"""Automatic clean-data checks that the schema cannot make.

The schema asks whether one question is well formed. This asks whether a set of questions
can be trusted as a test: no answer pattern a model could guess from, no repeats, no empty
rubrics. It cannot tell whether an answer is true. That is what the reviewers are for.
"""

from __future__ import annotations

import random
import re
import unicodedata
from collections import Counter

from .normalize import BN_LABELS, bn_to_ascii_digits, normalize_text

MIN_FOR_BALANCE = 12  # below this, an uneven answer key is ordinary chance
MAX_KEY_SHARE = 0.40  # an even key is 25% each
MAX_LONGEST_SHARE = 0.45  # how often the right option is the single longest one
MAX_EASY_SHARE = 0.40
SAME_QUESTION = 0.75
MIN_SHAPE = 20  # shorter questions, such as "১২৫ + ৮৭ কত?", look alike by nature
# A judge cannot mark from these: they do not say what a right answer contains.
EMPTY_RUBRICS = {"সঠিক উত্তর", "অংশের নির্ধারিত উত্তর", "correct answer"}
_INVISIBLE = re.compile("[\u200b\u2060\ufeff\u00a0]")


def balance_answer_keys(items: list[dict], seed: str) -> None:
    """Move the right option so ক, খ, গ and ঘ are each right about equally often."""
    rng = random.Random(seed)
    block: list[int] = []
    for item in items:
        if item["task_type"] != "mcq":
            continue
        if not block:
            block = rng.sample(range(4), 4)
        texts = [o["text"] for o in item["options"]]
        right = texts.pop(BN_LABELS.index(item["answer_key"]["label"]))
        place = block.pop()
        texts.insert(place, right)
        item["options"] = [
            {"label": label, "text": text} for label, text in zip(BN_LABELS, texts, strict=True)
        ]
        item["answer_key"]["label"] = BN_LABELS[place]


def _texts(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    return [text for v in value for text in _texts(v)] if isinstance(value, list) else []


def _item_findings(item: dict) -> list[str]:
    found = []
    fields = ("question", "options", "parts", "answer_key", "marking_rubric", "explanation")
    for text in _texts([item.get(f) for f in fields]):
        if _INVISIBLE.search(text):
            found.append("has an invisible character")
        if text != unicodedata.normalize("NFC", text) and text != unicodedata.normalize(
            "NFC", unicodedata.normalize("NFD", text)
        ):
            found.append("has Bangla letters stored in a non-standard way")
        if "  " in text or text != text.strip():
            found.append("has extra spaces")
    if item["task_type"] == "mcq":
        options = {normalize_text(bn_to_ascii_digits(o["text"])) for o in item["options"]}
        # Symbols such as − and √ are lost here, so only count options that keep some text.
        raw = {bn_to_ascii_digits(o["text"]).replace(" ", "") for o in item["options"]}
        if len(raw) < 4 or (len(options) < 4 and all(len(o) > 6 for o in options)):
            found.append("has two options that say the same thing")
    for part in item.get("parts") or [item]:
        where = f"part {part['label']} " if "parts" in item else ""
        if item["task_type"] == "mcq":
            continue
        if any(c["criterion"].strip() in EMPTY_RUBRICS for c in part["marking_rubric"]):
            found.append(f"{where}has a rubric that does not say what earns the mark")
        key = part["answer_key"]
        answer = normalize_text(key["text"])
        if (
            "numeric" not in key
            and len(answer) > 3
            and re.search(rf"(?<!\w){re.escape(answer)}(?!\w)", normalize_text(part["question"]))
        ):
            found.append(f"{where}gives the answer away in the question")
    return list(dict.fromkeys(found))


def _shape(item: dict) -> set[str]:
    """Three-letter pieces of the question with every number masked."""
    text = " ".join([item["question"], *(p["question"] for p in item.get("parts") or [])])
    text = re.sub(r"\d+", "#", normalize_text(bn_to_ascii_digits(text)))
    return {text[i : i + 3] for i in range(max(1, len(text) - 2))}


def check_quality(items: list[dict]) -> list[str]:
    """Plain-language findings; an empty list means nothing was found."""
    found = [f"{item['id']}: {f}" for item in items for f in _item_findings(item)]
    shapes = [(item["id"], _shape(item)) for item in items]
    for n, (first, a) in enumerate(shapes):
        for second, b in shapes[n + 1 :]:
            if min(len(a), len(b)) >= MIN_SHAPE and len(a & b) >= SAME_QUESTION * len(a | b):
                found.append(f"{second}: is almost the same question as {first}")
    mcq = [item for item in items if item["task_type"] == "mcq"]
    if len(mcq) >= MIN_FOR_BALANCE:
        label, n = Counter(i["answer_key"]["label"] for i in mcq).most_common(1)[0]
        if n > MAX_KEY_SHARE * len(mcq):
            found.append(f"answer key: {label} is right {n} of {len(mcq)} times")
        longest = 0
        for item in mcq:
            sizes = {o["label"]: len(o["text"]) for o in item["options"]}
            right = sizes.pop(item["answer_key"]["label"])
            longest += right > max(sizes.values())
        if longest > MAX_LONGEST_SHARE * len(mcq):
            found.append(f"options: the right one is the longest {longest} of {len(mcq)} times")
    easy = sum(item["difficulty"] == "easy" for item in items)
    if len(items) >= MIN_FOR_BALANCE and easy > MAX_EASY_SHARE * len(items):
        found.append(f"difficulty: {easy} of {len(items)} questions are easy")
    return found
