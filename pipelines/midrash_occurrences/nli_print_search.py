#!/usr/bin/env python3
"""Search NLI Alma SRU for print-edition candidates and score them conservatively."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "tools" / "nli"))
import nli_sru  # noqa: E402

try:
    from .rdf_authority import normalize_label  # noqa: E402
except ImportError:  # Direct script execution.
    from rdf_authority import normalize_label  # noqa: E402


def cql_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def attach_print_work_context(dataset: dict[str, object]) -> None:
    """Attach one source-row work assertion for catalogue query compatibility."""
    assertions_by_source: dict[str, list[dict[str, object]]] = {}
    for assertion in dataset.get("print_work_assertions", []):
        source_id = str(assertion.get("source_print_id") or assertion.get("print_id"))
        assertions_by_source.setdefault(source_id, []).append(assertion)
    for row in dataset.get("prints", []):
        assertions = assertions_by_source.get(str(row["print_id"]), [])
        if assertions:
            row["work_label_he"] = assertions[0].get("work_label_he")
            row["work_code"] = assertions[0].get("work_code")


def query_for(row: dict[str, object], *, include_year: bool = True) -> str | None:
    if row.get("duplicate_of"):
        return None
    if row.get("nli_mms_id"):
        return f'alma.mms_id={row["nli_mms_id"]}'
    label = row.get("work_label_he") or row.get("work_label_for_matching") or row.get("source_work_label")
    if not label:
        citation = str(row.get("citation") or "").strip()
        label = citation.split(",", 1)[0] if citation else None
    if not label:
        return None
    query = f'alma.title all "{cql_quote(str(label))}"'
    if include_year and row.get("year"):
        query += f' and alma.date_of_publication={int(row["year"])}'
    return query


def field_text(record: nli_sru.MarcRecord, tag: str) -> list[str]:
    return [
        " ".join(subfield.value for subfield in field.subfields if subfield.value)
        for field in record.tagged(tag)
    ]


def normalized_candidate(record: nli_sru.MarcRecord) -> dict[str, object]:
    titles = field_text(record, "245") + field_text(record, "240") + field_text(record, "246") + field_text(record, "740")
    publication = field_text(record, "260") + field_text(record, "264")
    creators = field_text(record, "100") + field_text(record, "700")
    digital = bool(record.tagged("907") or record.tagged("AVE") or record.tagged("856"))
    return {
        "mms_id": record.mms_id,
        "titles": titles,
        "publication": publication,
        "creators": creators,
        "parent_mms_ids": nli_sru.parent_ids(record),
        "has_digital_service": digital,
        "marc": {
            "leader": record.leader,
            "controlfields": {key: list(values) for key, values in record.controlfields.items()},
            "fields": nli_sru.field_objects(record.fields),
        },
    }


def tokens(value: str) -> set[str]:
    return {
        token
        for token in normalize_label(value).split()
        if len(token) >= 3 and token not in {"מדרש", "מהד", "ספר", "חלק"}
    }


def candidate_score(row: dict[str, object], candidate: dict[str, object]) -> tuple[float, list[str]]:
    reasons: list[str] = []
    label = str(row.get("work_label_he") or row.get("work_label_for_matching") or row.get("source_work_label") or "")
    title_text = " ".join(candidate["titles"])
    label_norm = normalize_label(label)
    title_norm = normalize_label(title_text)
    similarity = SequenceMatcher(None, label_norm, title_norm).ratio() if label_norm else 0.0
    overlap = len(tokens(label) & tokens(title_text)) / max(1, len(tokens(label)))
    title_score = max(similarity, overlap)
    score = 0.45 * title_score
    # A subject phrase buried in an unrelated title is not an edition match.
    # Require similarity to the title as a whole or a title that begins with
    # the supplied work label before this can satisfy the acceptance gate.
    if similarity >= 0.65 or title_norm.startswith(label_norm):
        reasons.append("title")

    year = row.get("year")
    publication = " ".join(candidate["publication"])
    fixed_008 = " ".join(candidate["marc"]["controlfields"].get("008", []))
    if year and re.search(rf"(?<!\d){int(year)}(?!\d)", publication + " " + fixed_008):
        score += 0.35
        reasons.append("year")

    citation_tokens = tokens(str(row.get("citation") or ""))
    record_tokens = tokens(title_text + " " + publication + " " + " ".join(candidate["creators"]))
    if citation_tokens:
        citation_overlap = len(citation_tokens & record_tokens) / len(citation_tokens)
        score += min(0.18, 0.30 * citation_overlap)
        if citation_overlap >= 0.25:
            reasons.append("citation")
    if candidate["has_digital_service"]:
        score += 0.02
        reasons.append("digital")
    return round(min(score, 1.0), 4), reasons


def fetch_query(query: str, cache_dir: Path, timeout: float) -> list[dict[str, object]]:
    digest = hashlib.sha256(query.encode("utf-8")).hexdigest()
    cache_path = cache_dir / f"query-{digest}.xml"
    payload = nli_sru.load_or_fetch(query, cache_path, maximum_records=25, timeout=timeout)
    return [normalized_candidate(record) for record in nli_sru.parse_sru_records(payload)]


def classify(row: dict[str, object], candidates: list[dict[str, object]]) -> dict[str, object]:
    scored = []
    for candidate in candidates:
        score, reasons = candidate_score(row, candidate)
        scored.append({**candidate, "score": score, "score_reasons": reasons})
    scored.sort(key=lambda item: (-float(item["score"]), str(item["mms_id"])))
    top = float(scored[0]["score"]) if scored else 0.0
    second = float(scored[1]["score"]) if len(scored) > 1 else 0.0
    top_reasons = set(scored[0]["score_reasons"]) if scored else set()
    accepted = bool(
        scored
        and top >= 0.85
        and top - second >= 0.12
        and {"title", "year"}.issubset(top_reasons)
    )
    return {
        "query": query_for(row),
        "status": "accepted" if accepted else "needs_review" if scored else "not_found",
        "accepted_mms_id": scored[0]["mms_id"] if accepted else None,
        "candidates": scored,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, default=Path("data/raw/nli_sru_editions"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    attach_print_work_context(dataset)
    rows = dataset["prints"]
    queries = sorted({query for row in rows if (query := query_for(row))})
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    print(f"searching unique_queries={len(queries)} workers={args.workers}", file=sys.stderr)
    results: dict[str, list[dict[str, object]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(fetch_query, query, args.cache_dir, args.timeout): query
            for query in queries
        }
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            query = futures[future]
            try:
                results[query] = future.result()
            except Exception as exc:
                results[query] = [{"error": str(exc)}]
            if index % 25 == 0 or index == len(queries):
                print(f"completed={index}/{len(queries)}", file=sys.stderr)
            time.sleep(0.02)

    fallback_queries = sorted(
        {
            fallback
            for row in rows
            if (primary := query_for(row))
            and not results.get(primary)
            and (fallback := query_for(row, include_year=False))
            and fallback != primary
        }
    )
    if fallback_queries:
        print(f"searching fallback_queries={len(fallback_queries)}", file=sys.stderr)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(fetch_query, query, args.cache_dir, args.timeout): query
                for query in fallback_queries
            }
            for future in concurrent.futures.as_completed(futures):
                query = futures[future]
                try:
                    results[query] = future.result()
                except Exception as exc:
                    results[query] = [{"error": str(exc)}]

    matches: list[dict[str, object]] = []
    marc_records: dict[str, dict[str, object]] = {}
    for row in rows:
        if row.get("duplicate_of"):
            matches.append({
                "print_id": row["print_id"], "query": None, "status": "duplicate",
                "accepted_mms_id": None, "candidates": [],
            })
            continue
        query = query_for(row)
        raw_candidates = results.get(query, []) if query else []
        fallback_query = query_for(row, include_year=False)
        if not raw_candidates and fallback_query:
            raw_candidates = results.get(fallback_query, [])
        errors = [candidate for candidate in raw_candidates if "error" in candidate]
        candidates = [candidate for candidate in raw_candidates if "mms_id" in candidate]
        match = classify(row, candidates)
        supplied_mms_id = str(row.get("nli_mms_id") or "")
        supplied_candidate = next(
            (candidate for candidate in match["candidates"] if str(candidate["mms_id"]) == supplied_mms_id),
            None,
        )
        if supplied_candidate:
            match["candidates"] = [
                supplied_candidate,
                *(candidate for candidate in match["candidates"] if candidate is not supplied_candidate),
            ]
            match["status"] = "accepted"
            match["accepted_mms_id"] = supplied_mms_id
            match["acceptance_basis"] = "source_provided_mms_id"
        if candidates and fallback_query and fallback_query != query and not results.get(query or ""):
            match["fallback_query"] = fallback_query
        if errors:
            match["status"] = "search_error"
            match["errors"] = errors
        match["print_id"] = row["print_id"]
        matches.append(match)
        for candidate in candidates:
            marc_records[str(candidate["mms_id"])] = candidate

    output = {
        "schema_version": "0.1.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "service": "NLI Alma SRU",
            "base_url": nli_sru.SRU_BASE_URL,
            "record_schema": "marcxml",
            "policy": "automatic acceptance requires anchored title and year evidence, score >= 0.85, and margin >= 0.12",
        },
        "fallback_query_count": len(fallback_queries),
        "matches": matches,
        "candidate_marc_records": list(marc_records.values()),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for match in matches:
        counts[str(match["status"])] = counts.get(str(match["status"]), 0) + 1
    print(json.dumps({"queries": len(queries), "fallback_queries": len(fallback_queries), "unique_marc_records": len(marc_records), "statuses": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
