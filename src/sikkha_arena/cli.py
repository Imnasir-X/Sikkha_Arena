"""Command-line interface: `sikkha-arena <command> ...`."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from collections import Counter
from itertools import islice
from pathlib import Path

from . import __version__
from .loader import (
    DataError,
    item_hash,
    load_items,
    load_jsonl,
    resolve_split,
    split_files,
    write_jsonl,
)
from .schema import validate_items


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_validate(a) -> int:
    rc = 0
    for src in a.paths:
        items = load_jsonl(resolve_split(src))
        errs = validate_items(items)
        from .verify import check_items

        n_checked, verr = check_items(items)
        errs += verr
        print(f"{src}: {len(items)} items, {n_checked} keys recomputed, {len(errs)} errors")
        for e in errs:
            print("  -", e)
        rc |= bool(errs)
    return rc


def cmd_stats(a) -> int:
    from .curriculum import class_band, resolve_stream

    items = load_items(a.split)
    _print(
        {
            "n": len(items),
            "task_type": Counter(i["task_type"] for i in items),
            "class_band": Counter(class_band(i["class_level"]) for i in items),
            "subject": Counter(i["subject"] for i in items),
            "stream": Counter(resolve_stream(i) for i in items),
            "chapter": dict(sorted(Counter(i["chapter"]["number"] for i in items).items())),
            "difficulty": Counter(i["difficulty"] for i in items),
            "thinking_level": Counter(i["thinking_level"] for i in items),
            "verified": Counter(str(i["verified"]) for i in items),
            "mcq_key_labels": Counter(
                i["answer_key"]["label"] for i in items if i["task_type"] == "mcq"
            ),
        }
    )
    return 0


def cmd_subjects(_a) -> int:
    from .curriculum import SUBJECTS

    for subject in SUBJECTS.values():
        classes = sorted({c for offer in subject.offers for c in offer.classes})
        streams = []
        for offer in subject.offers:
            for stream in offer.streams:
                if stream not in streams:
                    streams.append(stream)
        print(
            f"{subject.key}\t{subject.name_bn}\tclasses={','.join(map(str, classes))}\t"
            f"streams={','.join(streams)}\thsc_papers={subject.hsc_papers}"
        )
    return 0


def cmd_coverage(a) -> int:
    from .curriculum import coverage

    report = coverage(load_items(a.split))
    _print({k: v for k, v in report.items() if k != "slots"})
    for slot in report["slots"]:
        if a.missing and slot["n_items"]:
            continue
        print(
            f"{slot['class_band']:8} {slot['stream']:10} {slot['subject']:28} "
            f"items={slot['n_items']} verified={slot['n_verified']}"
        )
    return 0


def _adapter_kwargs(a, spec: str = "") -> dict:
    kw = {}
    if getattr(a, "base_url", None):
        kw["base_url"] = a.base_url
    if getattr(a, "api_key_env", None):
        kw["api_key_env"] = a.api_key_env
    if spec.startswith("mock-"):
        return kw
    if getattr(a, "allow_retention", False) and spec.startswith("openrouter:"):
        kw["allow_retention"] = True
    if getattr(a, "no_temperature", False):
        kw["temperature"] = None
    elif getattr(a, "temperature", None) is not None:
        kw["temperature"] = a.temperature
    if getattr(a, "max_tokens", None) is not None:
        kw["max_tokens"] = a.max_tokens
    return kw


def cmd_run(a) -> int:
    from .adapters import make_adapter
    from .grounding import make_grounding
    from .harness import BudgetReached, run
    from .judge import Judge

    model = make_adapter(a.model, **_adapter_kwargs(a, a.model))
    judge = Judge(make_adapter(a.judge, **_adapter_kwargs(a, a.judge))) if a.judge else None
    grounding = (
        make_grounding(
            a.grounding,
            bundle=a.mcp_bundle,
            mcp_command=shlex.split(a.mcp_command) if a.mcp_command else None,
            id_map_path=a.id_map,
            topic_tool=a.mcp_topic_tool,
            topic_arg=a.mcp_topic_arg,
            search_tool=a.mcp_search_tool,
            search_arg=a.mcp_search_arg,
        )
        if a.grounding != "none"
        else make_grounding("none")
    )
    safe = a.model.replace("/", "_").replace(":", "_")
    # Judged and unjudged runs are different results, so they get different folders.
    judged = "__judge-" + a.judge.replace("/", "_").replace(":", "_") if a.judge else ""
    out = Path(a.out) / f"{a.split}__{safe}__{a.grounding}{judged}"
    left = a.max_cost
    try:
        for number in range(1, a.runs + 1):
            # The first run keeps the plain folder, so adding repeats later reuses it.
            folder = out / f"run-{number}" if number > 1 else out
            summary = run(
                resolve_split(a.split),
                model,
                folder,
                grounding=grounding,
                judge=judge,
                split_name=a.split if a.split in ("dev", "test") else Path(a.split).stem,
                workers=a.workers,
                limit=a.limit,
                send_private=a.send_private,
                max_cost=left,
                run_number=number,
            )
            if left is not None:
                left = max(0.0, left - summary["cost_usd_this_command"])
            print(f"wrote {folder}/predictions.jsonl and summary.json")
            _print(_run_report(summary))
    except (ValueError, BudgetReached) as exc:
        print(exc)
        return 1
    finally:
        grounding.close()
    return 0


def _run_report(summary: dict) -> dict:
    return {
        "model": summary["model"],
        "run_number": summary["run_number"],
        "grounding_mode": summary["grounding_mode"],
        "n_items": summary["n_items"],
        "overall_pct_marks": summary["overall_pct_marks"],
        "overall_pct_ci95": summary["threshold"]["overall_pct_ci95"],
        "by_band": summary["threshold"]["by_band"],
        "comparable": summary["threshold"]["comparable"],
        "threshold_status": summary["threshold"]["status"],
        "not_comparable_because": summary["threshold"]["reasons"],
        "n_errors": summary["n_errors"],
        "n_judge_errors": summary["n_judge_errors"],
        "n_unparsed": summary["n_unparsed"],
        "usage": summary["usage"],
    }


def cmd_leaderboard(a) -> int:
    from .leaderboard import build_rows, collect, write

    rows = build_rows(collect(a.results), a.split)
    md, cs = write(rows, a.split, a.out)
    print(md.read_text(encoding="utf-8"))
    print(f"wrote {md} and {cs}")
    return 0


def cmd_review_export(a) -> int:
    from .review import export_sheet

    items = []
    for s in a.splits:
        items += load_items(s)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    n = export_sheet(items, a.out)
    print(f"wrote {n} rows to {a.out}")
    return 0


def cmd_review_agreement(a) -> int:
    from .review import agreement_report, read_sheet

    rep = agreement_report(read_sheet(a.sheet))
    _print(rep)
    if a.out:
        Path(a.out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def cmd_review_apply(a) -> int:
    from .review import apply_reviews, read_sheet

    rows = read_sheet(a.sheet)
    path = resolve_split(a.split)
    items, counts = apply_reviews(load_jsonl(path), rows)
    errs = validate_items(items)
    if errs:
        print("refusing to write: items invalid after applying reviews", *errs, sep="\n  - ")
        return 1
    if a.out:
        write_jsonl(a.out, items)
    else:
        rest = iter(items)  # same order as they were read, file by file
        for file in split_files(path):
            write_jsonl(file, list(islice(rest, len(load_jsonl(file)))))
    _print(counts)
    return 0


def cmd_calib_sheet(a) -> int:
    from .calibration import make_sheet

    paths = [resolve_split(split) for split in a.split]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    n = make_sheet(paths, a.predictions, a.out, n=a.n, seed=a.seed)
    print(f"wrote {n} answers to {a.out} for human scoring (target 50)")
    return 0


def cmd_calib_run(a) -> int:
    from .adapters import make_adapter
    from .calibration import run_calibration
    from .judge import Judge

    try:
        rep = run_calibration(
            a.sheet,
            Judge(make_adapter(a.judge, **_adapter_kwargs(a, a.judge))),
            a.out_csv,
            send_private=a.send_private,
        )
    except ValueError as exc:
        print(exc)
        return 1
    _print(rep)
    if a.report:
        Path(a.report).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    if not rep.get("decision", {}).get("accepted"):
        print("judge not accepted")
        return 2
    return 0


def cmd_pilot_check(a) -> int:
    from .pilot import check_pilot

    report = check_pilot(a.sets)
    for name, row in report["sets"].items():
        print(f"{name:14} {row['n']:2}/{row['target']} questions, {row['n_verified']:2} verified")
        for gap in row["gaps"]:
            print("  still needed:", gap)
    for error in report["errors"]:
        print("  error:", error)
    unfinished = any(row["gaps"] for row in report["sets"].values())
    return int(bool(report["errors"]) or (a.complete and unfinished))


def cmd_import_sheets(a) -> int:
    from .importer import import_set

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe cannot print Bangla otherwise
    try:
        report = import_set(a.set, write=not a.dry_run, finish=a.finish)
    except DataError as exc:
        print("Nothing was changed.", *str(exc).splitlines(), sep="\n  - ")
        return 1
    for writer, counts in report.writers.items():
        print(f"{writer}:", ", ".join(f"{n} {what}" for what, n in counts.items()) or "nothing yet")
    print(
        f"{len(report.verified)} verified, {len(report.to_fix)} to fix, "
        f"{len(report.waiting)} waiting for review"
    )
    for title, lines in (
        ("Mistakes in the sheets (these rows were left out)", report.problems),
        ("Reviewers want changes", report.to_fix),
        ("Worth a look", report.notes),
    ):
        if lines:
            print(f"\n{title}:", *lines, sep="\n  - ")
    print()
    if report.chosen:
        print("Final set:", ", ".join(f"{n} {split}" for split, n in report.chosen.items()))
    if a.dry_run:
        print("Dry run: nothing was written.")
    for path in report.written:
        print("wrote", path)
    if report.first_reviews:
        print("agreement between reviewers: sikkha_arena review-agreement", report.first_reviews)
    return int(bool(report.problems))


def cmd_quality(a) -> int:
    from .quality import check_quality

    items = [item for path in a.paths for item in load_jsonl(resolve_split(path))]
    found = check_quality(items)
    print(f"{len(items)} questions, {len(found)} things to clean")
    for line in found:
        print("  -", line)
    return int(bool(found))


def cmd_commit(a) -> int:
    items = load_jsonl(resolve_split(a.split))
    lines = [f"{it['id']}  sha256:{item_hash(it)}" for it in items]
    text = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {len(lines)} commitments to {a.out}")
    else:
        sys.stdout.write(text)
    return 0


def _positive(text: str) -> int:
    if (n := int(text)) < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sikkha-arena", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("validate", help="schema-check items and recompute numeric keys")
    s.add_argument("paths", nargs="+", help="split names (dev/test) or JSONL paths")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("stats", help="counts by type, class band, subject, stream")
    s.add_argument("split", nargs="?", default="dev")
    s.set_defaults(fn=cmd_stats)

    s = sub.add_parser("subjects", help="list every subject the harness can score")
    s.set_defaults(fn=cmd_subjects)

    s = sub.add_parser("coverage", help="items present against every subject slot")
    s.add_argument("split", nargs="?", default="dev")
    s.add_argument("--missing", action="store_true", help="print only slots with no items")
    s.set_defaults(fn=cmd_coverage)

    s = sub.add_parser("run", help="evaluate a model")
    s.add_argument("--model", required=True, help="mock-oracle | ollama:<m> | openrouter:<m> ...")
    s.add_argument("--split", default="dev", help="dev | test | path to JSONL")
    s.add_argument("--judge", help="adapter spec for the written-answer judge")
    s.add_argument("--grounding", default="none", choices=["none", "search", "topic"])
    s.add_argument("--mcp-command", help='e.g. "npx -y nctb-mcp" (live stdio MCP server)')
    s.add_argument("--mcp-bundle", help="path to nctb-mcp bundled JSON (offline)")
    s.add_argument("--id-map", default="data/topic_ids.csv", help="provisional->shared topic ids")
    s.add_argument("--mcp-topic-tool", default="get_topic")
    s.add_argument("--mcp-topic-arg", default="topic_id")
    s.add_argument("--mcp-search-tool", default="search_curriculum")
    s.add_argument("--mcp-search-arg", default="query")
    s.add_argument("--base-url")
    s.add_argument("--api-key-env")
    s.add_argument(
        "--temperature", type=float, help="default 0. A different value is not comparable."
    )
    s.add_argument(
        "--max-tokens", type=int, help="default 8192. A different value is not comparable."
    )
    s.add_argument(
        "--no-temperature",
        action="store_true",
        help="send no temperature, for a server that rejects it (OpenRouter is detected)",
    )
    s.add_argument("--runs", type=_positive, default=1, help="repeat the whole split N times")
    s.add_argument(
        "--max-cost",
        type=float,
        help="stop when this command has spent this many US dollars; "
        "answers already in progress still finish",
    )
    s.add_argument(
        "--send-private",
        action="store_true",
        help="allow private questions to go to a zero-retention online endpoint",
    )
    s.add_argument(
        "--allow-retention",
        action="store_true",
        help="OpenRouter: also use endpoints that may keep prompts. Not comparable.",
    )
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--limit", type=int)
    s.add_argument("--out", default="results")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("leaderboard", help="build Markdown/CSV leaderboard from results/")
    s.add_argument("--results", default="results")
    s.add_argument("--split", default="dev")
    s.add_argument("--out", default="leaderboard")
    s.set_defaults(fn=cmd_leaderboard)

    s = sub.add_parser("review-export", help="two-reviewer CSV sheet")
    s.add_argument("--splits", nargs="+", default=["dev", "test"])
    s.add_argument(
        "--out", default="data/private/review/review_sheet.csv", help="private: includes test items"
    )
    s.set_defaults(fn=cmd_review_export)

    s = sub.add_parser("review-agreement", help="percent agreement + Cohen's kappa")
    s.add_argument("sheet")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_review_agreement)

    s = sub.add_parser("review-apply", help="set verified=true where both reviewers accept")
    s.add_argument("sheet")
    s.add_argument("--split", required=True)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_review_apply)

    s = sub.add_parser("calib-sheet", help="sample written answers for human scoring")
    s.add_argument("--split", nargs="+", default=["dev"])
    s.add_argument("--predictions", nargs="+", required=True)
    s.add_argument("--n", type=int, default=50)
    s.add_argument("--seed", type=int, default=13)
    s.add_argument("--out", default="data/private/review/judge_calibration_sheet.csv")
    s.set_defaults(fn=cmd_calib_sheet)

    s = sub.add_parser(
        "calib-run", help="score human-graded answers with the judge, report agreement"
    )
    s.add_argument("sheet")
    s.add_argument("--judge", required=True)
    s.add_argument("--base-url")
    s.add_argument("--api-key-env")
    s.add_argument("--out-csv")
    s.add_argument("--report")
    s.add_argument("--send-private", action="store_true", help="as for `run`")
    s.add_argument("--no-temperature", action="store_true", help="as for `run`")
    s.set_defaults(fn=cmd_calib_run)

    s = sub.add_parser("pilot-check", help="compare the pilot question files with the plan")
    s.add_argument("sets", nargs="*", help="for example physics-ssc (default: all eight)")
    s.add_argument("--complete", action="store_true", help="fail while anything is still needed")
    s.set_defaults(fn=cmd_pilot_check)

    s = sub.add_parser("import-sheets", help="turn filled teacher sheets into question files")
    s.add_argument("set", help="for example physics-ssc; reads data/private/sheets/<set>/")
    s.add_argument("--dry-run", action="store_true", help="check the sheets and write nothing")
    s.add_argument("--finish", action="store_true", help="pick the final 50 and the 10 public ones")
    s.set_defaults(fn=cmd_import_sheets)

    s = sub.add_parser("quality", help="find answer patterns, repeats and empty rubrics")
    s.add_argument("paths", nargs="+", help="split names or JSONL files, checked together")
    s.set_defaults(fn=cmd_quality)

    s = sub.add_parser("commit", help="SHA-256 commitments for a (private) split")
    s.add_argument("split")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_commit)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
