# Midrash occurrence metadata pipeline

This directory builds the production metadata dataset for printed and
manuscript occurrences of midrashic works. The map/API under `apps/`,
`packages/atlas`, and `data/generated/atlas` is the earlier geographic proof of
concept and is not an input to this pipeline.

For objectives, design decisions, field maps, result counts, and the scholarly
question handoffs, see
[`docs/midrash-occurrences-data-build.md`](../../docs/midrash-occurrences-data-build.md).

## Definitive results

The human-readable final projection is written under
`data/derived/occurrences/` and contains exactly four authoritative CSV files:

| File | Purpose |
| --- | --- |
| `prints.csv` | One canonical print occurrence with final project values and selected NLI MARC metadata |
| `prints_associations.csv` | Deduplicated print-to-RDF-work relationships |
| `mss.csv` | One row per unique manuscript MMS ID with final project values and NLI MARC metadata |
| `mss_associations.csv` | Deduplicated manuscript-to-RDF-work relationships |

Repeated values use comma-separated human-readable text. The CSV writer quotes
cells containing commas. The projection excludes source/correction/reviewer
history, print duplicate rows, and manuscript source-row duplication. Of the 24
repeated manuscript MMS groups, major-register rows take precedence over minor
register rows; a populated project ID then takes precedence within one register.

`nli_digital_objects` renders each MARC 907 occurrence as one grouped,
human-readable description. Properties inside an object are comma-separated;
multiple objects are separated by semicolons. For example:

```text
Midrash Rabbah (digitized book, 124 images, public, OCR: yes, loaded 2024-11-01); Microfilm copy (microfilm, 238 images, public, OCR: no, loaded 2021-01-25)
```

The conversion uses MARC 907 `$e` for the label, `$g` for media type, `$i` for
image count, `$k` for access, `$o` to detect ALTO OCR, and `$h` for the load
date. It omits raw derivative-format names and the internal sample filename in
`$n`. Duplicate 907 objects are suppressed by representation ID (`$c`).

`nli_extracted_at_epoch` is populated only by a fresh NLI response. Cached
responses without a recorded retrieval time do not receive an inferred time.

Build the final projection from fresh NLI snapshots with:

```bash
python3 tools/nli/nli_sru.py \
  --csv data/derived/occurrences/prints.csv \
  --csv-column nli_mms_id \
  --related none \
  --cache-dir /path/to/new-empty-print-cache \
  --output data/derived/occurrences/_work/definitive_print_nli_snapshot.json

python3 tools/nli/nli_sru.py \
  --csv data/derived/occurrences/mss.csv \
  --csv-column nli_mms_id \
  --related none \
  --cache-dir /path/to/new-empty-manuscript-cache \
  --output data/derived/occurrences/_work/definitive_manuscript_nli_snapshot.json

python3 pipelines/midrash_occurrences/build_definitive_csvs.py \
  --print-nli-snapshot data/derived/occurrences/_work/definitive_print_nli_snapshot.json \
  --manuscript-nli-snapshot data/derived/occurrences/_work/definitive_manuscript_nli_snapshot.json
```

The concise manager-facing references are `DATA_MODEL.md` and `OPEN_ITEMS.md`
in the same directory. Source workbooks, decision manifests, cached MARC, and
the ignored `_work/` directory remain reproducibility evidence, not parallel
CSV sources of truth.

## Authority and evidence rules

- Noam Kashi's RDF v5 is authoritative for work identity, Hebrew labels,
  aliases, codes, and work-level NLI authority identifiers.
- Curated exclusions remove entities that have been determined to be
  bibliographic collections rather than works from the effective projection;
  the imported RDF remains preserved as evidence.
- The two source workbooks and decision manifests remain audit evidence. The
  four definitive CSVs contain only current effective values.
- Automatic work matching is accepted only for one unambiguous normalized RDF
  label or alias. Human-confirmed mappings live in decision manifests.
- NLI parent, volume, analytic-child, and digital records remain distinct.
- Published CSVs and the review workbook use the `NNL_ALEPH` prefix on NLI
  identifiers so Excel cannot truncate their 18-digit values. Internal JSON
  retains digit-only MMS IDs, and the retrieval CLI accepts either form.
- Uncertain or competing assertions remain reviewable rather than being
  collapsed into one unsupported truth.
- Duplicate evidence rows never appear in the definitive CSVs.
- Print/work and manuscript/work relationships live only in their respective
  association CSVs.

## Rebuild

Run from the repository root. Replace the two workbook paths with local copies
of the project inputs.

```bash
python3 pipelines/midrash_occurrences/build_dataset.py \
  --rdf data/source/midrash-v5.jsonld \
  --rdf-work-exclusions data/source/rdf_work_exclusions.json \
  --prints-xlsx /path/to/mayim_all_categories.xlsx \
  --manuscripts-xlsx /path/to/רישום\ מדרשים.xlsx \
  --print-work-decisions data/source/print_work_decisions.json \
  --print-corrections data/source/print_source_corrections.json \
  --manuscript-corrections data/source/manuscript_source_corrections.json \
  --output-dir data/derived/occurrences/_work

python3 pipelines/midrash_occurrences/nli_print_search.py \
  --dataset data/derived/occurrences/_work/dataset.json \
  --output data/derived/occurrences/_work/nli_print_matches.json

python3 pipelines/midrash_occurrences/nli_print_deep_search.py \
  --dataset data/derived/occurrences/_work/dataset.json \
  --matches data/derived/occurrences/_work/nli_print_matches.json \
  --decisions data/source/print_nli_decisions.json \
  --catalogue-verifications data/source/print_nli_catalogue_verifications.json \
  --output data/derived/occurrences/_work/nli_print_matches.json

python3 pipelines/midrash_occurrences/recommend_print_nli_decisions.py \
  --dataset data/derived/occurrences/_work/dataset.json \
  --print-matches data/derived/occurrences/_work/nli_print_matches.json \
  --decisions data/source/print_nli_decisions.json \
  --catalogue-verifications data/source/print_nli_catalogue_verifications.json

python3 tools/nli/nli_sru.py \
  --csv data/derived/occurrences/_work/manuscripts.csv \
  --csv-column mms_id \
  --related parents \
  --output data/derived/occurrences/_work/nli_manuscript_marc.json

python3 pipelines/midrash_occurrences/nli_related_export.py \
  --manuscript-marc data/derived/occurrences/_work/nli_manuscript_marc.json \
  --print-matches data/derived/occurrences/_work/nli_print_matches.json \
  --print-decisions data/source/print_nli_decisions.json \
  --output data/derived/occurrences/marc_records.json

python3 pipelines/midrash_occurrences/assemble_dataset.py \
  --dataset data/derived/occurrences/_work/dataset.json \
  --print-matches data/derived/occurrences/_work/nli_print_matches.json \
  --related-marc data/derived/occurrences/marc_records.json \
  --print-decisions data/source/print_nli_decisions.json \
  --print-corrections data/source/print_source_corrections.json \
  --work-dir data/derived/occurrences/_work \
  --published-dir data/derived/occurrences

python3 pipelines/midrash_occurrences/build_print_review.py \
  --dataset data/derived/occurrences/_work/dataset_enriched.json \
  --print-matches data/derived/occurrences/_work/nli_print_matches.json \
  --review-decisions data/source/print_nli_decisions.json \
  --output-dir data/derived/occurrences/_work
```

The first print search is conservative. The deep pass adds bounded
creator/citation searches for unresolved rows while retaining the SRU
responses under `data/raw`. `recommend_print_nli_decisions.py` preserves
existing resolved decisions, applies explicit catalogue verifications, and
marks weak or tied evidence `needs_research` without asserting a preferred MMS
ID.

The manuscript retrieval is exact by source MMS ID. `nli_related_export.py`
then follows `773 $w` parent links and accepts a sibling only when the sibling's
own `773 $w` points back to the discovered parent.

## Review workbook

After the rebuild, create the optional workbook from the two working JSON
files:

```bash
node pipelines/midrash_occurrences/build_review_workbook.mjs \
  data/derived/occurrences/_work/dataset_enriched.json \
  data/derived/occurrences/_work/print_nli_review.json \
  outputs/midrash_occurrences_review.xlsx \
  /tmp/midrash-atlas-review-previews
```

The workbook is an interface over the committed decision manifests and
published results. Editing it alone does not alter the dataset.

## Tests

```bash
python3 -m unittest pipelines.midrash_occurrences.test_pipeline
```

Raw NLI responses are cached, so a repeat build normally avoids network calls.
Full text is intentionally outside this phase: the sources do not provide a
uniform, version-level path from every occurrence to reusable text.
