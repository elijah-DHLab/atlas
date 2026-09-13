#!/usr/bin/env python3
"""Build an RDF-anchored dataset of midrashic print/manuscript occurrences."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

try:
    from .rdf_authority import Authority, Work, normalize_label
    from .xlsx_source import Cell, Workbook
except ImportError:  # Direct script execution.
    from rdf_authority import Authority, Work, normalize_label
    from xlsx_source import Cell, Workbook


PRINT_COLUMNS = 11
MANUSCRIPT_COLUMNS = 15
UNCERTAINTY_MARKERS = ("?", "לפני בירור", "לא מוכר", "אנתולוג", "מקצת")


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scalar(cell: Cell) -> object | None:
    return cell.value


def text(cell: Cell) -> str | None:
    value = scalar(cell)
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def identifier(cell: Cell) -> str | None:
    value = scalar(cell)
    if value is None:
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    result = str(value).strip()
    return result if result.isdigit() else None


def year(cell: Cell) -> int | None:
    value = scalar(cell)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def canonical(work: Work | None) -> dict[str, object | None]:
    return {
        "work_uri": work.uri if work else None,
        "work_code": work.code if work else None,
        "work_label_he": work.label_he if work else None,
        "work_nli_authority_ids": list(work.nli_authority_ids) if work else [],
    }


def load_print_work_decisions(
    path: Path | None, authority: Authority
) -> tuple[dict[str, dict], dict[int, dict], dict | None]:
    if path is None:
        return {}, {}, None
    document = json.loads(path.read_text(encoding="utf-8"))
    label_decisions: dict[str, dict] = {}
    row_decisions: dict[int, dict] = {}
    for decision in document.get("decisions", []):
        work_uri = decision.get("work_uri")
        if work_uri not in authority.by_uri:
            raise ValueError(
                f"print work decision {decision.get('decision_id')} references "
                f"unknown RDF work: {work_uri}"
            )
        target = decision.get("target", {})
        if target.get("source_work_label"):
            key = normalize_label(str(target["source_work_label"]))
            if key in label_decisions:
                raise ValueError(f"duplicate print label decision: {key}")
            label_decisions[key] = decision
        elif target.get("source_row") is not None:
            row_number = int(target["source_row"])
            if row_number in row_decisions:
                raise ValueError(f"duplicate print row decision: {row_number}")
            row_decisions[row_number] = decision
        else:
            raise ValueError(
                f"print work decision {decision.get('decision_id')} has no supported target"
            )
    return label_decisions, row_decisions, document


def load_print_corrections(path: Path | None) -> tuple[dict[int, dict], dict | None]:
    if path is None:
        return {}, None
    document = json.loads(path.read_text(encoding="utf-8"))
    corrections: dict[int, dict] = {}
    for correction in document.get("row_corrections", []):
        if correction.get("status") != "applied":
            continue
        row_number = int(correction["source_row"])
        if row_number in corrections:
            raise ValueError(f"duplicate applied print correction for row {row_number}")
        corrections[row_number] = correction
    return corrections, document


def applied_print_decision(
    *,
    row_number: int,
    source_label: str | None,
    citation: str | None,
    label_decisions: dict[str, dict],
    row_decisions: dict[int, dict],
) -> dict | None:
    decision = row_decisions.get(row_number)
    if decision:
        expected = decision.get("target", {}).get("expected_citation")
        if expected is not None and expected != citation:
            raise ValueError(
                f"print row {row_number} citation changed; decision expected {expected!r}, "
                f"found {citation!r}"
            )
        return decision
    if source_label:
        return label_decisions.get(normalize_label(source_label))
    return None


def choose_print_work(
    authority: Authority, source_label: str | None, citation: str | None
) -> tuple[Work | None, str, list[str]]:
    exact = authority.exact(source_label)
    if len(exact) == 1:
        return exact[0], "exact_rdf_alias", []
    candidates = authority.contained(citation)
    unique = {work.uri: work for work, _ in candidates}
    if len(unique) == 1:
        return next(iter(unique.values())), "inferred_from_print_citation", []
    possible = exact or list(unique.values())
    return None, "ambiguous" if possible else "unmatched", [
        work.uri for work in possible
    ]


def read_prints(
    path: Path,
    authority: Authority,
    label_decisions: dict[str, dict] | None = None,
    row_decisions: dict[int, dict] | None = None,
    corrections: dict[int, dict] | None = None,
) -> tuple[list[dict], list[dict]]:
    label_decisions = label_decisions or {}
    row_decisions = row_decisions or {}
    corrections = corrections or {}
    with Workbook(path) as workbook:
        rows = workbook.rows("רשימת דפוסים", max_columns=PRINT_COLUMNS)
    output: list[dict] = []
    reviews: list[dict] = []
    for row_number, row in enumerate(rows[1:], start=2):
        if not any(cell.value not in (None, "") for cell in row):
            continue
        correction = corrections.get(row_number, {})
        updates = correction.get("updates", {})
        citation = updates.get("citation", text(row[0]))
        source_work_label = updates.get("source_work_label", text(row[2]))
        automatic_work, automatic_method, candidates = choose_print_work(
            authority, source_work_label, citation
        )
        decision = applied_print_decision(
            row_number=row_number,
            source_label=source_work_label,
            citation=citation,
            label_decisions=label_decisions,
            row_decisions=row_decisions,
        )
        work = authority.by_uri[str(decision["work_uri"])] if decision else automatic_work
        method = str(decision["match_method"]) if decision else automatic_method
        if decision:
            candidates = []
        record = {
            "print_id": f"print:{row_number}",
            "source_sheet": "רשימת דפוסים",
            "source_row": row_number,
            "citation": citation,
            "print_type": text(row[1]),
            "source_work_label": source_work_label,
            **canonical(work),
            "work_match_method": method,
            "automatic_work_match_method": automatic_method,
            "work_match_candidates": candidates,
            "work_decision_id": decision.get("decision_id") if decision else None,
            "work_decided_by": decision.get("decided_by") if decision else None,
            "work_decided_at": decision.get("decided_at") if decision else None,
            "work_decision_note": decision.get("note") if decision else None,
            "place": updates.get("place", text(row[4])),
            "year": updates.get("year", year(row[5])),
            "year_end": updates.get("year_end"),
            "duplicate_of": f"print:{correction['duplicate_of']}" if correction.get("duplicate_of") else None,
            "canonical_active": not bool(correction.get("duplicate_of")),
            "source_correction_id": correction.get("correction_id"),
            "source_correction_label": correction.get("source_label"),
            "source_correction_text": correction.get("source_text"),
            "digital_editions": text(row[6]),
            "nli_mms_id": identifier(row[7]),
            "nli_scanned_text": text(row[8]),
            "sefaria_json_name": text(row[9]),
            "sefaria_json_link": text(row[10]),
            "nli_match_status": "provided" if identifier(row[7]) else "pending_search",
        }
        output.append(record)
        if record["canonical_active"] and (not work or (method != "exact_rdf_alias" and not decision)):
            reviews.append(
                {
                    "review_id": f"print-work:{row_number}",
                    "kind": "print_work_match",
                    "entity_id": record["print_id"],
                    "source_sheet": "רשימת דפוסים",
                    "source_row": row_number,
                    "status": "needs_review",
                    "reason": method,
                    "evidence": source_work_label or citation,
                    "candidate_work_uris": candidates or ([work.uri] if work else []),
                }
            )
    return output, reviews


def evidence_segments(value: str) -> list[str]:
    return [segment.strip() for segment in re.split(r"[;,\n]+", value) if segment.strip()]


def read_manuscripts(
    path: Path, authority: Authority
) -> tuple[list[dict], list[dict], list[dict]]:
    manuscripts: list[dict] = []
    assertions: list[dict] = []
    reviews: list[dict] = []
    seen_assertions: set[tuple[str, str, str]] = set()
    with Workbook(path) as workbook:
        sheets = {
            name: workbook.rows(name, max_columns=MANUSCRIPT_COLUMNS)
            for name in ("Midrash Mss", "Minor Mss")
        }
    for sheet_name, rows in sheets.items():
        for row_number, row in enumerate(rows[1:], start=2):
            if not any(cell.value not in (None, "") for cell in row):
                continue
            source_id = f"manuscript-row:{sheet_name}:{row_number}"
            mms_id = identifier(row[3])
            raw_primary = text(row[6])
            raw_notes = text(row[7])
            # Column G is the source list of works. Column H contains research
            # notes about those links and must not replace the list itself.
            relation_text = raw_primary
            manuscript = {
                "source_id": source_id,
                "source_sheet": sheet_name,
                "source_row": row_number,
                "project_manuscript_id": text(row[0]),
                "priority_group": text(row[1]),
                "priority": scalar(row[2]),
                "mms_id": mms_id,
                "source_mms_value": text(row[3]),
                "shelfmark_label": text(row[5]),
                "source_work_labels": raw_primary,
                "source_work_notes": raw_notes,
                "notes": text(row[8]),
                "source_record_url": text(row[13]),
            }
            manuscripts.append(manuscript)
            if not mms_id:
                reviews.append(
                    {
                        "review_id": f"manuscript-id:{sheet_name}:{row_number}",
                        "kind": "manuscript_identifier",
                        "entity_id": source_id,
                        "source_sheet": sheet_name,
                        "source_row": row_number,
                        "status": "needs_review",
                        "reason": "missing_or_invalid_nli_mms_id",
                        "evidence": text(row[3]),
                        "candidate_work_uris": [],
                    }
                )
            if not relation_text:
                reviews.append(
                    {
                        "review_id": f"manuscript-work:{sheet_name}:{row_number}",
                        "kind": "manuscript_work_match",
                        "entity_id": source_id,
                        "source_sheet": sheet_name,
                        "source_row": row_number,
                        "status": "needs_review",
                        "reason": "missing_work_description",
                        "evidence": None,
                        "candidate_work_uris": [],
                    }
                )
                continue
            for segment_index, segment in enumerate(evidence_segments(relation_text), 1):
                works = {
                    work.uri: (work, alias)
                    for work, alias in authority.contained(segment)
                }
                if not works:
                    reviews.append(
                        {
                            "review_id": f"manuscript-work:{sheet_name}:{row_number}:{segment_index}",
                            "kind": "manuscript_work_match",
                            "entity_id": source_id,
                            "source_sheet": sheet_name,
                            "source_row": row_number,
                            "status": "needs_review",
                            "reason": "unmatched_work_description",
                            "evidence": segment,
                            "candidate_work_uris": [],
                        }
                    )
                    continue
                uncertain = any(marker in segment for marker in UNCERTAINTY_MARKERS)
                for work, alias in works.values():
                    key = (source_id, work.uri, segment)
                    if key in seen_assertions:
                        continue
                    seen_assertions.add(key)
                    assertion_id = (
                        f"assertion:{sheet_name}:{row_number}:"
                        f"{normalize_label(work.code).replace(' ', '-')}"
                    )
                    assertions.append(
                        {
                            "assertion_id": assertion_id,
                            "manuscript_source_id": source_id,
                            "mms_id": mms_id,
                            **canonical(work),
                            "evidence": segment,
                            "matched_alias": alias,
                            "source_field": "חיבורים - טור זמני",
                            "relation_status": "uncertain" if uncertain else "source_claim",
                            "match_method": "rdf_alias_in_source_text",
                        }
                    )
                    if uncertain:
                        reviews.append(
                            {
                                "review_id": f"assertion-review:{assertion_id}",
                                "kind": "manuscript_work_assertion",
                                "entity_id": assertion_id,
                                "source_sheet": sheet_name,
                                "source_row": row_number,
                                "status": "needs_review",
                                "reason": "source_marks_relation_uncertain",
                                "evidence": segment,
                                "candidate_work_uris": [work.uri],
                            }
                        )
    return manuscripts, assertions, reviews


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: " | ".join(str(item) for item in value)
                    if isinstance(value, list)
                    else value
                    for key, value in row.items()
                }
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rdf", type=Path, required=True)
    parser.add_argument("--prints-xlsx", type=Path, required=True)
    parser.add_argument("--manuscripts-xlsx", type=Path, required=True)
    parser.add_argument("--print-work-decisions", type=Path)
    parser.add_argument("--print-corrections", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    authority = Authority.load(args.rdf)
    label_decisions, row_decisions, decision_document = load_print_work_decisions(
        args.print_work_decisions, authority
    )
    corrections, correction_document = load_print_corrections(args.print_corrections)
    prints, print_reviews = read_prints(
        args.prints_xlsx, authority, label_decisions, row_decisions, corrections
    )
    manuscripts, assertions, manuscript_reviews = read_manuscripts(
        args.manuscripts_xlsx, authority
    )
    reviews = print_reviews + manuscript_reviews
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    document = {
        "schema_version": "0.1.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sources": [
            {
                "role": "work_authority",
                "name": args.rdf.name,
                "sha256": checksum(args.rdf),
                "url": "https://kashi-noam.github.io/midrash-rdf-v5/rdf/midrash-v5.jsonld",
            },
            {"role": "print_occurrences", "name": args.prints_xlsx.name, "sha256": checksum(args.prints_xlsx)},
            {"role": "manuscript_occurrences", "name": args.manuscripts_xlsx.name, "sha256": checksum(args.manuscripts_xlsx)},
            *(
                [{
                    "role": "print_work_decisions",
                    "name": args.print_work_decisions.name,
                    "sha256": checksum(args.print_work_decisions),
                }]
                if args.print_work_decisions
                else []
            ),
            *([{"role": "print_source_corrections", "name": args.print_corrections.name, "sha256": checksum(args.print_corrections)}] if args.print_corrections else []),
        ],
        "print_work_decisions": decision_document,
        "print_source_corrections": correction_document,
        "works": [work.as_dict() for work in authority.works],
        "prints": prints,
        "manuscripts": manuscripts,
        "manuscript_work_assertions": assertions,
        "review_queue": reviews,
    }
    (output / "dataset.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(output / "prints.csv", prints, [
        "print_id", "source_row", "citation", "print_type", "source_work_label",
        "work_label_he", "work_code", "work_uri", "work_match_method",
        "automatic_work_match_method", "work_match_candidates",
        "work_nli_authority_ids", "work_decision_id", "work_decided_by",
        "work_decided_at", "work_decision_note", "place", "year", "year_end",
        "duplicate_of", "canonical_active", "source_correction_id",
        "source_correction_label", "source_correction_text",
        "nli_mms_id", "nli_match_status", "digital_editions", "nli_scanned_text",
        "sefaria_json_name", "sefaria_json_link",
    ])
    write_csv(output / "manuscripts.csv", manuscripts, [
        "source_id", "source_sheet", "source_row", "project_manuscript_id",
        "priority_group", "priority", "mms_id", "source_mms_value", "shelfmark_label",
        "source_work_labels", "source_work_notes", "notes", "source_record_url",
    ])
    write_csv(output / "manuscript_work_assertions.csv", assertions, [
        "assertion_id", "manuscript_source_id", "mms_id", "work_label_he", "work_code",
        "work_uri", "work_nli_authority_ids", "evidence", "matched_alias", "source_field",
        "relation_status", "match_method",
    ])
    write_csv(output / "review_queue.csv", reviews, [
        "review_id", "kind", "entity_id", "source_sheet", "source_row", "status",
        "reason", "evidence", "candidate_work_uris",
    ])
    if correction_document:
        write_csv(output / "print_corrections.csv", correction_document.get("row_corrections", []), [
            "correction_id", "source_row", "status", "duplicate_of", "updates",
            "source_label", "source_text",
        ])
        write_csv(output / "print_correction_questions.csv", correction_document.get("open_questions", []), [
            "question_id", "source_rows", "topic", "owner", "source_label",
            "source_text", "note",
        ])
    summary = {
        "works": len(authority.works),
        "prints": len(prints),
        "prints_with_rdf_work": sum(bool(row["work_uri"]) for row in prints),
        "prints_with_nli_mms_id": sum(bool(row["nli_mms_id"]) for row in prints),
        "manuscript_source_rows": len(manuscripts),
        "unique_manuscript_mms_ids": len({row["mms_id"] for row in manuscripts if row["mms_id"]}),
        "manuscript_work_assertions": len(assertions),
        "review_items": len(reviews),
        "applied_print_corrections": len(corrections),
        "inactive_duplicate_prints": sum(not row["canonical_active"] for row in prints),
        "open_print_correction_questions": len(correction_document.get("open_questions", [])) if correction_document else 0,
    }
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
