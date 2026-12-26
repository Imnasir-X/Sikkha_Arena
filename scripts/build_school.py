"""Build the public class 5 and class 6–8 seeds (schema 0.2).

Original items only. Topic ids are provisional: nctb-data 0.1.0 has no
primary or junior book. Nothing here is verified.

Run from the repo root: uv run python scripts/build_school.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sikkha_arena import CANARY  # noqa: E402
from sikkha_arena.curriculum import SUBJECTS  # noqa: E402
from sikkha_arena.loader import JUNIOR_PATH, PRIMARY_PATH, write_jsonl  # noqa: E402
from sikkha_arena.quality import balance_answer_keys  # noqa: E402
from sikkha_arena.schema import validate_items  # noqa: E402
from sikkha_arena.verify import check_items  # noqa: E402

VERSION = "0.2.1"
CREATED = "2026-11-13"
# Harder questions that replaced the easiest ones. They were drafted by an AI model.
REVISED = "2026-12-26"
REVISED_VERSION = "0.3.0"
REVISED_AUTHOR = "Drafted by Claude (AI) for Nasir Khan, GitHub Imnasir-X"
DATA_LICENSE = "CC BY 4.0"
AUTHOR = "Sikkha_Arena maintainers (drafted for Nasir Khan, GitHub Imnasir-X)"
LABELS = ("ক", "খ", "গ", "ঘ")


class Bank:
    def __init__(self, split: str, band: str) -> None:
        self.split = split
        self.band = band
        self._n: dict[str, int] = {}
        self.items: list[dict] = []

    def _id(self, code: str) -> str:
        self._n[code] = self._n.get(code, 0) + 1
        span = "c5" if self.band == "primary" else "c6-8"
        return f"bebench-{code}-{span}-{self._n[code]:03d}"

    def _add(
        self,
        subject: str,
        classes: list[int],
        chapter: int,
        title: str,
        topic: int,
        body: dict,
        created: str = CREATED,
    ):
        code = SUBJECTS[subject].topic_code
        language = "en" if subject == "english" else "bn"
        name = SUBJECTS[subject].name_bn
        span = "c5" if self.band == "primary" else "c6-8"
        item = {
            "id": self._id(code),
            "version": VERSION if created == CREATED else REVISED_VERSION,
            "schema_version": "0.2",
            "canary": CANARY,
            "language": language,
            "class_level": classes,
            "subject": subject,
            "stream": "common",
            "chapter": {"number": chapter, "title_bn": title, "edition": "NCTB school"},
            "topic_id": f"nctb:{code}:{span}:{language}:ch{chapter:02d}:t{topic:02d}",
            "topic_id_status": "provisional",
            "verified": False,
            "review": {"reviewers": [], "final_verdict": "pending"},
            "split": self.split,
            "source": {
                "type": "original_syllabus_aligned",
                "citation": (
                    f"Original item written for Sikkha_Arena school seed ({created}); "
                    f"aligned to the NCTB {name} syllabus, class {classes}, "
                    f"chapter {chapter} '{title}'. "
                    "Not copied from any textbook exercise or education-board question paper."
                ),
                "author": AUTHOR if created == CREATED else REVISED_AUTHOR,
                "created": created,
                "license": DATA_LICENSE,
                "syllabus_reference": "NCTB primary and junior syllabus. Topic ids are provisional.",
            },
        }
        item.update(body)
        self.items.append(item)

    def mcq(
        self,
        subject,
        classes,
        chapter,
        title,
        topic,
        question,
        options,
        label,
        explanation,
        expression=None,
        difficulty="easy",
        thinking="knowledge",
        created=CREATED,
    ):
        check = {"method": "author_subject_knowledge"}
        if expression is not None:
            check = {
                "method": "python_expression",
                "expression": expression,
                "option_rel_tol": 0.01,
            }
        self._add(
            subject,
            classes,
            chapter,
            title,
            topic,
            {
                "task_type": "mcq",
                "question": question,
                "options": [
                    {"label": lab, "text": text} for lab, text in zip(LABELS, options, strict=True)
                ],
                "answer_key": {"label": label},
                "marking_rubric": [{"criterion": "সঠিক বিকল্প", "marks": 1}],
                "max_marks": 1,
                "explanation": explanation,
                "difficulty": difficulty,
                "thinking_level": thinking,
                "answer_check": check,
            },
            created,
        )

    def short(
        self,
        subject,
        classes,
        chapter,
        title,
        topic,
        question,
        text,
        explanation,
        aliases=None,
        numeric=None,
        expression=None,
        rubric=None,
        difficulty="easy",
        thinking="application",
        created=CREATED,
    ):
        key = {"text": text, "aliases": list(aliases or [])}
        check = {"method": "author_subject_knowledge"}
        if numeric is not None:
            value, unit = numeric
            key["numeric"] = {"value": value, "unit": unit, "rel_tol": 0.01, "abs_tol": 0.0}
            check = {"method": "python_expression", "expression": expression}
        self._add(
            subject,
            classes,
            chapter,
            title,
            topic,
            {
                "task_type": "short_answer",
                "question": question,
                "answer_key": key,
                "marking_rubric": rubric or [{"criterion": f"সঠিক উত্তর: {text}", "marks": 1}],
                "max_marks": 1,
                "explanation": explanation,
                "difficulty": difficulty,
                "thinking_level": thinking,
                "answer_check": check,
            },
            created,
        )


def build_primary() -> list[dict]:
    b = Bank("primary", "primary")
    c5 = [5]
    b.mcq(
        "mathematics",
        c5,
        2,
        "যোগ ও বিয়োগ",
        1,
        "একটি সংখ্যা থেকে ২৭৫ বিয়োগ করার কথা ছিল। রিমা ভুল করে ২৭৫ যোগ করে ৯০০ পেল। সঠিক ফল কত?",
        ["৩৫০", "৬২৫", "১১৭৫", "৪৫০"],
        "ক",
        "সংখ্যাটি ৯০০ − ২৭৫ = ৬২৫। সঠিক ফল ৬২৫ − ২৭৫ = ৩৫০।",
        expression="900-275-275",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "mathematics",
        c5,
        4,
        "ক্ষেত্রফল",
        1,
        "২০ মিটার লম্বা ও ১৫ মিটার চওড়া একটি বাগানের ভেতরের চারদিকে ২ মিটার চওড়া রাস্তা আছে। রাস্তাটির ক্ষেত্রফল কত বর্গমিটার?",
        "১২৪ বর্গমিটার",
        "রাস্তা বাদে বাগান ১৬ মিটার লম্বা ও ১১ মিটার চওড়া। রাস্তার ক্ষেত্রফল = ৩০০ − ১৭৬ = ১২৪ বর্গমিটার। দুই পাশেই ২ মিটার করে কমে।",
        numeric=(124.0, "বর্গমিটার"),
        expression="20*15-(20-4)*(15-4)",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "mathematics",
        c5,
        3,
        "গুণ ও ভাগ",
        1,
        "৪ হালি ডিমের দাম ১৯২ টাকা। একই দরে ১৫টি ডিমের দাম কত টাকা? (১ হালি = ৪টি)",
        "১৮০ টাকা",
        "৪ হালিতে ১৬টি ডিম। একটির দাম ১৯২ ÷ ১৬ = ১২ টাকা, তাই ১৫টির দাম ১৮০ টাকা।",
        numeric=(180.0, "টাকা"),
        expression="192/(4*4)*15",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "bangla",
        c5,
        1,
        "বিপরীত শব্দ",
        1,
        "কোন জোড়ার শব্দ দুটি একে অন্যের বিপরীত নয়?",
        ["আকাশ – গগন", "উদয় – অস্ত", "সরল – জটিল", "লাভ – ক্ষতি"],
        "ক",
        "আকাশ ও গগন একই অর্থের শব্দ। বাকি জোড়াগুলো বিপরীত শব্দ।",
        difficulty="medium",
        thinking="comprehension",
        created=REVISED,
    )
    b.short(
        "bangla",
        c5,
        2,
        "পদ",
        1,
        "«মিনা ভালো মেয়ে, তাই সবাই তাকে ভালোবাসে।» বাক্যটিতে সর্বনাম পদ কয়টি?",
        "২টি",
        "«সবাই» ও «তাকে» সর্বনাম। «মিনা» ও «মেয়ে» বিশেষ্য।",
        aliases=["২", "দুটি", "দুইটি", "দুই"],
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "english",
        c5,
        1,
        "Grammar",
        1,
        "Which sentence is correct?",
        [
            "The children are playing with their toys.",
            "The childrens are playing with their toys.",
            "The children is playing with their toys.",
            "The childs are playing with their toys.",
        ],
        "ক",
        "Children is already plural, so it takes are and no extra s.",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "english",
        c5,
        2,
        "Vocabulary",
        1,
        "Write one word for a person who travels into space.",
        "astronaut",
        "A person who travels into space is an astronaut. A pilot flies aircraft.",
        aliases=["cosmonaut", "an astronaut"],
        difficulty="medium",
        thinking="knowledge",
        created=REVISED,
    )
    b.mcq(
        "elementary_science",
        c5,
        3,
        "উদ্ভিদ",
        1,
        "একটি টবের গাছকে এক সপ্তাহ বন্ধ অন্ধকার আলমারিতে রাখা হলো এবং পরিমাণমতো পানি দেওয়া হলো। তবু পাতা হলদে হয়ে গেল। এর প্রধান কারণ কী?",
        [
            "আলোর অভাবে খাদ্য তৈরি বন্ধ ছিল",
            "মাটিতে পানির অভাব ছিল",
            "গাছটি বেশি খাদ্য তৈরি করেছিল",
            "গাছের শ্বাস নেওয়ার দরকার ছিল না",
        ],
        "ক",
        "সবুজ পাতায় খাদ্য তৈরি করতে আলো লাগে। অন্ধকারে সালোকসংশ্লেষণ হয় না, তাই পাতা সবুজ রং হারায়।",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "elementary_science",
        c5,
        4,
        "পরিমাপ",
        1,
        "একটি বোতলে ২.৫ লিটার পানি আছে। তা থেকে ২০০ মিলিলিটারের ৭টি গ্লাস ভরা হলো। বোতলে আর কত মিলিলিটার পানি রইল?",
        "১১০০ মিলিলিটার",
        "২.৫ লিটার = ২৫০০ মিলিলিটার। গ্লাসে গেল ২০০ × ৭ = ১৪০০ মিলিলিটার, রইল ১১০০ মিলিলিটার।",
        numeric=(1100.0, "মিলিলিটার"),
        expression="2.5*1000-200*7",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "bangladesh_and_global_studies",
        c5,
        1,
        "আমাদের দেশ",
        1,
        "মিয়ানমারের সাথে বাংলাদেশের স্থলসীমান্ত দেশের কোন দিকে?",
        ["দক্ষিণ-পূর্ব", "উত্তর-পূর্ব", "দক্ষিণ-পশ্চিম", "উত্তর-পশ্চিম"],
        "ক",
        "মিয়ানমার বাংলাদেশের দক্ষিণ-পূর্বে। অন্য তিন দিকের স্থলসীমান্ত ভারতের সাথে।",
        difficulty="medium",
        thinking="knowledge",
        created=REVISED,
    )
    b.short(
        "bangladesh_and_global_studies",
        c5,
        2,
        "স্বাধীনতা",
        1,
        "১৯৭১ সালের ১৭ এপ্রিল বাংলাদেশের প্রথম সরকার যে স্থানে শপথ নেয়, তা বর্তমানে কোন জেলায়?",
        "মেহেরপুর",
        "শপথ হয় বৈদ্যনাথতলায়, যা পরে মুজিবনগর নামে পরিচিত হয়। স্থানটি এখন মেহেরপুর জেলায়।",
        aliases=["মেহেরপুর জেলা", "meherpur"],
        difficulty="medium",
        thinking="knowledge",
        created=REVISED,
    )
    balance_answer_keys(b.items, "primary")
    return b.items


def build_junior() -> list[dict]:
    b = Bank("junior", "junior")
    c = [6, 7, 8]
    b.short(
        "mathematics",
        c,
        5,
        "শতকরা",
        1,
        "একটি পণ্যের দাম প্রথমে ২০% বাড়ানো হলো। পরে নতুন দামের ওপর ২০% ছাড় দেওয়ায় দাম হলো ১৯২০ টাকা। শুরুতে দাম কত টাকা ছিল?",
        "২০০০ টাকা",
        "শেষ দাম = শুরুর দাম × ১.২ × ০.৮ = শুরুর দাম × ০.৯৬। তাই শুরুর দাম ১৯২০ ÷ ০.৯৬ = ২০০০ টাকা। বৃদ্ধি ও ছাড় কাটাকাটি হয় না।",
        numeric=(2000.0, "টাকা"),
        expression="1920/(1.2*0.8)",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "mathematics",
        c,
        2,
        "পূর্ণসংখ্যা",
        1,
        "(−১৮) ÷ ৩ − {৭ − (−২) × (−৫)} এর মান কত?",
        "−৩",
        "(−১৮) ÷ ৩ = −৬। (−২) × (−৫) = ১০, তাই বন্ধনীর মান ৭ − ১০ = −৩। −৬ − (−৩) = −৩।",
        numeric=(-3.0, ""),
        expression="-18/3-(7-(-2)*(-5))",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "mathematics",
        c,
        3,
        "ভগ্নাংশ",
        1,
        "একটি ড্রামের ২/৫ অংশ পানিতে পূর্ণ। আরও ২১ লিটার পানি ঢাললে ড্রামটির ৩/৪ অংশ পূর্ণ হয়। ড্রামটিতে মোট কত লিটার পানি ধরে?",
        ["৬০ লিটার", "২৮ লিটার", "৮৪ লিটার", "৫২.৫ লিটার"],
        "ক",
        "২১ লিটার হলো ৩/৪ − ২/৫ = ৭/২০ অংশ। তাই পুরো ড্রামে ২১ × ২০/৭ = ৬০ লিটার ধরে।",
        expression="21/(3/4-2/5)",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "general_science",
        c,
        6,
        "শব্দ",
        1,
        "পাহাড়ের সামনে দাঁড়িয়ে শব্দ করে একজন ৩ সেকেন্ড পর প্রতিধ্বনি শুনল। সে পাহাড়ের দিকে ৮৫ মিটার এগিয়ে আবার শব্দ করলে কত সেকেন্ড পর প্রতিধ্বনি শুনবে? (শব্দের বেগ ৩৪০ মিটার/সেকেন্ড)",
        ["২.৫", "২.৭৫", "১.২৫", "১.৫"],
        "ক",
        "প্রথম দূরত্ব ৩৪০ × ৩ ÷ ২ = ৫১০ মিটার, পরে ৪২৫ মিটার। সময় = ২ × ৪২৫ ÷ ৩৪০ = ২.৫ সেকেন্ড। শব্দ যায় ও ফিরে আসে, তাই দূরত্ব দুবার কমে।",
        expression="2*(340*3/2-85)/340",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "general_science",
        c,
        2,
        "গতি",
        1,
        "একজন সাইকেলচালক প্রথম ১২০ মিটার ৬ মিটার/সেকেন্ড এবং পরের ১২০ মিটার ৪ মিটার/সেকেন্ড দ্রুতিতে গেল। পুরো পথে তার গড় দ্রুতি কত মিটার/সেকেন্ড?",
        "৪.৮ মিটার/সেকেন্ড",
        "সময় লাগে ২০ + ৩০ = ৫০ সেকেন্ড। গড় দ্রুতি = ২৪০ ÷ ৫০ = ৪.৮ মিটার/সেকেন্ড। দুই দ্রুতির সরল গড় ৫ সঠিক নয়।",
        numeric=(4.8, "m/s"),
        expression="(120+120)/(120/6+120/4)",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "ict",
        c,
        1,
        "তথ্য",
        1,
        "একটি পেনড্রাইভে ৩ GB জায়গা খালি আছে। প্রতিটি ছবির আকার ৫ MB হলে সর্বাধিক কয়টি সম্পূর্ণ ছবি রাখা যাবে? (১ GB = ১০২৪ MB)",
        ["৬১৪", "৬১৫", "৬০০", "৫১২"],
        "ক",
        "৩ × ১০২৪ = ৩০৭২ MB। ৩০৭২ ÷ ৫ = ৬১৪.৪, তাই সম্পূর্ণ ছবি ৬১৪টি।",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "ict",
        c,
        3,
        "সংখ্যা পদ্ধতি",
        1,
        "দ্বিমিক সংখ্যা ১১০১ ও ১০১ এর গুণফল দশমিক পদ্ধতিতে কত?",
        "৬৫",
        "১১০১ = ৮ + ৪ + ১ = ১৩ এবং ১০১ = ৪ + ১ = ৫। গুণফল ৬৫।",
        numeric=(65.0, ""),
        expression="(8+4+1)*(4+1)",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "bangla",
        c,
        2,
        "পদ",
        1,
        "কোন বাক্যে «ভালো» শব্দটি ক্রিয়াবিশেষণ হিসেবে ব্যবহৃত হয়েছে?",
        ["মেয়েটি ভালো লেখে।", "ছেলেটি খুব ভালো।", "সবাই তোমার ভালো চায়।", "ভালো বই মনের খোরাক।"],
        "ক",
        "«ভালো লেখে» অংশে শব্দটি লেখার ধরন বোঝায়। অন্য বাক্যে তা বিশেষণ বা বিশেষ্য।",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "bangla",
        c,
        1,
        "বিপরীত শব্দ",
        1,
        "«অর্বাচীন» শব্দের বিপরীত শব্দ কী?",
        "প্রাচীন",
        "অর্বাচীন অর্থ নবীন বা আধুনিক কালের। বিপরীত শব্দ প্রাচীন।",
        difficulty="hard",
        thinking="knowledge",
        created=REVISED,
    )
    b.mcq(
        "english",
        c,
        2,
        "Grammar",
        1,
        "Choose the correct option: By the time we reached the station, the train ___.",
        ["had left", "has left", "leaves", "will leave"],
        "ক",
        "The train left before another past action (we reached), so the past perfect is needed.",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "english",
        c,
        1,
        "Grammar",
        1,
        "Fill the gap with the correct past form of 'be': Neither the teacher nor the students ___ in the room yesterday.",
        "were",
        "With neither ... nor, the verb agrees with the nearer subject, the students.",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "bangladesh_and_global_studies",
        c,
        3,
        "জাতীয় প্রতীক",
        1,
        "বাংলাদেশের জাতীয় প্রতীকে নিচের কোনটি নেই?",
        ["দোয়েল", "ধানের শীষ", "পাটপাতা", "তারকা"],
        "ক",
        "জাতীয় প্রতীকে আছে পানিতে ভাসমান শাপলা, দুই পাশে ধানের শীষ, ওপরে পাটপাতা ও চারটি তারকা। দোয়েল জাতীয় পাখি, কিন্তু প্রতীকে নেই।",
        difficulty="medium",
        thinking="comprehension",
        created=REVISED,
    )
    b.short(
        "bangladesh_and_global_studies",
        c,
        1,
        "রাজধানী",
        1,
        "মোগল সুবাদার ইসলাম খান ঢাকায় বাংলার রাজধানী স্থাপন করে সম্রাটের নামে শহরটির কী নাম দেন?",
        "জাহাঙ্গীরনগর",
        "তখন মোগল সম্রাট ছিলেন জাহাঙ্গীর, তাই নাম হয় জাহাঙ্গীরনগর।",
        aliases=["জাহাঙ্গীর নগর", "jahangirnagar"],
        difficulty="medium",
        thinking="knowledge",
        created=REVISED,
    )
    _speed_question(b, c)
    balance_answer_keys(b.items, "junior")
    return b.items


def _speed_question(b: Bank, classes: list[int]) -> None:
    def part(label, level, marks, question, text, rubric, numeric=None, expression=None):
        key = {"text": text, "aliases": []}
        check = {"method": "author_subject_knowledge"}
        if numeric is not None:
            value, unit = numeric
            key["numeric"] = {"value": value, "unit": unit, "rel_tol": 0.01, "abs_tol": 0.0}
            check = {"method": "python_expression", "expression": expression}
        return {
            "label": label,
            "thinking_level": level,
            "marks": marks,
            "question": question,
            "answer_key": key,
            "marking_rubric": [{"criterion": text, "marks": 1} for text in rubric],
            "answer_check": check,
        }

    parts = [
        part(
            "ক",
            "knowledge",
            1,
            "দ্রুতি কাকে বলে?",
            "একক সময়ে অতিক্রান্ত দূরত্বকে দ্রুতি বলে।",
            ["একক সময়ে অতিক্রান্ত দূরত্ব"],
        ),
        part(
            "খ",
            "comprehension",
            2,
            "দ্রুতির সাথে বেগের একটি পার্থক্য লেখ।",
            "বেগের দিক আছে, দ্রুতির দিক নেই।",
            ["বেগের দিক আছে", "দ্রুতির দিক নেই"],
        ),
        part(
            "গ",
            "application",
            3,
            "শিক্ষার্থীটির দ্রুতি নির্ণয় কর।",
            "দ্রুতি = ১০০/৫০ = ২ m/s",
            ["দ্রুতি = দূরত্ব/সময় সূত্র", "সঠিক মান বসানো", "২ m/s নির্ণয়"],
            numeric=(2.0, "m/s"),
            expression="100/50",
        ),
        part(
            "ঘ",
            "higher_ability",
            4,
            "একই সময়ে ২০০ মিটার হাঁটলে দ্রুতি কত হত, এবং তা আগের দ্রুতির কত গুণ?",
            "২০০/৫০ = ৪ m/s, যা ২ m/s এর ২ গুণ।",
            ["সঠিক সূত্রে মান বসানো", "৪ m/s নির্ণয়", "আগের দ্রুতির সাথে তুলনা", "২ গুণ বলে সিদ্ধান্ত"],
            numeric=(4.0, "m/s"),
            expression="200/50",
        ),
    ]
    b._add(
        "general_science",
        classes,
        2,
        "গতি",
        2,
        {
            "task_type": "srijonshil",
            "question": "একজন শিক্ষার্থী ৫০ সেকেন্ডে ১০০ মিটার হাঁটল।",
            "answer_key": {"parts": {p["label"]: p["answer_key"]["text"] for p in parts}},
            "marking_rubric": [
                {"criterion": "(ক) knowledge", "marks": 1},
                {"criterion": "(খ) comprehension", "marks": 2},
                {"criterion": "(গ) application", "marks": 3},
                {"criterion": "(ঘ) higher_ability", "marks": 4},
            ],
            "max_marks": 10,
            "explanation": "দ্রুতি ২ m/s। ২০০ মিটারে দ্রুতি ৪ m/s, যা দ্বিগুণ।",
            "difficulty": "medium",
            "thinking_level": "higher_ability",
            "answer_check": {"method": "author_subject_knowledge"},
            "parts": parts,
        },
    )


def main() -> None:
    primary, junior = build_primary(), build_junior()
    for name, items, path in (("primary", primary, PRIMARY_PATH), ("junior", junior, JUNIOR_PATH)):
        errs = validate_items(items)
        n, verr = check_items(items)
        errs += verr
        if errs:
            print(name)
            for err in errs:
                print(err)
            raise SystemExit(1)
        write_jsonl(path, items)
        print(f"wrote {len(items)} {name} items, {n} numeric keys, to {path}")


if __name__ == "__main__":
    main()
