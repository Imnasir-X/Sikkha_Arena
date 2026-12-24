"""Load and filter Sikkha_Arena JSONL files."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEV_PATH = PROJECT_ROOT / "data" / "dev" / "dev.jsonl"
# Public college seed (schema 0.2). Separate from the physics dev file so the
# SSC seed stays the file the v0.1 tests and commitments describe.
COLLEGE_PATH = PROJECT_ROOT / "data" / "dev" / "college.jsonl"
PRIMARY_PATH = PROJECT_ROOT / "data" / "dev" / "primary.jsonl"
JUNIOR_PATH = PROJECT_ROOT / "data" / "dev" / "junior.jsonl"
# The test split is private: gitignored, never published, never sent to
# third-party APIs by maintainers except for scored evaluation runs.
PRIVATE_DIR = PROJECT_ROOT / "data" / "private"
TEST_PATH = PRIVATE_DIR / "test.jsonl"
# The pilot is one file per set, so these two splits are folders.
PILOT_PUBLIC = PROJECT_ROOT / "data" / "dev" / "pilot"
PILOT_PRIVATE = PRIVATE_DIR / "pilot"
SPLIT_PATHS = {
    "dev": DEV_PATH,
    "test": TEST_PATH,
    "college": COLLEGE_PATH,
    "primary": PRIMARY_PATH,
    "junior": JUNIOR_PATH,
    "pilot-public": PILOT_PUBLIC,
    "pilot-private": PILOT_PRIVATE,
}


PRIVATE_SPLITS = {"test", "pilot-private"}


class DataError(ValueError):
    pass


def split_files(path: str | Path) -> list[Path]:
    """The JSONL files behind a split: itself, or every one in a folder."""
    path = Path(path)
    return sorted(path.glob("*.jsonl")) if path.is_dir() else [path]


def load_jsonl(path: str | Path) -> list[dict]:
    path = Path(path)
    if path.is_dir():
        return [item for file in split_files(path) for item in load_jsonl(file)]
    if not path.exists():
        raise DataError(f"{path} not found")
    items: list[dict] = []
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise DataError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
    return items


def is_private(items: Iterable[dict]) -> bool:
    """True if any item is marked private or is in the private folder on this computer."""
    items = list(items)
    if any(item.get("split") in PRIVATE_SPLITS for item in items):
        return True
    ids = {item.get("id") for item in items}
    return any(
        item.get("id") in ids for file in PRIVATE_DIR.rglob("*.jsonl") for item in load_jsonl(file)
    )


def resolve_split(split_or_path: str | Path) -> Path:
    s = str(split_or_path)
    return SPLIT_PATHS[s] if s in SPLIT_PATHS else Path(s)


def load_items(
    split_or_path: str | Path = "dev",
    *,
    task_types: Iterable[str] | None = None,
    chapters: Iterable[int] | None = None,
    verified_only: bool = False,
    limit: int | None = None,
) -> list[dict]:
    """Load items from a split name ('dev'/'college'/'test') or a JSONL path."""
    items = load_jsonl(resolve_split(split_or_path))
    tts = set(task_types) if task_types else None
    chs = set(chapters) if chapters else None
    out = [
        it
        for it in items
        if (tts is None or it.get("task_type") in tts)
        and (chs is None or it.get("chapter", {}).get("number") in chs)
        and (not verified_only or it.get("verified") is True)
    ]
    return out[:limit] if limit else out


def item_hash(item: dict) -> str:
    """SHA-256 of an item's canonical JSON.

    Publishing these for the private test split commits to its content without
    revealing it; a later reveal can be checked against the commitment.
    """
    canonical = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_jsonl(path: str | Path, rows: Iterable[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
