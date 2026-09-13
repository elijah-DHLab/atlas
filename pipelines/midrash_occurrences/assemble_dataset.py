#!/usr/bin/env python3
"""Merge RDF/source rows, NLI matches, and MARC metadata into final review data."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: " | ".join(str(item) for item in value) if isinstance(value, list) else value
                for key, value in row.items()
            })


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--print-matches", type=Path, required=True)
    parser.add_argument("--related-marc", type=Path, required=True)
    parser.add_argument("--print-decisions", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    print_search = json.loads(args.print_matches.read_text(encoding="utf-8"))
    related = json.loads(args.related_marc.read_text(encoding="utf-8"))
    decisions_doc = json.loads(args.print_decisions.read_text(encoding="utf-8"))
    decisions = {decision["print_id"]: decision for decision in decisions_doc["decisions"]}
    match_by_print = {match["print_id"]: match for match in print_search["matches"]}
    manuscript_marc = {record["mms_id"]: record for record in related["manuscripts"]["records"]}

    review_queue = list(dataset["review_queue"])
    for row in dataset["prints"]:
        match = match_by_print[row["print_id"]]
        decision = decisions.get(row["print_id"], {})
        candidates = match.get("candidates", [])
        row["automatic_nli_match_status"] = match["status"]
        row["automatic_nli_mms_id"] = match.get("accepted_mms_id")
        row["nli_match_status"] = decision.get("review_status", match["status"])
        row["nli_mms_id"] = decision.get("preferred_mms_id") or None
        row["nli_decided_by"] = decision.get("reviewer")
        row["nli_reviewer_type"] = decision.get("reviewer_type")
        row["nli_candidate_count"] = len(candidates)
        row["nli_candidate_mms_ids"] = [candidate["mms_id"] for candidate in candidates]
        row["nli_top_candidate_title"] = (
            candidates[0].get("titles", [None])[0] if candidates else None
        )
        row["nli_top_candidate_score"] = candidates[0].get("score") if candidates else None
        if match["status"] not in {"accepted", "duplicate"}:
            review_queue.append({
                "review_id": f"print-nli:{row['source_row']}",
                "kind": "print_nli_match",
                "entity_id": row["print_id"],
                "source_sheet": row["source_sheet"],
                "source_row": row["source_row"],
                "status": "needs_review",
                "reason": match["status"],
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

    dataset["schema_version"] = "0.2.0"
    dataset["assembled_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    dataset["review_queue"] = review_queue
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
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "dataset_enriched.json").write_text(
        json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(args.output_dir / "prints_enriched.csv", dataset["prints"], [
        "print_id", "source_row", "citation", "print_type", "source_work_label",
        "work_label_he", "work_code", "work_uri", "work_match_method",
        "automatic_work_match_method", "work_match_candidates",
        "work_nli_authority_ids", "work_decision_id", "work_decided_by",
        "work_decided_at", "work_decision_note", "place", "year", "year_end",
        "duplicate_of", "canonical_active", "source_correction_id",
        "source_correction_label", "source_correction_text",
        "nli_mms_id", "nli_match_status", "nli_decided_by", "nli_reviewer_type",
        "automatic_nli_mms_id", "automatic_nli_match_status", "nli_candidate_count",
        "nli_candidate_mms_ids", "nli_top_candidate_title", "nli_top_candidate_score",
        "digital_editions", "nli_scanned_text", "sefaria_json_name", "sefaria_json_link",
    ])
    write_csv(args.output_dir / "manuscripts_enriched.csv", dataset["manuscripts"], [
        "source_id", "source_sheet", "source_row", "project_manuscript_id",
        "priority_group", "priority", "mms_id", "source_mms_value", "shelfmark_label",
        "source_work_labels", "source_work_notes", "nli_record_found", "nli_title",
        "parent_mms_ids", "work_assertion_count", "notes", "source_record_url",
    ])
    write_csv(args.output_dir / "review_queue_enriched.csv", review_queue, [
        "review_id", "kind", "entity_id", "source_sheet", "source_row", "status",
        "reason", "evidence", "candidate_work_uris", "candidate_mms_ids",
    ])
    summary = {
        **dataset["nli_coverage"],
        "prints": len(dataset["prints"]),
        "prints_with_rdf_work": sum(bool(row["work_uri"]) for row in dataset["prints"]),
        "manuscript_source_rows": len(dataset["manuscripts"]),
        "manuscript_work_assertions": len(dataset["manuscript_work_assertions"]),
        "review_items": len(review_queue),
    }
    (args.output_dir / "summary_enriched.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
