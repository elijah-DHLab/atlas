#!/usr/bin/env python3
"""Fill unreviewed print-to-NLI decisions with conservative Codex recommendations."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from difflib import SequenceMatcher
from pathlib import Path

try:
    from .nli_print_search import attach_print_work_context
    from .rdf_authority import normalize_label
except ImportError:  # Direct script execution.
    from nli_print_search import attach_print_work_context
    from rdf_authority import normalize_label


REVIEW_DATE = "2026-09-13"
REVIEW_PURPOSE = "Review saved NLI print candidates and recommend record-family decisions."
REVIEW_PROMPT = "Fill all unreviewed print recommendations, identify the reviewer as Codex, resolve defensible matches, and retain ambiguous cases as needs_research."
STOPWORDS = {
    "מדרש", "מהד", "ספר", "חלק", "עם", "מאת", "של", "על", "יצא", "לאור",
    "הוצאת", "ירושלים", "כרך",
}


def tokens(value: object) -> set[str]:
    return {
        token for token in normalize_label(str(value or "")).split()
        if len(token) >= 3 and token not in STOPWORDS
    }


def joined(candidate: dict[str, object]) -> str:
    return " ".join(
        str(item)
        for field in ("titles", "publication", "creators")
        for item in candidate.get(field, [])
    )


def review_score(row: dict[str, object], candidate: dict[str, object]) -> float:
    citation = str(row.get("citation") or "")
    record = joined(candidate)
    citation_tokens = tokens(citation)
    overlap = len(citation_tokens & tokens(record)) / max(1, len(citation_tokens))
    sequence = SequenceMatcher(None, normalize_label(citation), normalize_label(record)).ratio()
    return round(0.55 * float(candidate.get("score") or 0) + 0.35 * overlap + 0.10 * sequence, 4)


def family_ids(preferred: dict[str, object], candidates: list[dict[str, object]]) -> set[str]:
    preferred_id = str(preferred["mms_id"])
    parents = {str(value) for value in preferred.get("parent_mms_ids", [])}
    family = {preferred_id}
    if parents:
        family.update(parents)
        family.update(
            str(candidate["mms_id"]) for candidate in candidates
            if parents & {str(value) for value in candidate.get("parent_mms_ids", [])}
        )
    else:
        family.update(
            str(candidate["mms_id"]) for candidate in candidates
            if preferred_id in {str(value) for value in candidate.get("parent_mms_ids", [])}
        )
    return family


def record_level(preferred: dict[str, object], candidates: list[dict[str, object]]) -> tuple[str, str]:
    parents = [str(value) for value in preferred.get("parent_mms_ids", [])]
    if parents:
        return "analytic_child", parents[0]
    preferred_id = str(preferred["mms_id"])
    if any(preferred_id in {str(value) for value in candidate.get("parent_mms_ids", [])} for candidate in candidates):
        return "parent", ""
    return "edition", ""


def compact_decision(decision: dict[str, object]) -> dict[str, object]:
    """Keep affirmative/open curation choices; discard reproducible rejections."""
    compact = dict(decision)
    compact["candidate_decisions"] = [
        item for item in decision.get("candidate_decisions", [])
        if item.get("decision") != "reject"
    ]
    return compact


def decision_for(
    row: dict[str, object], match: dict[str, object], provenance: dict[str, str],
    verification: dict[str, object] | None = None,
) -> dict[str, object]:
    candidates = list(match.get("candidates", []))
    base = {
        "print_id": row["print_id"], "reviewer": "Codex", "reviewer_type": "ai",
        "review_method": "codex_catalog_review_v2" if verification else "codex_catalog_review_v1",
        "reviewed_at": REVIEW_DATE,
        "ai_provenance": provenance,
    }
    if row.get("duplicate_of") or match.get("status") == "duplicate":
        return {
            **base, "preferred_mms_id": "", "preferred_record_level": "unknown",
            "parent_mms_id": "", "volume_mms_ids": [], "digital_mms_ids": [],
            "selection_reason": f"Duplicate source row; canonical occurrence is {row.get('duplicate_of')}.",
            "review_status": "resolved", "candidate_decisions": [],
        }
    if not candidates:
        return {
            **base, "preferred_mms_id": "", "preferred_record_level": "unknown",
            "parent_mms_id": "", "volume_mms_ids": [], "digital_mms_ids": [],
            "selection_reason": "Codex review found no NLI candidate in the saved search results; manual catalogue research is still required.",
            "review_status": "needs_research", "candidate_decisions": [],
        }

    ranked = sorted(
        ((review_score(row, candidate), candidate) for candidate in candidates),
        key=lambda item: (-item[0], str(item[1]["mms_id"])),
    )
    top_score, preferred = ranked[0]
    if verification:
        verified_id = str(verification["preferred_mms_id"])
        verified = next((candidate for candidate in candidates if str(candidate["mms_id"]) == verified_id), None)
        if verified is None:
            raise ValueError(f"verified MMS {verified_id} is absent from candidates for {row['print_id']}")
        preferred = verified
        top_score = review_score(row, preferred)
    second_score = ranked[1][0] if len(ranked) > 1 else 0.0
    automatically_accepted = match.get("status") == "accepted"
    resolved = bool(verification) or automatically_accepted or (
        top_score >= 0.55 and (len(ranked) == 1 or top_score - second_score >= 0.07)
    )
    family = family_ids(preferred, candidates)
    preferred_id = str(preferred["mms_id"])

    if resolved:
        level, parent_id = record_level(preferred, candidates)
        digital_ids = sorted(
            str(candidate["mms_id"]) for candidate in candidates
            if str(candidate["mms_id"]) in family and candidate.get("has_digital_service")
        )
        candidate_decisions = []
        for candidate in candidates:
            candidate_id = str(candidate["mms_id"])
            if candidate_id == preferred_id:
                disposition, note = "preferred", (
                    "Directly verified against the catalogue record."
                    if verification else "Highest-supported candidate in the Codex catalogue review."
                )
            elif candidate_id in family:
                disposition, note = "include", "Retained because the MARC parent relationship places it in the selected record family."
            else:
                # Rejected search paths remain recoverable in the cached search
                # evidence and Git history. They are not curation decisions and
                # do not belong in the authoritative decision layer.
                continue
            candidate_decisions.append({"mms_id": candidate_id, "decision": disposition, "note": note})
        if verification:
            evidence = str(verification.get("evidence") or "direct catalogue inspection")
        else:
            evidence = "the original automatic acceptance rule" if automatically_accepted else "citation-to-record overlap and a unique leading candidate"
        return {
            **base, "preferred_mms_id": preferred_id, "preferred_record_level": level,
            "parent_mms_id": parent_id, "volume_mms_ids": [], "digital_mms_ids": digital_ids,
            "selection_reason": f"Codex review selected this record using {evidence}. Related MARC children/parents are retained separately rather than collapsed.",
            "review_status": "resolved", "candidate_decisions": candidate_decisions,
            **({"catalogue_verification_id": verification["verification_id"]} if verification else {}),
        }

    candidate_decisions = []
    for candidate in candidates:
        candidate_id = str(candidate["mms_id"])
        if candidate_id in family:
            disposition, note = "needs_research", "Leading candidate or related MARC family member, but the available citation evidence is not decisive."
        else:
            continue
        candidate_decisions.append({"mms_id": candidate_id, "decision": disposition, "note": note})
    return {
        **base, "preferred_mms_id": "", "preferred_record_level": "unknown",
        "parent_mms_id": "", "volume_mms_ids": [], "digital_mms_ids": [],
        "selection_reason": "Codex review did not find a uniquely supported edition family. The leading candidate is marked needs_research and no preferred MMS ID is asserted.",
        "review_status": "needs_research", "candidate_decisions": candidate_decisions,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--print-matches", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--catalogue-verifications", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    attach_print_work_context(dataset)
    matches_doc = json.loads(args.print_matches.read_text(encoding="utf-8"))
    existing_doc = json.loads(args.decisions.read_text(encoding="utf-8"))
    existing_resolved = {}
    for source_decision in existing_doc.get("decisions", []):
        decision = dict(source_decision)
        decision.setdefault("reviewer_type", "human")
        decision.setdefault("review_method", "manual")
        if decision.get("review_status") == "resolved":
            existing_resolved[decision["print_id"]] = compact_decision(decision)
    matches = {match["print_id"]: match for match in matches_doc["matches"]}
    verifications = {}
    if args.catalogue_verifications:
        verification_doc = json.loads(args.catalogue_verifications.read_text(encoding="utf-8"))
        verifications = {item["print_id"]: item for item in verification_doc.get("verifications", [])}
    generated_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    provenance = {
        "provider": "OpenAI",
        "model": "Codex (GPT-5)",
        "generated_at": generated_at,
        "purpose": REVIEW_PURPOSE,
        "prompt_hash": hashlib.sha256(REVIEW_PROMPT.encode("utf-8")).hexdigest(),
    }
    decisions = []
    for row in dataset["prints"]:
        print_id = row["print_id"]
        match = matches[print_id]
        verification = verifications.get(print_id)
        # A newly identified duplicate or a new direct catalogue verification
        # supersedes an older AI recommendation. Other resolved reviews are
        # stable curation decisions and are carried forward unchanged.
        is_duplicate = bool(row.get("duplicate_of")) or match.get("status") == "duplicate"
        if not is_duplicate and not verification and print_id in existing_resolved:
            decisions.append(existing_resolved[print_id])
        else:
            decisions.append(decision_for(row, match, provenance, verification))
    output = {
        "schema_version": "0.2.0",
        "description": "Reviewed print-to-NLI record-family decisions. Reviewer type distinguishes human and AI-assisted review.",
        "policy": {
            "existing_decisions": "Preserve resolved decisions unchanged unless a new duplicate correction or explicit catalogue verification supersedes them.",
            "catalogue_verifications": "Explicit Codex catalogue verifications select a candidate only after direct title, responsibility, place/year, and record-type inspection.",
            "resolved": "Automatic acceptances are retained. Other records resolve only when the citation-aware review score is at least 0.55 and leads the next candidate by at least 0.07, or is the only candidate.",
            "needs_research": "No candidate, weak evidence, or an unresolved tie leaves the print reviewed but not resolved; no preferred MMS ID is asserted.",
            "record_family": "MARC parent links retain parents and children as separate members of one selected family.",
        },
        "decisions": decisions,
        "run_audit": [
            *existing_doc.get("run_audit", []),
            {
                **provenance,
                "review_method": "codex_catalog_review_v2",
                "reviewed_prints": sum(decision.get("reviewer") == "Codex" for decision in decisions),
                "catalogue_verifications": len(verifications),
            },
        ],
    }
    args.decisions.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    reviewers: dict[str, int] = {}
    for decision in decisions:
        counts[str(decision["review_status"])] = counts.get(str(decision["review_status"]), 0) + 1
        reviewers[str(decision["reviewer"])] = reviewers.get(str(decision["reviewer"]), 0) + 1
    print(json.dumps({"decisions": len(decisions), "statuses": counts, "reviewers": reviewers}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
