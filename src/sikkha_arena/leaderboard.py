"""Leaderboard: collect run summaries, pair with/without-MCP runs, emit Markdown + CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def collect(results_dir: str | Path) -> list[dict]:
    return [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(Path(results_dir).glob("**/summary.json"))
    ]


def _pct(s: dict, group: str, key: str):
    return s.get("by", {}).get(group, {}).get(key, {}).get("pct")


def _fmt(v) -> str:
    return "—" if v is None else f"{v:.1f}"


def _mean(values: list) -> float | None:
    known = [v for v in values if v is not None]
    return round(sum(known) / len(known), 2) if known else None


def _same_questions(runs: list[dict]) -> list[dict]:
    """Repeat runs of what the newest run measured. Older versions are not averaged in."""
    fields = ("data_sha256_of_item_hashes", "prompt_version", "scoring_version")
    newest = max(runs, key=lambda s: s.get("timestamp_utc") or "")
    return [s for s in runs if all(s.get(f) == newest.get(f) for f in fields)]


def _mean_group(runs: list[dict], group: str) -> dict:
    keys = {k: None for s in runs for k in s.get("by", {}).get(group, {})}
    return {k: _mean([_pct(s, group, k) for s in runs]) for k in keys}


def _cost(run: dict) -> float | None:
    """What the model's own answers cost. The judge is the benchmark's cost, not the model's."""
    used = (run.get("usage") or {}).get("model") or {}
    return used.get("cost_usd") if not used.get("calls_without_cost") else None


def build_rows(summaries: list[dict], split: str) -> list[dict]:
    """One row per (model, judge), averaged over repeat runs of the same questions."""
    found: dict[tuple, dict] = {}
    for s in summaries:
        if s.get("split") != split:
            continue
        modes = found.setdefault((s["model"], s.get("judge")), {})
        modes.setdefault(s.get("grounding_mode", "none"), []).append(s)
    rows = []
    for (model, judge), modes in found.items():
        modes = {mode: _same_questions(runs) for mode, runs in modes.items()}
        overall = {m: _mean([s["overall_pct_marks"] for s in runs]) for m, runs in modes.items()}
        base, mcp = overall.get("none"), overall.get("search")
        ref = modes.get("none") or modes.get("search") or modes.get("topic")
        types = _mean_group(ref, "task_type")
        row = {
            "model": model,
            "judge": judge or "none (exact/numeric only)",
            "n_items": ref[0]["n_items"],
            "n_runs": len(ref),
            "overall_no_mcp": base,
            "overall_mcp_search": mcp,
            "delta_mcp_search": (
                round(mcp - base, 2) if base is not None and mcp is not None else None
            ),
            "overall_mcp_topic": overall.get("topic"),
            "mcq": types.get("mcq"),
            "short_answer": types.get("short_answer"),
            "srijonshil": types.get("srijonshil"),
            "cost_usd_per_run": (
                sum(costs) / len(costs) if None not in (costs := [_cost(s) for s in ref]) else None
            ),
            "chapters": _mean_group(ref, "chapter"),
            "bands": _mean_group(ref, "class_band"),
            "subjects": _mean_group(ref, "subject"),
            "prompt_version": ref[0].get("prompt_version"),
            "n_verified_items": ref[0].get("n_verified_items"),
            "comparable": all((s.get("threshold") or {}).get("comparable") for s in ref),
            "n_failed": sum(
                s.get("n_errors", 0) + s.get("n_judge_errors", 0)
                for runs in modes.values()
                for s in runs
            ),
        }
        rows.append(row)
    rows.sort(key=lambda r: -(r["overall_no_mcp"] or r["overall_mcp_search"] or 0))
    return rows


def to_markdown(rows: list[dict], split: str) -> str:
    out = [
        f"## Sikkha_Arena — {split} split",
        "",
        "Scores are % of available marks. Read them by class band: primary (5), junior (6–8),",
        "SSC (9–10) and college HSC (11–12). One average is not a pass. MCQ is exact match;",
        "numeric answers use tolerance; written answers use the named judge.",
        "Δ = with MCP (search grounding) minus without.",
        "",
        "| # | Model | Judge | Items | No MCP | MCP (search) | Δ | MCP (topic, upper bound) "
        "| MCQ | Short | Srijonshil | Runs | Cost per run (US$) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        d = r["delta_mcp_search"]
        out.append(
            f"| {i} | {r['model']} | {r['judge']} | {r['n_items']} | {_fmt(r['overall_no_mcp'])} "
            f"| {_fmt(r['overall_mcp_search'])} | {'—' if d is None else f'{d:+.1f}'} "
            f"| {_fmt(r['overall_mcp_topic'])} | {_fmt(r['mcq'])} | {_fmt(r['short_answer'])} "
            f"| {_fmt(r['srijonshil'])} | {r['n_runs']} "
            f"| {'—' if r['cost_usd_per_run'] is None else format(r['cost_usd_per_run'], '.4f')} |"
        )
    bands = [b for b in ("primary", "junior", "ssc", "hsc") if any(b in r["bands"] for r in rows)]
    if bands:
        out += ["", "### By class band (no-MCP run where available)", ""]
        out.append("| Model | " + " | ".join(bands) + " |")
        out.append("|---|" + "---|" * len(bands))
        for r in rows:
            out.append(
                "| "
                + r["model"]
                + " | "
                + " | ".join(_fmt(r["bands"].get(b)) for b in bands)
                + " |"
            )
    subjects = sorted({s for r in rows for s in r["subjects"]})
    if len(subjects) > 1:
        out += ["", "### By subject (no-MCP run where available)", ""]
        out.append("| Model | " + " | ".join(subjects) + " |")
        out.append("|---|" + "---|" * len(subjects))
        for r in rows:
            cells = " | ".join(_fmt(r["subjects"].get(s)) for s in subjects)
            out.append(f"| {r['model']} | {cells} |")
    chapters = sorted({c for r in rows for c in r["chapters"]})
    # Chapter 3 of physics and chapter 3 of civics have nothing in common.
    if chapters and len(subjects) <= 1:
        out += ["", "### Per-chapter breakdown (no-MCP run where available)", ""]
        out.append("| Model | " + " | ".join(chapters) + " |")
        out.append("|---|" + "---|" * len(chapters))
        for r in rows:
            out.append(
                f"| {r['model']} | "
                + " | ".join(_fmt(r["chapters"].get(c)) for c in chapters)
                + " |"
            )
    broken = [r for r in rows if r.get("n_failed")]
    if broken:
        out += [
            "",
            "> Incomplete runs: "
            + ", ".join(f"{r['model']} ({r['n_failed']} failed)" for r in broken)
            + ". Their percentages leave out the failed answers. Rerun before comparing them.",
        ]
    if rows and not any(r["n_verified_items"] for r in rows):
        out += [
            "",
            "> Warning: no item in this split has passed two-reviewer verification yet "
            "(verified=false). Treat these numbers as a harness demo, not as results.",
        ]
    return "\n".join(out) + "\n"


def write(rows: list[dict], split: str, out_dir: str | Path) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / f"leaderboard_{split}.md"
    md.write_text(to_markdown(rows, split), encoding="utf-8")
    cs = out_dir / f"leaderboard_{split}.csv"
    cols = [k for k in (rows[0] if rows else {}) if k not in {"chapters", "bands", "subjects"}]
    with cs.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in cols})
    return md, cs
