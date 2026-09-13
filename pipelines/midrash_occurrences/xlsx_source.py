"""Small, dependency-free XLSX reader for tabular source ingestion.

The source workbooks were exported from Google Sheets and contain formula cells
whose cached Excel values are errors. The original Google Sheets value is kept
as the fallback argument of an ``IFERROR`` wrapper, so this reader preserves it.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET


MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


@dataclass(frozen=True)
class Cell:
    value: object | None
    formula: str | None = None


def column_number(reference: str) -> int:
    letters = re.match(r"[A-Z]+", reference)
    if not letters:
        raise ValueError(f"invalid XLSX cell reference: {reference}")
    result = 0
    for letter in letters.group(0):
        result = result * 26 + ord(letter) - ord("A") + 1
    return result


def _text(element: ET.Element | None) -> str | None:
    if element is None:
        return None
    return "".join(element.itertext())


def formula_fallback(formula: str | None) -> str | None:
    """Return the last quoted argument in an IFERROR formula, if present."""
    if not formula:
        return None
    match = re.search(r',\s*"((?:[^"]|"")*)"\s*\)$', formula, re.DOTALL)
    if not match:
        return None
    return match.group(1).replace('""', '"')


class Workbook:
    def __init__(self, path: Path):
        self.path = path
        self.archive = zipfile.ZipFile(path)
        self.shared_strings = self._shared_strings()
        self.sheet_paths = self._sheet_paths()

    def close(self) -> None:
        self.archive.close()

    def __enter__(self) -> "Workbook":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _shared_strings(self) -> list[str]:
        try:
            root = ET.fromstring(self.archive.read("xl/sharedStrings.xml"))
        except KeyError:
            return []
        return [_text(item) or "" for item in root.findall(f"{{{MAIN_NS}}}si")]

    def _sheet_paths(self) -> dict[str, str]:
        workbook = ET.fromstring(self.archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(
            self.archive.read("xl/_rels/workbook.xml.rels")
        )
        targets = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in relationships.findall(f"{{{PKG_REL_NS}}}Relationship")
        }
        paths: dict[str, str] = {}
        for sheet in workbook.findall(f".//{{{MAIN_NS}}}sheet"):
            relationship_id = sheet.attrib[f"{{{DOC_REL_NS}}}id"]
            target = targets[relationship_id].lstrip("/")
            if not target.startswith("xl/"):
                target = f"xl/{target}"
            paths[sheet.attrib["name"]] = target
        return paths

    def rows(self, sheet_name: str, *, max_columns: int) -> list[list[Cell]]:
        path = self.sheet_paths.get(sheet_name)
        if not path:
            raise ValueError(f"worksheet not found: {sheet_name}")
        root = ET.fromstring(self.archive.read(path))
        output: list[list[Cell]] = []
        for row_element in root.findall(f".//{{{MAIN_NS}}}row"):
            row_index = int(row_element.attrib["r"])
            while len(output) < row_index:
                output.append([Cell(None) for _ in range(max_columns)])
            cells = output[row_index - 1]
            for element in row_element.findall(f"{{{MAIN_NS}}}c"):
                index = column_number(element.attrib["r"]) - 1
                if index >= max_columns:
                    continue
                cell_type = element.attrib.get("t")
                formula = _text(element.find(f"{{{MAIN_NS}}}f"))
                raw_value = _text(element.find(f"{{{MAIN_NS}}}v"))
                if cell_type == "inlineStr":
                    value: object | None = _text(element.find(f"{{{MAIN_NS}}}is"))
                elif cell_type == "s" and raw_value is not None:
                    value = self.shared_strings[int(raw_value)]
                elif cell_type in {"str", "e"}:
                    value = raw_value
                elif raw_value is None:
                    value = None
                else:
                    try:
                        number = float(raw_value)
                        value = int(number) if number.is_integer() else number
                    except ValueError:
                        value = raw_value
                fallback = formula_fallback(formula)
                if formula and "DUMMYFUNCTION" in formula and fallback is not None:
                    value = fallback
                cells[index] = Cell(value=value, formula=formula)
        while output and not any(cell.value is not None for cell in output[-1]):
            output.pop()
        return output
