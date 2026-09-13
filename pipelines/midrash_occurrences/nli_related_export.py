#!/usr/bin/env python3
"""Expand accepted NLI records to their parent and sibling MARC families."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "tools" / "nli"))
import nli_sru  # noqa: E402


def chunks(values: list[str], size: int) -> list[list[str]]:
    return [values[start : start + size] for start in range(0, len(values), size)]


def fetch_parents(parent_ids: list[str], cache_dir: Path, timeout: float) -> list[dict]:
    output: list[dict] = []
    for batch in chunks(parent_ids, 40):
        for record in nli_sru.fetch_records(batch, cache_dir, timeout=timeout):
            output.append(nli_sru.normalize_record(record))
    return output


def fetch_siblings(
    parent_ids: list[str], cache_dir: Path, timeout: float, workers: int
) -> tuple[list[dict], list[dict[str, str]]]:
    output: dict[str, dict] = {}
    errors: list[dict[str, str]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(nli_sru.fetch_children, parent_id, cache_dir, timeout): parent_id
            for parent_id in parent_ids
        }
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            parent_id = futures[future]
            try:
                for record in future.result():
                    output[record.mms_id] = nli_sru.normalize_record(record)
            except Exception as exc:
                errors.append({"parent_mms_id": parent_id, "error": str(exc)})
            if index % 20 == 0 or index == len(parent_ids):
                print(f"sibling families completed={index}/{len(parent_ids)}", file=sys.stderr)
    return list(output.values()), errors


def role_map(
    requested: set[str], parents: set[str], records: dict[str, dict]
) -> dict[str, list[str]]:
    roles: dict[str, list[str]] = {}
    for mms_id in records:
        record_roles: list[str] = []
        if mms_id in requested:
            record_roles.append("requested")
        if mms_id in parents:
            record_roles.append("parent")
        if mms_id not in requested and any(
            parent_id in parents for parent_id in records[mms_id].get("parent_mms_ids", [])
        ):
            record_roles.append("sibling")
        roles[mms_id] = record_roles or ["related"]
    return roles


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manuscript-marc", type=Path, required=True)
    parser.add_argument("--print-matches", type=Path, required=True)
    parser.add_argument("--print-decisions", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, default=Path("data/raw/nli_sru"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manuscript_document = json.loads(args.manuscript_marc.read_text(encoding="utf-8"))
    manuscript_requested = set(manuscript_document["requested_mms_ids"])
    manuscript_records = {record["mms_id"]: record for record in manuscript_document["records"]}
    manuscript_parent_ids = {
        parent_id
        for mms_id in manuscript_requested
        for parent_id in manuscript_records.get(mms_id, {}).get("parent_mms_ids", [])
    }
    manuscript_siblings, manuscript_errors = fetch_siblings(
        sorted(manuscript_parent_ids), args.cache_dir, args.timeout, args.workers
    )
    for record in manuscript_siblings:
        manuscript_records.setdefault(record["mms_id"], record)

    print_document = json.loads(args.print_matches.read_text(encoding="utf-8"))
    decision_document = json.loads(args.print_decisions.read_text(encoding="utf-8"))
    resolved = [decision for decision in decision_document["decisions"] if decision.get("review_status") == "resolved"]
    print_requested = {
        str(mms_id)
        for decision in resolved
        for mms_id in [
            decision.get("preferred_mms_id"), decision.get("parent_mms_id"),
            *decision.get("volume_mms_ids", []), *decision.get("digital_mms_ids", []),
            *(item.get("mms_id") for item in decision.get("candidate_decisions", []) if item.get("decision") == "include"),
        ]
        if mms_id
    }
    candidate_by_id = {
        str(record["mms_id"]): record for record in print_document["candidate_marc_records"]
    }
    print_records = {
        mms_id: candidate_by_id[mms_id]
        for mms_id in print_requested
        if mms_id in candidate_by_id
    }
    # A reviewed decision is authoritative even when its selected record was
    # not returned by the latest broad candidate search (parents and included
    # family members are common examples). Retrieve every such MMS ID exactly
    # rather than silently omitting it from the export.
    missing_print_requested = sorted(print_requested - set(print_records))
    for record in fetch_parents(missing_print_requested, args.cache_dir, args.timeout):
        print_records[record["mms_id"]] = record
    unresolved_print_requested = sorted(print_requested - set(print_records))
    if unresolved_print_requested:
        raise ValueError(
            "selected print MMS IDs were not found: "
            + ", ".join(unresolved_print_requested)
        )
    print_parent_ids = {
        parent_id
        for record in print_records.values()
        for parent_id in record.get("parent_mms_ids", [])
    }
    missing_print_parents = sorted(print_parent_ids - set(print_records))
    for record in fetch_parents(missing_print_parents, args.cache_dir, args.timeout):
        print_records[record["mms_id"]] = record
    print_siblings, print_errors = fetch_siblings(
        sorted(print_parent_ids), args.cache_dir, args.timeout, args.workers
    )
    for record in print_siblings:
        print_records.setdefault(record["mms_id"], record)

    output = {
        "schema_version": "0.1.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "service": "NLI Alma SRU",
            "base_url": nli_sru.SRU_BASE_URL,
            "record_schema": "marcxml",
        },
        "manuscripts": {
            "requested_mms_ids": sorted(manuscript_requested),
            "parent_mms_ids": sorted(manuscript_parent_ids),
            "record_roles": role_map(manuscript_requested, manuscript_parent_ids, manuscript_records),
            "records": list(manuscript_records.values()),
            "errors": manuscript_document.get("errors", []) + manuscript_errors,
        },
        "prints": {
            "accepted_mms_ids": sorted(print_requested),
            "parent_mms_ids": sorted(print_parent_ids),
            "record_roles": role_map(print_requested, print_parent_ids, print_records),
            "records": list(print_records.values()),
            "errors": print_errors,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "manuscript_requested": len(manuscript_requested),
        "manuscript_parents": len(manuscript_parent_ids),
        "manuscript_family_records": len(manuscript_records),
        "print_accepted": len(print_requested),
        "print_parents": len(print_parent_ids),
        "print_family_records": len(print_records),
        "errors": len(manuscript_errors) + len(print_errors),
    }, ensure_ascii=False))
    return 0 if not manuscript_errors and not print_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
