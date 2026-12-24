"""The pilot question sets, and a check of the files against docs/pilot-plan.md.

Each set has a public file (data/dev/pilot) and a private one (data/private/pilot),
both named like `physics-ssc.jsonl`. An error is something wrong with a question that
exists. A gap is something still to write.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .curriculum import class_band
from .loader import SPLIT_PATHS, load_jsonl
from .normalize import BN_LABELS, normalize_text
from .schema import validate_items
from .verify import check_items

PILOT_SETS = {
    "physics-ssc": ("physics", "ssc"),
    "physics-hsc": ("physics", "hsc"),
    "accounting-ssc": ("accounting", "ssc"),
    "accounting-hsc": ("accounting", "hsc"),
    "civics-ssc": ("civics", "ssc"),
    "civics-hsc": ("civics_good_governance", "hsc"),
    "bangla-ssc": ("bangla", "ssc"),
    "bangla-hsc": ("bangla", "hsc"),
}
# Written ahead of time for after the pilot. They live in a "next" folder inside each split
# folder, so a pilot run neither includes them nor pays for them.
NEXT_SETS = {
    "chemistry-ssc": ("chemistry", "ssc"),
    "chemistry-hsc": ("chemistry", "hsc"),
    "higher_mathematics-ssc": ("higher_mathematics", "ssc"),
    "higher_mathematics-hsc": ("higher_mathematics", "hsc"),
    "biology-ssc": ("biology", "ssc"),
    "biology-hsc": ("biology", "hsc"),
}
SETS = PILOT_SETS | NEXT_SETS
COUNTS = {
    "pilot-public": {"mcq": 6, "short_answer": 2, "srijonshil": 2},
    "pilot-private": {"mcq": 24, "short_answer": 8, "srijonshil": 8},
}
SET_SIZE = sum(n for counts in COUNTS.values() for n in counts.values())
DIFFICULTY = {"easy": 15, "medium": 22, "hard": 13}
DIFFICULTY_SLACK = 3
KEY_RANGE = (6, 9)
MIN_CHAPTERS = 6


def set_file(folder: Path, name: str) -> Path:
    """Where a set is kept inside a split folder."""
    return (folder / "next" if name in NEXT_SETS else folder) / f"{name}.jsonl"


def check_pilot(names: list[str] | None = None, paths: dict[str, Path] | None = None) -> dict:
    names = names or list(PILOT_SETS)
    unknown = [name for name in names if name not in SETS]
    if unknown:
        raise SystemExit(f"unknown set {', '.join(unknown)}; choose from {', '.join(SETS)}")
    paths = paths or SPLIT_PATHS
    errors = _stray_files(paths)
    seen_ids, seen_questions = _existing(paths)
    sets = {}
    # Every set is read, so a question copied from a set not asked about is still found.
    for name in SETS:
        found: list[str] = []
        items = []
        for split in COUNTS:
            file = set_file(paths[split], name)
            rows = load_jsonl(file) if file.exists() else []
            found += _check_items(rows, name, split, seen_ids, seen_questions)
            items += rows
        if name in names:
            errors += found
            sets[name] = {
                "n": len(items),
                "target": SET_SIZE,
                "n_verified": sum(item.get("verified") is True for item in items),
                "gaps": _gaps(items),
            }
    return {"sets": sets, "errors": errors}


def _stray_files(paths: dict[str, Path]) -> list[str]:
    return [
        f"{split}: {file.name} is not a pilot set, but a run would include it"
        for split in COUNTS
        for file in sorted(paths[split].glob("*.jsonl"))
        if file.stem not in PILOT_SETS
    ]


def _question_key(item: dict) -> str:
    parts = [part.get("question", "") for part in item.get("parts") or []]
    return normalize_text(" ".join([str(item.get("question", "")), *parts]))


def _existing(paths: dict[str, Path]) -> tuple[dict, dict]:
    """Ids and questions already used by the other splits."""
    ids: dict[str, str] = {}
    questions: dict[str, str] = {}
    for split, path in paths.items():
        if split in COUNTS or not path.exists():
            continue
        for item in load_jsonl(path):
            ids[item["id"]] = split
            questions[_question_key(item)] = item["id"]
    return ids, questions


def _check_items(rows: list[dict], name: str, split: str, ids: dict, questions: dict) -> list[str]:
    where = f"{split}/{name}"
    invalid = validate_items(rows)
    if invalid:
        return [f"{where}: {error}" for error in invalid]
    errors = [f"{where}: {error}" for error in check_items(rows)[1]]
    subject, band = SETS[name]
    for item in rows:
        iid = item["id"]
        if (item["subject"], class_band(item["class_level"])) != (subject, band):
            errors.append(f"{where}: {iid} is not {subject} for {band}")
        if item["split"] != split:
            errors.append(f"{where}: {iid} says split {item['split']!r}")
        if iid in ids:
            errors.append(f"{where}: {iid} is already used in {ids[iid]}")
        ids[iid] = where
        key = _question_key(item)
        if key in questions and questions[key] != iid:
            errors.append(f"{where}: {iid} repeats the question in {questions[key]}")
        questions[key] = iid
    return errors


def _gaps(items: list[dict]) -> list[str]:
    gaps = []
    for split, wanted in COUNTS.items():
        have = Counter(i.get("task_type") for i in items if i.get("split") == split)
        for task, target in wanted.items():
            if have[task] != target:
                gaps.append(f"{split} {task}: {have[task]} of {target}")
    if len(items) < SET_SIZE:
        return gaps  # balance is judged once the set is full
    level = Counter(i.get("difficulty") for i in items)
    for name, target in DIFFICULTY.items():
        if abs(level[name] - target) > DIFFICULTY_SLACK:
            gaps.append(f"difficulty {name}: {level[name]}, plan is about {target}")
    keys = Counter(i["answer_key"].get("label") for i in items if i.get("task_type") == "mcq")
    low, high = KEY_RANGE
    for label in BN_LABELS:
        if not low <= keys[label] <= high:
            gaps.append(f"MCQ answer {label}: {keys[label]} times, plan is {low} to {high}")
    chapters = {(i.get("paper"), (i.get("chapter") or {}).get("number")) for i in items}
    if len(chapters) < MIN_CHAPTERS:
        gaps.append(f"chapters: {len(chapters)}, plan is at least {MIN_CHAPTERS}")
    papers = Counter(i["paper"] for i in items if i.get("paper"))
    if papers and papers[1] != papers[2]:
        gaps.append(f"papers: {papers[1]} from paper 1 and {papers[2]} from paper 2")
    unverified = sum(i.get("verified") is not True for i in items)
    if unverified:
        gaps.append(f"review: {unverified} questions not verified")
    return gaps
