#!/usr/bin/env python3
"""Merge RDF/source rows, NLI matches, and MARC metadata into final review data."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path


NLI_CATALOGUE_PREFIX = "NNL_ALEPH"


def spreadsheet_nli_identifier(value: object) -> object:
    """Prefix NLI identifiers so spreadsheet software cannot coerce them to numbers."""
    if isinstance(value, list):
        return [spreadsheet_nli_identifier(item) for item in value]
    if value is None or value == "":
        return value
    text = str(value)
    if text.startswith(NLI_CATALOGUE_PREFIX):
        return text
    return f"{NLI_CATALOGUE_PREFIX}{text}" if text.isdigit() else text


def write_csv(
    path: Path,
    rows: list[dict],
    fields: list[str],
    nli_identifier_fields: set[str] | None = None,
) -> None:
    nli_identifier_fields = nli_identifier_fields or set()

    def cell_value(key: str, value: object) -> object:
        if key in nli_identifier_fields:
            value = spreadsheet_nli_identifier(value)
        if isinstance(value, list):
            return " | ".join(str(item) for item in value)
        return value

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: cell_value(key, value) for key, value in row.items()})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--print-matches", type=Path, required=True)
    parser.add_argument("--related-marc", type=Path, required=True)
    parser.add_argument("--print-decisions", type=Path, required=True)
    parser.add_argument("--print-corrections", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--published-dir", type=Path, required=True)
    return parser.parse_args()


PRINT_RELATION_FIELDS = {
    "work_label_he", "work_code", "work_uri", "work_nli_authority_ids",
    "work_match_method", "automatic_work_match_method", "work_match_candidates",
    "work_decision_id", "work_decided_by", "work_decided_at",
    "work_decision_note", "work_disposition",
}


def normalize_print_model(dataset: dict, correction_document: dict | None = None) -> None:
    """Normalize legacy embedded work/duplicate fields into the v0.3 model."""
    corrections = {
        int(item["source_row"]): item
        for item in (correction_document or {}).get("row_corrections", [])
        if item.get("status") == "applied"
    }
    legacy_assertions: list[dict] = []
    existing_assertions = dataset.get("print_work_assertions")
    excluded_print_ids = {
        f"print:{source_row}"
        for source_row, correction in corrections.items()
        if correction.get("exclude_from_occurrences")
    }
    if excluded_print_ids:
        dataset["prints"] = [
            row for row in dataset["prints"]
            if str(row["print_id"]) not in excluded_print_ids
        ]
        if existing_assertions is not None:
            dataset["print_work_assertions"] = [
                assertion for assertion in existing_assertions
                if str(assertion.get("source_print_id") or assertion["print_id"])
                not in excluded_print_ids
            ]
            existing_assertions = dataset["print_work_assertions"]
        dataset["review_queue"] = [
            item for item in dataset.get("review_queue", [])
            if str(item.get("entity_id")) not in excluded_print_ids
        ]
    duplicate_targets: dict[str, str] = {}
    for row in dataset["prints"]:
        correction = corrections.get(row.get("source_row"))
        if correction:
            updates = correction.get("updates", {})
            row["duplicate_of"] = (
                f"print:{correction['duplicate_of']}"
                if correction.get("duplicate_of") else None
            )
            for field in ("citation", "place", "year", "year_end"):
                if field in updates:
                    row[field] = updates[field]
            if "source_work_label" in updates:
                row["work_label_for_matching"] = updates["source_work_label"]
            row["source_correction_id"] = correction.get("correction_id")
            row["source_correction_label"] = correction.get("source_label")
            row["source_correction_text"] = correction.get("source_text")
        legacy_print_type = row.get("print_type")
        if "source_print_type" not in row:
            row["source_print_type"] = legacy_print_type
        corrected_print_type = (
            correction.get("updates", {}).get("print_type") if correction else None
        )
        row["print_type"] = corrected_print_type or legacy_print_type or row.get("source_print_type")
        row.pop("canonical_active", None)
        duplicate_targets[str(row["print_id"])] = str(row.get("duplicate_of") or row["print_id"])
        if existing_assertions is None and row.get("work_uri"):
            source_print_id = str(row["print_id"])
            legacy_assertions.append({
                "assertion_id": f"assertion:{source_print_id}:{str(row['work_code']).replace(':', '-')}",
                "print_id": row.get("duplicate_of") or source_print_id,
                "source_print_id": source_print_id,
                "work_label_he": row.get("work_label_he"),
                "work_code": row.get("work_code"),
                "work_uri": row.get("work_uri"),
                "work_nli_authority_ids": row.get("work_nli_authority_ids", []),
                "evidence": row.get("work_label_for_matching") or row.get("citation"),
                "matched_alias": (
                    row.get("work_label_for_matching")
                    if row.get("automatic_work_match_method") == "exact_rdf_alias" else None
                ),
                "source_field": "source_work_label" if row.get("source_work_label") else "citation",
                "relation_status": "confirmed" if row.get("work_decision_id") else "source_claim",
                "match_method": row.get("work_match_method"),
                "automatic_match_method": row.get("automatic_work_match_method"),
                "decision_id": row.get("work_decision_id"),
                "decided_by": row.get("work_decided_by"),
                "decided_at": row.get("work_decided_at"),
                "decision_note": row.get("work_decision_note"),
            })
        if existing_assertions is None:
            disposition = row.get("work_disposition")
            has_work = bool(row.get("work_uri"))
            row["work_mapping_status"] = (
                "asserted" if has_work else
                "outside_scope" if disposition == "outside_scope" else "unresolved"
            )
        for field in PRINT_RELATION_FIELDS:
            row.pop(field, None)
    if existing_assertions is None:
        dataset["print_work_assertions"] = legacy_assertions
    else:
        for assertion in existing_assertions:
            source_id = str(assertion.get("source_print_id") or assertion["print_id"])
            assertion["print_id"] = duplicate_targets.get(source_id, source_id)


def flat_marc_relationships(related: dict, decisions: dict[str, dict]) -> list[dict]:
    """Flatten NLI family roles without collapsing distinct MARC records."""
    print_sources: dict[str, list[str]] = {}
    for print_id, decision in decisions.items():
        if decision.get("review_status") != "resolved":
            continue
        selected = {
            str(value) for value in [
                decision.get("preferred_mms_id"), decision.get("parent_mms_id"),
                *decision.get("volume_mms_ids", []), *decision.get("digital_mms_ids", []),
                *(item.get("mms_id") for item in decision.get("candidate_decisions", []) if item.get("decision") == "include"),
            ] if value
        }
        for mms_id in selected:
            print_sources.setdefault(mms_id, []).append(print_id)

    rows: list[dict] = []
    for scope in ("manuscripts", "prints"):
        section = related[scope]
        role_map = section.get("record_roles", {})
        for record in section.get("records", []):
            mms_id = str(record["mms_id"])
            roles = [str(role) for role in role_map.get(mms_id, ["related"])]
            rows.append({
                "scope": "manuscript" if scope == "manuscripts" else "print",
                "mms_id": mms_id,
                "roles": roles,
                "is_requested": "requested" in roles,
                "is_parent": "parent" in roles,
                "is_sibling": "sibling" in roles,
                "parent_mms_ids": record.get("parent_mms_ids", []),
                "record_kind": record.get("record_kind"),
                "title": (record.get("title") or [None])[0],
                "source_print_ids": sorted(print_sources.get(mms_id, [])),
            })
    return sorted(rows, key=lambda row: (row["scope"], row["mms_id"]))


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    print_search = json.loads(args.print_matches.read_text(encoding="utf-8"))
    related = json.loads(args.related_marc.read_text(encoding="utf-8"))
    decisions_doc = json.loads(args.print_decisions.read_text(encoding="utf-8"))
    correction_document = (
        json.loads(args.print_corrections.read_text(encoding="utf-8"))
        if args.print_corrections else None
    )
    normalize_print_model(dataset, correction_document)
    decisions = {decision["print_id"]: decision for decision in decisions_doc["decisions"]}
    match_by_print = {match["print_id"]: match for match in print_search["matches"]}
    manuscript_marc = {record["mms_id"]: record for record in related["manuscripts"]["records"]}

    review_queue = list(dataset["review_queue"])
    for row in dataset["prints"]:
        match = match_by_print[row["print_id"]]
        decision = decisions.get(row["print_id"], {})
        candidates = match.get("candidates", [])
        row["automatic_nli_match_status"] = "duplicate" if row.get("duplicate_of") else match["status"]
        row["automatic_nli_mms_id"] = match.get("accepted_mms_id")
        row["nli_match_status"] = "resolved" if row.get("duplicate_of") else decision.get("review_status", match["status"])
        row["nli_mms_id"] = None if row.get("duplicate_of") else decision.get("preferred_mms_id") or None
        row["nli_decided_by"] = decision.get("reviewer")
        row["nli_reviewer_type"] = decision.get("reviewer_type")
        row["nli_candidate_count"] = len(candidates)
        row["nli_candidate_mms_ids"] = [candidate["mms_id"] for candidate in candidates]
        row["nli_top_candidate_title"] = (
            candidates[0].get("titles", [None])[0] if candidates else None
        )
        row["nli_top_candidate_score"] = candidates[0].get("score") if candidates else None
        if decision.get("review_status") != "resolved":
            review_queue.append({
                "review_id": f"print-nli:{row['source_row']}",
                "kind": "print_nli_match",
                "entity_id": row["print_id"],
                "source_sheet": row["source_sheet"],
                "source_row": row["source_row"],
                "status": "needs_review",
                "reason": decision.get("review_status", match["status"]),
                "evidence": row["citation"],
                "candidate_work_uris": [],
                "candidate_mms_ids": row["nli_candidate_mms_ids"],
            })

    assertion_counts: dict[str, int] = {}
    for assertion in dataset["manuscript_work_assertions"]:
        assertion_counts[assertion["manuscript_source_id"]] = assertion_counts.get(assertion["manuscript_source_id"], 0) + 1
    for row in dataset["manuscripts"]:
        marc = manuscript_marc.get(row.get("mms_id"))
        row["nli_record_found"] = bool(marc)
        row["nli_title"] = marc.get("title", [None])[0] if marc else None
        row["parent_mms_ids"] = marc.get("parent_mms_ids", []) if marc else []
        row["work_assertion_count"] = assertion_counts.get(row["source_id"], 0)

    dataset["schema_version"] = "0.3.0"
    dataset["assembled_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    dataset["review_queue"] = review_queue
    dataset["nli_marc_relationships"] = flat_marc_relationships(related, decisions)
    dataset["nli_coverage"] = {
        "print_search_candidates": len(print_search["candidate_marc_records"]),
        "automatically_accepted_print_rows": sum(row["automatic_nli_match_status"] == "accepted" for row in dataset["prints"]),
        "resolved_print_rows": sum(row["nli_match_status"] == "resolved" for row in dataset["prints"]),
        "resolved_print_rows_with_mms_id": sum(row["nli_match_status"] == "resolved" and bool(row["nli_mms_id"]) for row in dataset["prints"]),
        "resolved_unique_print_mms_ids": len({row["nli_mms_id"] for row in dataset["prints"] if row["nli_mms_id"]}),
        "manuscript_requested_mms_ids": len(related["manuscripts"]["requested_mms_ids"]),
        "manuscript_parent_mms_ids": len(related["manuscripts"]["parent_mms_ids"]),
        "manuscript_family_marc_records": len(related["manuscripts"]["records"]),
        "resolved_print_family_marc_records": len(related["prints"]["records"]),
    }
    args.work_dir.mkdir(parents=True, exist_ok=True)
    args.published_dir.mkdir(parents=True, exist_ok=True)
    (args.work_dir / "dataset_enriched.json").write_text(
        json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(args.published_dir / "prints.csv", dataset["prints"], [
        "print_id", "source_row", "source_citation", "citation", "source_print_type", "print_type",
        "source_work_label", "work_label_for_matching", "work_mapping_status",
        "source_place", "place",
        "source_year", "year", "year_end",
        "duplicate_of", "source_correction_id",
        "source_correction_label", "source_correction_text",
        "source_nli_mms_id", "nli_mms_id", "nli_match_status", "nli_decided_by", "nli_reviewer_type",
        "automatic_nli_mms_id", "automatic_nli_match_status", "nli_candidate_count",
        "digital_editions", "nli_scanned_text", "sefaria_json_name", "sefaria_json_link",
    ], {"source_nli_mms_id", "nli_mms_id", "automatic_nli_mms_id"})
    write_csv(args.published_dir / "print_work_assertions.csv", dataset["print_work_assertions"], [
        "assertion_id", "print_id", "source_print_id", "work_label_he", "work_code",
        "work_uri", "work_nli_authority_ids", "evidence", "matched_alias", "source_field",
        "relation_status", "match_method", "automatic_match_method", "decision_id",
        "decided_by", "decided_at", "decision_note",
    ], {"work_nli_authority_ids"})
    write_csv(args.published_dir / "manuscripts.csv", dataset["manuscripts"], [
        "source_id", "source_sheet", "source_row", "project_manuscript_id",
        "priority_group", "priority", "mms_id", "source_mms_value", "shelfmark_label",
        "source_work_labels", "source_work_notes", "nli_record_found", "nli_title",
        "parent_mms_ids", "work_assertion_count", "notes", "source_record_url",
        "source_correction_id", "source_correction_label", "source_correction_evidence",
    ], {"mms_id", "source_mms_value", "parent_mms_ids"})
    write_csv(args.published_dir / "manuscript_work_assertions.csv", dataset["manuscript_work_assertions"], [
        "assertion_id", "manuscript_source_id", "mms_id", "work_label_he", "work_code",
        "work_uri", "work_nli_authority_ids", "evidence", "matched_alias", "source_field",
        "relation_status", "match_method",
    ], {"mms_id", "work_nli_authority_ids"})
    write_csv(args.published_dir / "marc_relationships.csv", dataset["nli_marc_relationships"], [
        "scope", "mms_id", "roles", "is_requested", "is_parent", "is_sibling",
        "parent_mms_ids", "record_kind", "title", "source_print_ids",
    ], {"mms_id", "parent_mms_ids"})
    summary = {
        **dataset["nli_coverage"],
        "prints": len(dataset["prints"]),
        "prints_with_rdf_work": len({row["print_id"] for row in dataset["print_work_assertions"]}),
        "print_work_assertions": len(dataset["print_work_assertions"]),
        "manuscript_source_rows": len(dataset["manuscripts"]),
        "manuscript_work_assertions": len(dataset["manuscript_work_assertions"]),
        "review_items": len(review_queue),
    }
    (args.published_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
