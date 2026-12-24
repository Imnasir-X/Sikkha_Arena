"""Unit parsing for numeric answers.

`parse_unit` reads the unit at the start of a string and returns its SI factor and
dimension. It returns None for anything it does not know, and the caller then
compares the bare number: a unit this file has not heard of never costs marks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .normalize import nfc

# Exponents of: metre, kilogram, second, ampere, kelvin, mole, taka.
_NONE = (0, 0, 0, 0, 0, 0, 0)
_M = (1, 0, 0, 0, 0, 0, 0)
_KG = (0, 1, 0, 0, 0, 0, 0)
_S = (0, 0, 1, 0, 0, 0, 0)
_A = (0, 0, 0, 1, 0, 0, 0)
_K = (0, 0, 0, 0, 1, 0, 0)
_MOL = (0, 0, 0, 0, 0, 1, 0)
_TAKA = (0, 0, 0, 0, 0, 0, 1)
_N = (1, 1, -2, 0, 0, 0, 0)
_J = (2, 1, -2, 0, 0, 0, 0)
_W = (2, 1, -3, 0, 0, 0, 0)
_PA = (-1, 1, -2, 0, 0, 0, 0)
_C = (0, 0, 1, 1, 0, 0, 0)
_V = (2, 1, -3, -1, 0, 0, 0)
_OHM = (2, 1, -3, -2, 0, 0, 0)
_HZ = (0, 0, -1, 0, 0, 0, 0)
_AREA = (2, 0, 0, 0, 0, 0, 0)
_VOLUME = (3, 0, 0, 0, 0, 0, 0)


@dataclass(frozen=True)
class Unit:
    factor: float
    dim: tuple[int, ...]


# (SI factor, dimension, symbol, English words, Bangla words)
_PREFIXED = [
    (1.0, _M, "m", "meter metre", "মিটার"),
    (1e-3, _KG, "g", "gram", "গ্রাম"),
    (1.0, _S, "s", "second", "সেকেন্ড"),
    (1.0, _A, "A", "ampere amp", "অ্যাম্পিয়ার"),
    (1.0, _MOL, "mol", "mole", "মোল"),
    (1.0, _N, "N", "newton", "নিউটন"),
    (1.0, _J, "J", "joule", "জুল"),
    (1.0, _W, "W", "watt", "ওয়াট"),
    (3600.0, _J, "Wh", "", ""),
    (1.0, _PA, "Pa", "pascal", "প্যাসকেল"),
    (1.0, _C, "C", "coulomb", "কুলম্ব"),
    (1.0, _V, "V", "volt", "ভোল্ট"),
    (1.0, _OHM, "Ω", "ohm", "ওহম ও'ম"),
    (1.0, _HZ, "Hz", "hertz", "হার্জ"),
    (1e-3, _VOLUME, "L", "liter litre", "লিটার"),
]
_PREFIXES = [
    ("n", 1e-9, "nano", "ন্যানো"),
    ("μ", 1e-6, "micro", "মাইক্রো"),
    ("m", 1e-3, "milli", "মিলি"),
    ("c", 1e-2, "centi", "সেন্টি"),
    ("k", 1e3, "kilo", "কিলো"),
    ("M", 1e6, "mega", "মেগা"),
    ("G", 1e9, "giga", "গিগা"),
]
_PLAIN = [
    (1.0, _K, "K °C kelvin কেলভিন"),
    (60.0, _S, "min minute minutes মিনিট"),
    (3600.0, _S, "h hr hour hours ঘণ্টা ঘন্টা"),
    (1.0, _S, "sec সে"),
    (1.0, _M, "মি"),
    (1e-2, _M, "সেমি"),
    (1e-3, _M, "মিমি"),
    (1e3, _M, "কিমি"),
    (1.0, _KG, "Kg KG kgs কেজি"),
    (1e3, _J, "KJ"),
    (3.6e6, _J, "KWh KWH kwh kWhr"),
    (1e-3, _VOLUME, "l"),
    (1e-6, _VOLUME, "ml"),
    (1.0, _AREA, "বর্গমিটার"),
    (1.0, _VOLUME, "ঘনমিটার"),
    (1.0, _TAKA, "টাকা taka tk Tk BDT ৳"),
    (1e-2, _NONE, "% percent শতাংশ"),
]


def _table() -> dict[str, Unit]:
    table: dict[str, Unit] = {}
    for factor, dim, symbol, english, bangla in _PREFIXED:
        forms = [("", 1.0, "", ""), *_PREFIXES]
        for sym_prefix, scale, en_prefix, bn_prefix in forms:
            unit = Unit(factor * scale, dim)
            table[sym_prefix + symbol] = unit
            for word in english.split():
                table[en_prefix + word] = table[en_prefix + word + "s"] = unit
            for word in bangla.split():
                table[bn_prefix + word] = unit
    for factor, dim, names in _PLAIN:
        for name in names.split():
            table[name] = Unit(factor, dim)
    return {nfc(name): unit for name, unit in table.items()}


_UNITS = _table()
# Symbols written without a space. "ms" is a millisecond unless its exponent is
# negative: "ms⁻¹" is how metres per second is usually typed.
_JOINED = {"Nm": ("N", "m"), "Ns": ("N", "s"), "kgm": ("kg", "m"), "Jkg": ("J", "kg")}
_PER = {"/", "per", nfc("প্রতি")}
_TOKEN_RE = re.compile(
    r"[\s·×*().]*(?:(/)|(%|৳|°\s*C|[A-Za-zΩμ]+|[\u0980-\u09FF]+(?:'[\u0980-\u09FF]+)?)"
    r"(?:\s*\^\s*\(?\s*([-+]?\d+)|([-+]?\d+))?)"
)


def _lookup(name: str) -> Unit | None:
    # Words are case-insensitive. Symbols are not: "mW" and "MW" differ.
    return _UNITS.get(name) or (_UNITS.get(name.lower()) if len(name) > 3 else None)


def parse_unit(text: str, *, whole: bool = False) -> Unit | None:
    """The unit `text` starts with. With `whole`, every word has to belong to it."""
    # Micro sign and ohm sign have look-alike code points.
    text = nfc(text).replace("µ", "μ").replace("\u2126", "Ω")
    factor, dim, pos = 1.0, _NONE, 0
    sign, found, after_per = 1, False, False
    while m := _TOKEN_RE.match(text, pos):
        slash, name, caret_exp, bare_exp = m.groups()
        if slash or name in _PER:
            if not found:
                return None
            # "J/kg K" is read as J/(kg K), the way it is normally meant.
            sign, after_per, pos = -1, True, m.end()
            continue
        exp = int(caret_exp or bare_exp or 1)
        name = name.replace(" ", "")
        names = ("m", "s") if name == "ms" and exp < 0 else _JOINED.get(name, (name,))
        units = [_lookup(n) for n in names]
        if any(u is None for u in units):
            if after_per or whole:
                return None  # "N per <unknown>" is not N
            break
        for i, unit in enumerate(units):
            power = exp if i == len(units) - 1 else 1
            # An explicit negative exponent already says "per".
            power = power if power < 0 else sign * power
            factor *= unit.factor**power
            dim = tuple(a + b * power for a, b in zip(dim, unit.dim, strict=True))
        found, after_per, pos = True, False, m.end()
    if not found or after_per or (whole and text[pos:].strip(" ).")):
        return None
    return Unit(factor, dim)
