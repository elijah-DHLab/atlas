# Repository tracks

The repository now has two explicit tracks.

## Production data build

- `pipelines/midrash_occurrences`: RDF-anchored print/manuscript ingestion,
  normalization, matching, and human-review outputs.
- `tools/nli`: reusable NLI Alma SRU/MARC acquisition.
- `data/source`: project-owned authorities and source exports.
- `data/raw`: immutable upstream responses.
- `data/derived/occurrences`: deterministic occurrence dataset and review
  tables.

## Geographic proof of concept

- `apps/api` and `apps/web`: PoC command, API, and interface.
- `packages/atlas`, `packages/gazetteer`, `packages/llm`, and
  `packages/provenance`: reusable packages first developed for the PoC.
- `data/generated/atlas`: PoC-facing exports.
- `docs/poc-architecture.md` and the feature/location documents: PoC design
  record.

The PoC paths remain in place so its commands and history keep working. New
production datasets do not depend on the PoC export schema.
