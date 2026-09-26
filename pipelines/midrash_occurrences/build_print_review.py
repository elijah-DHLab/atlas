#!/usr/bin/env python3
"""Build flat print-level and candidate-level NLI review tables."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def joined(value: object) -> object:
    return " | ".join(str(item) for item in value) if isinstance(value, list) else value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--print-matches", type=Path, required=True)
    parser.add_argument("--review-decisions", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    print_matches = json.loads(args.print_matches.read_text(encoding="utf-8"))
    matches = {match["print_id"]: match for match in print_matches["matches"]}
    decision_document = (
        json.loads(args.review_decisions.read_text(encoding="utf-8"))
        if args.review_decisions
        else {"decisions": []}
    )
    decisions = {decision["print_id"]: decision for decision in decision_document["decisions"]}
    assertions_by_source: dict[str, list[dict]] = {}
    for assertion in dataset.get("print_work_assertions", []):
        source_id = str(assertion.get("source_print_id") or assertion.get("print_id"))
        assertions_by_source.setdefault(source_id, []).append(assertion)

    review_rows: list[dict] = []
    candidate_rows: list[dict] = []
    for print_row in dataset["prints"]:
        work_assertions = assertions_by_source.get(str(print_row["print_id"]), [])
        work = work_assertions[0] if work_assertions else {}
        match = matches[print_row["print_id"]]
        candidates = match.get("candidates", [])
        decision = decisions.get(print_row["print_id"], {})
        if print_row.get("duplicate_of"):
            candidates = []
            decision = {
                **decision,
                "preferred_mms_id": "",
                "preferred_record_level": "unknown",
                "parent_mms_id": "",
                "volume_mms_ids": [],
                "digital_mms_ids": [],
                "selection_reason": f"Duplicate source row; canonical occurrence is {print_row['duplicate_of']}.",
                "review_status": "resolved",
                "candidate_decisions": [],
            }
        candidate_decisions = {
            item["mms_id"]: item for item in decision.get("candidate_decisions", [])
        }
        candidate_ids = {candidate.get("mms_id") for candidate in candidates}
        unknown_candidate_ids = set(candidate_decisions) - candidate_ids
        if unknown_candidate_ids:
            raise ValueError(
                f"{print_row['print_id']} decisions reference unknown candidates: "
                f"{sorted(unknown_candidate_ids)}"
            )
        preferred_mms_id = decision.get("preferred_mms_id", "")
        if preferred_mms_id and preferred_mms_id not in candidate_ids:
            raise ValueError(
                f"{print_row['print_id']} preferred MMS ID is not a candidate: "
                f"{preferred_mms_id}"
            )
        review_rows.append(
            {
                "print_id": print_row["print_id"],
                "source_row": print_row["source_row"],
                "citation": print_row.get("citation"),
                "source_work_label": print_row.get("source_work_label"),
                "work_label_he": work.get("work_label_he"),
                "work_code": work.get("work_code"),
                "work_uri": work.get("work_uri"),
                "work_match_method": work.get("match_method"),
                "work_decision_id": work.get("decision_id"),
                "place": print_row.get("place"),
                "year": print_row.get("year"),
                "automatic_nli_status": "duplicate" if print_row.get("duplicate_of") else match.get("status"),
                "automatic_mms_id": None if print_row.get("duplicate_of") else match.get("accepted_mms_id"),
                "candidate_count": len(candidates),
                "top_candidate_mms_id": candidates[0].get("mms_id") if candidates else None,
                "top_candidate_title": (candidates[0].get("titles") or [None])[0] if candidates else None,
                "top_candidate_score": candidates[0].get("score") if candidates else None,
                "preferred_mms_id": preferred_mms_id,
                "preferred_record_level": decision.get("preferred_record_level", ""),
                "parent_mms_id": decision.get("parent_mms_id", ""),
                "volume_mms_ids": decision.get("volume_mms_ids", []),
                "digital_mms_ids": decision.get("digital_mms_ids", []),
                "selection_reason": decision.get("selection_reason", ""),
                "review_status": decision.get("review_status", "unreviewed"),
                "reviewer": decision.get("reviewer", ""),
                "reviewer_type": decision.get("reviewer_type", "human" if decision.get("reviewer") else ""),
                "review_method": decision.get("review_method", "manual" if decision.get("reviewer") else ""),
                "reviewed_at": decision.get("reviewed_at", ""),
            }
        )
        candidate_source = candidates or [{}]
        for rank, candidate in enumerate(candidate_source, 1):
            parent_ids = candidate.get("parent_mms_ids", [])
            candidate_decision = candidate_decisions.get(candidate.get("mms_id"), {})
            candidate_rows.append(
                {
                    "print_id": print_row["print_id"],
                    "source_row": print_row["source_row"],
                    "citation": print_row.get("citation"),
                    "work_label_he": work.get("work_label_he"),
                    "work_code": work.get("work_code"),
                    "candidate_rank": rank if candidates else None,
                    "candidate_mms_id": candidate.get("mms_id"),
                    "candidate_title": joined(candidate.get("titles", [])),
                    "candidate_publication": joined(candidate.get("publication", [])),
                    "candidate_creators": joined(candidate.get("creators", [])),
                    "candidate_parent_mms_ids": parent_ids,
                    "automatic_record_level": "analytic_child" if parent_ids else "unknown",
                    "has_digital_service": candidate.get("has_digital_service"),
                    "score": candidate.get("score"),
                    "score_reasons": candidate.get("score_reasons", []),
                    "candidate_decision": candidate_decision.get("decision", ""),
                    "candidate_note": candidate_decision.get("note", ""),
                    "reviewer": decision.get("reviewer", "") if candidate_decision else "",
                    "reviewer_type": decision.get("reviewer_type", "human" if decision.get("reviewer") else "") if candidate_decision else "",
                    "reviewed_at": decision.get("reviewed_at", "") if candidate_decision else "",
                }
            )

    review_fields = [
        "print_id", "source_row", "citation", "source_work_label", "work_label_he",
        "work_code", "work_uri", "work_match_method", "work_decision_id", "place",
        "year", "automatic_nli_status", "automatic_mms_id", "candidate_count",
        "top_candidate_mms_id", "top_candidate_title", "top_candidate_score",
        "preferred_mms_id", "preferred_record_level", "parent_mms_id",
        "volume_mms_ids", "digital_mms_ids", "selection_reason", "review_status",
        "reviewer", "reviewer_type", "review_method", "reviewed_at",
    ]
    candidate_fields = [
        "print_id", "source_row", "citation", "work_label_he", "work_code",
        "candidate_rank", "candidate_mms_id", "candidate_title",
        "candidate_publication", "candidate_creators", "candidate_parent_mms_ids",
        "automatic_record_level", "has_digital_service", "score", "score_reasons",
        "candidate_decision", "candidate_note", "reviewer", "reviewer_type", "reviewed_at",
    ]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    review_document = {
        "schema_version": "0.1.0",
        "record_level_values": {
            "edition": "A bibliographic record for the edition as a whole.",
            "volume": "A bibliographic record for one physical or bibliographic volume.",
            "parent": "A parent/host record that organizes child or volume records.",
            "analytic_child": "A record for a component contained within a parent publication.",
            "unknown": "The record hierarchy could not yet be classified.",
        },
        "review_status_values": {
            "unreviewed": "No human decision has been recorded.",
            "in_progress": "A reviewer has started but not completed the decision.",
            "resolved": "The preferred record set and its level have been confirmed.",
            "needs_research": "The available evidence is insufficient for a final decision.",
        },
        "candidate_decision_values": {
            "preferred": "Use this candidate as the preferred edition-level or principal record.",
            "include": "Include this candidate as part of the selected edition family.",
            "reject": "Do not include this candidate in the selected edition family.",
            "needs_research": "Leave this candidate open pending additional research.",
        },
        "print_review_fields": review_fields,
        "candidate_review_fields": candidate_fields,
        "review_decisions": decision_document,
        "print_review": review_rows,
        "print_candidates": candidate_rows,
    }
    (args.output_dir / "print_nli_review.json").write_text(
        json.dumps(review_document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "print_review_rows": len(review_rows),
        "candidate_review_rows": len(candidate_rows),
        "candidate_associations": sum(bool(row["candidate_mms_id"]) for row in candidate_rows),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
