"""Evaluation harness: run a model over a split, score, and write predictions + summary."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import __version__
from .adapters.base import Adapter, Reply
from .curriculum import BAND_ORDER, STREAM_ORDER, describe, exam_label
from .grounding import Grounding, NoGrounding
from .judge import JUDGE_PROMPT_VERSION, Judge
from .loader import is_private, item_hash, load_jsonl
from .normalize import normalize_text
from .prompts import (
    PROMPT_FINGERPRINT,
    PROMPT_VERSION,
    mcq_messages,
    short_messages,
    srijonshil_messages,
)
from .protocol import (
    UNSCORED,
    failed_units,
    left_the_machine,
    may_be_retained,
    protocol_card,
    same_model,
    threshold_block,
)
from .scoring import (
    SCORING_VERSION,
    Score,
    number_is_enough,
    score_mcq,
    score_numeric,
    score_text,
)


class Usage:
    """Adds up what one item, or one run, used. Costs are what the server billed."""

    SUMS = ("input_tokens", "output_tokens", "reasoning_tokens", "cost_usd", "seconds")

    def __init__(self):
        self.roles: dict[str, dict] = {}

    def add(self, role: str, reply: Reply) -> None:
        served = reply.usage.get("provider")
        self.merge(
            role,
            {
                "calls": 1,
                "calls_without_cost": int("cost_usd" not in reply.usage),
                "cut_off": int(reply.cut_off),
                **{k: reply.usage[k] for k in self.SUMS if k in reply.usage},
                **({"providers": {served: 1}} if served else {}),
            },
        )

    def merge(self, role: str, other: dict) -> None:
        total = self.roles.setdefault(role, {})
        for key, value in other.items():
            if key == "providers":
                into = total.setdefault(key, {})
                for name, n in value.items():
                    into[name] = into.get(name, 0) + n
            else:
                total[key] = round(total.get(key, 0) + value, 8)

    def merge_all(self, roles: dict | None) -> None:
        for role, other in (roles or {}).items():
            self.merge(role, other)

    @property
    def cost(self) -> float:
        return sum(r.get("cost_usd", 0) for r in self.roles.values())


class BudgetReached(RuntimeError):
    """The run stopped at --max-cost. Everything already paid for is saved."""


def _auto_text_key(key: dict) -> bool:
    """True if a text key is a short term (<= 3 words) that string matching can score."""
    refs = [key["text"], *key.get("aliases", [])]
    return any(0 < len(normalize_text(r).split()) <= 3 for r in refs)


def _score_written(
    text: str,
    question: str,
    source: dict,
    rubric: list[dict],
    marks: float,
    judge: Judge | None,
    exam: str = "",
    spent: Usage | None = None,
) -> Score:
    """Number answers: auto-scored (full marks or 0). Others: judge if given, else match."""
    key = source["answer_key"]
    if number_is_enough(source):
        return score_numeric(text, key, marks)
    if judge is None and ("numeric" in key or not _auto_text_key(key)):
        # Explanatory answer and no judge: not auto-scorable; excluded from the totals.
        return Score(0, marks, "needs_judge")
    if judge is not None and not text.strip():
        return Score(0, marks, "unparsed")  # nothing to grade
    if judge is not None:
        # A judge that fails says nothing about the answer, so it is not a zero.
        try:
            score, reply = judge.grade_reply(question, key["text"], rubric, marks, text, exam=exam)
            raw = reply.text
            if spent is not None:
                spent.add("judge", reply)
        except Exception as exc:
            return Score(0, marks, "judge_error", detail=str(exc)[:300])
        if score is None:
            return Score(0, marks, "judge_error", detail=f"unparsed judge output: {raw[:200]}")
        return Score(score, marks, "judge", detail=raw[:300])
    return score_text(text, key, marks)


def eval_item(item: dict, model: Adapter, grounding: Grounding, judge: Judge | None = None) -> dict:
    """Evaluate one item; returns a prediction record."""
    rec: dict = {
        "id": item.get("id"),
        "task_type": item.get("task_type"),
        "topic_id": item.get("topic_id"),
        "chapter": (item.get("chapter") or {}).get("number"),
        "thinking_level": item.get("thinking_level"),
    }
    spent = Usage()

    def ask(messages: list[dict], meta: dict) -> str:
        reply = model.complete(messages, meta=meta)
        spent.add("model", reply)
        return reply.text

    try:
        info = describe(item)
        exam = exam_label(info)
        rec.update(
            class_band=info["class_band"],
            subject=info["subject"],
            stream=info["stream"],
            class_level=info["class_level"],
        )
        ctx = grounding.context(item, item["question"]) if grounding.mode != "none" else ""
        meta = {"item": item, "grounding": ctx}
        rec["grounded"] = bool(ctx)
        if item["task_type"] == "mcq":
            out = ask(mcq_messages(item, ctx), meta=meta)
            sc = score_mcq(out, item)
            rec.update(output=out, **_flat(sc))
        elif item["task_type"] == "short_answer":
            out = ask(short_messages(item, ctx), meta=meta)
            sc = _score_written(
                out,
                item["question"],
                item,
                item["marking_rubric"],
                item["max_marks"],
                judge,
                exam,
                spent,
            )
            rec.update(output=out, **_flat(sc))
        else:
            parts = []
            for part in item["parts"]:
                out = ask(srijonshil_messages(item, part, ctx), meta={**meta, "part": part})
                sc = _score_written(
                    out,
                    f"{item['question']}\n({part['label']}) {part['question']}",
                    part,
                    part["marking_rubric"],
                    part["marks"],
                    judge,
                    exam,
                    spent,
                )
                parts.append(
                    {
                        "label": part["label"],
                        "thinking_level": part["thinking_level"],
                        "output": out,
                        **_flat(sc),
                    }
                )
            rec["parts"] = parts
            scored = [p for p in parts if p["method"] not in UNSCORED]
            rec["score"] = sum(p["score"] for p in scored)
            rec["max_marks"] = sum(p["max_marks"] for p in scored)
            rec["n_parts_needing_judge"] = sum(p["method"] == "needs_judge" for p in parts)
            rec["n_parts_judge_error"] = sum(p["method"] == "judge_error" for p in parts)
            rec["method"] = "parts"
    except Exception as exc:  # record failures instead of aborting the run
        rec.update(score=0, max_marks=item["max_marks"], method="error", detail=str(exc)[:300])
    rec["usage"] = spent.roles
    return rec


def _flat(sc: Score) -> dict:
    d = sc.to_dict()
    return {k: v for k, v in d.items() if v is not None}


def summarize(preds: list[dict]) -> dict:
    """Marks-weighted scores overall and by task type, chapter, topic and thinking level."""

    def bucket():
        return {"score": 0.0, "max": 0.0, "n": 0}

    groups: dict[str, dict] = defaultdict(lambda: defaultdict(bucket))
    total = bucket()
    errors = unparsed = needs_judge = judge_errors = 0
    for p in preds:
        needs_judge += int(p.get("method") == "needs_judge")
        needs_judge += p.get("n_parts_needing_judge", 0)
        judge_errors += int(p.get("method") == "judge_error")
        judge_errors += p.get("n_parts_judge_error", 0)
        # A creative item whose every part still needs a judge has no marks to add.
        unscored_item = p.get("method") == "parts" and not p.get("max_marks")
        if p.get("method") == "error":
            errors += 1
        if p.get("method") in UNSCORED or unscored_item:
            continue
        for key, val in (
            ("task_type", p["task_type"]),
            ("chapter", f"ch{int(p['chapter']):02d}"),
            ("topic", p["topic_id"]),
            ("class_band", p.get("class_band") or "unknown"),
            ("subject", p.get("subject") or "unknown"),
            ("stream", p.get("stream") or "unknown"),
        ):
            g = groups[key][val]
            g["score"] += p["score"]
            g["max"] += p["max_marks"]
            g["n"] += 1
        # Thinking level: srijonshil parts count at their own levels.
        units = p.get("parts") or [p]
        for u in units:
            if u.get("method") in UNSCORED:
                continue
            g = groups["thinking_level"][u["thinking_level"]]
            g["score"] += u["score"]
            g["max"] += u["max_marks"]
            g["n"] += 1
            unparsed += u.get("method") == "unparsed"
        total["score"] += p["score"]
        total["max"] += p["max_marks"]
        total["n"] += 1

    for band in BAND_ORDER:
        groups["class_band"].setdefault(band, {"score": 0.0, "max": 0.0, "n": 0})

    def pct(b):
        return round(100 * b["score"] / b["max"], 2) if b["max"] else None

    def ordered(group: str, mapping: dict) -> list:
        if group == "class_band":
            first = [name for name in BAND_ORDER if name in mapping]
        elif group == "stream":
            first = [name for name in STREAM_ORDER if name in mapping]
        else:
            first = []
        rest = sorted(name for name in mapping if name not in first)
        return first + rest

    by = {
        k: {
            name: {"pct": pct(b), "n": b["n"], "score": b["score"], "max": b["max"]}
            for name in ordered(k, v)
            for b in [v[name]]
        }
        for k, v in groups.items()
    }
    task_pcts = [b["pct"] for b in by.get("task_type", {}).values() if b["pct"] is not None]
    return {
        "overall_pct_marks": pct(total),
        "macro_task_type_pct": round(sum(task_pcts) / len(task_pcts), 2) if task_pcts else None,
        "n_items": len(preds),
        "n_scored_items": total["n"],
        "n_errors": errors,
        "n_judge_errors": judge_errors,
        "n_unparsed": unparsed,
        "n_units_needing_judge": needs_judge,
        "by": by,
    }


def _adapter_key(adapter) -> dict:
    return {
        name: getattr(adapter, name, None)
        for name in ("name", "base_url", "temperature", "max_tokens", "seed", "no_retention")
    }


def _record_key(item: dict, model: Adapter, grounding: Grounding, judge: Judge | None) -> str:
    """Identifies everything that decides one item's score.

    A resumed run reuses a saved answer only when this is unchanged, so an edited
    question, a new prompt or an added judge is always evaluated again.
    """
    parts = {
        "item": item_hash(item),
        "prompt": PROMPT_FINGERPRINT,
        "scoring": SCORING_VERSION,
        "model": _adapter_key(model),
        "grounding": grounding.fingerprint(),
        "judge": [JUDGE_PROMPT_VERSION, _adapter_key(judge.adapter)] if judge else None,
    }
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _keep_old_predictions(path: Path) -> None:
    """Copy predictions aside before a run that would drop some of them."""
    n = 1
    while (old := path.with_name(f"predictions.old-{n}.jsonl")).exists():
        n += 1
    shutil.copy2(path, old)


def _read_predictions(path: Path) -> list[dict]:
    """Saved records. A run killed while writing can leave a broken last line."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and "id" in record:
            records.append(record)
    return records


def _write_predictions(path: Path, records: list[dict]) -> None:
    """Replace the file in one step, so a crash leaves the old one or the new one."""
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def run(
    data_path: str | Path,
    model: Adapter,
    out_dir: str | Path,
    *,
    grounding: Grounding | None = None,
    judge: Judge | None = None,
    split_name: str = "dev",
    workers: int = 4,
    limit: int | None = None,
    resume: bool = True,
    send_private: bool = False,
    max_cost: float | None = None,
    run_number: int = 1,
) -> dict:
    if same_model(model, judge):
        raise ValueError(
            f"judge {judge.name!r} is the model under test. Use a different model to grade."
        )
    graders = [model, *([judge.adapter] if judge else [])]
    available = load_jsonl(data_path)
    items = available[:limit] if limit else available
    if not items:
        raise ValueError(f"no questions in {data_path}")
    if is_private(items):
        for adapter in graders:
            guard_private(adapter, send_private)
    for adapter in graders:
        adapter.prepare()
    grounding = grounding or NoGrounding()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pred_path = out_dir / "predictions.jsonl"

    keys = {it["id"]: _record_key(it, model, grounding, judge) for it in items}
    done: dict[str, dict] = {}
    superseded = False
    for r in _read_predictions(pred_path):
        if failed_units(r):
            continue
        if resume and r.get("run_key") and r["run_key"] == keys.get(r["id"]):
            done[r["id"]] = r
        else:
            superseded = True
    todo = [it for it in items if it["id"] not in done]

    if todo and max_cost is not None and max_cost <= 0:
        raise BudgetReached(f"no money left for {out_dir}; raise --max-cost to continue")
    if todo and (out_dir / "summary.json").exists():
        # It describes the earlier answers. A stopped run must not leave it looking current.
        os.replace(out_dir / "summary.json", out_dir / "summary.stale.json")

    # MCP stdio clients are not thread-safe; serialise when grounding is live.
    n_workers = 1 if grounding.source == "mcp" else max(1, workers)
    if superseded:
        _keep_old_predictions(pred_path)
    _write_predictions(pred_path, list(done.values()))
    by_id = dict(done)
    spent = Usage()  # by this command, including attempts that failed
    stopped = ""
    lock = threading.Lock()
    remote = {"model"} if left_the_machine(model) else set()
    if judge and left_the_machine(judge.adapter):
        remote.add("judge")

    def work(item: dict) -> dict | None:
        """One item, or None when the budget ran out before it started."""
        nonlocal stopped
        if stopped:
            return None
        record = eval_item(item, model, grounding, judge)
        with lock:
            spent.merge_all(record["usage"])
            if max_cost is not None and not stopped:
                if any(spent.roles.get(role, {}).get("calls_without_cost") for role in remote):
                    stopped = "the server does not report cost, so --max-cost cannot work"
                elif spent.cost >= max_cost:
                    stopped = f"spent ${spent.cost:.2f} of the ${max_cost:.2f} limit"
        return record

    # Each answer is saved as it arrives, so an interrupted run resumes from there.
    with (
        ThreadPoolExecutor(max_workers=n_workers) as pool,
        pred_path.open("a", encoding="utf-8") as fh,
        (out_dir / "usage.jsonl").open("a", encoding="utf-8") as usage_log,
    ):
        futures = [pool.submit(work, it) for it in todo]
        try:
            for future in as_completed(futures):
                r = future.result()
                if r is None:
                    continue
                r["run_key"] = keys[r["id"]]
                by_id[r["id"]] = r
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                fh.flush()
                # Never rewritten, so it still holds the cost of answers later replaced.
                usage_log.write(json.dumps({"id": r["id"], "usage": r["usage"]}) + "\n")
                usage_log.flush()
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    if stopped and len(by_id) < len(items):
        raise BudgetReached(
            f"stopped: {stopped}. {len(by_id)} of {len(items)} items are saved; "
            "run the command again to continue."
        )
    preds = [by_id[it["id"]] for it in items]
    _write_predictions(pred_path, preds)

    summary = {
        "benchmark": "sikkha-arena",
        "harness_version": __version__,
        "prompt_version": PROMPT_VERSION,
        "scoring_version": SCORING_VERSION,
        "judge": judge.name if judge else None,
        "judge_prompt_version": JUDGE_PROMPT_VERSION if judge else None,
        "model": model.name,
        "split": split_name,
        "run_number": run_number,
        "grounding_mode": grounding.mode,
        "grounding_source": grounding.source,
        "data_sha256_of_item_hashes": _data_fingerprint(items),
        "item_version": sorted({it.get("version", "?") for it in items}),
        "n_verified_items": sum(1 for it in items if it.get("verified") is True),
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        **summarize(preds),
        "usage": _usage_summary(preds, out_dir / "usage.jsonl"),
    }
    summary["protocol"] = protocol_card(model, judge)
    summary["threshold"] = threshold_block(
        items,
        preds,
        model,
        summary.get("by", {}).get("class_band", {}),
        n_available=len(available),
        judge=judge,
    )
    summary["cost_usd_this_command"] = round(spent.cost, 6)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def guard_private(adapter: Adapter, send_private: bool) -> None:
    """The private split may leave this computer only on purpose, and never to be kept."""
    if not left_the_machine(adapter):
        return
    if may_be_retained(adapter):
        raise ValueError(f"{adapter.name} may keep prompts, so it cannot get private questions")
    if not send_private:
        raise ValueError(
            f"{adapter.name} is not on this computer. Add --send-private to send it the "
            "private questions. It is asked to keep nothing."
        )


def _usage_summary(preds: list[dict], log: Path) -> dict:
    """Use behind these answers, and the full bill including replaced attempts."""
    current, ever = Usage(), Usage()
    for pred in preds:
        current.merge_all(pred.get("usage"))
    for line in _read_predictions(log):
        ever.merge_all(line.get("usage"))
    return {**current.roles, "cost_usd_with_retries": round(ever.cost, 6)}


def _data_fingerprint(items: list[dict]) -> str:
    h = hashlib.sha256()
    for it in items:
        h.update(item_hash(it).encode())
    return h.hexdigest()
