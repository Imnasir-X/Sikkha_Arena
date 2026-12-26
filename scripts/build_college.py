"""Build the public college seed (schema 0.2).

These items are original. They are not textbook exercises and not board papers.
Chapter numbers follow the commonly published NCTB HSC books. Topic ids are
provisional until a teacher aligns them with nctb-data. Every item stays
verified=false.

Run from the repo root: uv run python scripts/build_college.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sikkha_arena import CANARY  # noqa: E402
from sikkha_arena.curriculum import SUBJECTS  # noqa: E402
from sikkha_arena.loader import COLLEGE_PATH, write_jsonl  # noqa: E402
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
LICENSE = DATA_LICENSE
AUTHOR = "Sikkha_Arena maintainers (drafted for Nasir Khan, GitHub Imnasir-X)"
LABELS = ("ক", "খ", "গ", "ঘ")


def _base(
    subject: str, classes: list[int], stream: str, paper, chapter: int, title: str, topic: int
):
    code = SUBJECTS[subject].topic_code
    language = "en" if subject == "english" else "bn"
    return {
        "subject": subject,
        "code": code,
        "classes": classes,
        "stream": stream,
        "paper": paper,
        "chapter": chapter,
        "title": title,
        "language": language,
        "topic_id": f"nctb:{code}:c11-12:{language}:ch{chapter:02d}:t{topic:02d}",
    }


class Bank:
    def __init__(self) -> None:
        self._n: dict[str, int] = {}
        self.items: list[dict] = []

    def _id(self, code: str) -> str:
        self._n[code] = self._n.get(code, 0) + 1
        return f"bebench-{code}-c11-12-{self._n[code]:03d}"

    def _finish(self, meta: dict, body: dict, created: str = CREATED) -> None:
        name = SUBJECTS[meta["subject"]].name_bn
        paper = f", paper {meta['paper']}" if meta["paper"] else ""
        item = {
            "id": self._id(meta["code"]),
            "version": VERSION if created == CREATED else REVISED_VERSION,
            "schema_version": "0.2",
            "canary": CANARY,
            "language": meta["language"],
            "class_level": meta["classes"],
            "subject": meta["subject"],
            "stream": meta["stream"],
            "chapter": {
                "number": meta["chapter"],
                "title_bn": meta["title"],
                "edition": "NCTB HSC",
            },
            "topic_id": meta["topic_id"],
            "topic_id_status": "provisional",
            "verified": False,
            "review": {"reviewers": [], "final_verdict": "pending"},
            "split": "college",
            "source": {
                "type": "original_syllabus_aligned",
                "citation": (
                    f"Original item written for Sikkha_Arena college seed ({created}); "
                    f"aligned to the NCTB HSC syllabus for {name}, class {meta['classes']}"
                    f"{paper}, chapter {meta['chapter']} '{meta['title']}'. "
                    "Not copied from any textbook exercise or education-board question paper."
                ),
                "author": AUTHOR if created == CREATED else REVISED_AUTHOR,
                "created": created,
                "license": LICENSE,
                "syllabus_reference": "NCTB higher secondary syllabus, class 11-12.",
            },
        }
        if meta["paper"] is not None:
            item["paper"] = meta["paper"]
        item.update(body)
        self.items.append(item)

    def mcq(
        self,
        subject,
        classes,
        stream,
        paper,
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
        meta = _base(subject, classes, stream, paper, chapter, title, topic)
        check: dict = {"method": "author_subject_knowledge"}
        if expression is not None:
            check = {
                "method": "python_expression",
                "expression": expression,
                "option_rel_tol": 0.01,
            }
        self._finish(
            meta,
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
        stream,
        paper,
        chapter,
        title,
        topic,
        question,
        text,
        explanation,
        aliases=None,
        numeric=None,
        rel_tol=0.01,
        expression=None,
        rubric=None,
        marks=1,
        difficulty="easy",
        thinking="application",
        created=CREATED,
    ):
        meta = _base(subject, classes, stream, paper, chapter, title, topic)
        key: dict = {"text": text, "aliases": list(aliases or [])}
        check: dict = {"method": "author_subject_knowledge"}
        if numeric is not None:
            value, unit = numeric
            key["numeric"] = {"value": value, "unit": unit, "rel_tol": rel_tol, "abs_tol": 0.0}
            check = {"method": "python_expression", "expression": expression}
        self._finish(
            meta,
            {
                "task_type": "short_answer",
                "question": question,
                "answer_key": key,
                "marking_rubric": rubric or [{"criterion": f"সঠিক উত্তর: {text}", "marks": marks}],
                "max_marks": marks,
                "explanation": explanation,
                "difficulty": difficulty,
                "thinking_level": thinking,
                "answer_check": check,
            },
            created,
        )


def build_items() -> list[dict]:
    b = Bank()
    # --- science ---
    b.mcq(
        "physics",
        [11],
        "science",
        1,
        4,
        "নিউটনীয় বলবিদ্যা",
        1,
        "৫ kg ভরের একটি বস্তুর ওপর পরস্পর লম্ব দিকে ২০ N ও ১৫ N বল একসাথে কাজ করছে। বস্তুটির ত্বরণ কত?",
        ["৫ m s⁻²", "৭ m s⁻²", "১ m s⁻²", "৪ m s⁻²"],
        "ক",
        "লব্ধি বল √(২০² + ১৫²) = ২৫ N, তাই ত্বরণ ২৫/৫ = ৫ m s⁻²। বল দুটি সরাসরি যোগ করলে ভুল করে ৭ আসে।",
        expression="sqrt(20**2+15**2)/5",
        difficulty="medium",
        thinking="application",
    )
    b.short(
        "physics",
        [11],
        "science",
        1,
        6,
        "মহাকর্ষ ও অভিকর্ষ",
        1,
        "পৃথিবীর ব্যাসার্ধ ৬৪০০ km এবং ভূপৃষ্ঠে g = ৯.৮ m s⁻²। ভূপৃষ্ঠ থেকে ৩২০০ km উচ্চতায় বৃত্তাকার কক্ষপথে ঘূর্ণায়মান একটি কৃত্রিম উপগ্রহের পর্যায়কাল কত মিনিট?",
        "প্রায় ১৫৫.৫ মিনিট",
        "কক্ষপথের ব্যাসার্ধ r = ৯৬০০ km। সেখানে g′ = ৯.৮ × (৬৪০০/৯৬০০)² ≈ ৪.৩৬ m s⁻²। T = ২π√(r/g′) ≈ ৯৩২৮ s ≈ ১৫৫.৫ মিনিট। r এর জায়গায় শুধু উচ্চতা বসালে উত্তর ভুল হয়।",
        numeric=(155.468517, "মিনিট"),
        expression="2*pi*sqrt(9600000/(9.8*(6400/9600)**2))/60",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "physics",
        [12],
        "science",
        2,
        2,
        "স্থির তড়িৎ",
        1,
        "দুটি বিন্দু আধানের দূরত্ব দ্বিগুণ করলে কুলম্ব বল কত অংশে নেমে আসে?",
        ["অর্ধেক", "দ্বিগুণ", "এক-চতুর্থাংশ", "চারগুণ"],
        "গ",
        "F ∝ 1/r²। r দ্বিগুণ হলে বল আগের এক-চতুর্থাংশ হয়।",
        thinking="application",
        difficulty="medium",
    )
    _physics_motion(b)

    b.mcq(
        "chemistry",
        [11],
        "science",
        1,
        3,
        "মৌলের পর্যায়বৃত্ত ধর্ম",
        1,
        "একটি মৌলের প্রথম পাঁচটি আয়নীকরণ শক্তি যথাক্রমে ৫৭৮, ১৮১৭, ২৭৪৫, ১১৫৭৭ ও ১৪৮৪২ kJ mol⁻¹। মৌলটিকে X ধরলে এর সাধারণ অক্সাইডের সংকেত কোনটি?",
        ["X₂O₃", "XO", "X₂O", "XO₂"],
        "ক",
        "তৃতীয়টির পর আয়নীকরণ শক্তি হঠাৎ অনেক বেড়েছে, তাই যোজ্যতা ইলেকট্রন ৩টি। X³⁺ ও O²⁻ মিলে X₂O₃ গঠন করে।",
        difficulty="medium",
        thinking="higher_ability",
        created=REVISED,
    )
    b.short(
        "chemistry",
        [12],
        "science",
        2,
        3,
        "পরিমাণগত রসায়ন",
        1,
        "১০.৮ g Al এর সাথে ৩৫.৫ g Cl₂ বিক্রিয়া করে ৩৫.৬ g AlCl₃ পাওয়া গেল। বিক্রিয়া: 2Al + 3Cl₂ → 2AlCl₃। AlCl₃ এর শতকরা উৎপাদ কত? (Al = ২৭, Cl = ৩৫.৫)",
        "৮০%",
        "Al ০.৪ mol ও Cl₂ ০.৫ mol। ০.৫ mol Cl₂ এর জন্য লাগে ০.৩৩৩ mol Al, তাই Cl₂ সীমিত বিক্রিয়ক। তাত্ত্বিক উৎপাদ ০.৩৩৩ × ১৩৩.৫ = ৪৪.৫ g। শতকরা উৎপাদ = ৩৫.৬/৪৪.৫ × ১০০ = ৮০%।",
        numeric=(80.0, "%"),
        expression="35.6/(35.5/71*2/3*133.5)*100",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "chemistry",
        [12],
        "science",
        2,
        2,
        "জৈব রসায়ন",
        1,
        "C₄H₁₀O সংকেতের একটি যৌগ Na এর সাথে H₂ গ্যাস দেয়, লুকাস বিকারকে সাথে সাথে ঘোলাটে হয় এবং অম্লীয় K₂Cr₂O₇ দিয়ে সহজে জারিত হয় না। যৌগটি কোনটি?",
        ["২-মিথাইলপ্রোপান-২-অল", "২-মিথাইলপ্রোপান-১-অল", "বিউটান-২-অল", "ডাইইথাইল ইথার"],
        "ক",
        "Na এর সাথে H₂ দেওয়ায় যৌগটি ইথার নয়, অ্যালকোহল। লুকাস বিকারকে সাথে সাথে ঘোলাটে হওয়া ও সহজে জারিত না হওয়া টারশিয়ারি অ্যালকোহলের বৈশিষ্ট্য।",
        difficulty="hard",
        thinking="higher_ability",
        created=REVISED,
    )

    b.mcq(
        "biology",
        [11],
        "science",
        1,
        1,
        "কোষ ও এর গঠন",
        1,
        "একটি প্রাণিকোষে প্রচুর অমসৃণ এন্ডোপ্লাজমিক জালিকা, সুগঠিত গলজি বস্তু এবং কোষঝিল্লির কাছে অনেক ক্ষরণ ভেসিকল দেখা গেল। কোষটির প্রধান কাজ কোনটি হওয়ার সম্ভাবনা বেশি?",
        ["প্রোটিন এনজাইম ক্ষরণ", "স্টেরয়েড হরমোন ক্ষরণ", "চর্বি সঞ্চয়", "অক্সিজেন পরিবহন"],
        "ক",
        "অমসৃণ এন্ডোপ্লাজমিক জালিকায় প্রোটিন তৈরি হয়, গলজি বস্তু তা প্রক্রিয়াজাত করে ভেসিকলে ভরে। স্টেরয়েড তৈরির কোষে মসৃণ জালিকা বেশি থাকে।",
        difficulty="medium",
        thinking="higher_ability",
        created=REVISED,
    )
    b.short(
        "biology",
        [11],
        "science",
        1,
        1,
        "কোষ ও এর গঠন",
        2,
        "একটি রাসায়নিক মাইটোকন্ড্রিয়ার অন্তঃঝিল্লিকে H⁺ আয়নের জন্য ভেদ্য করে দেয়, কিন্তু ইলেকট্রন পরিবহন শিকল চালু থাকে। এতে অক্সিডেটিভ ফসফোরাইলেশনে ATP উৎপাদন এবং অক্সিজেন ব্যবহার কীভাবে বদলাবে? কারণসহ লেখ।",
        "H⁺ এর ঘনত্ব পার্থক্য নষ্ট হয়, তাই ATP সিন্থেজ প্রায় চলে না এবং ATP উৎপাদন অনেক কমে যায়। ইলেকট্রন পরিবহন চালু থাকায় অক্সিজেন ব্যবহার চলতে থাকে, এমনকি বাড়তে পারে।",
        "ATP সিন্থেজ চলে H⁺ এর ঢালের শক্তিতে। H⁺ ঝিল্লি দিয়ে সরাসরি ফিরে এলে ঢাল থাকে না, কিন্তু অক্সিজেন ইলেকট্রন গ্রহণ করতে থাকে।",
        marks=2,
        rubric=[
            {"criterion": "ATP উৎপাদন কমবে, কারণ H⁺ এর ঢাল নষ্ট হয়", "marks": 1},
            {"criterion": "অক্সিজেন ব্যবহার চলতে থাকবে বা বাড়বে, কারণ ইলেকট্রন পরিবহন চালু আছে", "marks": 1},
        ],
        difficulty="hard",
        thinking="higher_ability",
        created=REVISED,
    )
    b.mcq(
        "biology",
        [12],
        "science",
        2,
        11,
        "জিনতত্ত্ব ও বিবর্তন",
        1,
        "একজন মহিলা লাল-সবুজ বর্ণান্ধতার বাহক এবং তাঁর স্বামীর দৃষ্টি স্বাভাবিক। তাঁদের প্রথম দুটি সন্তানের দুজনই বর্ণান্ধ পুত্র হওয়ার সম্ভাবনা কত? (যমজ নয়)",
        ["১/১৬", "১/৪", "১/৮", "১/২"],
        "ক",
        "প্রতিটি সন্তানের বর্ণান্ধ পুত্র হওয়ার সম্ভাবনা ১/২ × ১/২ = ১/৪। দুটি সন্তান স্বাধীন ঘটনা, তাই ১/৪ × ১/৪ = ১/১৬।",
        expression="1/4*1/4",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    b.short(
        "higher_mathematics",
        [11],
        "science",
        1,
        1,
        "ম্যাট্রিক্স ও নির্ণায়ক",
        1,
        "A একটি ৩×৩ ম্যাট্রিক্স এবং |A| = ৪। |২ adj(A)| এর মান কত?",
        "১২৮",
        "|adj(A)| = |A|² = ১৬। ৩×৩ ম্যাট্রিক্সকে ২ দিয়ে গুণ করলে নির্ণায়ক ২³ = ৮ গুণ হয়, তাই মান ৮ × ১৬ = ১২৮।",
        numeric=(128.0, ""),
        expression="2**3*4**2",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "higher_mathematics",
        [11],
        "science",
        1,
        9,
        "অন্তরীকরণ",
        1,
        "x³ + y³ − ৩xy = ৩ বক্ররেখার (১, ২) বিন্দুতে dy/dx এর মান কত?",
        "১/৩",
        "অন্তরীকরণ করে ৩x² + ৩y²y′ − ৩y − ৩xy′ = ০, তাই y′ = (y − x²)/(y² − x) = (২ − ১)/(৪ − ১) = ১/৩।",
        numeric=(0.333333, ""),
        expression="(2-1**2)/(2**2-1)",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "higher_mathematics",
        [11],
        "science",
        1,
        10,
        "যোগজীকরণ",
        1,
        "০ থেকে ৩ সীমার মধ্যে |x² − ৪| এর নির্দিষ্ট সমাকলনের মান কত?",
        "২৩/৩",
        "x = ২ তে চিহ্ন বদলায়। ০ থেকে ২ পর্যন্ত ∫(৪ − x²)dx = ১৬/৩ এবং ২ থেকে ৩ পর্যন্ত ∫(x² − ৪)dx = ৭/৩। মোট ২৩/৩। পরম মান উপেক্ষা করলে ভুল করে −৩ আসে।",
        numeric=(7.666667, ""),
        expression="(4*2-2**3/3)+((3**3-2**3)/3-4)",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "higher_mathematics",
        [12],
        "science",
        2,
        3,
        "জটিল সংখ্যা",
        1,
        "i² = −১ হলে (১ + i)¹⁰ ÷ (১ − i)⁶ এর মান কত?",
        "৪",
        "(১ + i)² = ২i, তাই (১ + i)¹⁰ = (২i)⁵ = ৩২i। (১ − i)² = −২i, তাই (১ − i)⁶ = (−২i)³ = ৮i। ভাগফল ৪।",
        numeric=(4.0, ""),
        expression="2**5/2**3",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    # --- commerce ---
    b.short(
        "accounting",
        [11],
        "commerce",
        1,
        1,
        "হিসাববিজ্ঞান পরিচিতি",
        1,
        "বছরের শুরুতে সম্পদ ৮০,০০০ টাকা ও দায় ৩০,০০০ টাকা ছিল। বছরের মধ্যে মালিক ১০,০০০ টাকা অতিরিক্ত মূলধন আনেন এবং ৬,০০০ টাকা উত্তোলন করেন। বছর শেষে সম্পদ ১,১০,০০০ টাকা ও দায় ৪২,০০০ টাকা। বছরের নিট মুনাফা কত টাকা?",
        "১৪,০০০ টাকা",
        "প্রারম্ভিক মূলধন ৫০,০০০ এবং সমাপনী মূলধন ৬৮,০০০ টাকা। মুনাফা = ৬৮,০০০ + ৬,০০০ − ১০,০০০ − ৫০,০০০ = ১৪,০০০ টাকা।",
        numeric=(14000.0, "টাকা"),
        expression="(110000-42000)+6000-10000-(80000-30000)",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "accounting",
        [11],
        "commerce",
        1,
        8,
        "দৃশ্যমান ও অদৃশ্যমান সম্পদের হিসাবরক্ষণ",
        1,
        "১ জানুয়ারি ২০২২ তারিখে ৯০,০০০ টাকায় একটি যন্ত্র কিনে সংস্থাপনে ১০,০০০ টাকা ব্যয় করা হলো। ক্রমহ্রাসমান জের পদ্ধতিতে বার্ষিক ২০% অবচয় ধার্য হয়। ৩১ ডিসেম্বর ২০২৪ তারিখে ওই বছরের অবচয় ধার্যের পর যন্ত্রটি ৪৫,০০০ টাকায় বিক্রি হলে ক্ষতি কত টাকা?",
        "৬,২০০ টাকা",
        "যন্ত্রের মোট ব্যয় ১,০০,০০০ টাকা। তিন বছর পর বইমূল্য ১,০০,০০০ × ০.৮³ = ৫১,২০০ টাকা। ক্ষতি = ৫১,২০০ − ৪৫,০০০ = ৬,২০০ টাকা।",
        numeric=(6200.0, "টাকা"),
        expression="(90000+10000)*0.8**3-45000",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "accounting",
        [12],
        "commerce",
        2,
        2,
        "অংশীদারি ব্যবসায়ের হিসাব",
        1,
        "অ ও ব এর মূলধন যথাক্রমে ২,০০,০০০ ও ১,০০,০০০ টাকা এবং মুনাফা বণ্টনের অনুপাত ৩:২। চুক্তি অনুযায়ী মূলধনের সুদ বার্ষিক ১০% এবং ব মাসে ২,০০০ টাকা বেতন পান। সুদ ও বেতন ধার্যের আগে বছরের মুনাফা ৯০,০০০ টাকা হলে সুদ, বেতন ও মুনাফার অংশ মিলিয়ে ব মোট কত টাকা পাবেন?",
        "৪৮,৪০০ টাকা",
        "মূলধনের সুদ ২০,০০০ + ১০,০০০ এবং বেতন ২৪,০০০ টাকা। অবশিষ্ট মুনাফা ৩৬,০০০ টাকা, ব এর অংশ ১৪,৪০০। মোট ১০,০০০ + ২৪,০০০ + ১৪,৪০০ = ৪৮,৪০০ টাকা।",
        numeric=(48400.0, "টাকা"),
        expression="10000+24000+(90000-30000-24000)*2/5",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    b.mcq(
        "business_organization",
        [11],
        "commerce",
        1,
        1,
        "ব্যবসায়ের মৌলিক ধারণা",
        1,
        "একজন ব্যবসায়ী মৌসুমে আলু কিনে হিমাগারে রাখেন এবং ছয় মাস পর একই বাজারে বিক্রি করেন। আলু হিমাগারে রাখার ফলে প্রধানত কোন উপযোগ সৃষ্টি হয়?",
        ["সময়গত", "স্থানগত", "রূপগত", "স্বত্বগত"],
        "ক",
        "পণ্যের রূপ বা বাজার বদলায়নি, শুধু এক সময়ের পণ্য অন্য সময়ে পাওয়া যাচ্ছে। গুদামজাতকরণ তাই সময়গত উপযোগ সৃষ্টি করে।",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "business_organization",
        [11],
        "commerce",
        1,
        4,
        "অংশীদারি ব্যবসায়",
        1,
        "ক, খ ও গ একটি সাধারণ অংশীদারি ব্যবসায়ের সমান অংশীদার। বিলোপের সময় ব্যবসায়ের দেনা ৯ লাখ টাকা ও সম্পদ ৬ লাখ টাকা। খ ও গ দুজনই দেউলিয়া। পাওনাদাররা ক এর ব্যক্তিগত সম্পদ থেকে সর্বোচ্চ কত টাকা দাবি করতে পারেন?",
        ["৩ লাখ টাকা", "১ লাখ টাকা", "২ লাখ টাকা", "৯ লাখ টাকা"],
        "ক",
        "সম্পদ দিয়ে শোধের পর ৩ লাখ টাকা বাকি থাকে। সাধারণ অংশীদারের দায় অসীম এবং একক ও যৌথ, তাই পুরো ৩ লাখ টাকাই ক এর কাছ থেকে দাবি করা যায়।",
        expression="9-6",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "business_organization",
        [12],
        "commerce",
        2,
        1,
        "ব্যবস্থাপনার পরিচিতি",
        1,
        "মাস শেষে ব্যবস্থাপক দেখলেন বিক্রয় লক্ষ্যের চেয়ে ২০% কম। তিনি কারণ বের করে সংশোধনের ব্যবস্থা নিলেন, কিন্তু লক্ষ্য বদলালেন না। এটি ব্যবস্থাপনার কোন কাজ?",
        ["নিয়ন্ত্রণ", "পরিকল্পনা", "সংগঠন", "প্রেষণা"],
        "ক",
        "নির্ধারিত মানের সাথে প্রকৃত ফল তুলনা করে বিচ্যুতি সংশোধন করাই নিয়ন্ত্রণ। নতুন লক্ষ্য ঠিক করলে তা পরিকল্পনা হতো।",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )

    b.short(
        "finance_banking_insurance",
        [11],
        "commerce",
        1,
        1,
        "অর্থ",
        1,
        "বার্ষিক সুদের হার ২০% এবং সুদ বছরে চারবার চক্রবৃদ্ধি হয়। ২ বছর পর ১,০০,০০০ টাকা পেতে আজ কত টাকা জমা রাখতে হবে? (নিকটতম টাকায়)",
        "প্রায় ৬৭,৬৮৪ টাকা",
        "প্রতি তিন মাসে সুদ ৫% এবং মোট ৮টি মেয়াদ। বর্তমান মূল্য = ১,০০,০০০ ÷ (১.০৫)⁸ ≈ ৬৭,৬৮৪ টাকা।",
        numeric=(67683.936203, "টাকা"),
        expression="100000/(1+0.20/4)**8",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "finance_banking_insurance",
        [12],
        "commerce",
        2,
        1,
        "কেন্দ্রীয় ব্যাংক",
        1,
        "কেন্দ্রীয় ব্যাংক নগদ জমার হার ২০% নির্ধারণ করেছে। একটি ব্যাংকে ১,০০,০০০ টাকার নতুন প্রাথমিক আমানত এলো। জনগণ নগদ টাকা হাতে না রাখলে এবং ব্যাংকগুলো অতিরিক্ত রিজার্ভ না রাখলে পুরো ব্যাংক ব্যবস্থা সর্বোচ্চ মোট কত টাকার ঋণ দিতে পারবে?",
        "৪,০০,০০০ টাকা",
        "মোট আমানত = ১,০০,০০০ ÷ ০.২০ = ৫,০০,০০০ টাকা। এর ২০% জমা রেখে মোট ঋণ ৪,০০,০০০ টাকা। ৫,০০,০০০ হলো আমানত, ঋণ নয়।",
        numeric=(400000.0, "টাকা"),
        expression="100000/0.20*(1-0.20)",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "finance_banking_insurance",
        [12],
        "commerce",
        2,
        3,
        "বীমা",
        1,
        "একটি গুদামে ১০,০০,০০০ টাকার পণ্য আছে, কিন্তু অগ্নিবীমা করা হয়েছে ৬,০০,০০০ টাকার। পলিসিতে গড়পড়তা (average) ধারা আছে। আগুনে ৪,০০,০০০ টাকার পণ্য নষ্ট হলে বীমা কোম্পানি কত টাকা ক্ষতিপূরণ দেবে?",
        ["২,৪০,০০০ টাকা", "৪,০০,০০০ টাকা", "৬,০০,০০০ টাকা", "১,৬০,০০০ টাকা"],
        "ক",
        "গড়পড়তা ধারায় ক্ষতিপূরণ = ক্ষতি × বীমাকৃত মূল্য ÷ প্রকৃত মূল্য = ৪,০০,০০০ × ৬/১০ = ২,৪০,০০০ টাকা।",
        expression="400000*600000/1000000",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    # --- arts ---
    b.mcq(
        "history",
        [11],
        "arts",
        1,
        1,
        "বাংলাদেশের ইতিহাস",
        1,
        "ঘটনাগুলো সময়ের ক্রমে সাজাও: (i) ছয় দফা ঘোষণা, (ii) যুক্তফ্রন্টের নির্বাচনি জয়, (iii) আগরতলা মামলা, (iv) আইয়ুব খানের ক্ষমতা দখল।",
        ["ii → iv → i → iii", "ii → i → iv → iii", "iv → ii → i → iii", "ii → iv → iii → i"],
        "ক",
        "যুক্তফ্রন্টের জয় ১৯৫৪, আইয়ুব খানের ক্ষমতা দখল ১৯৫৮, ছয় দফা ১৯৬৬ এবং আগরতলা মামলা ১৯৬৮ সালে।",
        difficulty="medium",
        thinking="comprehension",
        created=REVISED,
    )
    b.mcq(
        "history",
        [12],
        "arts",
        2,
        2,
        "মুক্তিযুদ্ধ",
        1,
        "মুক্তিযুদ্ধের কোন সেক্টরের নির্দিষ্ট স্থলসীমানা ছিল না এবং তা মূলত নৌ-কমান্ডোদের অভিযানের জন্য গঠিত হয়েছিল?",
        ["১০ নম্বর সেক্টর", "১ নম্বর সেক্টর", "৯ নম্বর সেক্টর", "১১ নম্বর সেক্টর"],
        "ক",
        "১০ নম্বর সেক্টর ছিল নৌ-কমান্ডোদের জন্য। অন্য দশটি সেক্টরের নির্দিষ্ট এলাকা ছিল।",
        difficulty="medium",
        thinking="knowledge",
        created=REVISED,
    )
    b.short(
        "history",
        [12],
        "arts",
        2,
        2,
        "মুক্তিযুদ্ধ",
        2,
        "মুজিবনগর সরকারের শপথ গ্রহণের দিন থেকে ঢাকায় পাকিস্তানি বাহিনীর আত্মসমর্পণের দিন পর্যন্ত কত দিন পার হয়েছিল? শপথের দিনটি গণনায় ধরবে না।",
        "২৪৩ দিন",
        "শপথ ১৭ এপ্রিল এবং আত্মসমর্পণ ১৬ ডিসেম্বর ১৯৭১। এপ্রিলে ১৩ দিন, মে থেকে নভেম্বর ২১৪ দিন ও ডিসেম্বরে ১৬ দিন, মোট ২৪৩ দিন। ১০ এপ্রিল সরকার গঠনের তারিখ, শপথের নয়।",
        numeric=(243.0, "দিন"),
        rel_tol=0.001,
        expression="13+31+30+31+31+30+31+30+16",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    b.mcq(
        "civics_good_governance",
        [11],
        "arts",
        1,
        1,
        "সংবিধান",
        1,
        "কোনো সংসদের মোট সদস্যসংখ্যা ৩৫০। বাংলাদেশের সংবিধানের ১৪২ অনুচ্ছেদ অনুযায়ী সংবিধান সংশোধনের বিল পাস করতে কমপক্ষে কতজন সদস্যের ভোট লাগবে?",
        ["২৩৪", "১৭৬", "২১০", "২৬৩"],
        "ক",
        "সংশোধনী বিলে মোট সদস্যসংখ্যার অন্যূন দুই-তৃতীয়াংশের ভোট লাগে। ৩৫০ এর দুই-তৃতীয়াংশ ২৩৩.৩, তাই কমপক্ষে ২৩৪ জন। সাধারণ সংখ্যাগরিষ্ঠতা ১৭৬ এখানে যথেষ্ট নয়।",
        expression="350*2//3+1",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "civics_good_governance",
        [11],
        "arts",
        1,
        2,
        "সরকারের অঙ্গ",
        1,
        "সংসদে পাস হওয়া একটি আইনকে সর্বোচ্চ আদালত সংবিধানের সাথে অসামঞ্জস্যপূর্ণ বলে বাতিল ঘোষণা করল। আদালত কোন ক্ষমতা প্রয়োগ করল?",
        ["বিচার বিভাগীয় পর্যালোচনা", "অর্পিত আইন প্রণয়ন", "সংসদীয় সার্বভৌমত্ব", "অধ্যাদেশ জারি"],
        "ক",
        "আইন সংবিধানসম্মত কি না তা যাচাই করে বাতিল করার ক্ষমতাই বিচার বিভাগীয় পর্যালোচনা। অধ্যাদেশ জারি নির্বাহী বিভাগের ক্ষমতা।",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "civics_good_governance",
        [12],
        "arts",
        2,
        3,
        "মৌলিক অধিকার",
        1,
        "পুলিশ একজনকে সাধারণ ফৌজদারি মামলায় গ্রেপ্তার করে ৩০ ঘণ্টা আটক রাখল, কিন্তু ম্যাজিস্ট্রেটের সামনে হাজির করল না। গ্রেপ্তার ও আটক সম্পর্কে সংবিধানের কোন অনুচ্ছেদের রক্ষাকবচ সরাসরি লঙ্ঘিত হলো? শুধু নম্বর লেখ।",
        "৩৩",
        "৩৩ অনুচ্ছেদ অনুযায়ী গ্রেপ্তারের চব্বিশ ঘণ্টার মধ্যে, যাতায়াতের সময় বাদে, আটক ব্যক্তিকে ম্যাজিস্ট্রেটের সামনে হাজির করতে হয়।",
        aliases=["৩৩ অনুচ্ছেদ", "৩৩(২)", "তেত্রিশ"],
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )

    b.mcq(
        "logic",
        [11],
        "arts",
        1,
        2,
        "বচন",
        1,
        "«সকল শিক্ষার্থী হয় পরিশ্রমী» বচনটি মিথ্যা। এ থেকে নিশ্চিতভাবে কোনটি বলা যায়?",
        [
            "«কিছু শিক্ষার্থী নয় পরিশ্রমী» সত্য",
            "«কোনো শিক্ষার্থী নয় পরিশ্রমী» সত্য",
            "«কিছু শিক্ষার্থী হয় পরিশ্রমী» মিথ্যা",
            "«কিছু শিক্ষার্থী হয় পরিশ্রমী» সত্য",
        ],
        "ক",
        "A বচনের বিরুদ্ধ হলো O বচন, তাই A মিথ্যা হলে O সত্য। E ও I এর সত্যতা এ থেকে নিশ্চিত হয় না।",
        difficulty="hard",
        thinking="higher_ability",
        created=REVISED,
    )
    b.mcq(
        "logic",
        [11],
        "arts",
        1,
        2,
        "বচন",
        2,
        "নিচের কোন বচনটির বৈধ আবর্তন করা যায় না?",
        ["কিছু ফুল নয় লাল", "সকল ফুল হয় সুন্দর", "কোনো ফুল নয় পাথর", "কিছু ফুল হয় লাল"],
        "ক",
        "O বচনের বিধেয় ব্যাপ্য, কিন্তু উদ্দেশ্য অব্যাপ্য। আবর্তন করলে অব্যাপ্য পদ ব্যাপ্য হয়ে যায়, তাই O বচনের আবর্তন হয় না।",
        difficulty="medium",
        thinking="comprehension",
        created=REVISED,
    )
    b.short(
        "logic",
        [12],
        "arts",
        2,
        3,
        "ন্যায়",
        1,
        "«সকল কবি হয় মানুষ। সকল শিক্ষক হয় মানুষ। অতএব, সকল শিক্ষক হয় কবি।» যুক্তিটিতে কোন অনুপপত্তি ঘটেছে?",
        "অব্যাপ্য মধ্যপদ অনুপপত্তি",
        "মধ্যপদ «মানুষ» দুটি আশ্রয়বাক্যেই A বচনের বিধেয়, তাই একবারও ব্যাপ্য হয়নি।",
        aliases=["অব্যাপ্য মধ্যপদ", "অব্যাপ্ত মধ্যপদ", "অব্যাপ্য হেতু", "undistributed middle"],
        difficulty="hard",
        thinking="higher_ability",
        created=REVISED,
    )

    b.mcq(
        "economics",
        [11],
        "arts",
        1,
        2,
        "চাহিদা",
        1,
        "একটি দ্রব্যের চাহিদা অপেক্ষক Qd = ১০০ − ৫P এবং যোগান অপেক্ষক Qs = ২০ + ৩P। সরকার সর্বোচ্চ দাম ৮ টাকা বেঁধে দিলে বাজারে কী ঘটবে?",
        ["১৬ একক ঘাটতি", "১৬ একক উদ্বৃত্ত", "৫০ এককে ভারসাম্য", "৬০ একক ঘাটতি"],
        "ক",
        "P = ৮ হলে Qd = ৬০ ও Qs = ৪৪, তাই ঘাটতি ১৬ একক। ভারসাম্য দাম ১০ টাকা, বেঁধে দেওয়া দাম তার নিচে।",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "economics",
        [11],
        "arts",
        1,
        2,
        "চাহিদা",
        2,
        "একটি দ্রব্যের দাম ১০% বাড়লে চাহিদার পরিমাণ ২০% কমে। চাহিদার দাম স্থিতিস্থাপকতার পরম মান কত?",
        "স্থিতিস্থাপকতার পরম মান = ২০/১০ = ২",
        "|Ed| = ২।",
        numeric=(2.0, ""),
        expression="20/10",
        difficulty="medium",
    )
    b.short(
        "economics",
        [12],
        "commerce",
        2,
        1,
        "অর্থনীতির পরিচিতি",
        1,
        "একজন কৃষক একই জমিতে ধান, পাট বা আলুর যেকোনো একটি চাষ করতে পারেন। নিট আয় হবে যথাক্রমে ৪০,০০০, ৩৫,০০০ ও ৫০,০০০ টাকা। তিনি আলু চাষ করলে সুযোগ ব্যয় কত টাকা?",
        "৪০,০০০ টাকা",
        "সুযোগ ব্যয় হলো ত্যাগ করা সবচেয়ে ভালো একটি বিকল্প, এখানে ধানের ৪০,০০০ টাকা। ধান ও পাট একসাথে করা যেত না, তাই যোগ হয় না।",
        numeric=(40000.0, "টাকা"),
        expression="40000",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )

    # --- every college student ---
    b.mcq(
        "bangla",
        [11],
        "common",
        1,
        1,
        "ছন্দ",
        1,
        "«অন্ধকার» শব্দটি স্বরবৃত্ত, মাত্রাবৃত্ত ও অক্ষরবৃত্ত ছন্দে যথাক্রমে কত মাত্রার?",
        ["তিন, পাঁচ ও চার", "তিন, চার ও পাঁচ", "চার, পাঁচ ও তিন", "পাঁচ, তিন ও চার"],
        "ক",
        "অন্ + ধ + কার্: বদ্ধ, মুক্ত ও বদ্ধ অক্ষর। স্বরবৃত্তে ১ + ১ + ১ = ৩, মাত্রাবৃত্তে ২ + ১ + ২ = ৫ এবং অক্ষরবৃত্তে শুধু শেষের বদ্ধ অক্ষর দুই মাত্রা, তাই ১ + ১ + ২ = ৪।",
        difficulty="hard",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "bangla",
        [12],
        "common",
        2,
        1,
        "সন্ধি",
        1,
        "নিচের কোন শব্দটি নিপাতনে সিদ্ধ সন্ধির উদাহরণ?",
        ["গবাক্ষ", "গবেষণা", "নাবিক", "পবন"],
        "ক",
        "নিয়মে গো + অক্ষ থেকে গবক্ষ হওয়ার কথা, কিন্তু হয় গবাক্ষ। গো + এষণা, নৌ + ইক ও পো + অন নিয়ম মেনে গঠিত।",
        difficulty="hard",
        thinking="comprehension",
        created=REVISED,
    )
    b.short(
        "bangla",
        [12],
        "common",
        2,
        3,
        "কারক",
        1,
        "«পাগলে কী না বলে, ছাগলে কী না খায়।» বাক্যটিতে «ছাগলে» কোন কারকে কোন বিভক্তি?",
        "কর্তৃকারকে সপ্তমী বিভক্তি",
        "খাওয়ার কাজটি করে ছাগল, তাই শব্দটি কর্তৃকারক। «এ» সপ্তমী বিভক্তি। বিভক্তি দেখে অধিকরণ ভাবা ভুল।",
        aliases=[
            "কর্তৃকারকে ৭মী বিভক্তি",
            "কর্তৃকারকে সপ্তমী",
            "কর্তৃকারকে ৭মী",
            "কর্তায় সপ্তমী",
            "কর্তায় ৭মী",
            "কর্তা কারকে সপ্তমী বিভক্তি",
            "কর্তা কারকে ৭মী বিভক্তি",
        ],
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )

    b.mcq(
        "english",
        [11],
        "common",
        1,
        1,
        "Grammar",
        1,
        "Choose the correct option: Had the authorities acted sooner, the accident ___.",
        [
            "could have been avoided",
            "could be avoided",
            "had been avoided",
            "can have been avoided",
        ],
        "ক",
        "This is a third conditional with inversion (If they had acted sooner), so the main clause needs could have been + past participle.",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "english",
        [11],
        "common",
        1,
        2,
        "Grammar",
        1,
        "Choose the correct passive form of 'Who taught you grammar?'",
        [
            "By whom were you taught grammar?",
            "By whom you were taught grammar?",
            "By whom was you taught grammar?",
            "Who was taught grammar by you?",
        ],
        "ক",
        "The question needs the auxiliary before the subject, and you takes were. The last option changes who did the teaching.",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.short(
        "english",
        [12],
        "common",
        2,
        1,
        "Grammar",
        1,
        "Write only the correct form of the verb in brackets: It is high time the city (take) action against air pollution.",
        "took",
        "It is high time + subject takes a past form, although the meaning is present.",
        aliases=["should take"],
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )

    b.short(
        "ict",
        [11],
        "common",
        None,
        3,
        "সংখ্যা পদ্ধতি",
        1,
        "৮-বিট ২-এর পরিপূরক (2's complement) পদ্ধতিতে 11101100 কোন দশমিক সংখ্যা নির্দেশ করে?",
        "−২০",
        "প্রথম বিট ১, তাই সংখ্যাটি ঋণাত্মক। বিট উল্টে ১ যোগ করলে 00010100 = ২০, তাই মান −২০। চিহ্ন উপেক্ষা করলে ভুল করে ২৩৬ আসে।",
        numeric=(-20.0, ""),
        expression="128+64+32+8+4-256",
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    b.mcq(
        "ict",
        [11],
        "common",
        None,
        3,
        "সংখ্যা পদ্ধতি",
        1,
        "b ভিত্তিক সংখ্যা পদ্ধতিতে 24 + 32 = 100। b এর মান কত?",
        ["৬", "৫", "৭", "৮"],
        "ক",
        "(২b + ৪) + (৩b + ২) = b², অর্থাৎ b² − ৫b − ৬ = ০, তাই b = ৬। ঋণাত্মক মূলটি ভিত্তি হতে পারে না।",
        expression="(5+sqrt(5**2+4*6))/2",
        difficulty="hard",
        thinking="higher_ability",
        created=REVISED,
    )
    b.short(
        "ict",
        [12],
        "common",
        None,
        4,
        "ওয়েব ডিজাইন পরিচিতি এবং HTML",
        1,
        "HTML এ একটি টেবিলের কলাম ৩টি। প্রথম সারিতে একটিমাত্র ঘর পুরো সারি জুড়ে থাকবে। ওই <td> ট্যাগে কোন অ্যাট্রিবিউট ও মান লিখতে হবে?",
        'colspan="3"',
        "colspan একটি ঘরকে কয়টি কলাম জুড়ে রাখবে তা ঠিক করে। rowspan সারির জন্য, তাই এখানে ভুল।",
        aliases=["colspan=3", "colspan='3'"],
        difficulty="medium",
        thinking="application",
        created=REVISED,
    )
    balance_answer_keys(b.items, "college")
    return b.items


def _physics_motion(b: Bank) -> None:
    """One creative question so the college seed uses the board's four parts."""

    def part(label, level, marks, question, text, rubric, numeric=None, expression=None):
        key: dict = {"text": text, "aliases": []}
        check: dict = {"method": "author_subject_knowledge"}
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
            "ত্বরণ কাকে বলে?",
            "সময়ের সাথে বেগের পরিবর্তনের হারকে ত্বরণ বলে।",
            ["সময়ের সাপেক্ষে বেগ পরিবর্তনের হার"],
        ),
        part(
            "খ",
            "comprehension",
            2,
            "স্থির অবস্থা থেকে যাত্রা শুরু করলে আদিবেগ শূন্য ধরা হয় কেন?",
            "স্থির বস্তুর বেগ শূন্য, তাই যাত্রার মুহূর্তে আদিবেগ u = 0।",
            ["আদিবেগ যাত্রা শুরুর মুহূর্তের বেগ", "স্থির বস্তুর বেগ শূন্য"],
        ),
        part(
            "গ",
            "application",
            3,
            "৫ সেকেন্ড পরে বস্তুটির বেগ নির্ণয় কর।",
            "v = u + at = ০ + ২ × ৫ = ১০ m s⁻¹",
            ["v = u + at সূত্র", "সঠিক মান বসানো", "১০ m s⁻¹ নির্ণয়"],
            numeric=(10.0, "m s⁻¹"),
            expression="0 + 2*5",
        ),
        part(
            "ঘ",
            "higher_ability",
            4,
            "অতিক্রান্ত দূরত্ব নির্ণয় কর এবং দেখাও যে এই দূরত্ব শেষ বেগ ও সময়ের গুণফলের অর্ধেক।",
            "s = ut + ½at² = ০ + ½ × ২ × ৫² = ২৫ m। vt/2 = ১০ × ৫ / ২ = ২৫ m, তাই দুটি সমান।",
            ["দূরত্বের সঠিক সূত্র", "s = ২৫ m নির্ণয়", "vt/2 = ২৫ m নির্ণয়", "দুটি সমান বলে সিদ্ধান্ত"],
            numeric=(25.0, "m"),
            expression="0.5*2*5**2",
        ),
    ]
    meta = _base("physics", [11], "science", 1, 3, "গতিবিদ্যা", 1)
    b._finish(
        meta,
        {
            "task_type": "srijonshil",
            "question": "একটি বস্তু স্থির অবস্থা থেকে যাত্রা শুরু করে ৫ s ধরে ২ m s⁻² সুষম ত্বরণে চলে।",
            "answer_key": {"parts": {p["label"]: p["answer_key"]["text"] for p in parts}},
            "marking_rubric": [
                {"criterion": "(ক) knowledge", "marks": 1},
                {"criterion": "(খ) comprehension", "marks": 2},
                {"criterion": "(গ) application", "marks": 3},
                {"criterion": "(ঘ) higher_ability", "marks": 4},
            ],
            "max_marks": 10,
            "explanation": "v = ১০ m s⁻¹ এবং s = ২৫ m। s = vt/2 যখন u = 0।",
            "difficulty": "medium",
            "thinking_level": "higher_ability",
            "answer_check": {"method": "author_subject_knowledge"},
            "parts": parts,
        },
    )


def main() -> None:
    items = build_items()
    errs = validate_items(items)
    n, verr = check_items(items)
    errs += verr
    if errs:
        for err in errs:
            print(err)
        raise SystemExit(1)
    write_jsonl(COLLEGE_PATH, items)
    print(f"wrote {len(items)} items, {n} numeric keys checked, to {COLLEGE_PATH}")


if __name__ == "__main__":
    main()
