#!/usr/bin/env python3
"""Augment unresolved print searches with creator/citation queries against NLI."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import sys
from pathlib import Path

try:
    from .nli_print_search import attach_print_work_context, cql_quote, candidate_score, fetch_query
    from .rdf_authority import normalize_label
except ImportError:
    from nli_print_search import attach_print_work_context, cql_quote, candidate_score, fetch_query
    from rdf_authority import normalize_label


GENERIC = {
    "מדרש", "מדרשים", "ספר", "מהד", "מהדיר", "עורך", "עורכים", "פירוש",
    "תרגום", "מבוא", "הערות", "הוצאה", "דפוס", "ראשון", "בתוך", "כרך",
    "חלק", "עמ", "כתב", "כתבי", "יד", "translated", "translation", "edition",
    "critical", "introduction", "notes", "edited", "editor", "vols", "volume",
    "jerusalem", "philadelphia", "london", "berlin", "vienna", "new", "york",
    "ירושלים", "פילדלפיה", "לונדון", "ברלין", "וינה", "וילנה", "ונציה",
    "פראג", "לייפציג", "פרנקפורט", "סלוניקי", "קושטא", "תל", "אביב",
    "מהדורה", "מדעית", "ביקורתית", "מפורש", "חדש", "הראשון", "צילום",
    "רבותנו", "התנאים", "חמישה", "חומשי", "התורה", "translated", "hebrew",
    "english", "basis", "manuscripts", "early", "annotation", "commentary",
}


def tokens(value: object) -> list[str]:
    return [
        token for token in normalize_label(str(value or "")).split()
        if len(token) >= 4 and not token.isdigit()
    ]


def distinctive_clues(row: dict[str, object]) -> list[str]:
    citation_tokens = tokens(row.get("citation"))
    excluded = set(tokens(row.get("work_label_he") or row.get("work_label_for_matching") or row.get("source_work_label")))
    excluded.update(tokens(row.get("place")))
    excluded.update(GENERIC)
    candidates: list[str] = []
    citation = str(row.get("citation") or "")
    first_segment = tokens(re.split(r"[,;]", citation, maxsplit=1)[0])
    ordered_tokens = [*first_segment, *citation_tokens]
    for token in ordered_tokens:
        if token in excluded or token in candidates:
            continue
        candidates.append(token)
    # Surnames and title-specific terms tend to be the longest surviving
    # tokens. Use one clue per row; the original title/year query remains in
    # the candidate pool, and a bounded deep pass avoids broad catalogue noise.
    return sorted(candidates, key=lambda token: (-len(token), candidates.index(token)))[:1]


def deep_queries(row: dict[str, object]) -> list[str]:
    year = row.get("year")
    label = str(row.get("work_label_he") or row.get("work_label_for_matching") or row.get("source_work_label") or "").strip()
    queries: list[str] = []
    for clue in distinctive_clues(row):
        quoted = cql_quote(clue)
        if year:
            queries.append(f'alma.all_for_ui all "{quoted}" and alma.date_of_publication={int(year)}')
        if label:
            queries.append(
                f'alma.title all "{cql_quote(label)}" and alma.all_for_ui all "{quoted}"'
            )
    return list(dict.fromkeys(queries))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--matches", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--catalogue-verifications", type=Path)
    parser.add_argument("--cache-dir", type=Path, default=Path("data/raw/nli_sru_editions_deep"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    attach_print_work_context(dataset)
    matches_doc = json.loads(args.matches.read_text(encoding="utf-8"))
    decisions_doc = json.loads(args.decisions.read_text(encoding="utf-8"))
    verification_doc = (
        json.loads(args.catalogue_verifications.read_text(encoding="utf-8"))
        if args.catalogue_verifications else {"verifications": []}
    )
    rows = {row["print_id"]: row for row in dataset["prints"]}
    matches = {match["print_id"]: match for match in matches_doc["matches"]}
    unresolved = {
        decision["print_id"] for decision in decisions_doc["decisions"]
        if decision.get("review_status") == "needs_research"
        and not rows.get(decision["print_id"], {}).get("duplicate_of")
    }
    verified_ids = {
        item["print_id"]: str(item["preferred_mms_id"])
        for item in verification_doc.get("verifications", [])
    }
    selected_ids: dict[str, set[str]] = {}
    for decision in decisions_doc.get("decisions", []):
        values = [
            decision.get("preferred_mms_id"),
            decision.get("parent_mms_id"),
            *decision.get("volume_mms_ids", []),
            *decision.get("digital_mms_ids", []),
            *(
                item.get("mms_id")
                for item in decision.get("candidate_decisions", [])
                if item.get("decision") in {"preferred", "include", "needs_research"}
            ),
        ]
        selected_ids[decision["print_id"]] = {str(value) for value in values if value}
    target_prints = unresolved | set(verified_ids) | {
        print_id for print_id, mms_ids in selected_ids.items() if mms_ids
    }
    query_to_prints: dict[str, set[str]] = {}
    for print_id in target_prints:
        for query in deep_queries(rows[print_id]):
            query_to_prints.setdefault(query, set()).add(print_id)
    for print_id, mms_id in verified_ids.items():
        query_to_prints.setdefault(f"alma.mms_id={mms_id}", set()).add(print_id)
    for print_id, mms_ids in selected_ids.items():
        for mms_id in mms_ids:
            query_to_prints.setdefault(f"alma.mms_id={mms_id}", set()).add(print_id)

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, list[dict[str, object]]] = {}
    print(f"deep_search queries={len(query_to_prints)} prints={len(unresolved)}", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(fetch_query, query, args.cache_dir, args.timeout): query
            for query in query_to_prints
        }
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            query = futures[future]
            try:
                results[query] = future.result()
            except Exception as exc:
                results[query] = [{"error": str(exc)}]
            if index % 50 == 0 or index == len(futures):
                print(f"deep_search completed={index}/{len(futures)}", file=sys.stderr)

    all_records = {str(record["mms_id"]): record for record in matches_doc["candidate_marc_records"]}
    augmented = 0
    search_errors = 0
    for print_id in target_prints:
        row = rows[print_id]
        match = matches[print_id]
        candidates = {str(candidate["mms_id"]): dict(candidate) for candidate in match.get("candidates", [])}
        queries = deep_queries(row)
        if print_id in verified_ids:
            queries.append(f"alma.mms_id={verified_ids[print_id]}")
        queries.extend(f"alma.mms_id={mms_id}" for mms_id in sorted(selected_ids.get(print_id, set())))
        queries = list(dict.fromkeys(queries))
        for query in queries:
            for result in results.get(query, []):
                if "error" in result:
                    search_errors += 1
                    continue
                mms_id = str(result["mms_id"])
                candidate = candidates.setdefault(mms_id, dict(result))
                candidate.setdefault("deep_query_hits", [])
                if query not in candidate["deep_query_hits"]:
                    candidate["deep_query_hits"].append(query)
                all_records[mms_id] = result
        rescored = []
        for candidate in candidates.values():
            score, reasons = candidate_score(row, candidate)
            candidate["score"] = score
            candidate["score_reasons"] = reasons
            rescored.append(candidate)
        rescored.sort(
            key=lambda candidate: (
                -len(candidate.get("deep_query_hits", [])),
                -float(candidate.get("score") or 0),
                str(candidate["mms_id"]),
            )
        )
        before = len(match.get("candidates", []))
        match["candidates"] = rescored
        match["deep_queries"] = queries
        match["deep_search_version"] = "creator_citation_v1"
        match["deep_candidates_added"] = max(0, len(rescored) - before)
        augmented += int(len(rescored) > before)

    matches_doc["schema_version"] = "0.2.0"
    error_details = [
        {"query": query, "error": str(result[0]["error"])}
        for query, result in results.items()
        if result and "error" in result[0]
    ]
    matches_doc["deep_search"] = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "policy": "Unresolved rows receive bounded creator, citation-token, title, and year queries. Results remain candidates until the review policy resolves them.",
        "query_count": len(query_to_prints),
        "unresolved_prints_searched": len(unresolved),
        "verified_prints_refetched": len(verified_ids),
        "selected_prints_refetched": sum(bool(mms_ids) for mms_ids in selected_ids.values()),
        "prints_with_deep_candidates": sum(
            any(candidate.get("deep_query_hits") for candidate in matches[print_id].get("candidates", []))
            for print_id in target_prints
        ),
        "prints_with_new_candidates_this_run": augmented,
        "query_errors": search_errors,
        "query_error_details": error_details,
    }
    matches_doc["candidate_marc_records"] = list(all_records.values())
    args.output.write_text(json.dumps(matches_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(matches_doc["deep_search"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
