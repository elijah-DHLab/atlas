# Midrashic occurrences dataset

This is the production data-build track. The existing map/API under `apps/`,
`packages/atlas`, and `data/generated/atlas` remains the geographic proof of
concept; it is not an input to this pipeline.

See [the technical account](../../docs/midrash-occurrences-data-build.md) for
the complete source-to-output lineage, matching rules, counts, and limitations
of the current first-pass build.

The pipeline preserves three layers:

1. source rows from the print and manuscript workbooks;
2. RDF-controlled composition identities and labels;
3. explicit source-to-work assertions, including unresolved and uncertain
   assertions in a review queue.

No fuzzy match becomes an accepted relationship. A match is automatic only
when a source label is an unambiguous RDF label/alias. A composition found only
inside a print citation is emitted as an inferred match and stays in review
unless a provenance-bearing human decision explicitly confirms it.

Run from the repository root:

```bash
python3 pipelines/midrash_occurrences/build_dataset.py \
  --rdf data/source/midrash-v5.jsonld \
  --prints-xlsx /path/to/mayim_all_categories.xlsx \
  --manuscripts-xlsx /path/to/רישום\ מדרשים.xlsx \
  --print-work-decisions data/source/print_work_decisions.json \
  --print-corrections data/source/print_source_corrections.json \
  --output-dir data/derived/occurrences
```

`print_source_corrections.json` preserves Daniel Caine's correction text and
applies only definite changes. Duplicates remain as source evidence with
`duplicate_of` and `canonical_active=false`; unresolved scholarly and policy
questions are exported separately. The manifest points to
`data/source/daniel_caine_corrections_email.md`, which preserves the complete
original email verbatim under the source label `Daniel Caine Corrections`.

The importer uses only the Python standard library. It can read the Google
Sheets fallbacks embedded in the print workbook, so the broken Excel
`DUMMYFUNCTION` cells do not become `#NAME?` values in the dataset.

Confirmed human print-to-work mappings live in
`data/source/print_work_decisions.json`. They are validated against the RDF and
applied after automatic matching, with decision provenance retained on each
affected print row.

Search the NLI catalog for edition-record candidates after building:

```bash
python3 pipelines/midrash_occurrences/nli_print_search.py \
  --dataset data/derived/occurrences/dataset.json \
  --output data/derived/occurrences/nli_print_matches.json
```

Candidate MARC is preserved in the output. A single MMS ID is accepted only
when the title/year/citation score clears a conservative threshold and is
separated from the next candidate; all other candidates remain review items.

Retrieve the manuscript MARC records by their supplied MMS IDs and follow
their parent links:

```bash
python3 tools/nli/nli_sru.py \
  --csv data/derived/occurrences/manuscripts.csv \
  --csv-column mms_id \
  --related parents \
  --output data/derived/occurrences/nli_manuscript_marc.json
```

The raw SRU responses are cached under `data/raw/nli_sru`. Repeated source rows
with the same MMS ID are requested only once. Rows without a valid numeric MMS
ID remain in the review dataset but cannot be retrieved from NLI.

After manuscript retrieval and print review, expand accepted records to their
parent and sibling MARC families:

```bash
python3 pipelines/midrash_occurrences/nli_related_export.py \
  --manuscript-marc data/derived/occurrences/nli_manuscript_marc.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --print-decisions data/source/print_nli_decisions.json \
  --output data/derived/occurrences/nli_related_marc.json
```

Finally, assemble the source mappings and NLI results into the enriched JSON
and CSV review dataset:

```bash
python3 pipelines/midrash_occurrences/assemble_dataset.py \
  --dataset data/derived/occurrences/dataset.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --related-marc data/derived/occurrences/nli_related_marc.json \
  --print-decisions data/source/print_nli_decisions.json \
  --output-dir data/derived/occurrences
```

Build the editable print review tables:

```bash
python3 pipelines/midrash_occurrences/recommend_print_nli_decisions.py \
  --dataset data/derived/occurrences/dataset_enriched.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --decisions data/source/print_nli_decisions.json

python3 pipelines/midrash_occurrences/build_print_review.py \
  --dataset data/derived/occurrences/dataset_enriched.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --review-decisions data/source/print_nli_decisions.json \
  --output-dir data/derived/occurrences
```

The recommendation pass preserves existing human decisions and fills every
remaining row as reviewed by `Codex`, with `reviewer_type=ai`. Automatic
acceptances remain resolved. Other candidates resolve only when a
citation-aware score is at least 0.55 and leads the next candidate by at least
0.07 (or is the only candidate). Weak, tied, or missing evidence becomes
`needs_research`, without asserting a preferred MMS ID.

`print_nli_review.csv` contains one row per print. Its review decision fields
are `preferred_mms_id`, `preferred_record_level`, `parent_mms_id`,
`volume_mms_ids`, `digital_mms_ids`, `selection_reason`, `review_status`,
`reviewer`, `reviewer_type`, `review_method`, and `reviewed_at`. A multivolume edition keeps one preferred record
while retaining parent, volume, and digital-record identifiers separately.
`print_nli_candidates.csv` contains every candidate and accepts the decisions
`preferred`, `include`, `reject`, and `needs_research`.
Confirmed decisions collected during review are stored in
`data/source/print_nli_decisions.json`, so rebuilding these tables or the
workbook preserves them.

The workbook builder uses `@oai/artifact-tool` and writes a guided Excel review
interface from `dataset_enriched.json` and `print_nli_review.json`:

```bash
node pipelines/midrash_occurrences/build_review_workbook.mjs \
  data/derived/occurrences/dataset_enriched.json \
  data/derived/occurrences/print_nli_review.json \
  outputs/midrash_occurrences_review.xlsx \
  /tmp/midrash-atlas-review-previews
```

Text is intentionally deferred in this pass. The supplied print rows do not
contain stable text identifiers, and NLI MARC/digital-service links primarily
identify catalog records and page images. Adding full text therefore requires
a separate version-level mapping and rights/provenance policy rather than a
low-cost field extraction.
