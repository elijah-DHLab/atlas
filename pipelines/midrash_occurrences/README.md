# Midrash occurrence metadata pipeline

This directory builds the production metadata dataset for printed and
manuscript occurrences of midrashic works. The map/API under `apps/`,
`packages/atlas`, and `data/generated/atlas` is the earlier geographic proof of
concept and is not an input to this pipeline.

For objectives, design decisions, field maps, result counts, and the scholarly
question handoffs, see
[`docs/midrash-occurrences-data-build.md`](../../docs/midrash-occurrences-data-build.md).

## Published results

Only the following derived files are project deliverables:

| File | Purpose |
| --- | --- |
| `prints.csv` | Source-preserving print rows, corrections, canonical duplicate links, and reviewed NLI result |
| `print_work_assertions.csv` | Evidence-preserving many-to-many print-to-RDF-work claims |
| `manuscripts.csv` | Retained manuscript rows with validated MMS IDs and NLI metadata |
| `manuscript_work_assertions.csv` | Recognized manuscript-to-RDF-work claims |
| `marc_relationships.csv` | Flat requested/parent/sibling/related record index |
| `marc_records.json` | Complete MARC families for manuscripts and resolved prints |
| `summary.json` | Machine-readable build counts |

They are written under `data/derived/occurrences/`. Large search joins and
workbook inputs go under the ignored `data/derived/occurrences/_work/`
directory. The review workbook is generated under the ignored `outputs/`
directory; neither is a parallel source of truth.

## Authority and evidence rules

- Noam Kashi's RDF v5 is authoritative for work identity, Hebrew labels,
  aliases, codes, and work-level NLI authority identifiers.
- Curated exclusions remove entities that have been determined to be
  bibliographic collections rather than works from the effective projection;
  the imported RDF remains preserved as evidence.
- The two source workbooks remain evidence: corrections create effective
  values without overwriting the original cell values.
- Automatic work matching is accepted only for one unambiguous normalized RDF
  label or alias. Human-confirmed mappings live in decision manifests.
- NLI parent, volume, analytic-child, and digital records remain distinct.
- Published CSVs and the review workbook use the `NNL_ALEPH` prefix on NLI
  identifiers so Excel cannot truncate their 18-digit values. Internal JSON
  retains digit-only MMS IDs, and the retrieval CLI accepts either form.
- Uncertain or competing assertions remain reviewable rather than being
  collapsed into one unsupported truth.
- `source_print_type` preserves the source classification; `print_type` is the
  effective classification after curated corrections. Neither has duplicate
  semantics. `duplicate_of` is the sole canonical duplicate relationship.
- Print/work relationships live only in `print_work_assertions.csv`; a print
  may have zero, one, or several work assertions.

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
