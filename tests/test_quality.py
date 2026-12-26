"""Checks on a whole set of questions."""

import copy

import pytest

from sikkha_arena.cli import main
from sikkha_arena.harness import _score_written
from sikkha_arena.loader import (
    COLLEGE_PATH,
    DEV_PATH,
    JUNIOR_PATH,
    PRIMARY_PATH,
    load_jsonl,
    write_jsonl,
)
from sikkha_arena.quality import balance_answer_keys, check_quality
from sikkha_arena.scoring import number_is_enough

NOUNS = [
    "নদী",
    "পাহাড়",
    "জাহাজ",
    "বিদ্যালয়",
    "কারখানা",
    "উপগ্রহ",
    "বাগান",
    "সেতু",
    "হাসপাতাল",
    "গ্রন্থাগার",
    "বিমান",
    "মরুভূমি",
]


def mcq(n, label="ক", options=("এক", "দুই", "তিন", "চার"), question=None):
    return {
        "id": f"q{n}",
        "task_type": "mcq",
        "question": question or f"{NOUNS[n % 12] * 3} সম্পর্কে কোনটি ঠিক?",
        "options": [{"label": k, "text": t} for k, t in zip("কখগঘ", options, strict=True)],
        "answer_key": {"label": label},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প", "marks": 1}],
        "explanation": "কারণ।",
        "difficulty": "medium",
    }


def short(question="রাজধানী কোনটি?", answer="ঢাকা", rubric="ঢাকা উল্লেখ"):
    return {
        "id": "s1",
        "task_type": "short_answer",
        "question": question,
        "answer_key": {"text": answer, "aliases": []},
        "marking_rubric": [{"criterion": rubric, "marks": 1}],
        "explanation": "কারণ।",
        "difficulty": "medium",
    }


def test_a_clean_set_has_no_findings():
    assert check_quality([mcq(n, "কখগঘ"[n % 4]) for n in range(12)] + [short()]) == []


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (short(rubric="সঠিক উত্তর"), "rubric that does not say"),
        (short(question="ঢাকা কোন দেশের রাজধানী?"), "gives the answer away"),
        (short(question="রাজধানী\u200b কোনটি?"), "invisible character"),
        (short(question="রাজধানী  কোনটি?"), "extra spaces"),
        (mcq(1, options=("১২ N", "12 N", "৭ N", "৮ N")), "say the same thing"),
    ],
)
def test_one_bad_question_is_named(item, expected):
    found = check_quality([item])
    assert len(found) == 1 and expected in found[0]


def test_symbols_and_joiners_are_not_mistakes():
    assert check_quality([mcq(1, options=("২", "√২", "−২", "১/২"))]) == []
    assert check_quality([short(question="র\u200d্যাব ও বাক্\u200cস্বাধীনতা কী?")]) == []


def test_patterns_across_a_set_are_found():
    found = check_quality([mcq(n, options=("সবচেয়ে লম্বা", "দুই", "তিন", "চার")) for n in range(12)])
    assert any("ক is right 12 of 12" in f for f in found)
    assert any("longest 12 of 12" in f for f in found)
    first = mcq(1, question="৩ kg ভরের একটি বস্তুতে ৪ m s⁻² ত্বরণ দিতে কত বল লাগে?")
    again = mcq(2, question="৭ kg ভরের একটি বস্তুতে ৯ m s⁻² ত্বরণ দিতে কত বল লাগে?")
    assert "almost the same question" in check_quality([first, again])[0]


def test_balancing_moves_the_right_answer_without_changing_it():
    items = [mcq(n) for n in range(16)]
    before = copy.deepcopy(items)
    balance_answer_keys(items, "seed")
    assert sorted(i["answer_key"]["label"] for i in items) == sorted("কখগঘ" * 4)
    for old, new in zip(before, items, strict=True):
        texts = {o["label"]: o["text"] for o in new["options"]}
        assert texts[new["answer_key"]["label"]] == "এক"
        assert set(texts.values()) == {o["text"] for o in old["options"]}
    balance_answer_keys(before, "seed")
    assert before == items


def test_public_seeds_have_no_pattern_or_repeat():
    found = check_quality(
        [i for p in (COLLEGE_PATH, PRIMARY_PATH, JUNIOR_PATH, DEV_PATH) for i in load_jsonl(p)]
    )
    assert found == []


def test_command_line_reports_and_fails(capsys, tmp_path):
    assert main(["quality", "college", "primary", "junior", "dev"]) == 0
    easy = tmp_path / "easy.jsonl"
    write_jsonl(easy, [{**item, "difficulty": "easy"} for item in load_jsonl(COLLEGE_PATH)])
    assert main(["quality", str(easy)]) == 1
    assert "questions are easy" in capsys.readouterr().out


def test_reasoning_part_is_not_marked_by_its_number_alone():
    numeric = {"value": 25.0, "unit": "m", "rel_tol": 0.01, "abs_tol": 0.0}
    key = {"text": "২৫ m, দুটি সমান", "aliases": [], "numeric": numeric}
    rubric = [{"criterion": "২৫ m", "marks": 1}, {"criterion": "তুলনা", "marks": 3}]
    part = {"label": "ঘ", "answer_key": key}
    assert not number_is_enough(part)
    assert number_is_enough({**part, "label": "গ"})
    assert number_is_enough({"answer_key": key})
    alone = _score_written("উত্তর: ২৫ m", "প্রশ্ন", part, rubric, 4, None)
    assert alone.method == "needs_judge"
