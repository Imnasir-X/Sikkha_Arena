"""Scoring bugs that made a result wrong or a broken run look valid."""

import csv
import json

import pytest

from sikkha_arena.adapters.base import Adapter
from sikkha_arena.adapters.mock import MockOracle
from sikkha_arena.adapters.openai_compat import _reply_text
from sikkha_arena.calibration import SHEET_COLS, make_sheet, read_sheet, run_calibration
from sikkha_arena.cli import main
from sikkha_arena.harness import run
from sikkha_arena.judge import Judge
from sikkha_arena.leaderboard import build_rows, to_markdown
from sikkha_arena.loader import COLLEGE_PATH, DEV_PATH, JUNIOR_PATH, PRIMARY_PATH, load_jsonl
from sikkha_arena.normalize import ascii_to_bn_digits
from sikkha_arena.scoring import parse_numeric, score_numeric, text_match


def _marks(text, value, unit=""):
    key = {"numeric": {"value": value, "unit": unit, "rel_tol": 0.01, "abs_tol": 0.0}}
    return score_numeric(text, key, 1).score


@pytest.mark.parametrize(
    "answer,value,unit",
    [
        ("উত্তর: $1.68 \\times 10^5$ J", 168000, "J"),
        ("উত্তর: $1.68 \\times 10^{5}\\,\\text{J}$", 168000, "J"),
        ("উত্তর: \\boxed{168{,}000\\ \\mathrm{J}}", 168000, "J"),
        ("উত্তর: ১৬৮ kJ", 168000, "J"),
        ("উত্তর: ১৬৮ কিলোজুল", 168000, "J"),
        ("উত্তর: Q = mL = 0.5 × 336000 = 168000 J", 168000, "J"),
        ("উত্তর: 12 N (F = ma = 3 × 4)", 12, "N"),
        ("উত্তর: F = ma, তাই F = 3 × 4 = 12 N", 12, "N"),
        ("উত্তর: 10^5 Pa", 100000, "Pa"),
        ("উত্তর: 20 kN/m²", 20000, "Pa"),
        ("উত্তর: ০.০১ সেমি", 0.1, "mm"),
        ("উত্তর: 5.4 × 10⁷ J", 15, "kWh"),
        ("উত্তর: ১৫ ইউনিট", 15, "kWh"),
        ("উত্তর: 5 ms^-2", 5, "m s⁻²"),
        ("উত্তর: 5 ms⁻²", 5, "m s⁻²"),
        ("উত্তর: 5 m/s2", 5, "m s⁻²"),
        ("উত্তর: $5\\ \\frac{m}{s^2}$", 5, "m s⁻²"),
        ("উত্তর: 5 N/kg", 5, "m s⁻²"),
        ("উত্তর: ৫ মিটার/সেকেন্ড²", 5, "m s⁻²"),
        ("উত্তর: ৫ মিটার প্রতি সেকেন্ড", 5, "m/s"),
        ("উত্তর: প্রতি সেকেন্ডে ৫ মিটার", 5, "m/s"),
        ("উত্তর: ১৮ কিমি/ঘণ্টা", 5, "m/s"),
        ("উত্তর: 4200 J/kg K", 4200, "J kg⁻¹ K⁻¹"),
        ("উত্তর: 4200 J/(kg·°C)", 4200, "J kg⁻¹ K⁻¹"),
        ("উত্তর: 0.6 g/cm³", 600, "kg m⁻³"),
        ("উত্তর: ৫০ হাজার টাকা", 50000, "টাকা"),
        ("উত্তর: ৫০,০০০ টাকা", 50000, "টাকা"),
        ("উত্তর: ৮০%", 80, "%"),
        ("উত্তর: ৮০", 80, "%"),
        ("উত্তর: ৬০%", 0.6, "অংশ"),
        ("উত্তর: 5 ohm", 5, "Ω"),
        ("উত্তর: ১৮০০ mA", 1.8, "A"),
        ("উত্তর: 2 L", 2000, "মিলিলিটার"),
        ("উত্তর: 168000", 168000, "J"),
        ("উত্তর: 168000 একক", 168000, "J"),
    ],
)
def test_right_answers_in_other_notation_get_the_marks(answer, value, unit):
    key = {"numeric": {"value": value, "unit": unit, "rel_tol": 0.01, "abs_tol": 0.0}}
    if unit == "অংশ":
        key["numeric"]["alt_values"] = [60.0]
    assert score_numeric(answer, key, 2).score == 2


@pytest.mark.parametrize(
    "answer,value,unit",
    [
        ("উত্তর: 168000 kJ", 168000, "J"),
        ("উত্তর: 168000 N", 168000, "J"),
        ("উত্তর: 1.68 \\times 10^4 J", 168000, "J"),
        ("উত্তর: 5 km/h", 5, "m/s"),
        ("উত্তর: 60 m", 60, "cm"),
        ("উত্তর: Q = 168000 × 2 = 336000 J", 168000, "J"),
    ],
)
def test_wrong_values_and_units_do_not(answer, value, unit):
    assert _marks(answer, value, unit) == 0


def test_every_public_numeric_key_accepts_its_own_answer():
    seen = 0
    for path in (DEV_PATH, COLLEGE_PATH, PRIMARY_PATH, JUNIOR_PATH):
        for item in load_jsonl(path):
            for unit in item.get("parts") or [item]:
                num = unit["answer_key"].get("numeric")
                if not num:
                    continue
                seen += 1
                plain = f"{num['value']:g} {num.get('unit', '')}"
                for text in (plain, ascii_to_bn_digits(plain), f"x = 1 + 2 = {plain}"):
                    assert score_numeric(f"উত্তর: {text}", unit["answer_key"], 1).score == 1, text
    assert seen > 30


def test_number_parsing_still_falls_back_to_the_last_number():
    assert parse_numeric("a = 20/10 = 2 m s⁻²") == 2.0
    assert parse_numeric("মান 5\nউত্তর: উপরে দেওয়া হলো") == 5.0


@pytest.mark.parametrize(
    "answer,ok",
    [
        ("উত্তর: ব্যারোমিটার", True),
        ("উত্তর: এটি ব্যারোমিটারের সাহায্যে মাপা হয়।", True),
        ("উত্তর: থার্মোমিটার নয়, ব্যারোমিটার", True),
        ("Answer: not a thermometer but a barometer", True),
        ("উত্তর: এটি ব্যারোমিটার নয়, থার্মোমিটার", False),
        ("উত্তর: ব্যারোমিটার যন্ত্র নয়", False),
        ("Answer: It is not a barometer.", False),
        ("Answer: It isn't a barometer.", False),
    ],
)
def test_negated_terms_do_not_match(answer, ok):
    assert text_match(answer, {"text": "ব্যারোমিটার", "aliases": ["barometer"]}) is ok


def test_short_terms_match_whole_words_only():
    assert not text_match("Answer: this", {"text": "is"})
    assert text_match("Answer: She is a student.", {"text": "is"})
    assert not text_match("উত্তর: ২৭০", {"text": "২৭"})
    assert text_match("উত্তর: ২৭ নং অনুচ্ছেদ", {"text": "২৭"})
    assert text_match("উত্তর: ১৬ই ডিসেম্বর", {"text": "১৬ ডিসেম্বর"})
    assert text_match("উত্তর: ঢাকায়", {"text": "ঢাকা"})
    assert not text_match("উত্তর: বলবিদ্যা", {"text": "বল"})


class _BrokenJudge(Adapter):
    def __init__(self, reply=None):
        self.name = "broken-judge"
        self.reply = reply

    def generate(self, messages, meta=None):
        if self.reply is None:
            raise RuntimeError("judge is down")
        return self.reply


class _Flaky(MockOracle):
    """The oracle, failing on MCQ items until it is repaired."""

    def __init__(self):
        self.broken = True
        self.calls = 0

    def generate(self, messages, meta=None):
        self.calls += 1
        if self.broken and meta["item"]["task_type"] == "mcq":
            raise RuntimeError("down")
        return super().generate(messages, meta)


@pytest.fixture
def verified_split(tmp_path):
    path = tmp_path / "verified.jsonl"
    rows = [{**item, "verified": True} for item in load_jsonl(DEV_PATH)]
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    return path


@pytest.mark.parametrize("reply", [None, "I cannot grade this"])
def test_a_failed_judge_is_not_a_wrong_answer(tmp_path, verified_split, reply):
    s = run(verified_split, MockOracle(), tmp_path / "o", judge=Judge(_BrokenJudge(reply)))
    assert s["overall_pct_marks"] == 100.0
    assert s["n_judge_errors"] > 0 and s["n_errors"] == 0
    assert s["threshold"]["comparable"] is False
    assert s["threshold"]["by_band"]["ssc"]["pass"] is None


def test_a_run_with_failed_requests_is_not_comparable_until_finished(tmp_path, verified_split):
    model = _Flaky()
    s = run(verified_split, model, tmp_path / "o")
    assert s["n_errors"] == 13
    assert s["threshold"]["comparable"] is False
    assert s["threshold"]["status"] == "not_comparable"
    assert s["threshold"]["by_band"]["ssc"]["pass"] is None
    assert "Incomplete runs" in to_markdown(build_rows([s], "dev"), "dev")

    model.broken, model.calls = False, 0
    s = run(verified_split, model, tmp_path / "o")
    assert model.calls == 13  # only the failures were asked again
    assert s["n_errors"] == 0
    assert s["threshold"]["comparable"] is True
    assert s["threshold"]["by_band"]["ssc"]["pass"] is True
    assert "Incomplete runs" not in to_markdown(build_rows([s], "dev"), "dev")


def test_a_limited_run_is_not_comparable(tmp_path, verified_split):
    s = run(verified_split, MockOracle(), tmp_path / "o", limit=5)
    assert s["threshold"]["comparable"] is False
    assert s["threshold"]["by_band"]["ssc"]["pass"] is None


def test_adding_a_judge_grades_the_written_answers(tmp_path):
    out = tmp_path / "o"
    assert run(DEV_PATH, MockOracle(), out)["n_units_needing_judge"] > 0
    before = (out / "predictions.jsonl").read_text(encoding="utf-8")
    judge = Judge(_BrokenJudge('{"score": 1}'))
    s = run(DEV_PATH, MockOracle(), out, judge=judge)
    assert s["n_units_needing_judge"] == 0
    # The answers it replaced are kept.
    assert (out / "predictions.old-1.jsonl").read_text(encoding="utf-8") == before


def test_resume_reruns_an_edited_item_only(tmp_path, verified_split):
    model = _Flaky()
    model.broken = False
    run(verified_split, model, tmp_path / "o")
    model.calls = 0
    run(verified_split, model, tmp_path / "o")
    assert model.calls == 0
    assert not (tmp_path / "o" / "predictions.old-1.jsonl").exists()

    rows = load_jsonl(verified_split)
    rows[0]["question"] += " "
    verified_split.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8"
    )
    run(verified_split, model, tmp_path / "o")
    assert model.calls == 1


def test_cli_keeps_judged_and_unjudged_runs_apart(tmp_path):
    args = ["run", "--model", "mock-oracle", "--split", "dev", "--limit", "2"]
    assert main([*args, "--out", str(tmp_path)]) == 0
    assert main([*args, "--judge", "mock-judge", "--out", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {
        "dev__mock-oracle__none",
        "dev__mock-oracle__none__judge-mock-judge",
    }


def test_an_interrupted_run_keeps_what_it_finished(tmp_path, verified_split):
    class Interrupted(MockOracle):
        calls = 0
        stop_after = 12

        def generate(self, messages, meta=None):
            self.calls += 1
            if self.stop_after and self.calls > self.stop_after:
                raise KeyboardInterrupt
            return super().generate(messages, meta)

    model, out = Interrupted(), tmp_path / "o"
    with pytest.raises(KeyboardInterrupt):
        run(verified_split, model, out, workers=1)
    saved = load_jsonl(out / "predictions.jsonl")
    assert len(saved) == 12
    # A hard kill can also cut the last line short.
    with (out / "predictions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write('{"id": "bebench-phy-0')

    model.stop_after, model.calls = None, 0
    s = run(verified_split, model, out)
    whole = MockOracle()
    n_requests = sum(len(i.get("parts") or [i]) for i in load_jsonl(verified_split))
    assert model.calls == n_requests - 12
    assert s["overall_pct_marks"] == run(verified_split, whole, tmp_path / "w")["overall_pct_marks"]
    ids = [r["id"] for r in load_jsonl(out / "predictions.jsonl")]
    assert ids == [i["id"] for i in load_jsonl(verified_split)]


class _RecordingJudge(Adapter):
    name = "recording-judge"

    def __init__(self):
        self.prompts = set()

    def generate(self, messages, meta=None):
        self.prompts.add(json.dumps(messages, ensure_ascii=False))
        return '{"score": 1}'


@pytest.mark.parametrize("split", [DEV_PATH, COLLEGE_PATH])
def test_calibration_shows_the_judge_the_same_prompts_as_a_run(tmp_path, split):
    real, checked = _RecordingJudge(), _RecordingJudge()
    run(split, MockOracle(), tmp_path / "o", judge=Judge(real))
    sheet = tmp_path / "sheet.csv"
    make_sheet(split, [tmp_path / "o" / "predictions.jsonl"], sheet, n=500)
    rows = read_sheet(sheet)
    _write_sheet(sheet, [{**r, "human_score": 1} for r in rows])
    report = run_calibration(sheet, Judge(checked))
    assert checked.prompts == real.prompts
    assert report["n_without_exam"] == 0


def test_a_sheet_without_the_exam_cannot_accept_a_judge(tmp_path):
    run(DEV_PATH, MockOracle(), tmp_path / "o")
    sheet = tmp_path / "sheet.csv"
    make_sheet(DEV_PATH, [tmp_path / "o" / "predictions.jsonl"], sheet)
    _write_sheet(sheet, [{**r, "exam": "", "human_score": 1} for r in read_sheet(sheet)])
    decision = run_calibration(sheet, Judge(_RecordingJudge()))["decision"]
    assert any("no exam" in reason for reason in decision["reasons"])


def _write_sheet(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=SHEET_COLS)
        writer.writeheader()
        writer.writerows(rows)


def test_a_reply_cut_off_while_reasoning_is_an_error():
    # The shape Ollama returned for qwen3-vl:4b.
    cut = {
        "message": {"role": "assistant", "content": "", "reasoning": "3 multiplied by 4 is 12."},
        "finish_reason": "length",
    }
    with pytest.raises(RuntimeError, match="token limit"):
        _reply_text(cut)
    with pytest.raises(RuntimeError, match="token limit"):
        _reply_text({"message": {"content": "<think>maybe Answer: 7"}, "finish_reason": "length"})
    done = {
        "message": {"content": "<think>Answer: 7?</think>\nAnswer: 12"},
        "finish_reason": "stop",
    }
    assert _reply_text(done) == "Answer: 12"
    # Choosing to say nothing is still the model's own answer.
    assert _reply_text({"message": {"content": ""}, "finish_reason": "stop"}) == ""
