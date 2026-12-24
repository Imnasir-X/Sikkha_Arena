"""Teacher sheets to question files, using the real blank sheets from teacher-pack."""

import json
import re
import zipfile
from xml.etree import ElementTree as ET

import pytest

from sikkha_arena import loader
from sikkha_arena.cli import main
from sikkha_arena.importer import import_set
from sikkha_arena.loader import DataError, load_jsonl
from sikkha_arena.normalize import BN_LABELS
from sikkha_arena.pilot import check_pilot
from sikkha_arena.verify import safe_eval
from sikkha_arena.xlsx import read_workbook

PACK = loader.PROJECT_ROOT / "teacher-pack"
MCQ, SHORT, CREATIVE, START = "বহুনির্বাচনি", "সংক্ষিপ্ত", "সৃজনশীল", "শুরু"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PARTS = {
    name: f"xl/worksheets/sheet{n}.xml"
    for name, n in ((START, 1), (MCQ, 3), (SHORT, 4), (CREATIVE, 5))
}
REVIEW_PARTS = {START: "xl/worksheets/sheet1.xml", "যাচাই": "xl/worksheets/sheet2.xml"}
LEVELS = ["সহজ", "সহজ", "সহজ", "মাঝারি", "মাঝারি", "মাঝারি", "মাঝারি", "মাঝারি", "কঠিন", "কঠিন"]


def fill(template, target, parts, sheets):
    """Copy a blank sheet with some cells filled in. A tuple is (formula, result)."""
    with zipfile.ZipFile(PACK / template) as old, zipfile.ZipFile(target, "w") as new:
        for name in old.namelist():
            data = old.read(name)
            values = next((v for s, v in sheets.items() if parts[s] == name), None)
            if values:
                root = ET.fromstring(data)
                rows = {r.get("r"): r for r in root.iter(f"{NS}row")}
                for ref, value in values.items():
                    row = rows[re.sub(r"\D", "", ref)]
                    cell = next((c for c in row if c.get("r") == ref), None)
                    if cell is None:
                        cell = ET.SubElement(row, f"{NS}c", r=ref)
                    cell[:] = []
                    cell.attrib.pop("t", None)
                    if isinstance(value, tuple):
                        ET.SubElement(cell, f"{NS}f").text = value[0]
                        value = value[1]
                    if isinstance(value, str):
                        cell.set("t", "inlineStr")
                        ET.SubElement(ET.SubElement(cell, f"{NS}is"), f"{NS}t").text = value
                    elif value is not None:
                        ET.SubElement(cell, f"{NS}v").text = str(value)
                data = ET.tostring(root, encoding="utf-8")
            new.writestr(name, data)


def row(n, *pairs):
    return {f"{col}{n}": value for col, value in pairs}


def meta(n, seed, first="C"):
    cols = [chr(ord(first) + i) for i in range(1, 4)]
    return row(
        n, *zip(cols, (seed % 7 + 1, f"অধ্যায় {seed % 7 + 1}", LEVELS[seed % 10]), strict=True)
    )


def mcq(k, who):
    n = k + 1
    return {
        **meta(n, k),
        **row(n, ("G", "প্রয়োগ"), ("H", f"{who} প্রশ্ন {k}: ৩ kg ভরে {k} m s⁻² ত্বরণ দিতে কত বল লাগে?")),
        **{f"{c}{n}": f"{v} N" for c, v in zip("IJKL", _options(k), strict=True)},
        **row(n, ("M", BN_LABELS[k % 4]), ("N", "F = ma"), ("O", f"3*{k}")),
    }


def _options(k):
    wrong = iter((3 * k + 100, 3 * k + 200, 3 * k + 300))
    return [3 * k if n == k % 4 else next(wrong) for n in range(4)]


def short(k, who):
    n = k + 1
    return {
        **meta(n, k + 3),
        **row(n, ("G", "জ্ঞান"), ("H", f"{who} সংক্ষিপ্ত {k}: চাপ মাপার যন্ত্র কী?"), ("I", 1)),
        **row(n, ("J", "ব্যারোমিটার"), ("K", "barometer\nব্যারোমিটার যন্ত্র"), ("O", "সঠিক নাম"), ("P", 1)),
        f"S{n}": "ব্যারোমিটার চাপ মাপে।",
    }


def creative(k, who):
    t = 2 + (k - 1) * 4
    cells = {**meta(t, k + 5, "E"), f"I{t}": f"{who} উদ্দীপক {k}: একটি গাড়ি ১০ s এ ২০ m s⁻¹ বেগ পায়।"}
    for i in range(4):
        n = t + i
        cells |= row(n, ("J", f"অংশ {i}?"), ("K", f"উত্তর {i}"), ("O", "যুক্তি"), ("P", i + 1))
    return cells | row(t + 2, ("L", 2), ("M", "m s⁻²"), ("N", "20/10"))


def book(who, m=20, s=8, c=8, subject="পদার্থবিজ্ঞান", level="এসএসসি"):
    def merged(make, count):
        return {ref: v for k in range(1, count + 1) for ref, v in make(k, who).items()}

    start = {"B3": who, "B4": subject, "B5": level}
    return {
        START: start,
        MCQ: merged(mcq, m),
        SHORT: merged(short, s),
        CREATIVE: merged(creative, c),
    }


def reviews(who, writer, rows):
    """rows: {"M3": "accept" or ("revise", "reason")}"""
    codes = [f"{x}{n}" for x, count in (("M", 20), ("S", 8), ("C", 8)) for n in range(1, count + 1)]
    cells = {}
    for code, verdict in rows.items():
        verdict, note = (verdict, "") if isinstance(verdict, str) else verdict
        ok = "yes" if verdict == "accept" else "no"
        values = ("আমার উত্তর", ok, "yes", "yes", "yes", verdict, note)
        cells |= row(codes.index(code) + 3, *zip("CDEFGHI", values, strict=True))
    start = {"B3": who, "B4": writer, "B5": "পদার্থবিজ্ঞান", "B6": "এসএসসি"}
    return {START: start, "যাচাই": cells}


class Desk:
    def __init__(self, root):
        self.private = root / "private"
        self.sheets = self.private / "sheets" / "physics-ssc"
        self.sheets.mkdir(parents=True)
        self.paths = {
            **loader.SPLIT_PATHS,
            "pilot-public": root / "public",
            "pilot-private": self.private / "pilot",
        }

    def write(self, name, sheets):
        fill("question-writing-sheet.xlsx", self.sheets / name, PARTS, sheets)

    def review(self, who, writer, rows, name=None):
        path = self.sheets / (name or f"review-{who}-{writer}.xlsx")
        fill("question-review-sheet.xlsx", path, REVIEW_PARTS, reviews(who, writer, rows))

    def items(self, split="pilot-private"):
        file = self.paths[split] / "physics-ssc.jsonl"
        return load_jsonl(file) if file.exists() else []


@pytest.fixture
def desk(tmp_path, monkeypatch):
    desk = Desk(tmp_path)
    monkeypatch.setattr(loader, "PRIVATE_DIR", desk.private)
    monkeypatch.setattr(loader, "SPLIT_PATHS", desk.paths)
    return desk


def test_a_good_sheet_becomes_valid_questions(desk):
    desk.write("AB.xlsx", book("AB", 2, 1, 1))
    report = import_set("physics-ssc")
    assert report.problems == []
    items = desk.items()
    assert [i["id"][-3:] for i in items] == ["101", "102", "103", "104"]
    assert {i["split"] for i in items} == {"pilot-private"}
    assert not any(i["verified"] for i in items)
    assert items[2]["answer_key"]["aliases"] == ["barometer", "ব্যারোমিটার যন্ত্র"]
    assert items[3]["parts"][2]["answer_key"]["numeric"]["value"] == 2
    assert check_pilot(["physics-ssc"], desk.paths)["errors"] == []


def test_ai_drafts_say_so_and_ai_cannot_review(desk):
    desk.write("AI.xlsx", book("AI", 1, 0, 0))
    import_set("physics-ssc")
    source = desk.items()[0]["source"]
    assert source["author"] == "AI draft for Sikkha_Arena"
    assert "drafted by an AI model" in source["citation"]
    desk.review("AI", "XK", {"M1": "accept"})
    with pytest.raises(DataError, match="not from AI"):
        import_set("physics-ssc")


def test_nothing_that_could_be_published_names_a_teacher(desk):
    desk.write("ZQ.xlsx", {**book("ZQ", 0, 0, 0), SHORT: short(1, "")})
    for who in ("XK", "YW"):
        desk.review(who, "ZQ", {"S1": "accept"})
    import_set("physics-ssc")
    text = json.dumps(desk.items(), ensure_ascii=False)
    assert desk.items()[0]["verified"]
    assert not any(name in text for name in ("ZQ", "XK", "YW"))


@pytest.mark.parametrize(
    ("sheet", "change", "expected"),
    [
        (MCQ, {"M2": None}, "সঠিক উত্তর"),
        (MCQ, {"K2": "103 N"}, "distinct"),
        (MCQ, {"M2": "ক"}, "matches options"),
        (MCQ, {"D2": "চার"}, "is not a number"),
        (MCQ, {"C2": 1}, "only for HSC"),
        (MCQ, {"F2": "খুব সহজ"}, "is not one of"),
        (MCQ, {"A2": 7}, "sorted or moved"),
        (MCQ, {"O2": "__import__('os')"}, "cannot verify"),
        (MCQ, {"O2": "9**9**9**9"}, "cannot verify"),
        (SHORT, {"P2": 2}, "add up to 2"),
        (SHORT, {"I2": 3}, "must be 1 or 2"),
        (SHORT, {"M2": "N"}, "a unit or a calculation is filled in"),
        (SHORT, {"L2": 5}, "needs its calculation"),
        (SHORT, {"L2": 5, "N2": "2*3"}, "calculation gives 6"),
        (SHORT, {"Q2": "আরও"}, "both the reason and its marks"),
        (SHORT, {"J2": ("A1", None)}, "formula without a result"),
        (CREATIVE, {"K4": None}, "আদর্শ উত্তর"),
        (CREATIVE, {"J5": None}, "প্রশ্ন"),
        (CREATIVE, {"P5": 3}, "add up to 3, not 4"),
    ],
)
def test_a_mistake_is_named_and_only_that_question_is_left_out(desk, sheet, change, expected):
    sheets = book("AB", 2, 2, 2)
    sheets[sheet] |= change
    desk.write("AB.xlsx", sheets)
    report = import_set("physics-ssc")
    assert any(expected in p for p in report.problems), report.problems
    assert len(desk.items()) == 5


def test_teachers_may_type_bangla_digits_and_excel_formulas(desk):
    sheets = book("AB", 0, 1, 0)
    sheets[SHORT] |= {"L2": "২১,৬৬৬.৬৭", "M2": "টাকা", "N2": "= (১,৫০,০০০ − ২০,০০০) ÷ ৬"}
    desk.write("AB.xlsx", sheets)
    assert import_set("physics-ssc").problems == []
    numeric = desk.items()[0]["answer_key"]["numeric"]
    assert numeric["value"] == pytest.approx(130000 / 6)
    assert numeric["abs_tol"] == 0.5  # money is not marked right when it is 1% wrong
    assert numeric["rel_tol"] == 0
    sheets[SHORT] |= {"L2": 6, "M2": "N", "N2": ("2*3", 6)}
    desk.write("AB.xlsx", sheets)
    assert import_set("physics-ssc").problems == []
    assert desk.items()[0]["answer_check"]["expression"] == "2*3"


def test_ids_stay_the_same_when_sheets_change(desk):
    sheets = book("AB", 3, 0, 0)
    desk.write("AB.xlsx", sheets)
    import_set("physics-ssc")
    before = {i["question"]: i["id"] for i in desk.items()}
    broken = {**sheets, MCQ: {**sheets[MCQ], "M2": None}}
    desk.write("AB.xlsx", broken)
    desk.write("CD.xlsx", book("CD", 1, 0, 0))
    import_set("physics-ssc")
    desk.write("AB.xlsx", sheets)
    import_set("physics-ssc")
    after = {i["question"]: i["id"] for i in desk.items()}
    assert before.items() <= after.items()
    assert len(set(after.values())) == 4


def test_two_accepts_verify_and_a_changed_question_needs_new_reviews(desk):
    sheets = book("AB", 2, 0, 0)
    desk.write("AB.xlsx", sheets)
    desk.review("CD", "AB", {"M1": "accept", "M2": "accept"})
    assert import_set("physics-ssc").verified == []
    desk.review("EF", "AB", {"M1": "accept", "M2": ("revise", "একক ভুল")})
    report = import_set("physics-ssc")
    assert report.verified == ["AB-M1"]
    assert "একক ভুল" in report.to_fix[0]
    assert report.first_reviews.exists()

    sheets[MCQ] |= {"H2": "বদলানো প্রশ্ন: ৩ kg ভরে ১ m s⁻² ত্বরণ দিতে কত বল লাগে?"}
    desk.write("AB.xlsx", sheets)
    report = import_set("physics-ssc")
    assert report.verified == []
    assert any("AB-M1: changed after CD" in n for n in report.notes)
    # New review files for the new wording, next to the old ones.
    for who in ("CD", "EF"):
        cells = {"M1": ("accept", "সংশোধনের পরে দেখেছি")}
        desk.review(who, "AB", cells, f"review-{who}-2.xlsx")
    report = import_set("physics-ssc")
    assert report.verified == ["AB-M1"]
    assert report.notes == []


@pytest.mark.parametrize(
    ("cells", "expected"),
    [
        ({"H3": None}, "is empty"),
        ({"D3": "no"}, "cannot be accept"),
        ({"H3": "revise"}, "Say what has to change"),
        ({"D3": "maybe"}, "yes or no"),
    ],
)
def test_unfinished_reviews_do_not_count(desk, cells, expected):
    desk.write("AB.xlsx", book("AB", 1, 0, 0))
    desk.review("EF", "AB", {"M1": "accept"})
    sheets = reviews("CD", "AB", {"M1": "accept"})
    sheets["যাচাই"] |= cells
    fill("question-review-sheet.xlsx", desk.sheets / "bad.xlsx", REVIEW_PARTS, sheets)
    report = import_set("physics-ssc")
    assert any(expected in p for p in report.problems), report.problems
    assert report.verified == []


def _refused(desk, expected):
    with pytest.raises(DataError, match=expected):
        import_set("physics-ssc")
    assert not desk.paths["pilot-private"].exists()


def test_unusable_files_change_nothing(desk):
    _refused(desk, "no writing sheet")
    desk.write("AB.xlsx", book("AB", 1, 0, 0))
    desk.review("AB", "AB", {"M1": "accept"})
    _refused(desk, "their own questions")
    (desk.sheets / "review-AB-AB.xlsx").unlink()
    desk.write("copy.xlsx", book("ab", 1, 0, 0))
    _refused(desk, "Keep only the newest")
    desk.write("copy.xlsx", book("CD", 1, 0, 0, subject="বাংলা"))
    _refused(desk, "bangla-ssc sheet")
    moved = book("CD", 1, 0, 0)
    moved[MCQ]["I1"] = "প্রশ্ন"
    desk.write("copy.xlsx", moved)
    _refused(desk, "Columns were moved")
    (desk.sheets / "copy.xlsx").write_bytes(b"not a zip")
    _refused(desk, "not a normal .xlsx")


def test_hostile_files_are_refused(desk, monkeypatch):
    def pack(sheet):
        with zipfile.ZipFile(PACK / "question-writing-sheet.xlsx") as old:
            path = desk.sheets / "AB.xlsx"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as new:
                for name in old.namelist():
                    new.writestr(name, sheet if name == PARTS[MCQ] else old.read(name))

    entity = '<!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>'
    pack(entity.encode())
    _refused(desk, "never writes")
    pack(entity.encode("utf-16"))
    _refused(desk, "never writes")
    monkeypatch.setattr("sikkha_arena.xlsx.MAX_PART_BYTES", 2_000_000)
    pack(b" " * 2_000_001)
    _refused(desk, "too large")


def test_calculations_cannot_freeze_or_crash_the_check():
    for text in ("9**9**9**9", "(-8)**0.5", "1/0", "'a'*9", "-" * 501 + "1", "(" * 300, "1e999"):
        with pytest.raises((ValueError, ArithmeticError, SyntaxError, TypeError)):
            safe_eval(text)


def test_dates_made_by_excel_are_caught(desk):
    desk.write("AB.xlsx", book("AB", 1, 0, 0))
    path = desk.sheets / "AB.xlsx"
    with zipfile.ZipFile(path) as old:
        files = {name: old.read(name) for name in old.namelist()}
    styles = ET.fromstring(files["xl/styles.xml"])
    formats = next(styles.iter(f"{NS}cellXfs"))
    ET.SubElement(formats, f"{NS}xf", numFmtId="14")
    files["xl/styles.xml"] = ET.tostring(styles)
    sheet = ET.fromstring(files[PARTS[MCQ]])
    cell = next(c for c in sheet.iter(f"{NS}c") if c.get("r") == "J2")
    cell.attrib.pop("t")
    cell.set("s", str(len(formats) - 1))
    cell[:] = []
    ET.SubElement(cell, f"{NS}v").text = "46024"
    files[PARTS[MCQ]] = ET.tostring(sheet)
    with zipfile.ZipFile(path, "w") as new:
        for name, data in files.items():
            new.writestr(name, data)
    assert any("into a date" in p for p in import_set("physics-ssc").problems)


def test_shared_strings_as_excel_saves_them(tmp_path):
    main_ns = NS.strip("{}")
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    path = tmp_path / "x.xlsx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main_ns}" xmlns:r="{rel}"><sheets><sheet name="ক" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="p"><Relationship Id="rId1" Target="/xl/worksheets/a.xml"/></Relationships>',
        )
        z.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{main_ns}"><si><r><t>দুই </t></r><r><t>ভাগ</t></r><rPh><t>x</t></rPh></si></sst>',
        )
        z.writestr(
            "xl/worksheets/a.xml",
            f'<worksheet xmlns="{main_ns}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>0.1</v></c></row></sheetData></worksheet>',
        )
    cells = read_workbook(path)["ক"]
    assert (cells["A1"].text, cells["B1"].text) == ("দুই ভাগ", "0.1")


def full_desk(desk):
    for who, others in (("AB", ("CD", "EF")), ("CD", ("AB", "EF"))):
        desk.write(f"{who}.xlsx", book(who))
        for other in others:
            codes = [f"{x}{n}" for x, c in (("M", 20), ("S", 8), ("C", 8)) for n in range(1, c + 1)]
            desk.review(other, who, dict.fromkeys(codes, "accept"))


def test_finish_picks_the_final_fifty_once(desk):
    full_desk(desk)
    assert len(import_set("physics-ssc").verified) == 72
    assert desk.items("pilot-public") == []
    report = import_set("physics-ssc", finish=True)
    assert report.chosen == {"pilot-public": 10, "pilot-private": 40}
    checked = check_pilot(["physics-ssc"], desk.paths)
    assert checked["errors"] == []
    assert checked["sets"]["physics-ssc"]["gaps"] == []
    public = desk.items("pilot-public")
    private = desk.items()
    import_set("physics-ssc", finish=True)
    assert (desk.items("pilot-public"), desk.items()) == (public, private)


def test_a_public_question_never_turns_private(desk):
    full_desk(desk)
    import_set("physics-ssc", finish=True)
    ledger = json.loads((desk.private / "pilot/ledger/physics-ssc.json").read_text("utf-8"))
    key, entry = next(
        (k, q) for k, q in ledger["questions"].items() if q["role"] == "pilot-public" and "-M" in k
    )
    who, n = key[:2], int(key.split("-M")[1])
    sheets = book(who)
    sheets[MCQ][f"N{n + 1}"] = "নতুন ব্যাখ্যা"
    desk.write(f"{who}.xlsx", sheets)
    import_set("physics-ssc", finish=True)
    everywhere = [i["id"] for i in desk.items() + desk.items("pilot-public")]
    assert len(everywhere) == 50
    assert entry["id"] not in everywhere


def test_finish_waits_for_enough_verified_questions(desk):
    desk.write("AB.xlsx", book("AB", 2, 0, 0))
    with pytest.raises(DataError, match="30 more verified mcq"):
        import_set("physics-ssc", finish=True)
    assert desk.items() == []


def test_questions_from_elsewhere_are_not_overwritten(desk):
    desk.write("AB.xlsx", book("AB", 1, 0, 0))
    import_set("physics-ssc")
    (desk.private / "pilot/ledger/physics-ssc.json").unlink()
    with pytest.raises(DataError, match="did not come from these sheets"):
        import_set("physics-ssc")


def test_command_line(desk, capsys):
    desk.write("AB.xlsx", book("AB", 1, 1, 0))
    assert main(["import-sheets", "physics-ssc", "--dry-run"]) == 0
    assert "nothing was written" in capsys.readouterr().out
    assert not desk.paths["pilot-private"].exists()
    assert main(["import-sheets", "physics-ssc"]) == 0
    assert len(desk.items()) == 2
    assert main(["import-sheets", "bangla-ssc"]) == 1
    assert "put the filled sheets in" in capsys.readouterr().out
