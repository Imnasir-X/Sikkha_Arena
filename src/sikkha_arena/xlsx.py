"""Read cell values from an .xlsx file with the standard library only.

Enough for the teacher sheets: text, numbers, formulas and the number format, which shows
when Excel has turned what was typed into a date or a percentage.
"""

from __future__ import annotations

import posixpath
import re
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from .loader import DataError

MAX_PART_BYTES = 30_000_000
# Built-in formats that show a number as it was typed: general, plain, thousands, scientific, text.
_PLAIN_FORMATS = {0, 1, 2, 3, 4, 11, 37, 38, 39, 40, 48, 49}
_ESCAPE_RE = re.compile(r"_x([0-9A-Fa-f]{4})_")


@dataclass(frozen=True)
class Cell:
    value: str | float | bool | None
    formula: str | None = None
    # Excel shows this number as something else: a date, a time, a percentage, a fraction.
    reformatted: bool = False

    @property
    def text(self) -> str:
        if self.value is None:
            return ""
        if isinstance(self.value, float):
            return format(self.value, ".15g")
        return str(self.value).replace("\r\n", "\n").strip()


def _name(node: ElementTree.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]


def _children(node: ElementTree.Element, name: str) -> list[ElementTree.Element]:
    return [child for child in node if _name(child) == name]


def _string(node: ElementTree.Element) -> str:
    """Text of a shared or inline string, without phonetic hints."""
    text = "".join(t.text or "" for t in _children(node, "t"))
    for run in _children(node, "r"):
        text += "".join(t.text or "" for t in _children(run, "t"))
    return _ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), text)


class _Book:
    def __init__(self, archive: zipfile.ZipFile):
        self.archive = archive
        self.names = set(archive.namelist())

    def xml(self, part: str) -> ElementTree.Element:
        if self.archive.getinfo(part).file_size > MAX_PART_BYTES:
            raise DataError("the file is too large to be a teacher sheet")
        data = self.archive.read(part)
        if b"<!DOCTYPE" in data or b"\0" in data:  # entities, or UTF-16 hiding them
            raise DataError("the file contains XML that Excel never writes")
        return ElementTree.fromstring(data)

    def strings(self) -> list[str]:
        part = "xl/sharedStrings.xml"
        return [_string(si) for si in self.xml(part)] if part in self.names else []

    def reformatted_styles(self) -> set[int]:
        if "xl/styles.xml" not in self.names:
            return set()
        for node in self.xml("xl/styles.xml"):
            if _name(node) == "cellXfs":
                return {
                    n
                    for n, xf in enumerate(node)
                    if int(xf.get("numFmtId", 0)) not in _PLAIN_FORMATS
                }
        return set()

    def sheets(self) -> dict[str, str]:
        """Sheet name to the part that holds it."""
        targets = {
            rel.get("Id"): posixpath.normpath(posixpath.join("/xl", rel.get("Target", "")))[1:]
            for rel in self.xml("xl/_rels/workbook.xml.rels")
        }
        found = {}
        for node in self.xml("xl/workbook.xml").iter():
            if _name(node) == "sheet":
                rel_id = next((v for k, v in node.attrib.items() if k.endswith("}id")), None)
                found[node.get("name", "")] = targets[rel_id]
        return found


def _cell(node: ElementTree.Element, strings: list[str], reformatted: set[int]) -> Cell:
    kind = node.get("t", "n")
    formula = next((f.text for f in _children(node, "f")), None)
    raw = next((v.text for v in _children(node, "v")), None)
    if kind == "inlineStr":
        return Cell("".join(_string(s) for s in _children(node, "is")), formula)
    if raw is None:
        return Cell(None, formula)
    if kind == "s":
        return Cell(strings[int(raw)], formula)
    if kind == "b":
        return Cell(raw == "1", formula)
    if kind in {"str", "e", "d"}:
        return Cell(_ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 16)), raw), formula)
    return Cell(float(raw), formula, int(node.get("s", 0)) in reformatted)


def read_workbook(path: str | Path) -> dict[str, dict[str, Cell]]:
    """Every sheet as {"B4": Cell}. Cells with nothing in them are left out."""
    try:
        with zipfile.ZipFile(path) as archive:
            book = _Book(archive)
            strings, reformatted = book.strings(), book.reformatted_styles()
            return {
                name: {
                    node.get("r", ""): cell
                    for node in book.xml(part).iter()
                    if _name(node) == "c"
                    and (cell := _cell(node, strings, reformatted)) != Cell(None)
                }
                for name, part in book.sheets().items()
            }
    except OSError as exc:
        raise DataError(f"{Path(path).name}: cannot be opened. Close it in Excel first") from exc
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        ElementTree.ParseError,
        KeyError,
        IndexError,
        ValueError,
        RuntimeError,  # a zip with a password
    ) as exc:
        if isinstance(exc, DataError):
            raise DataError(f"{Path(path).name}: {exc}") from exc
        raise DataError(
            f"{Path(path).name}: not a normal .xlsx file. Open it in Excel and use "
            "Save As > Excel Workbook, without a password"
        ) from exc
