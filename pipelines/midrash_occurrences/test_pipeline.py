from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from .assemble_dataset import spreadsheet_nli_identifier
from .build_dataset import applied_print_decision, load_print_corrections, load_print_work_decisions
from .nli_print_search import candidate_score
from .rdf_authority import Authority, Work, normalize_label
from .xlsx_source import Workbook, formula_fallback
from tools.nli.nli_sru import normalize_mms_id


class PipelineUnitTests(unittest.TestCase):
    def test_spreadsheet_nli_identifiers_round_trip_without_numeric_coercion(self) -> None:
        digits = "990001929610205171"
        safe = spreadsheet_nli_identifier(digits)
        self.assertEqual(safe, f"NNL_ALEPH{digits}")
        self.assertEqual(normalize_mms_id(str(safe)), digits)
        self.assertEqual(normalize_mms_id(f'="{digits}"'), digits)
        self.assertEqual(normalize_mms_id(f"'{digits}"), digits)

    def test_print_corrections_load_only_applied_rows(self) -> None:
        document = {"row_corrections": [
            {"source_row": 24, "status": "applied", "updates": {"year": 1894}},
            {"source_row": 280, "status": "open", "updates": {"year": 1813}},
        ]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corrections.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            corrections, loaded = load_print_corrections(path)
        self.assertEqual(corrections[24]["updates"]["year"], 1894)
        self.assertNotIn(280, corrections)
        self.assertEqual(loaded, document)
    def test_human_print_work_decisions_are_validated_and_applied(self) -> None:
        work = Work(
            uri="mdr:Hibbur_DeuteronomyZuta",
            code="2:1.5",
            label_he="דברים זוטא",
            label_en="Deuteronomy Zuta",
            aliases_he=("דברים זוטא",),
            nli_authority_ids=("987011382539105171",),
        )
        authority = Authority([work])
        document = {
            "decisions": [
                {
                    "decision_id": "label-decision",
                    "target": {"source_work_label": "ספרי זוטא דברים"},
                    "work_uri": work.uri,
                    "match_method": "human_confirmed_label_mapping",
                },
                {
                    "decision_id": "row-decision",
                    "target": {"source_row": 145, "expected_citation": "citation"},
                    "work_uri": work.uri,
                    "match_method": "human_confirmed_inferred_mapping",
                },
                {
                    "decision_id": "outside-scope-decision",
                    "target": {"source_work_label": "ספרי דברים"},
                    "disposition": "outside_scope",
                    "match_method": "human_confirmed_outside_scope",
                },
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "decisions.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            labels, rows, _ = load_print_work_decisions(path, authority)
        self.assertEqual(
            applied_print_decision(
                row_number=10,
                source_label="ספרי זוטא דברים",
                citation="anything",
                label_decisions=labels,
                row_decisions=rows,
            )["decision_id"],
            "label-decision",
        )
        self.assertEqual(
            applied_print_decision(
                row_number=145,
                source_label=None,
                citation="citation",
                label_decisions=labels,
                row_decisions=rows,
            )["decision_id"],
            "row-decision",
        )
        self.assertEqual(
            applied_print_decision(
                row_number=8,
                source_label="ספרי דברים",
                citation="anything",
                label_decisions=labels,
                row_decisions=rows,
            )["disposition"],
            "outside_scope",
        )

    def test_rdf_projection_can_exclude_collection_pseudo_works(self) -> None:
        document = {
            "@graph": [
                {
                    "@id": "mdr:Hibbur_Keep",
                    "@type": "mdr:Hibbur",
                    "dcterms:identifier": "1",
                    "rdfs:label": {"@language": "he", "@value": "מדרש"},
                },
                {
                    "@id": "mdr:Hibbur_Collection",
                    "@type": "mdr:Hibbur",
                    "dcterms:identifier": "2",
                    "rdfs:label": {"@language": "he", "@value": "אסופה"},
                },
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rdf.jsonld"
            path.write_text(json.dumps(document), encoding="utf-8")
            authority = Authority.load(path, {"mdr:Hibbur_Collection"})
        self.assertEqual([work.uri for work in authority.works], ["mdr:Hibbur_Keep"])

    def test_formula_fallback_preserves_excel_quotes(self) -> None:
        formula = '=IFERROR(__xludf.DUMMYFUNCTION("x"),"י""ב לויטרבך")'
        self.assertEqual(formula_fallback(formula), 'י"ב לויטרבך')

    def test_normalize_label_handles_hebrew_punctuation(self) -> None:
        self.assertEqual(normalize_label("תנחומא – ילמדנו"), normalize_label("תנחומא-ילמדנו"))

    def test_column_values_are_read_without_third_party_packages(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "small.xlsx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>')
                archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
                archive.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>כותרת</t></si></sst>')
                archive.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>42</v></c></row></sheetData></worksheet>')
            with Workbook(path) as workbook:
                rows = workbook.rows("Data", max_columns=2)
            self.assertEqual(rows[0][0].value, "כותרת")
            self.assertEqual(rows[0][1].value, 42)

    def test_print_candidate_score_requires_matching_evidence(self) -> None:
        row = {
            "work_label_he": "מכילתא דרבי ישמעאל",
            "citation": "הורוויץ-רבין, 1931, פרנקפורט",
            "year": 1931,
        }
        candidate = {
            "titles": ["מכילתא דרבי ישמעאל"],
            "publication": ["פרנקפורט : 1931"],
            "creators": ["הורוויץ, חיים שאול"],
            "has_digital_service": True,
            "marc": {"controlfields": {"008": ["1931"]}},
        }
        score, reasons = candidate_score(row, candidate)
        self.assertGreaterEqual(score, 0.82)
        self.assertIn("title", reasons)
        self.assertIn("year", reasons)

    def test_subject_phrase_in_unrelated_title_is_not_title_evidence(self) -> None:
        row = {
            "work_label_he": "ספרי זוטא דברים",
            "citation": "מ' כהנא, 2003, ירושלים",
            "year": 2003,
        }
        candidate = {
            "titles": ["עדים זוממים: בעקבות ספרי זוטא דברים"],
            "publication": [],
            "creators": ["הנשקה, דוד"],
            "has_digital_service": True,
            "marc": {"controlfields": {"008": ["2003"]}},
        }
        _, reasons = candidate_score(row, candidate)
        self.assertNotIn("title", reasons)



if __name__ == "__main__":
    unittest.main()
