"""Harder class 9-10 physics questions that replace the easiest public ones.

The private source of the physics seed holds the older wording, so build_seed.py applies
these on top of it. Only the public dev split changes: the private test split and its
commitments stay as they were. Drafted by an AI model and not checked by a teacher.

Run from the repo root: uv run python scripts/physics_dev_revisions.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sikkha_arena.loader import DEV_PATH, load_jsonl, write_jsonl  # noqa: E402
from sikkha_arena.schema import validate_items  # noqa: E402
from sikkha_arena.verify import check_items  # noqa: E402

VERSION = "0.3.0"
CREATED = "2026-12-26"
AUTHOR = "Drafted by Claude (AI) for Nasir Khan, GitHub Imnasir-X"

REVISIONS: dict[str, dict] = {
    "bebench-phy-001": {
        "question": "কোন রাশির এককটি মৌলিক এককে প্রকাশ করলে kg m² s⁻³ হয়?",
        "options": [
            {"label": "ক", "text": "ক্ষমতা"},
            {"label": "খ", "text": "কাজ"},
            {"label": "গ", "text": "চাপ"},
            {"label": "ঘ", "text": "ভরবেগ"},
        ],
        "answer_key": {"label": "ক"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (ক) নির্বাচন", "marks": 1}],
        "explanation": "ক্ষমতা = কাজ/সময়। কাজের একক kg m² s⁻², তাই ক্ষমতার একক kg m² s⁻³।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "author_physics_knowledge"},
    },
    "bebench-phy-007": {
        "question": "h উচ্চতা থেকে একটি বস্তু স্থির অবস্থায় ছেড়ে দিলে t সময়ে "
        "ভূমিতে পড়ে। t/২ সময়ে বস্তুটি ভূমি থেকে কত উচ্চতায় থাকবে? "
        "(বায়ুর বাধা নগণ্য)",
        "options": [
            {"label": "ক", "text": "h/৪"},
            {"label": "খ", "text": "৩h/৪"},
            {"label": "গ", "text": "h/২"},
            {"label": "ঘ", "text": "h/৩"},
        ],
        "answer_key": {"label": "খ"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (খ) নির্বাচন", "marks": 1}],
        "explanation": "পতনের দূরত্ব সময়ের বর্গের সমানুপাতিক। t/২ সময়ে পড়ে h/৪, তাই ভূমি থেকে উচ্চতা ৩h/৪।",
        "difficulty": "hard",
        "thinking_level": "higher_ability",
        "answer_check": {"method": "author_physics_knowledge"},
    },
    "bebench-phy-010": {
        "question": "অনুভূমিক মেঝেতে স্থির ১০ kg ভরের একটি বাক্সকে ৫০ N অনুভূমিক "
        "বলে টানা হলো। গতীয় ঘর্ষণ বল ২০ N হলে ৩ s পরে বাক্সটির বেগ "
        "কত?",
        "options": [
            {"label": "ক", "text": "৯ m s⁻¹"},
            {"label": "খ", "text": "১৫ m s⁻¹"},
            {"label": "গ", "text": "৬ m s⁻¹"},
            {"label": "ঘ", "text": "২১ m s⁻¹"},
        ],
        "answer_key": {"label": "ক"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (ক) নির্বাচন", "marks": 1}],
        "explanation": "লব্ধি বল ৫০ − ২০ = ৩০ N, ত্বরণ ৩ m s⁻²। ৩ s পরে বেগ ৯ m s⁻¹।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {
            "method": "python_expression",
            "expression": "(50-20)/10*3",
            "option_rel_tol": 0.01,
        },
    },
    "bebench-phy-016": {
        "question": "২ kg ভরের একটি বস্তুকে ভূমি থেকে ২০ m উচ্চতায় স্থির অবস্থা "
        "থেকে ছেড়ে দেওয়া হলো। ভূমি থেকে ৫ m উচ্চতায় এর গতিশক্তি "
        "কত? (g = ৯.৮ m s⁻², বায়ুর বাধা নগণ্য)",
        "options": [
            {"label": "ক", "text": "২৯৪ J"},
            {"label": "খ", "text": "৯৮ J"},
            {"label": "গ", "text": "৩৯২ J"},
            {"label": "ঘ", "text": "১৯৬ J"},
        ],
        "answer_key": {"label": "ক"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (ক) নির্বাচন", "marks": 1}],
        "explanation": "গতিশক্তি = হারানো বিভবশক্তি = mg(২০ − ৫) = ২ × ৯.৮ × ১৫ "
        "= ২৯৪ J। ৯৮ J হলো ওই উচ্চতায় বিভবশক্তি।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {
            "method": "python_expression",
            "expression": "2*9.8*(20-5)",
            "option_rel_tol": 0.01,
        },
    },
    "bebench-phy-025": {
        "question": "৯৯০ m লম্বা একটি লোহার পাইপের এক প্রান্তে আঘাত করলে অন্য "
        "প্রান্তে দুটি শব্দ শোনা যায়, একটি লোহার মধ্য দিয়ে ও "
        "অন্যটি বায়ুর মধ্য দিয়ে। শব্দ দুটি শোনার মধ্যে সময়ের "
        "ব্যবধান কত? (শব্দের বেগ বায়ুতে ৩৩০ m s⁻¹, লোহায় ৪৯৫০ m "
        "s⁻¹)",
        "options": [
            {"label": "ক", "text": "২.৮ s"},
            {"label": "খ", "text": "৩.২ s"},
            {"label": "গ", "text": "৩.০ s"},
            {"label": "ঘ", "text": "০.২ s"},
        ],
        "answer_key": {"label": "ক"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (ক) নির্বাচন", "marks": 1}],
        "explanation": "বায়ুতে সময় ৯৯০/৩৩০ = ৩ s, লোহায় ৯৯০/৪৯৫০ = ০.২ s। ব্যবধান ২.৮ s।",
        "difficulty": "hard",
        "thinking_level": "application",
        "answer_check": {
            "method": "python_expression",
            "expression": "990/330-990/4950",
            "option_rel_tol": 0.01,
        },
    },
    "bebench-phy-028": {
        "question": "একটি স্বচ্ছ পদার্থ থেকে শূন্যস্থানে আলো যাওয়ার ক্ষেত্রে "
        "ক্রান্তি কোণ ৩০°। পদার্থটির মধ্যে আলোর বেগ কত? (শূন্যস্থানে "
        "আলোর বেগ ৩ × ১০⁸ m s⁻¹)",
        "options": [
            {"label": "ক", "text": "২ × ১০⁸ m s⁻¹"},
            {"label": "খ", "text": "৬ × ১০⁸ m s⁻¹"},
            {"label": "গ", "text": "২.৬ × ১০⁸ m s⁻¹"},
            {"label": "ঘ", "text": "১.৫ × ১০⁸ m s⁻¹"},
        ],
        "answer_key": {"label": "ঘ"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (ঘ) নির্বাচন", "marks": 1}],
        "explanation": "প্রতিসরাঙ্ক n = ১/sin ৩০° = ২। বেগ = ৩ × ১০⁸/২ = ১.৫ × ১০⁸ m s⁻¹।",
        "difficulty": "hard",
        "thinking_level": "application",
        "answer_check": {
            "method": "python_expression",
            "expression": "3*10**8*0.5",
            "option_rel_tol": 0.01,
        },
    },
    "bebench-phy-037": {
        "question": "ইউরেনিয়াম-২৩৮ (পারমাণবিক সংখ্যা ৯২) নিউক্লিয়াস থেকে পরপর "
        "একটি আলফা কণা ও দুটি বিটা (β⁻) কণা নির্গত হলো। নতুন "
        "নিউক্লিয়াসের ভর সংখ্যা ও পারমাণবিক সংখ্যা যথাক্রমে কত?",
        "options": [
            {"label": "ক", "text": "২৩৪ ও ৯০"},
            {"label": "খ", "text": "২৩৬ ও ৯২"},
            {"label": "গ", "text": "২৩৪ ও ৯২"},
            {"label": "ঘ", "text": "২৩৪ ও ৮৮"},
        ],
        "answer_key": {"label": "গ"},
        "marking_rubric": [{"criterion": "সঠিক বিকল্প (গ) নির্বাচন", "marks": 1}],
        "explanation": "আলফা নির্গমনে ভর সংখ্যা ৪ ও পারমাণবিক সংখ্যা ২ কমে। "
        "প্রতিটি বিটা নির্গমনে পারমাণবিক সংখ্যা ১ বাড়ে। ফলে ২৩৪ "
        "ও ৯২।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "author_physics_knowledge"},
    },
    "bebench-phy-042": {
        "question": "২০ m s⁻¹ বেগে চলন্ত গাড়ির চালক সামনে বাধা দেখার ০.৫ s পরে "
        "ব্রেক চাপলেন। এরপর গাড়িটি ৫ m s⁻² সুষম মন্দনে থেমে গেল। "
        "বাধা দেখার পর থেকে থামা পর্যন্ত গাড়িটি কত দূরত্ব গেল?",
        "answer_key": {
            "text": "মোট দূরত্ব = ২০ × ০.৫ + ২০²/(২ × ৫) = ১০ + ৪০ = ৫০ m",
            "aliases": [],
            "numeric": {"value": 50.0, "unit": "m", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "ব্রেক চাপার আগে সমবেগে ১০ m এবং পরে v²/(২a) = ৪০ m যায়, মোট ৫০ m।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "20*0.5+20**2/(2*5)"},
    },
    "bebench-phy-048": {
        "question": "একটি পাম্প ৫ মিনিটে ১৫০০ kg পানি ১০ m উঁচু ট্যাংকে তোলে। "
        "পাম্পটির কর্মদক্ষতা ৭০% হলে এটি কত ওয়াট তড়িৎ ক্ষমতা গ্রহণ "
        "করে? (g = ৯.৮ m s⁻²)",
        "answer_key": {
            "text": "গৃহীত ক্ষমতা = (১৫০০ × ৯.৮ × ১০)/(৩০০ × ০.৭) = ৭০০ W",
            "aliases": [],
            "numeric": {"value": 700.0, "unit": "W", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "কার্যকর ক্ষমতা = ১৪৭০০০/৩০০ = ৪৯০ W। গৃহীত ক্ষমতা = ৪৯০/০.৭ = ৭০০ W।",
        "difficulty": "hard",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "1500*9.8*10/(5*60)/0.7"},
    },
    "bebench-phy-051": {
        "question": "৬০০ N ওজনের একজন মানুষ ১৫০ N ওজনের একটি বস্তা নিয়ে এক "
        "পায়ে দাঁড়িয়ে আছেন। তাঁর প্রতিটি পায়ের তলার ক্ষেত্রফল "
        "০.০১৫ m²। তিনি মেঝেতে কত চাপ দিচ্ছেন?",
        "answer_key": {
            "text": "চাপ = (৬০০ + ১৫০)/০.০১৫ = ৫০০০০ Pa",
            "aliases": [],
            "numeric": {"value": 50000.0, "unit": "Pa", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "মোট বল ৭৫০ N এবং এক পায়ের ক্ষেত্রফল ০.০১৫ m²। চাপ = ৭৫০/০.০১৫ = ৫০০০০ Pa।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "(600+150)/0.015"},
    },
    "bebench-phy-054": {
        "question": "−১০ °C তাপমাত্রার ০.২ kg বরফকে ২০ °C তাপমাত্রার পানিতে "
        "পরিণত করতে মোট কত তাপ লাগবে? (আপেক্ষিক তাপ: বরফ ২১০০, পানি "
        "৪২০০ J kg⁻¹ K⁻¹; বরফ গলনের আপেক্ষিক সুপ্ততাপ ৩৩৬০০০ J kg⁻¹)",
        "answer_key": {
            "text": "মোট তাপ = ০.২ × ২১০০ × ১০ + ০.২ × ৩৩৬০০০ + ০.২ × ৪২০০ × ২০ = ৮৮২০০ J",
            "aliases": [],
            "numeric": {"value": 88200.0, "unit": "J", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "বরফ গরম করতে ৪২০০ J, গলাতে ৬৭২০০ J ও পানি গরম করতে ১৬৮০০ J, মোট ৮৮২০০ J।",
        "difficulty": "hard",
        "thinking_level": "application",
        "answer_check": {
            "method": "python_expression",
            "expression": "0.2*2100*10+0.2*336000+0.2*4200*20",
        },
    },
    "bebench-phy-057": {
        "question": "পানিতে আলোর বেগ ২.২৫ × ১০⁸ m s⁻¹ এবং একটি কাচে ১.৮ × ১০⁸ m "
        "s⁻¹। পানির সাপেক্ষে কাচটির প্রতিসরাঙ্ক কত?",
        "answer_key": {
            "text": "প্রতিসরাঙ্ক = (২.২৫ × ১০⁸)/(১.৮ × ১০⁸) = ১.২৫",
            "aliases": [],
            "numeric": {"value": 1.25, "unit": "", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "পানির সাপেক্ষে কাচের প্রতিসরাঙ্ক = পানিতে বেগ/কাচে বেগ = ২.২৫/১.৮ = ১.২৫।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "2.25/1.8"},
    },
    "bebench-phy-060": {
        "question": "২২০ V – ১০০ W লেখা একটি বাতি ১১০ V লাইনে প্রতিদিন ৪ ঘণ্টা "
        "করে ৩০ দিন জ্বালানো হলো। বাতির রোধ অপরিবর্তিত ধরলে মোট কত "
        "ইউনিট (kWh) বিদ্যুৎ শক্তি খরচ হবে?",
        "answer_key": {
            "text": "ক্ষমতা = ১০০ × (১১০/২২০)² = ২৫ W; শক্তি = ০.০২৫ kW × ৪ h × ৩০ = ৩ kWh = ৩ ইউনিট",
            "aliases": [],
            "numeric": {"value": 3.0, "unit": "kWh", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [
            {"criterion": "সঠিক সূত্র বা পদ্ধতি", "marks": 1},
            {"criterion": "সঠিক চূড়ান্ত মান ও একক", "marks": 1},
        ],
        "explanation": "রোধ একই থাকলে ক্ষমতা ভোল্টেজের বর্গের সমানুপাতিক, তাই ক্ষমতা ২৫ W এবং শক্তি ৩ kWh।",
        "difficulty": "hard",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "100*(110/220)**2*4*30/1000"},
    },
    "bebench-phy-066": {
        "question": "বায়ুমণ্ডলীয় চাপ ০.৭৬ m পারদস্তম্ভের চাপের সমান। পারদের "
        "বদলে পানি দিয়ে ব্যারোমিটার বানালে পানিস্তম্ভের উচ্চতা কত "
        "মিটার হবে? (ঘনত্ব: পারদ ১৩৬০০, পানি ১০০০ kg m⁻³; পানির "
        "বাষ্পচাপ নগণ্য)",
        "answer_key": {
            "text": "প্রায় ১০.৩ মিটার",
            "aliases": [],
            "numeric": {"value": 10.336, "unit": "m", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [{"criterion": "সঠিক উত্তর: প্রায় ১০.৩ মিটার", "marks": 1}],
        "explanation": "h₁ρ₁ = h₂ρ₂, তাই h₂ = ০.৭৬ × ১৩৬০০/১০০০ = ১০.৩৪ m।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "0.76*13600/1000"},
    },
    "bebench-phy-069": {
        "question": "একটি আলোকরশ্মি সমতল দর্পণের পৃষ্ঠের সাথে ৩৫° কোণ করে আপতিত "
        "হলো। আপতিত ও প্রতিফলিত রশ্মির মধ্যবর্তী কোণ কত ডিগ্রি?",
        "answer_key": {
            "text": "১১০°",
            "aliases": [],
            "numeric": {"value": 110.0, "unit": "°", "rel_tol": 0.01, "abs_tol": 0.0},
        },
        "marking_rubric": [{"criterion": "সঠিক উত্তর: ১১০°", "marks": 1}],
        "explanation": "আপতন কোণ মাপা হয় অভিলম্ব থেকে, তাই তা ৯০° − ৩৫° = ৫৫°। "
        "মধ্যবর্তী কোণ ২ × ৫৫° = ১১০°।",
        "difficulty": "medium",
        "thinking_level": "application",
        "answer_check": {"method": "python_expression", "expression": "2*(90-35)"},
    },
}


def apply_revisions(items: list[dict]) -> list[dict]:
    """Return the items with every revised question put in place of the old one."""
    out = []
    for item in items:
        if item["id"] in REVISIONS:
            source = item["source"]
            citation = source["citation"].replace(source["created"], CREATED)
            source = {**source, "citation": citation, "author": AUTHOR, "created": CREATED}
            item = {**item, "version": VERSION, "source": source, **REVISIONS[item["id"]]}
        out.append(item)
    return out


def main() -> None:
    items = apply_revisions(load_jsonl(DEV_PATH))
    n, errs = check_items(items)
    errs += validate_items(items)
    if errs:
        raise SystemExit("\n".join(errs))
    write_jsonl(DEV_PATH, items)
    print(f"wrote {len(items)} items, {n} numeric keys checked, to {DEV_PATH}")


if __name__ == "__main__":
    main()
