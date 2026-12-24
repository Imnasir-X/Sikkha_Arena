"""Turn the filled teacher sheets of one pilot set into question files.

The sheets in data/private/sheets/<set>/ are the source: the question files are rebuilt from
them on every import, so a mistake is fixed in the sheet and never in the JSONL. A small
ledger (data/private/pilot/ledger/<set>.json) remembers what the sheets cannot say: the id
each question got, the exact wording a review was about, and which questions went public.

A question is verified only when two teachers who did not write it accept its current
wording. If the wording changes, the old reviews stop counting.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import chain
from pathlib import Path

from . import CANARY, loader
from .curriculum import BAND_ID, SUBJECTS, infer_stream
from .loader import DataError, load_jsonl, write_jsonl
from .normalize import BN_LABELS, bn_to_ascii_digits, nfc
from .pilot import COUNTS, SETS, _existing, _gaps, _question_key, set_file
from .review import REVIEWER_FIELDS, VERDICTS, YESNO, apply_reviews, sheet_columns
from .schema import SRIJONSHIL_PARTS, THINKING_LEVELS, validate_item
from .scoring import unit_of
from .verify import check_item, safe_eval
from .xlsx import Cell, read_workbook

PUBLIC, PRIVATE = "pilot-public", "pilot-private"
FIRST_ID = 101
AI_WRITER = "AI"  # initials for sheets drafted by an AI model; never allowed to review
SELECTION_TRIES = 3000

START, MCQ, SHORT, CREATIVE, REVIEW = "শুরু", "বহুনির্বাচনি", "সংক্ষিপ্ত", "সৃজনশীল", "যাচাই"
SUBJECT_NAMES = {
    "পদার্থবিজ্ঞান": "physics",
    "হিসাববিজ্ঞান": "accounting",
    "পৌরনীতি": "civics",
    "বাংলা": "bangla",
    "রসায়ন": "chemistry",
    "উচ্চতর গণিত": "higher_mathematics",
    "জীববিজ্ঞান": "biology",
}
LEVEL_NAMES = {"এসএসসি": "ssc", "এইচএসসি": "hsc"}
DIFFICULTY_NAMES = {"সহজ": "easy", "মাঝারি": "medium", "কঠিন": "hard"}
SKILL_NAMES = {name: key for key, name in THINKING_LEVELS.items()}

_META = ["নং", "অবস্থা", "পত্র (শুধু এইচএসসি)", "অধ্যায় নম্বর", "অধ্যায়ের নাম", "মান", "দক্ষতা"]
_SOURCE = "উৎস ও তারিখ (লাগলে)"
# The first row of each sheet. A moved or deleted column would put answers in the wrong place.
HEADERS = {
    MCQ: [*_META, "প্রশ্ন", *BN_LABELS, "সঠিক উত্তর", "ব্যাখ্যা: কেন ঠিক, অন্যগুলো কেন ভুল", "হিসাব (থাকলে)", _SOURCE],
    SHORT: [
        *_META, "প্রশ্ন", "নম্বর (1 বা 2)", "আদর্শ উত্তর", "অন্য গ্রহণযোগ্য রূপ", "সংখ্যার মান", "একক", "হিসাব",
        "কীসের জন্য নম্বর (১)", "নম্বর", "কীসের জন্য নম্বর (২)", "নম্বর", "ব্যাখ্যা", _SOURCE,
    ],
    CREATIVE: [
        "নং", "অবস্থা", "অংশ", "নম্বর", *_META[2:6], "উদ্দীপক", "প্রশ্ন", "আদর্শ উত্তর", "সংখ্যার মান", "একক", "হিসাব",
        *chain.from_iterable((f"কীসের জন্য নম্বর ({n})", "নম্বর") for n in "১২৩৪"),
        "ভিন্ন পদ্ধতি, উৎস বা মন্তব্য",
    ],
    REVIEW: [
        "কোড", "অবস্থা", "আমার উত্তর", "উত্তর ঠিক?", "বাংলা ঠিক?", "সিলেবাসে আছে?", "নম্বর বণ্টন ঠিক?", "সিদ্ধান্ত",
        "মন্তব্য ও ঠিক সংশোধন",
    ],
}  # fmt: skip
SHAPES = {
    MCQ: ("M", 20, 1),
    SHORT: ("S", 8, 1),
    CREATIVE: ("C", 8, 4),
}  # code, questions, rows each
CODES = [f"{letter}{n}" for letter, count, _ in SHAPES.values() for n in range(1, count + 1)]


@dataclass
class Report:
    set_name: str
    problems: list[str] = field(default_factory=list)  # something a person has to fix
    notes: list[str] = field(default_factory=list)  # imported, but worth a look
    writers: dict[str, Counter] = field(default_factory=dict)
    verified: list[str] = field(default_factory=list)
    to_fix: list[str] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)
    chosen: dict[str, int] = field(default_factory=dict)
    first_reviews: Path | None = None
    written: list[Path] = field(default_factory=list)


def _hash(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class _Row:
    """One row of one sheet. Mistakes are collected, so a teacher hears about all at once."""

    def __init__(self, file: str, sheet: str, cells: dict[str, Cell], row: int, out: list[str]):
        self.file, self.sheet, self.cells, self.row, self.out = file, sheet, cells, row, out

    def fail(self, col: str, message: str) -> None:
        name = HEADERS[self.sheet][ord(col) - 65]
        self.out.append(f"{self.file}, {self.sheet} {col}{self.row} ({name}): {message}")

    def cell(self, col: str) -> Cell:
        return self.cells.get(f"{col}{self.row}", Cell(None))

    def text(self, col: str, required: bool = True) -> str:
        cell = self.cell(col)
        if cell.reformatted:
            self.fail(
                col,
                "Excel changed this into a date or percentage. Set the cell to Text and type it again",
            )
        elif isinstance(cell.value, str) and re.fullmatch(r"#[A-Z/0!?]+", cell.value):
            self.fail(col, f"shows the Excel error {cell.value}")
        elif cell.formula is not None and cell.value is None:
            self.fail(col, "holds a formula without a result. Type the value")
        elif required and not cell.text:
            self.fail(col, "is empty")
        return cell.text

    def choice(self, col: str, options: dict[str, object]) -> object:
        text = nfc(self.text(col))
        found = {nfc(k): v for k, v in options.items()}
        if text and text not in found:
            self.fail(col, f"{text!r} is not one of {', '.join(options)}")
        return found.get(text)

    def number(self, col: str, required: bool = True) -> float | None:
        text = self.text(col, required)
        if not text or self.cell(col).reformatted:
            return None
        try:
            value = float(bn_to_ascii_digits(text).replace(",", "").replace("−", "-"))
        except ValueError:
            value = math.nan
        if not math.isfinite(value):
            self.fail(col, f"{text!r} is not a number")
            return None
        return int(value) if value == int(value) else value

    def expression(self, col: str) -> str:
        """The calculation in Python's spelling. Teachers also type ×, ÷, ^, = and Bangla digits."""
        cell = self.cell(col)
        text = cell.formula or (self.text(col, False) if cell.reformatted else cell.text)
        text = bn_to_ascii_digits(text).strip().lstrip("=").strip()
        text = re.sub(r"\b\d{1,3}(?:,\d{2,3})*,\d{3}\b", lambda m: m[0].replace(",", ""), text)
        return text.translate(str.maketrans({"×": "*", "÷": "/", "−": "-", "–": "-", "^": "**"}))

    def rubric(self, pairs: tuple[str, ...], total: float | None) -> list[dict]:
        rubric = []
        for n, (words, marks) in enumerate(pairs):
            text, value = self.text(words, n == 0), self.number(marks, n == 0)
            if bool(text) != (value is not None) and n:
                self.fail(words, "needs both the reason and its marks")
            elif value is not None and value <= 0:
                self.fail(marks, "marks must be more than 0")
            elif text and value is not None:
                rubric.append({"criterion": text, "marks": value})
        if total is not None and rubric and abs(sum(c["marks"] for c in rubric) - total) > 1e-9:
            self.fail(
                pairs[0][1],
                f"the marks add up to {sum(c['marks'] for c in rubric):g}, not {total:g}",
            )
        return rubric

    def numeric(self, value_col: str, unit_col: str, expr_col: str, notes: list[str]) -> tuple:
        """(numeric key, answer check) for a calculation, or (None, None) for a text answer."""
        value = self.number(value_col, required=False)
        unit, expression = self.text(unit_col, required=False), self.expression(expr_col)
        if value is None:
            if unit or expression:
                self.fail(value_col, "is empty, but a unit or a calculation is filled in")
            return None, None
        if not expression:
            self.fail(expr_col, "is empty. A number needs its calculation, for example 0.5*4200*40")
            return None, None
        try:
            exact = safe_eval(expression)
        except (ValueError, SyntaxError, ArithmeticError, TypeError) as exc:
            self.fail(expr_col, f"cannot be calculated: {exc}")
            return None, None
        if not math.isclose(exact, value, rel_tol=0.005, abs_tol=1e-9):
            self.fail(value_col, f"says {value:g}, but the calculation gives {exact:.10g}")
            return None, None
        known = unit_of(unit)
        if unit and known is None:
            notes.append(
                f"{self.file}, {self.sheet} {unit_col}{self.row}: unit {unit!r} is not known, so only the number is compared"
            )
        # The exact result is the key. The sheet may hold a rounded one.
        exact = value if math.isclose(exact, value, rel_tol=1e-9) else exact
        money = known is not None and known == unit_of("টাকা")
        # 1% covers rounding in science. In accounts, 1% of a lakh is a wrong answer.
        tolerance = (
            {"rel_tol": 0.0, "abs_tol": min(0.5, abs(exact) / 100) or 1e-9}
            if money
            else {"rel_tol": 0.01, "abs_tol": 0.0 if exact else 1e-9}
        )
        return (
            {"value": exact, "unit": unit, **tolerance},
            {"method": "python_expression", "expression": expression},
        )


def _knowledge_check(source: str) -> dict:
    if source:
        return {"method": "reference_checked", "reference": source}
    return {"method": "author_subject_knowledge"}


def _place(row: _Row, paper_col: str, band: str) -> dict:
    """Chapter, class and paper. The three columns after the paper follow the same order."""
    chapter_col, title_col, level_col = (chr(ord(paper_col) + n) for n in (1, 2, 3))
    number = row.number(chapter_col)
    if number is not None and (not isinstance(number, int) or not 1 <= number <= 99):
        row.fail(chapter_col, "must be a chapter number from 1 to 99")
    place = {
        "chapter": {"number": number, "title_bn": row.text(title_col)},
        "difficulty": row.choice(level_col, DIFFICULTY_NAMES),
        "class_level": [9, 10],
    }
    if band == "hsc":
        paper = row.number(paper_col)
        if paper not in (None, 1, 2):
            row.fail(paper_col, "must be 1 or 2")
        elif paper:
            place |= {"class_level": [10 + paper], "paper": paper}
    elif row.text(paper_col, required=False):
        row.fail(paper_col, "is only for HSC. Leave it empty")
    return place


def _mcq(row: _Row, band: str, notes: list[str]) -> dict:
    source, expression = row.text("P", required=False), row.expression("O")
    check = _knowledge_check(source)
    if expression:
        check = {"method": "python_expression", "expression": expression, "option_rel_tol": 0.01}
        check |= {"reference": source} if source else {}
    return {
        "task_type": "mcq",
        **_place(row, "C", band),
        "thinking_level": row.choice("G", SKILL_NAMES),
        "question": row.text("H"),
        "options": [{"label": label, "text": row.text(col)} for label, col in zip(BN_LABELS, "IJKL", strict=True)],
        "answer_key": {"label": row.choice("M", {label: label for label in BN_LABELS})},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প", "marks": 1}],
        "max_marks": 1,
        "explanation": row.text("N"),
        "answer_check": check,
    }  # fmt: skip


def _short(row: _Row, band: str, notes: list[str]) -> dict:
    marks = row.number("I")
    if marks not in (None, 1, 2):
        row.fail("I", "must be 1 or 2")
    other = row.text("K", required=False)
    aliases = [a.strip() for a in re.split(r"[\n;|]", other) if a.strip()]
    if any(re.search(r",\s", a) for a in aliases):
        # Not split here: in "লাল, নীল" the comma may belong to one answer.
        notes.append(
            f"{row.file}, {row.sheet} K{row.row}: read as one answer with a comma in it. If these are separate answers, put each on its own line"
        )
    key = {"text": row.text("J"), "aliases": aliases}
    source = row.text("T", required=False)
    numeric, check = row.numeric("L", "M", "N", notes)
    if numeric:
        key["numeric"] = numeric
        check |= {"reference": source} if source else {}
    return {
        "task_type": "short_answer",
        **_place(row, "C", band),
        "thinking_level": row.choice("G", SKILL_NAMES),
        "question": row.text("H"),
        "answer_key": key,
        "marking_rubric": row.rubric((("O", "P"), ("Q", "R")), marks),
        "max_marks": marks,
        "explanation": row.text("S"),
        "answer_check": check or _knowledge_check(source),
    }


def _creative(row: _Row, band: str, notes: list[str]) -> dict:
    place, stem = _place(row, "E", band), row.text("I")
    parts = []
    for n, (label, level, marks) in enumerate(SRIJONSHIL_PARTS):
        line = _Row(row.file, row.sheet, row.cells, row.row + n, row.out)
        if n:
            for col in "EFGHI":
                if line.text(col, required=False):
                    line.fail(col, "belongs in the first of the four rows")
        if nfc(line.text("C")) != label or line.number("D") != marks:
            line.fail("C", f"this row must stay part {label} with {marks} marks")
        answer, note = line.text("K"), line.text("W", required=False)
        key: dict = {"text": answer, "aliases": []}
        numeric, check = line.numeric("L", "M", "N", notes)
        if numeric:
            key["numeric"] = numeric
        if note:
            # The judge marks against this text, so another accepted method has to be in it.
            key = {**key, "text": f"{answer}\n(শিক্ষকের নোট: {note})", "aliases": [answer]}
        parts.append(
            {
                "label": label,
                "thinking_level": level,
                "marks": marks,
                "question": line.text("J"),
                "answer_key": key,
                "marking_rubric": line.rubric((("O", "P"), ("Q", "R"), ("S", "T"), ("U", "V")), marks),
                "answer_check": check or _knowledge_check(""),
            }
        )  # fmt: skip
    return {
        "task_type": "srijonshil",
        **place,
        "thinking_level": "higher_ability",
        "question": stem,
        "parts": parts,
        "answer_key": {"parts": {p["label"]: p["answer_key"]["text"] for p in parts}},
        "marking_rubric": [{"criterion": f"({p['label']}) {p['thinking_level']}", "marks": p["marks"]} for p in parts],
        "max_marks": 10,
        "explanation": "\n".join(f"({p['label']}) {p['answer_key']['text']}" for p in parts),
        "answer_check": _knowledge_check(""),
    }  # fmt: skip


_BUILD = {MCQ: _mcq, SHORT: _short, CREATIVE: _creative}
# Columns the sheet fills in by itself.
_FIXED = {MCQ: "AB", SHORT: "AB", CREATIVE: "ABCD", REVIEW: "AB"}


def _position(ref: str) -> tuple[str, int]:
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    return (m[1], int(m[2])) if m else ("", 0)


def _check_layout(file: str, book: dict, sheet: str, first: int, last: int) -> list[str]:
    if sheet not in book:
        return [f"{file}: the sheet {sheet} is missing"]
    cells, headers = book[sheet], HEADERS[sheet]
    for n, name in enumerate(headers):
        found = cells.get(f"{chr(65 + n)}1", Cell(None)).text
        if nfc(found) != nfc(name):
            return [
                f"{file}, {sheet}: column {chr(65 + n)} should be {name!r}, not {found!r}. Columns were moved, so copy the answers into a fresh sheet"
            ]
    for ref, cell in cells.items():
        col, row = _position(ref)
        outside = row > last or len(col) > 1 or ord(col or "A") - 64 > len(headers)
        if outside and row >= first and cell.text:
            return [
                f"{file}, {sheet} {ref}: there is text outside the table. Move it into a numbered row, or into a second blank sheet with other initials"
            ]
    return []


@dataclass
class _Sheet:
    file: str
    book: dict
    person: str
    writer: str  # whose questions these are; the same as person in a writing sheet


def _open_sheets(folder: Path, set_name: str) -> tuple[dict[str, _Sheet], list[_Sheet]]:
    """Writing sheets by writer, and review sheets. Any file that cannot be used stops the import."""
    errors: list[str] = []
    writers: dict[str, _Sheet] = {}
    reviews: list[_Sheet] = []
    want = set_name.split("-")
    # "~$" files are locks Excel leaves while a sheet is open.
    for path in sorted(
        p for p in folder.iterdir() if p.is_file() and not p.name.startswith(("~$", "."))
    ):
        if path.suffix.lower() != ".xlsx":
            errors.append(f"{path.name}: only .xlsx files can be read")
            continue
        try:
            book = read_workbook(path)
        except DataError as exc:
            errors.append(str(exc))
            continue
        start = book.get(START, {})
        is_review = REVIEW in book
        if not is_review and MCQ not in book:
            errors.append(f"{path.name}: neither a writing sheet nor a review sheet")
            continue

        def field(ref: str, start: dict = start) -> str:
            return nfc(start.get(ref, Cell(None)).text)

        row = 4 if is_review else 3
        person, writer = field("B3").upper(), field(f"B{row}").upper()
        subject = {nfc(k): v for k, v in SUBJECT_NAMES.items()}.get(field(f"B{row + 1}"))
        level = {nfc(k): v for k, v in LEVEL_NAMES.items()}.get(field(f"B{row + 2}"))
        if not person or not writer or not subject or not level:
            errors.append(f"{path.name}, {START}: fill in the initials, subject and level")
            continue
        if [subject, level] != want:
            errors.append(f"{path.name}: this is a {subject}-{level} sheet, not {set_name}")
            continue
        if is_review:
            errors += _check_layout(path.name, book, REVIEW, 3, 2 + len(CODES))
            if person == AI_WRITER:
                errors.append(f"{path.name}: a review has to come from a teacher, not from AI")
            elif person == writer:
                errors.append(f"{path.name}: {person} cannot review their own questions")
            reviews.append(_Sheet(path.name, book, person, writer))
            continue
        for sheet, (_, count, height) in SHAPES.items():
            errors += _check_layout(path.name, book, sheet, 2, 1 + count * height)
        if writer in writers:
            errors.append(
                f"{path.name}: {writers[writer].file} is also from {writer}. Keep only the newest"
            )
        writers[writer] = _Sheet(path.name, book, person, writer)
    for review in reviews:
        if review.writer not in writers and not errors:
            errors.append(
                f"{review.file}: reviews {review.writer}, but there is no writing sheet from {review.writer}"
            )
    if not writers and not errors:
        errors.append(f"no writing sheet in {folder}")
    if errors:
        raise DataError("\n".join(errors))
    return writers, reviews


def _read_questions(sheet: _Sheet, band: str, report: Report) -> dict[str, dict]:
    """Question content by code, for example M3. A question with a mistake is left out."""
    found = {}
    report.writers[sheet.writer] = Counter()
    for name, (letter, count, height) in SHAPES.items():
        cells = sheet.book[name]
        for n in range(1, count + 1):
            first = 2 + (n - 1) * height
            filled = any(
                cells.get(f"{chr(65 + col)}{row}", Cell(None)).text
                for row in range(first, first + height)
                for col in range(len(_FIXED[name]), len(HEADERS[name]))
            )
            if not filled:
                continue
            problems: list[str] = []
            row = _Row(sheet.file, name, cells, first, problems)
            if row.number("A") != n:
                row.fail("A", f"should be {n}. The rows were sorted or moved")
            content = _BUILD[name](row, band, report.notes)
            report.writers[sheet.writer]["with mistakes" if problems else content["task_type"]] += 1
            if problems:
                report.problems += problems
            else:
                found[f"{letter}{n}"] = content
    return found


def _item(content: dict, entry: dict, set_name: str, by_ai: bool) -> dict:
    subject_key, band = SETS[set_name]
    subject = SUBJECTS[subject_key]
    chapter = content["chapter"]
    return {
        "id": entry["id"],
        "version": "0.1.0",
        "schema_version": "0.2",
        "canary": CANARY,
        "language": "bn",
        "subject": subject_key,
        "stream": infer_stream(subject, content["class_level"]),
        # t00: the sheet names a chapter, not a topic.
        "topic_id": f"nctb:{subject.topic_code}:{BAND_ID[band]}:bn:ch{chapter['number']:02d}:t00",
        "topic_id_status": "chapter_only",
        **content,
        "source": {
            "type": "original_syllabus_aligned",
            "citation": f"Original question {'drafted by an AI model' if by_ai else 'written by a teacher'} for the Sikkha_Arena pilot; chapter {chapter['number']} '{chapter['title_bn']}'.",
            "author": "AI draft for Sikkha_Arena"
            if by_ai
            else "Teacher contributor to Sikkha_Arena",
            "created": entry["created"],
            "license": "CC BY 4.0",
        },
        "verified": False,
        "review": {"reviewers": [], "final_verdict": "pending"},
        "split": entry["role"] if entry.get("role") == PUBLIC else PRIVATE,
    }


def _load_ledger(path: Path, set_name: str) -> dict:
    if not path.exists():
        return {"set": set_name, "questions": {}, "reviews": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _other_questions(set_name: str) -> tuple[set[str], dict[str, str]]:
    """Ids and questions used anywhere outside this set."""
    ids, questions = _existing(loader.SPLIT_PATHS)
    used = set(ids)
    for split in COUNTS:
        for name in SETS:
            file = set_file(loader.SPLIT_PATHS[split], name)
            if name != set_name and file.exists():
                for item in load_jsonl(file):
                    used.add(item["id"])
                    questions[_question_key(item)] = item["id"]
    return used, questions


def _build_items(
    contents: dict[str, dict], ledger: dict, set_name: str, report: Report
) -> dict[str, dict]:
    """Items by ledger key, for example "AB-M3". New questions get the next free id."""
    subject_key, band = SETS[set_name]
    prefix = f"bebench-{SUBJECTS[subject_key].topic_code}-{BAND_ID[band]}-"
    used, seen = _other_questions(set_name)
    numbers = [
        int(i[len(prefix) :])
        for i in {*used, *(q["id"] for q in ledger["questions"].values())}
        if i.startswith(prefix)
    ]
    next_id = max([FIRST_ID - 1, *numbers]) + 1
    items = {}
    for key, content in contents.items():
        entry = ledger["questions"].get(key)
        if entry is None:
            entry = {
                "id": f"{prefix}{next_id}",
                "created": dt.date.today().isoformat(),
                "role": None,
            }
        item = _item(content, entry, set_name, key.startswith(f"{AI_WRITER}-"))
        errors = validate_item(item) or check_item(item)
        repeat = seen.get(_question_key(item))
        if repeat:
            errors.append(f"repeats the question {repeat}")
        if errors:
            report.problems += [f"{key}: {e.removeprefix(item['id'] + ': ')}" for e in errors]
            continue
        if key not in ledger["questions"]:
            ledger["questions"][key] = entry
            next_id += 1
        seen[_question_key(item)] = key
        items[key] = item
    return items


def _read_reviews(
    reviews: list[_Sheet],
    contents: dict[str, dict],
    items: dict[str, dict],
    ledger: dict,
    report: Report,
) -> dict[str, dict[str, dict]]:
    """Reviews that are about the current wording: {"AB-M3": {"CD": values}}."""
    current: dict[str, dict[str, dict]] = defaultdict(dict)
    outdated = {}
    for sheet in reviews:
        for n, code in enumerate(CODES):
            problems: list[str] = []
            row = _Row(sheet.file, REVIEW, sheet.book[REVIEW], n + 3, problems)
            if not any(row.cell(col).text for col in "CDEFGHI"):
                continue
            key = f"{sheet.writer}-{code}"
            if row.text("A") != code:
                row.fail("A", f"should be {code}. The rows were sorted or moved")
            yes_no = {
                f: row.text(c).lower() for f, c in zip(REVIEWER_FIELDS[1:5], "DEFG", strict=True)
            }
            values = {"my_answer": row.text("C"), **yes_no, "verdict": row.text("H").lower()}
            values["notes"] = row.text("I", required=False)
            if any(v and v not in YESNO for v in yes_no.values()):
                row.fail("D", "columns D to G must be yes or no")
            if values["verdict"] and values["verdict"] not in VERDICTS:
                row.fail("H", f"must be one of {', '.join(VERDICTS)}")
            if values["verdict"] == "accept" and "no" in yes_no.values():
                row.fail("H", "cannot be accept when one answer is no")
            if values["verdict"] in ("revise", "reject") and not values["notes"]:
                row.fail("I", "is empty. Say what has to change")
            if problems:
                report.problems += problems
                continue
            if key not in items:
                if key not in contents:
                    report.problems.append(
                        f"{sheet.file}: reviews {code}, but {sheet.writer} has no usable question {code}"
                    )
                continue
            # A review belongs to the wording it was first imported with.
            wording, mark = _hash(contents[key]), _hash(values)
            history = ledger["reviews"].setdefault(key, {}).setdefault(sheet.person, [])
            entry = next((e for e in history if e["row"] == mark), None)
            if entry is None:
                entry = {"row": mark, "wording": wording, "values": values}
                history.append(entry)
            if entry["wording"] != wording:
                outdated[key, sheet.person] = (
                    f"{key}: changed after {sheet.person} reviewed it, so that review no longer counts. If {sheet.person} has checked the new wording, add a word to the notes column"
                )
                continue
            if current[key].get(sheet.person, values) != values:
                report.problems.append(
                    f"{sheet.file}: {sheet.person} has two different reviews of {key}. Keep only the newest file"
                )
                current[key][sheet.person] = {**values, "verdict": ""}
                continue
            current[key][sheet.person] = values
    report.notes += [t for (key, who), t in outdated.items() if who not in current[key]]
    return current


def _apply(items: dict[str, dict], current: dict[str, dict[str, dict]], report: Report) -> None:
    for key, item in items.items():
        found = sorted(current.get(key, {}).items())
        if len(found) > 2:
            report.problems.append(f"{key}: {len(found)} reviewers, but the plan is two")
            found = []
        # Initials and notes stay in the ledger: these files may be published.
        row = {"id": item["id"]}
        for n, (_, values) in enumerate(found, 1):
            row |= {f"r{n}_{f}": values.get(f, "") for f in REVIEWER_FIELDS}
            row |= {f"r{n}_name": f"reviewer-{n}", f"r{n}_notes": ""}
        ((items[key],), _) = apply_reviews([item], [row] if found else [])
        objections = [
            f"{who} says {v['verdict']}: {v['notes']}"
            for who, v in found
            if v["verdict"] in ("revise", "reject")
        ]
        if items[key]["verified"]:
            report.verified.append(key)
        elif objections:
            report.to_fix.append(f"{key}: {'; '.join(objections)}")
        else:
            report.waiting.append(f"{key}: {len(found)} of 2 reviews")


def _choose(items: dict[str, dict], ledger: dict, set_name: str) -> None:
    """Pick the final 50 from the verified questions, and which 10 of them are public.

    A choice is kept for good. A question that was public can never become a private one,
    and a private one never becomes public.
    """
    questions = ledger["questions"]
    for key, entry in questions.items():
        if entry["role"] in COUNTS and not (key in items and items[key]["verified"]):
            entry["role"] = "retired"
    free = {
        task: [
            k
            for k, i in items.items()
            if i["verified"] and i["task_type"] == task and questions[k]["role"] is None
        ]
        for task in COUNTS[PUBLIC]
    }
    kept = {
        (split, task): [
            k for k, i in items.items() if questions[k]["role"] == split and i["task_type"] == task
        ]
        for split in COUNTS
        for task in COUNTS[split]
    }
    holes = {place: COUNTS[place[0]][place[1]] - len(keys) for place, keys in kept.items()}
    short = []
    for task, keys in free.items():
        need = holes[PUBLIC, task] + holes[PRIVATE, task]
        if len(keys) < need:
            short.append(f"{need - len(keys)} more verified {task}")
    if short:
        raise DataError(f"cannot finish {set_name} yet: it needs {', '.join(short)}")
    rng = random.Random(set_name)
    best: tuple[int, dict[str, str]] | None = None
    for _ in range(SELECTION_TRIES):
        roles = {}
        for task, keys in free.items():
            picked = rng.sample(keys, holes[PUBLIC, task] + holes[PRIVATE, task])
            roles |= {
                k: PUBLIC if n < holes[PUBLIC, task] else PRIVATE for n, k in enumerate(picked)
            }
        chosen = [{**items[k], "split": role} for k, role in roles.items()]
        chosen += [items[k] for keys in kept.values() for k in keys]
        gaps = len(_gaps(chosen))
        if best is None or gaps < best[0]:
            best = (gaps, roles)
        if not gaps:
            break
    for key, role in best[1].items():
        questions[key]["role"] = role
        items[key]["split"] = role


def _replace(path: Path, write) -> None:
    """Write beside the file first, so a crash never leaves half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    write(temporary)
    os.replace(temporary, path)


def _write_first_reviews(path: Path, ledger: dict) -> bool:
    """Both first reviews of each question, before any fix, for `review-agreement`."""
    rows = []
    for key, people in ledger["reviews"].items():
        firsts = [(who, history[0]["values"]) for who, history in sorted(people.items())][:2]
        if len(firsts) == 2:
            row = {"id": ledger["questions"][key]["id"]}
            for n, (who, values) in enumerate(firsts, 1):
                row |= {f"r{n}_{f}": values.get(f, "") for f in REVIEWER_FIELDS} | {
                    f"r{n}_name": who
                }
            rows.append(row)
    if not rows:
        return False

    def write(temporary: Path) -> None:
        with temporary.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=sheet_columns(), restval="")
            writer.writeheader()
            writer.writerows(rows)

    _replace(path, write)
    return True


def import_set(set_name: str, *, write: bool = True, finish: bool = False) -> Report:
    """Rebuild one set from its sheets. Raises DataError, changing nothing, if a file is unusable."""
    if set_name not in SETS:
        raise DataError(f"unknown set {set_name}; choose from {', '.join(SETS)}")
    folder = loader.PRIVATE_DIR / "sheets" / set_name
    if not folder.is_dir():
        raise DataError(f"put the filled sheets in {folder} first")
    private_dir = loader.SPLIT_PATHS[PRIVATE]
    files = {split: set_file(loader.SPLIT_PATHS[split], set_name) for split in COUNTS}
    ledger_path = private_dir / "ledger" / f"{set_name}.json"
    ledger = _load_ledger(ledger_path, set_name)

    known = {q["id"] for q in ledger["questions"].values()}
    for file in files.values():
        strangers = [
            i["id"] for i in (load_jsonl(file) if file.exists() else []) if i["id"] not in known
        ]
        if strangers:
            raise DataError(
                f"{file} holds {len(strangers)} questions that did not come from these sheets ({strangers[0]}). Nothing was changed, so they are not lost"
            )

    report = Report(set_name)
    writers, reviews = _open_sheets(folder, set_name)
    gone = {key.rsplit("-", 1)[0] for key in ledger["questions"]} - set(writers)
    if gone:
        raise DataError(
            f"the writing sheet from {', '.join(sorted(gone))} was here before and is missing now. Put it back"
        )

    contents = {
        f"{writer}-{code}": content
        for writer, sheet in writers.items()
        for code, content in _read_questions(sheet, SETS[set_name][1], report).items()
    }
    items = _build_items(contents, ledger, set_name, report)
    current = _read_reviews(reviews, contents, items, ledger, report)
    _apply(items, current, report)
    questions = ledger["questions"]
    if finish:
        _choose(items, ledger, set_name)
    # Before the set is finished, everything is private. Afterwards the spares are left out.
    finished = any(q["role"] for q in questions.values())
    chosen = [i for k, i in items.items() if not finished or questions[k]["role"] in COUNTS]
    rows = {
        split: sorted((i for i in chosen if i["split"] == split), key=lambda i: i["id"])
        for split in COUNTS
    }
    report.chosen = {split: len(r) for split, r in rows.items()} if finished else {}
    if not write:
        return report

    # The ledger goes first: ids that were handed out must never be handed out again.
    text = json.dumps(ledger, ensure_ascii=False, indent=1)
    _replace(ledger_path, lambda p: p.write_text(text, encoding="utf-8"))
    for split, file in files.items():
        if rows[split] or file.exists():
            _replace(file, lambda p, split=split: write_jsonl(p, rows[split]))
            report.written.append(file)
    first = loader.PRIVATE_DIR / "review" / f"{set_name}-first-reviews.csv"
    if _write_first_reviews(first, ledger):
        report.first_reviews = first
    return report
