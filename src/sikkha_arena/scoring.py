"""Answer extraction and scoring.

* MCQ: robust option parsing across ক/খ/গ/ঘ, A/B/C/D, 1-4 and ১-৪, then exact match.
* Numeric: number extraction with Bangla digits, Indian digit grouping, ×10^n and
  superscript exponents, fractions and LaTeX; units are converted (168 kJ is
  168000 J), then compared with relative/absolute tolerance.
* Text short answers: normalised exact/alias match, or a whole-word match for short
  terms that are not negated; anything richer goes to the LLM judge (see judge.py).
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import asdict, dataclass

from .normalize import (
    BN_LABELS,
    bn_to_ascii_digits,
    label_index,
    nfc,
    normalize_text,
)
from .units import Unit, parse_unit

# Change this whenever the same reply could get a different score. A resumed run
# does not reuse scores made by another version.
SCORING_VERSION = "scoring-v0.4"

_BN_CHAR = r"\u0980-\u09FF"
_LABEL = r"[কখগঘ]|[A-Da-d]|[1-4]|[১-৪]"
# "ans" is a marker, and it also sits inside English words such as "transfer".
# The Latin markers have to be whole words. Bangla "উত্তর" is its own script.
_MARKER = (
    r"(?:সঠিক\s*উত্তর|উত্তর|"
    r"(?<![A-Za-z])(?:correct\s*answer|correct\s*option|final\s*answer|answer|ans)(?![A-Za-z]))"
)
_MARKER_RE = re.compile(
    _MARKER
    + r"\s*(?:হলো|হল|হচ্ছে|is|:|：|-|–|=)?\s*(?:হলো|হল|is|:)?\s*[\(\[]?\s*("
    + _LABEL
    + r")\s*[\)\]]?(?!["
    + _BN_CHAR
    + r"A-Za-z0-9])",
    re.IGNORECASE,
)
# A standalone label: not glued to other Bangla letters/vowel signs or Latin letters.
_STANDALONE_BN = re.compile(r"(?<![" + _BN_CHAR + r"])([কখগঘ])(?![" + _BN_CHAR + r"])")
_STANDALONE_EN = re.compile(r"(?:(?<=\()|(?<![A-Za-z0-9]))([A-D])(?=[\)\.:।]|\s*$)")
_ANSWER_MARKER_RE = re.compile(_MARKER, re.IGNORECASE)


@dataclass
class Score:
    score: float
    max_marks: float
    method: str  # exact | numeric | text | judge | unparsed | needs_judge | judge_error
    parsed: str | None = None
    detail: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _after_last_marker(text: str) -> str | None:
    matches = list(_ANSWER_MARKER_RE.finditer(text))
    return text[matches[-1].end() :] if matches else None


def parse_mcq(text: str, options: list[dict] | None = None) -> str | None:
    """Return the chosen Bangla label (ক/খ/গ/ঘ) or None if it cannot be determined."""
    if not text:
        return None
    text = unicodedata.normalize("NFC", text)

    # 1. Explicit "উত্তর: খ" / "Answer: B" markers; the last one wins.
    marked = _MARKER_RE.findall(text)
    if marked:
        idx = label_index(marked[-1])
        if idx is not None:
            return BN_LABELS[idx]

    def standalone(chunk: str) -> set[int]:
        found = {BN_LABELS.index(m) for m in _STANDALONE_BN.findall(chunk)}
        found |= {ord(m) - ord("A") for m in _STANDALONE_EN.findall(chunk)}
        stripped = bn_to_ascii_digits(chunk.strip().strip("().।:"))
        if stripped in {"1", "2", "3", "4"}:
            found.add(int(stripped) - 1)
        return found

    # 2. A single standalone label on the last non-empty line, then in the whole text.
    lines = [ln for ln in text.splitlines() if ln.strip()]
    for chunk in ([lines[-1]] if lines else []) + [text]:
        found = standalone(chunk)
        if len(found) == 1:
            return BN_LABELS[found.pop()]

    # 3. Exactly one option's text appears in the answer.
    if options:
        norm = normalize_text(text)
        hits = [
            o["label"]
            for o in options
            if normalize_text(o["text"]) and normalize_text(o["text"]) in norm
        ]
        # Drop options whose text is a substring of another hit (e.g. "৬" inside "৬০").
        if len(hits) > 1:
            texts = {o["label"]: normalize_text(o["text"]) for o in options}
            hits = [h for h in hits if not any(h != o and texts[h] in texts[o] for o in hits)]
        if len(hits) == 1:
            return hits[0]
    return None


def score_mcq(text: str, item: dict) -> Score:
    parsed = parse_mcq(text, item.get("options"))
    if parsed is None:
        return Score(0, 1, "unparsed")
    correct = parsed == item["answer_key"]["label"]
    return Score(1 if correct else 0, 1, "exact", parsed)


# ---------------------------------------------------------------- numeric
_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_SUP_RUN = re.compile(r"([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)")
_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9.^+\-−])"
    r"(?:([-+−]?)10\s*\^\s*\(?\s*([-+−]?\d+)\s*\)?"  # a bare power of ten
    r"|([-+−]?\d+(?:\.\d+)?|[-+−]?\.\d+)"
    r"(?:\s*/\s*(\d+(?:\.\d+)?))?"  # fraction a/b
    r"(?:\s*(?:×|x|X|\*|·)\s*10\s*\^?\s*\(?\s*([-+−]?\d+)\s*\)?|[eE]([-+−]?\d+))?)"
)
_GROUPING = re.compile(r"(?<=\d),(?=\d{2,3}(?:\D|$))")
_LATEX = [
    (re.compile(r"(?<=\d)(?:\{,\}|\\,)(?=\d{2,3}(?:\D|$))"), ""),  # 168{,}000 and 168\,000
    (re.compile(r"\\[,;:! ]|\\[()\[\]]|\\left|\\right|\\q?quad|[$~]|\*\*"), " "),
    (re.compile(r"\\(?:times|cdot)(?![A-Za-z])"), "×"),
    (re.compile(r"\\(?:approx|simeq)(?![A-Za-z])"), "≈"),
    (re.compile(r"\\Omega(?![A-Za-z])"), "Ω"),
    (re.compile(r"\\mu(?![A-Za-z])"), "μ"),
    (re.compile(r"\^\s*\{?\s*\\circ\s*\}?"), "°"),
    (re.compile(r"\\%"), "%"),
    (re.compile(r"\^\s*\{\s*([-+−]?\s*\d+)\s*\}"), r"^\1"),
    (re.compile(r"\\(?:text|mathrm|mathbf|mathit|operatorname|textbf)\s*\{([^{}]*)\}"), r"\1"),
    (re.compile(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}"), r" \1/\2"),
    (re.compile(r"\\boxed\s*\{([^{}]*)\}"), r"\1"),
]


def _prep_numbers(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = bn_to_ascii_digits(text)
    for pattern, plain in _LATEX:
        text = pattern.sub(plain, text)
    text = _SUP_RUN.sub(lambda m: "^" + m.group(1).translate(_SUPERSCRIPT), text)
    # Repeat to collapse Indian grouping like 4,20,000.
    for _ in range(3):
        text = _GROUPING.sub("", text)
    return text.replace("−", "-")


def _numbers(prepped: str) -> list[tuple[float, int, int]]:
    """(value, start, end) of every number in already prepared text."""
    out: list[tuple[float, int, int]] = []
    for m in _NUM_RE.finditer(prepped):
        ten_sign, ten_exp, base, denom, exp10, exp_e = m.groups()
        try:
            if ten_exp:
                val = 10.0 ** int(ten_exp)
                val = -val if ten_sign == "-" else val
            else:
                val = float(base)
                if denom:
                    d = float(denom)
                    if d == 0:
                        continue
                    val /= d
                exp = exp10 or exp_e
                if exp:
                    val *= 10.0 ** int(exp)
        except (ValueError, OverflowError):
            continue
        out.append((val, m.start(), m.end()))
    return out


def extract_numbers(text: str) -> list[float]:
    """All numbers in reading order, with ×10^n / e-notation / a/b applied."""
    return [val for val, _, _ in _numbers(_prep_numbers(text))]


_EQUALS = re.compile(r"[=≈⇒→]")
_CLAUSE = re.compile(r"[;।\n]|,(?!\d)|(?<=\s)(?:এবং|ও|and)(?=\s)")
_ASIDE = re.compile(r"\([^()]*[=≈][^()]*\)")
_MULTIPLIER = re.compile(r"\s*(হাজার|লাখ|লক্ষ|কোটি|thousand|lakh|million|crore|billion)", re.I)
_MULTIPLIERS = {
    "হাজার": 1e3, "লাখ": 1e5, "লক্ষ": 1e5, "কোটি": 1e7,
    "thousand": 1e3, "lakh": 1e5, "million": 1e6, "crore": 1e7, "billion": 1e9,
}  # fmt: skip


def _quantity(segment: str, *, last: bool) -> tuple[float, str] | None:
    nums = _numbers(segment)
    if not nums:
        return None
    val, start, end = nums[-1 if last else 0]
    rest = segment[end:]
    if m := _MULTIPLIER.match(rest):
        val *= _MULTIPLIERS[m.group(1).lower()]
        rest = rest[m.end() :]
    # "প্রতি সেকেন্ডে ৫ মিটার" names half of its unit before the number.
    if re.search(r"প্রতি|\bper\b", segment[:start]):
        rest = ""
    return val, rest


def parse_quantity(text: str) -> tuple[float, str] | None:
    """The answer number and the text that follows it, where its unit is.

    After the last 'উত্তর/answer' marker this is the first clause with a number, and
    inside that clause the result of the working: "Q = 0.5 × 336000 = 168000 J" is
    168000. With no marker, or no number after it, it is the last number.
    """
    if not text:
        return None
    tail = _after_last_marker(text)
    if tail is not None:
        # "12 N (F = ma = 3 × 4)": working in brackets is not the answer.
        prepped = _prep_numbers(tail)
        for candidate in (_ASIDE.sub(" ", prepped), prepped):
            for clause in _CLAUSE.split(candidate):
                for segment in reversed(_EQUALS.split(clause)):
                    if found := _quantity(segment, last=False):
                        return found
    return _quantity(_prep_numbers(text), last=True)


def parse_numeric(text: str) -> float | None:
    """The answer number alone. See `parse_quantity`."""
    found = parse_quantity(text)
    return found[0] if found else None


def unit_of(text: str) -> Unit | None:
    """The unit of an answer key, or None if scoring does not know it."""
    return parse_unit(_prep_numbers(text), whole=True)


def numeric_match(value: float, key: dict, unit_text: str = "") -> bool:
    """Compare with the key, converting units when both sides name a known one.

    A missing or unknown unit is not penalised: the question names the unit it
    wants. A known unit of another kind (newtons for joules) is wrong.
    """
    targets = [key["value"], *key.get("alt_values", [])]
    rel, abs_ = key.get("rel_tol", 0.0), key.get("abs_tol", 0.0)
    want = unit_of(key.get("unit") or "")
    got = parse_unit(unit_text) if want else None
    if want and got:
        if want.dim != got.dim:
            return False
        value *= got.factor / want.factor
    return any(math.isclose(value, t, rel_tol=rel, abs_tol=abs_) for t in targets)


def number_is_enough(question: dict) -> bool:
    """Whether the right number alone earns the marks, so no judge is needed.

    Part ঘ of a creative question asks for reasoning. Its number is only one step of it.
    """
    return "numeric" in question["answer_key"] and question.get("label") != BN_LABELS[3]


def score_numeric(text: str, key: dict, max_marks: float) -> Score:
    found = parse_quantity(text)
    if found is None:
        return Score(0, max_marks, "unparsed")
    val, unit_text = found
    ok = numeric_match(val, key["numeric"], unit_text)
    return Score(max_marks if ok else 0, max_marks, "numeric", repr(val))


# ---------------------------------------------------------------- text
# Endings a Bangla word or number takes without becoming another word.
_BN_SUFFIXES = set(
    nfc("টি টা টির টার টিকে টাকে গুলো গুলি র ের এর কে তে এ ে েই য় য়ে ই ও রা জন নং").split()
)
_NEGATED_AFTER = {nfc(x) for x in ("নয়", "নয়", "না", "নহে", "নেই", "নন", "not")}
_NEGATED_BEFORE = {"not", "isn", "never", "no", "cannot"}
_TEXT_CLAUSE = re.compile(r"[,;।\n]|\.(?=\s|$)|\bbut\b|\bকিন্তু\b", re.IGNORECASE)


def _same_word(word: str, ref: str) -> bool:
    if word == ref:
        return True
    # Only Bangla words and numbers inflect this way ("this" is not "is").
    if not word.startswith(ref) or re.search(r"[a-z]", ref):
        return False
    return word[len(ref) :] in _BN_SUFFIXES


def _affirms(text: str, ref: str) -> bool:
    """True if `ref` appears in `text` as whole words that are not negated."""
    words = [(w, i) for i, c in enumerate(_TEXT_CLAUSE.split(text)) for w in _words(c)]
    want = _words(ref)
    n = len(want)
    for at in range(len(words) - n + 1):
        if not all(_same_word(words[at + k][0], want[k]) for k in range(n)):
            continue
        first, last = words[at][1], words[at + n - 1][1]
        # Three back: "isn't a" is the words isn, t, a.
        before = {w for w, clause in words[max(0, at - 3) : at] if clause == first}
        after = {w for w, clause in words[at + n : at + n + 2] if clause == last}
        if not (before & _NEGATED_BEFORE or after & _NEGATED_AFTER):
            return True
    return False


def _words(text: str) -> list[str]:
    return normalize_text(text).split()


def text_match(text: str, key: dict) -> bool:
    """Normalised match of the answer against the reference and its aliases.

    Short reference terms (up to three words) match if the answer uses them as whole
    words without negating them; longer references must match exactly. Longer,
    explanatory answers should be scored by the LLM judge instead.
    """
    region = _after_last_marker(text) or text
    ans = normalize_text(region)
    if not ans:
        return False
    for ref in [key["text"], *key.get("aliases", [])]:
        r = normalize_text(ref)
        if not r:
            continue
        if ans == r or (len(r.split()) <= 3 and _affirms(region, ref)):
            return True
    return False


def score_text(text: str, key: dict, max_marks: float) -> Score:
    if not text or not text.strip():
        return Score(0, max_marks, "unparsed")
    ok = text_match(text, key)
    return Score(max_marks if ok else 0, max_marks, "text")
