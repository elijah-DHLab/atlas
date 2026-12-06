from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from .assemble_dataset import normalize_print_model, spreadsheet_nli_identifier
from .build_definitive_csvs import choose_manuscript_rows, digital_columns
from .build_dataset import applied_print_decision, load_print_corrections, load_print_work_decisions
from .nli_print_search import candidate_score
from .rdf_authority import Authority, Work, normalize_label
from .xlsx_source import Workbook, formula_fallback
from tools.nli.nli_sru import normalize_mms_id


class PipelineUnitTests(unittest.TestCase):
    def test_definitive_manuscript_selection_prefers_major_and_project_id(self) -> None:
        rows = [
            {"mms_id": "1", "source_sheet": "Minor Mss", "source_row": 4, "project_manuscript_id": None},
            {"mms_id": "1", "source_sheet": "Midrash Mss", "source_row": 8, "project_manuscript_id": "7"},
            {"mms_id": "2", "source_sheet": "Midrash Mss", "source_row": 20, "project_manuscript_id": None},
            {"mms_id": "2", "source_sheet": "Midrash Mss", "source_row": 10, "project_manuscript_id": "9"},
        ]
        selected = choose_manuscript_rows(rows)
        self.assertEqual(selected["1"]["source_sheet"], "Midrash Mss")
        self.assertEqual(selected["2"]["source_row"], 10)

    def test_digital_service_renders_label_before_availability(self) -> None:
        record = {"marc": {"fields": [{
            "tag": "AVE", "subfields": [
                {"code": "e", "value": "Available"},
                {"code": "n", "value": "קישור לתמונה באמצעות IIIF"},
            ],
        }, {
            "tag": "AVE", "subfields": [
                {"code": "e", "value": "Available"},
                {"code": "n", "value": "לספר באתר היברובוקס הקש כאן"},
            ],
        }]}}
        self.assertEqual(
            digital_columns(record)["nli_digital_services"],
            "IIIF image (Available), HebrewBooks (Available)",
        )

    def test_digital_objects_keep_each_907_description_together(self) -> None:
        record = {"marc": {"fields": [{
            "tag": "907", "subfields": [
                {"code": "c", "value": "IE1"},
                {"code": "e", "value": "Midrash Rabbah"},
                {"code": "g", "value": "GoobiBook"},
                {"code": "i", "value": "124"},
                {"code": "k", "value": "AR_EVERYONE"},
                {"code": "o", "value": "PRESERVATION_MASTER-jp2|MODIFIED_MASTER_ALTO-xml"},
                {"code": "h", "value": "20241101"},
                {"code": "n", "value": "master_00000035.jp2"},
            ],
        }, {
            "tag": "907", "subfields": [
                {"code": "c", "value": "IE2"},
                {"code": "g", "value": "microfilm"},
                {"code": "i", "value": "238"},
                {"code": "k", "value": "AR_EVERYONE"},
                {"code": "h", "value": "20210125"},
            ],
        }]}}
        value = digital_columns(record)["nli_digital_objects"]
        self.assertEqual(
            value,
            "Midrash Rabbah (digitized book, 124 images, public, OCR: yes, loaded 2024-11-01); "
            "Digital object (microfilm, 238 images, public, OCR: no, loaded 2021-01-25)",
        )
        self.assertNotIn("master_00000035.jp2", value)
        self.assertNotIn("PRESERVATION_MASTER", value)

    def test_legacy_print_work_fields_are_normalized_into_assertions(self) -> None:
        dataset = {"prints": [{
            "print_id": "print:143", "source_row": 143, "print_type": "כפולה",
            "source_work_label": "במדבר רבה", "work_label_for_matching": "במדבר רבה",
            "work_label_he": "במדבר רבה", "work_code": "1.4:1", "work_uri": "mdr:Hibbur_NumbersRabbah",
            "work_nli_authority_ids": [], "work_match_method": "exact_rdf_alias",
            "automatic_work_match_method": "exact_rdf_alias", "canonical_active": True,
        }]}
        corrections = {"row_corrections": [{
            "source_row": 143, "status": "applied", "duplicate_of": 126,
            "correction_id": "duplicate-143", "source_label": "audit", "source_text": "same printing",
        }]}
        normalize_print_model(dataset, corrections)
        row = dataset["prints"][0]
        assertion = dataset["print_work_assertions"][0]
        self.assertEqual(row["source_print_type"], "כפולה")
        self.assertEqual(row["print_type"], "כפולה")
        self.assertEqual(row["duplicate_of"], "print:126")
        self.assertNotIn("canonical_active", row)
        self.assertNotIn("work_uri", row)
        self.assertEqual(assertion["print_id"], "print:126")
        self.assertEqual(assertion["source_print_id"], "print:143")

    def test_normalized_print_mapping_status_and_assertions_are_preserved(self) -> None:
        dataset = {
            "prints": [{
                "print_id": "print:2", "source_row": 2,
                "source_print_type": "מהדורה ביקורתית", "work_mapping_status": "asserted",
                "duplicate_of": None,
            }],
            "print_work_assertions": [{
                "assertion_id": "assertion:print:2:work", "print_id": "print:2",
                "source_print_id": "print:2", "work_uri": "mdr:Hibbur_Work",
            }],
        }
        normalize_print_model(dataset)
        self.assertEqual(dataset["prints"][0]["work_mapping_status"], "asserted")
        self.assertEqual(dataset["print_work_assertions"][0]["print_id"], "print:2")

    def test_normalization_applies_effective_type_and_exclusions(self) -> None:
        dataset = {
            "prints": [
                {"print_id": "print:81", "source_row": 81, "source_print_type": None},
                {"print_id": "print:153", "source_row": 153, "source_print_type": None},
            ],
            "print_work_assertions": [
                {"assertion_id": "a81", "print_id": "print:81", "source_print_id": "print:81"},
                {"assertion_id": "a153", "print_id": "print:153", "source_print_id": "print:153"},
            ],
            "review_queue": [{"entity_id": "print:81"}, {"entity_id": "print:153"}],
        }
        corrections = {"row_corrections": [
            {"source_row": 81, "status": "applied", "exclude_from_occurrences": True},
            {"source_row": 153, "status": "applied", "updates": {"print_type": "מהדורה ביקורתית"}},
        ]}
        normalize_print_model(dataset, corrections)
        self.assertEqual([row["print_id"] for row in dataset["prints"]], ["print:153"])
        self.assertEqual(dataset["prints"][0]["print_type"], "מהדורה ביקורתית")
        self.assertEqual([row["assertion_id"] for row in dataset["print_work_assertions"]], ["a153"])
        self.assertEqual([row["entity_id"] for row in dataset["review_queue"]], ["print:153"])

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
