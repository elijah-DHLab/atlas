# Midrash occurrences dataset: technical account of the first-pass build

## 1. Scope and status

This document describes the production-oriented data build created from Noam
Kashi's RDF, the print-edition spreadsheet, and the manuscript-registration
spreadsheet. The current build was regenerated on 13 September 2026 after the
first three human print-work decisions and Daniel Caine's print-list
corrections were recorded.

The result is a deterministic ingestion, matching, MARC-retrieval, and review
pipeline. It is not yet the completed scholarly dataset. The pipeline accepts
only narrowly defined automatic matches and preserves unresolved cases in a
review queue instead of selecting a single answer without sufficient evidence.

Current overall results:

| Area | Result |
| --- | ---: |
| RDF `mdr:Hibbur` works loaded | 159 |
| Print source rows | 317 |
| Active canonical print occurrences | 307 |
| Preserved duplicate source rows | 10 |
| Prints assigned an RDF work | 244 |
| Active prints without an RDF work assignment | 68 |
| Automatically accepted print-to-NLI rows | 27 |
| Print rows whose NLI candidates require review | 245 |
| Print rows with no NLI candidate | 35 |
| Preserved duplicate rows skipped by NLI search | 10 |
| Unique print candidate MARC records retained | 867 |
| Reviewed/resolved print rows | 148 |
| Reviewed rows still needing research | 169 |
| Manuscript source rows | 399 |
| Unique valid manuscript MMS IDs | 372 |
| Manuscript rows with a retrieved NLI record | 395 |
| RDF-linked manuscript/work assertions | 464 |
| Total review items | 495 |
| Manuscript-family MARC records | 1,515 |
| Reviewed print-family MARC records | 168 |

The immediate next phase is print review: resolve the incomplete RDF work
assignments, define the preferred NLI record level, and review the unresolved
NLI candidates before treating the print list or its MARC family export as
complete.

## 2. Repository organization

The repository now has two logical tracks. Existing PoC paths were not moved,
so their commands and history remain valid.

| Track | Paths | Role |
| --- | --- | --- |
| Production occurrence dataset | `pipelines/midrash_occurrences` | Spreadsheet ingestion, RDF matching, NLI print search, related-record export, final assembly |
| Reusable NLI acquisition | `tools/nli` | Public Alma SRU queries, MARCXML parsing, normalization, and caching |
| Production data | `data/source`, `data/raw`, `data/derived/occurrences` | Authorities and project inputs, immutable upstream responses, deterministic outputs |
| Geographic PoC | `apps/api`, `apps/web`, `packages/atlas`, `packages/gazetteer`, `data/generated/atlas` | Existing map/API/frontend proof of concept |

The production occurrence dataset does not depend on the geographic PoC export
schema.

## 3. Sources and provenance

| Role | Source | SHA-256 used for this run |
| --- | --- | --- |
| Work authority | `data/source/midrash-v5.jsonld` | `b516aa63773e1a14e0df058808b17d21b60d23609b19f79a8617bd1cd125b4a0` |
| Print occurrences | `mayim_all_categories.xlsx`, sheet `רשימת דפוסים` | `9adb8f3a42e1976cd8ce8fd4a6910891e5cda25bebe0c800d9af7ce192c59913` |
| Manuscript occurrences | `רישום מדרשים.xlsx`, sheets `Midrash Mss` and `Minor Mss` | `9fd8392007d8c9a24028aedc94bdf377588d898b4bc2d11db1ff563ca4a992d0` |
| Human print-work decisions | `data/source/print_work_decisions.json` | `231463237e668452b90d5e2ed17c5eaf4a1260211f390ac4036813323ddbc14b` |
| Print corrections | `data/source/print_source_corrections.json` and `data/source/daniel_caine_corrections_email.md` | Recorded as `Daniel Caine Corrections`; complete original email preserved verbatim |
| MARC metadata | NLI Alma SRU, MARCXML | Raw responses cached locally |

The RDF source URL is
<https://kashi-noam.github.io/midrash-rdf-v5/rdf/midrash-v5.jsonld>. The NLI
SRU endpoint is
<https://nli.alma.exlibrisgroup.com/view/sru/972NNL_INST>.

The source checksums are written into `dataset.json` and
`dataset_enriched.json`, allowing a generated dataset to be associated with
the exact source files from which it was built.

## 4. Identifier model

The pipeline keeps work identities separate from bibliographic identities.

| Identifier | Example | Meaning |
| --- | --- | --- |
| RDF work code | `1.3:1:1.0` | Project classification code for the abstract work |
| RDF URI | `mdr:Hibbur_VayikraRabbah` | RDF entity representing the abstract work |
| NLI authority ID | `987007286638505171` | NLI authority identity associated with the work/name |
| NLI MMS ID | `997009537844705171` | Particular NLI bibliographic, volume, manuscript, or analytic record |

For example, `ויקרא רבה` is an abstract work represented by an RDF URI and
work code. The Margulies print edition and a manuscript containing the work are
separate occurrences, each of which may be described by one or more NLI MARC
records.

## 5. Stage 1: reading the Excel sources

The importer in `pipelines/midrash_occurrences/xlsx_source.py` reads XLSX files
directly as ZIP/XML using the Python standard library.

This was necessary because the print workbook was exported from Google Sheets
and contains formulas such as:

```text
IFERROR(__xludf.DUMMYFUNCTION(...), "ויקרא רבה")
```

Excel cannot evaluate the Google Sheets expression and may display `#NAME?`,
but the last known source value is embedded as the final `IFERROR` argument.
`formula_fallback()` extracts that quoted value. This is used particularly for
the print citation and work-name columns.

General source-value handling is deliberately limited:

- Text values are converted to strings and stripped of leading/trailing
  whitespace.
- Years are retained only when the XLSX value is an integer.
- MMS identifiers are retained only when their normalized value contains only
  digits; numeric Excel cells are converted to integer strings.
- Original display text is preserved separately from the normalized value used
  for matching.
- The importer does not recalculate arbitrary Google Sheets formulas.

## 6. Stage 2: RDF work dictionary

`pipelines/midrash_occurrences/rdf_authority.py` loads the JSON-LD graph and
selects every node whose `@type` is `mdr:Hibbur`. For each of the 159 works it
constructs a `Work` record containing:

| Field | RDF derivation |
| --- | --- |
| `uri` | The `mdr:Hibbur` node's `@id` |
| `code` | `dcterms:identifier` |
| `label_he` | First Hebrew `rdfs:label` on the work node; used as the canonical display name |
| `label_en` | First English `rdfs:label` on the work node |
| `aliases_he` | Hebrew work labels plus Hebrew labels on linked `mdr:hasCatalogEntry` nodes |
| `nli_authority_ids` | Identifiers reached through `mdr:hasMazal` whose `bf:source` is `mdr:Auth_NLI` |

### 6.1 RDF label normalization

`normalize_label()` applies Unicode NFKD normalization and then:

1. Removes combining marks, including Hebrew diacritics.
2. Converts Hebrew maqaf to `-`.
3. Converts Hebrew geresh/gershayim to ordinary apostrophe/quotation marks.
4. Replaces spaces, hyphens, dashes, colons, semicolons, commas, periods,
   slashes, brackets, braces, and quotation marks with a single space.
5. Collapses repeated whitespace.
6. Applies Unicode case-folding.

This normalization permits punctuation and spacing variation. It does not use
edit-distance or semantic fuzzy matching to create RDF relationships.

The authority exposes two matching operations:

- `exact(label)`: return all works whose normalized Hebrew alias equals the
  normalized input.
- `contained(text)`: find RDF aliases as complete normalized phrases inside
  free text, preferring longer aliases and suppressing redundant shorter
  matches.

## 7. Stage 3: print ingestion and RDF matching

`build_dataset.py` reads the 317 nonempty rows in `רשימת דפוסים`, preserves
source values, and assigns RDF work data where the matching rules permit it.

### 7.1 Original print workbook to data model

| Original column | Original heading | Base dataset field | Handling |
| --- | --- | --- | --- |
| A | `דפוס` | `citation` | Google Sheets fallback recovered where needed; text trimmed |
| B | `סוג דפוס` | `print_type` | Source value, trimmed |
| C | `יצירה` | `source_work_label` | Original source label preserved; normalized copy used for RDF matching |
| D | `קוד יצירה` | — | Not preserved; authoritative RDF code is written separately as `work_code` |
| E | `place` | `place` | Source text, trimmed |
| F | `year` | `year` | Retained only as an integer year |
| G | `digital editions` | `digital_editions` | Source text, trimmed |
| H | `NLI-ID` | initially `nli_mms_id` | Accepted only as a digit-only identifier; all source cells were empty in this run |
| I | `NLI-Scanned text` | `nli_scanned_text` | Source text, trimmed |
| J | `Sefaria JSON Name` | `sefaria_json_name` | Source text, trimmed |
| K | `Sefaria JSON - LINK` | `sefaria_json_link` | Source text, trimmed |

Every row also receives a generated `print_id` such as `print:14` and retains
its original Excel row number in `source_row`.

### 7.2 Daniel Caine correction layer

The original workbook is not overwritten. Before RDF matching and NLI search,
the importer applies only entries whose status is `applied` in
`data/source/print_source_corrections.json`. Each affected row retains
`source_correction_id`, `source_correction_label`, and
`source_correction_text`. The source label is exactly
`Daniel Caine Corrections`, and the complete email is preserved verbatim in
`data/source/daniel_caine_corrections_email.md`.

This pass applies 27 structured row corrections: definite year/place/work-label
or citation fixes, plus 10 explicit duplicate links. A duplicate remains in the
dataset with `duplicate_of=<canonical source row>` and
`canonical_active=false`; it is not searched again or counted as an unresolved
canonical occurrence. Eight unresolved question groups are exported to
`print_correction_questions.csv` and the workbook's `Open Questions` sheet.
They do not silently change data. For example, the proposed 1813 correction for
row 280 was not applied because the cited Hebrew year תרנ"ג corresponds to
1893; the contradiction is preserved for review.

### 7.3 Print work-selection algorithm

`choose_print_work()` first computes the automatic result:

1. Normalize original source column C and look it up with `Authority.exact()`.
2. If exactly one RDF work matches, select it as `exact_rdf_alias`.
3. Otherwise, search the citation in source column A with
   `Authority.contained()`.
4. If the citation contains exactly one RDF work, select it provisionally as
   `inferred_from_print_citation` and create a review item.
5. If the source label or citation yields multiple possible works, select none
   and record `ambiguous`, including the candidate RDF URIs.
6. If neither source label nor citation yields a work, select none and record
   `unmatched`.

The importer then applies the structured human decisions in
`data/source/print_work_decisions.json`. A decision may target either a stable
source-row/citation pair or a normalized source-work label. Each selected URI
is validated against the loaded RDF authority. The automatic result remains in
`automatic_work_match_method`; the final method and decision provenance are
stored in `work_match_method`, `work_decision_id`, `work_decided_by`,
`work_decided_at`, and `work_decision_note`. Thus a human correction does not
erase the earlier automatic evidence.

`exact_rdf_alias` can match any Hebrew alias extracted from the RDF, not only
the canonical `rdfs:label`. Once selected, the output uses the work's canonical
Hebrew label and RDF code.

### 7.4 Print RDF results

| Match method | Rows | Result |
| --- | ---: | --- |
| `exact_rdf_alias` | 240 | RDF work assigned automatically |
| `human_confirmed_label_mapping` | 2 | Human-confirmed label decision; RDF work assigned |
| `human_confirmed_inferred_mapping` | 2 | Citation inference confirmed by Mia; RDF work assigned |
| `ambiguous` | 13 | No RDF work assigned |
| `unmatched` | 60 | No RDF work assigned |
| **Total** | **317** | **244 assigned; 73 unresolved** |

The two originally citation-inferred rows were confirmed by Mia on 13
September 2026:

| Source row | Original work label | Citation evidence | Assigned work |
| ---: | --- | --- | --- |
| 145 | blank | `מדרש דברים רבה, מהד' ש' ליברמן...` | `דברים רבה` (`mdr:Hibbur_DeuteronomyRabbah`) |
| 222 | `ספרי אסופות של מדרשים` | `ש"א ורטהימר, בתי מדרשות...` | `בתי מדרשות` (`mdr:Hibbur_BateiMidrashot`) |

Mia also confirmed that the source label `ספרי זוטא דברים` maps to the RDF
canonical work `דברים זוטא` (`mdr:Hibbur_DeuteronomyZuta`, code `2:1.5`). This
decision applies to source rows 10 and 125.

The 13 ambiguous rows all use `ספרי אסופות של מדרשים`. That alias is
associated with both `mdr:Hibbur_BateiMidrashot` and
`mdr:Hibbur_OtzarHamidrashim`. Row 222 is the exception because its citation
contains the more specific alias `בתי מדרשות`.

The 60 still-unmatched rows consist of seven unique source labels:

| Original source column C | Rows |
| --- | ---: |
| `מכילתא דרבי ישמעאל` | 14 |
| `מכילתא דרבי שמעון בר יוחאי` | 5 |
| `מכילתא דברים` | 2 |
| `ספרא - תורת כהנים` | 11 |
| `ספרי במדבר` | 11 |
| `ספרי דברים` | 12 |
| `ספרי זוטא במדבר` | 5 |
| **Total** | **60** |

### 7.4 Open questions for Eliezer

For each remaining unmatched label, Eliezer should choose one of these four
outcomes and, for options 1 or 3, supply the intended RDF URI:

1. It is an existing RDF work under another name.
2. It is missing from the RDF and should be added as a new work.
3. It should map to a broader or otherwise different existing RDF entity.
4. It should intentionally remain unresolved in this dataset.

| Source label | Affected rows | Eliezer's choice (1–4) | RDF URI or note |
| --- | ---: | --- | --- |
| `מכילתא דרבי ישמעאל` | 14 |  |  |
| `מכילתא דרבי שמעון בר יוחאי` | 5 |  |  |
| `מכילתא דברים` | 2 |  |  |
| `ספרא - תורת כהנים` | 11 |  |  |
| `ספרי במדבר` | 11 |  |  |
| `ספרי דברים` | 12 |  |  |
| `ספרי זוטא במדבר` | 5 |  |  |

The same choice is required separately for each unresolved collection row;
the shared label alone is insufficient to decide whether the citation denotes
`בתי מדרשות`, `אוצר מדרשים`, a different work, or no single work.

| Source row | Cited collection | Eliezer's choice (1–4) | RDF URI or note |
| ---: | --- | --- | --- |
| 218 | א' ילינק, בית המדרש א-ו, לייפציג תרי"ג-תרל"ח. |  |  |
| 219 | ח"מ הורוויץ, אגדת אגדות, ברלין תרמ"א. |  |  |
| 220 | ח"מ הורוויץ, בית עקד האגדות, פרנקפורט תרמ"א-תרמ"ב. |  |  |
| 221 | ח"מ הורוויץ, ספר תוספתא עתיקתא, פרנקפורט תר"ן. |  |  |
| 223 | ש"א ורטהימר, ספר לקט מדרשים, ירושלים תרס"ג. |  |  |
| 224 | ש"א ורטהימר, ספר אוצר מדרשים כתבי יד, ירושלים (?) תרע"ג. |  |  |
| 225 | ש"א ורטהימר, ספר מדרשים כתבי יד, ירושלים תרפ"ג. |  |  |
| 226 | א' גרינהוט, ספר הלקוטים, ירושלים תרנ"ח-תרס"ד. |  |  |
| 227 | י"ד אייזנשטיין, אוצר מדרשים, ניו יורק תרע"ה. |  |  |
| 228 | ל' גינצבורג, גנזי שכטר א, ניו יורק תרפ"ח. |  |  |
| 229 | ע' דשא-הלוי, ספר ילקוט מדרשים, צפת תשס"ג-תשס"ז. |  |  |
| 230 | Mann, *The Bible as Read and Preached in the Old Synagogue*, Cincinnati 1940–1966. |  |  |
| 317 | י"ד אייזנשטיין, אוצר מדרשים, ניו יורק תרע"ה. |  |  |

### 7.5 Print mapping output columns

`prints.csv`, `prints_enriched.csv`, and the workbook's `Prints` sheet preserve
both automatic and confirmed matching evidence. In addition to the source and
RDF fields described above, the decision-specific fields are:

| Field | Meaning |
| --- | --- |
| `source_work_label` | Original column C (`יצירה`) preserved verbatim except trimming/formula fallback |
| `work_label_he` | Canonical Hebrew label of the selected RDF work |
| `work_code`, `work_uri` | Authoritative RDF identifiers |
| `automatic_work_match_method` | Result before human decisions were applied |
| `work_match_method` | Final method, including a human-confirmed method where applicable |
| `work_decision_id` | Stable key into `print_work_decisions.json` |
| `work_decided_by`, `work_decided_at` | Human decision provenance |
| `work_decision_note` | Human-readable rationale |

The original print column D remains a source-lineage gap: it is replaced
by the RDF code but is not retained as a separate original-value field. The
original H cells were all empty in the supplied workbook. The final assembler
currently overwrites `nli_mms_id` with the accepted search result, so a future
manually populated source H must be protected before the pipeline is rerun.

## 8. Stage 4: print search in NLI

`nli_print_search.py` searches the NLI Alma SRU catalog and retains complete
MARC for every candidate.

### 8.1 Query construction

The search title is selected in this order:

1. Canonical RDF work label, if an RDF work was assigned.
2. Original source work label.
3. Text before the first comma in the citation, if neither work label exists.

The primary query is:

```text
alma.title all "<work label>" and alma.date_of_publication=<year>
```

If the primary query returns no records and a year exists, the pipeline retries
with a title-only query. Each query returns at most 25 records. Responses are
cached by the SHA-256 hash of the query under `data/raw/nli_sru_editions`, so a
rerun can reuse the exact response without contacting NLI again.

### 8.2 Candidate normalization

For scoring, each candidate contains:

- MMS ID from MARC `001`.
- Titles from fields `245`, `240`, `246`, and `740`.
- Publication statements from `260` and `264`.
- Creators from `100` and `700`.
- Parent MMS IDs from `773 $w`.
- A digital-service flag based on the presence of `907`, `AVE`, or `856`.
- The complete MARC leader, control fields, data fields, indicators, and
  subfields.

### 8.3 Candidate score

The score is capped at 1.0 and comprises:

| Component | Calculation | Maximum contribution |
| --- | --- | ---: |
| Title | `max(SequenceMatcher ratio, work-token overlap)` × 0.45 | 0.45 |
| Year | Exact four-digit year found in publication fields or MARC `008` | 0.35 |
| Citation | `min(0.18, 0.30 × citation-token overlap)` | 0.18 |
| Digital | Candidate has `907`, `AVE`, or `856` | 0.02 |
| **Total** | Capped at 1.0 | **1.00** |

Tokens shorter than three characters are ignored, as are the common tokens
`מדרש`, `מהד`, `ספר`, and `חלק`.

Title evidence is considered present only if either:

- whole-title similarity is at least 0.65; or
- the normalized candidate title begins with the normalized work label.

This prevents an unrelated title that merely discusses a work from satisfying
the title gate.

### 8.4 Automatic acceptance

The highest-scoring candidate is accepted only when all four conditions hold:

1. At least one candidate exists.
2. The top score is at least 0.85.
3. The top score leads the second score by at least 0.12. If there is only one
   candidate, the comparison score is zero.
4. The top candidate has both title and year evidence.

Statuses are:

| Status | Meaning | Rows |
| --- | --- | ---: |
| `accepted` | All automatic acceptance gates passed | 27 |
| `needs_review` | Candidates exist, but one or more gates failed | 245 |
| `not_found` | Neither the primary nor fallback query returned a candidate | 35 |
| `duplicate` | Source row is preserved but points to another canonical source row | 10 |
| `search_error` | Query failed; supported by the code but absent from this run | 0 |

There are 23 unique accepted MMS IDs among the 27 accepted rows. `accepted`
means that the automated bibliographic rule passed, not that a scholar has
confirmed the preferred record level.

### 8.5 Reviewed NLI selection policy

For a multivolume edition, the dataset does not collapse every catalog record
into one MMS ID. It records one preferred principal record and separately
retains the edition's hierarchy and digitized manifestations. The editable
print-level fields are:

| Field | Meaning |
| --- | --- |
| `preferred_mms_id` | Principal NLI record chosen to represent the print edition |
| `preferred_record_level` | Structural role of the preferred record, using the controlled values below |
| `parent_mms_id` | Host or parent record when the chosen record is a child or volume |
| `volume_mms_ids` | All volume-level records belonging to the edition, separated by ` | ` |
| `digital_mms_ids` | Digitized manifestations that should be retained, separated by ` | ` |
| `selection_reason` | Short, evidence-based explanation of why this record set was chosen |
| `review_status` | `unreviewed`, `in_progress`, `resolved`, or `needs_research` |
| `reviewer` | Reviewer name; `Codex` identifies the AI catalogue-review pass |
| `reviewer_type` | `human` or `ai` |
| `review_method` | `manual` or the named reproducible review policy |
| `reviewed_at` | Review date in `YYYY-MM-DD` format |

The controlled `preferred_record_level` values mean:

| Value | Meaning |
| --- | --- |
| `edition` | Bibliographic record describing the edition as a whole |
| `volume` | Record describing one physical or bibliographic volume |
| `parent` | Host record whose children or volumes describe the publication |
| `analytic_child` | Record for a component contained within a parent publication |
| `unknown` | The NLI record hierarchy cannot yet be classified |

On the candidate sheet, a reviewer can mark each candidate `preferred`,
`include`, `reject`, or `needs_research`. `preferred` identifies the principal
record; `include` retains another member of the same edition family. Automatic
scores remain present as evidence even when the reviewed decision differs.

The completed Codex pass uses `codex_catalog_review_v1`. It preserves the one
existing Mia decision, and reviews all other print rows. Automatic acceptances
remain resolved. For other candidate sets, a citation-aware score combines the
original NLI score (55%), source-citation token overlap (35%), and normalized
sequence similarity (10%). A row resolves only when the leading score is at
least 0.55 and leads the second candidate by at least 0.07, or when it is the
only candidate. Weak evidence, ties, and no-result searches are recorded as
`needs_research`; they are reviewed but deliberately do not receive a
preferred MMS ID.

The resulting review counts are 148 `resolved`, 169 `needs_research`, and zero
`unreviewed`. The 148 resolved rows include 10 preserved duplicates, which do
not receive an MMS ID; 138 resolved rows do have a selected MMS ID. Reviewer
provenance is one human decision by Mia and 316 AI-assisted decisions by
Codex.

### 8.6 Example: automatically accepted

For source row 14, `מ' מרגליות, 1953-1954, ירושלים`, the RDF match is
`ויקרא רבה`, code `1.3:1:1.0`. The NLI search returned two candidates:

| MMS ID | First title | Score | Score reasons |
| --- | --- | ---: | --- |
| `997009537844705171` | `מדרש ויקרא רבה, א.` | 0.95 | title, year, citation |
| `990012393030205171` | `מדרש ויקרא רבה ... על-פי כתבי-יד...` | 0.60 | citation |

The first candidate passed the score, margin, title, and year gates and was
written to output column H. A human decision may still be required about
whether a volume-level, complete-edition, parent, or child record is preferred.

### 8.7 Example: deliberately not accepted

For source row 145, the two leading candidates scored 1.00 and 0.98. The first
was `אגרת בקרת`, a work about the Lieberman edition, while the second was the
edition itself. The 0.02 margin is below the required 0.12, and the leading
candidate did not satisfy the anchored-title rule. No MMS ID was accepted.

## 9. Stage 5: manuscript ingestion and RDF work assertions

`build_dataset.py` reads `Midrash Mss` and `Minor Mss`. It creates one source
record per nonempty spreadsheet row and a separate assertion for every
successfully recognized manuscript/work relationship.

### 9.1 Original manuscript workbook to data model

| Original column | Original heading | Dataset field | Handling |
| --- | --- | --- | --- |
| A | `Midrash_MSS ID` | `project_manuscript_id` | Preserved as trimmed text |
| B | `קבוצת תעדוף` | `priority_group` | Preserved in CSV/JSON |
| C | `תעדוף MiDRASH` | `priority` | Preserved as source scalar |
| D | `מספר מערכת` | `source_mms_value`, parsed `mms_id` | Raw display value retained; usable MMS ID only if numeric |
| E | `הערות לתעתוק MiDRASH` | — | Not copied |
| F | `כינוי כתב היד בכתיב` | `shelfmark_label` | Preserved as trimmed text |
| G | `חיבורים - טור זמני` | `source_work_labels` | Preserved and used to create work assertions |
| H | `הערות חיבורים` | `source_work_notes` | Preserved; not used as a replacement for G |
| I | `הערות` | `notes` | Preserved |
| J | `זמינות תעתוק` | — | Not copied |
| K | `מקור תעתוק` | — | Not copied |
| L | `הערה לזמינות תעתוק` | — | Not copied |
| M | `הערה עיונית` | — | Not copied |
| N | `קישור לכתב היד בספריית המקור` | `source_record_url` | Preserved |
| O | `לטיפול במחקר משלים צדקני` | — | Not copied |

The manuscript extraction is therefore task-specific rather than a complete
archival reproduction of the source workbook. If the production dataset must
preserve all source evidence internally, columns E and J–M/O should be added.

Every row receives a generated source ID such as
`manuscript-row:Midrash Mss:49`, which remains available even when no MMS ID is
present.

### 9.2 Work Assertion algorithm

Column G, `חיבורים - טור זמני`, is treated as the source statement about works.
Column H contains research notes and is preserved separately.

For each manuscript row:

1. Split column G at commas, semicolons, and line breaks.
2. Normalize each segment.
3. Search the segment with `Authority.contained()`.
4. Prefer longer aliases and suppress redundant shorter matches.
5. Create one assertion for each distinct RDF work found in the segment.
6. Preserve the original segment as `evidence`.
7. If no work is found, create a review item and no RDF assertion.

Work Assertions contain:

| Field / worksheet heading | Meaning |
| --- | --- |
| `assertion_id` / `מזהה קשר` | Generated assertion identifier |
| `manuscript_source_id` / `שורת כתב יד` | Stable link to the imported spreadsheet row |
| `mms_id` / `מספר מערכת` | Validated manuscript MMS ID, if available |
| `work_label_he` / `יצירה` | Canonical RDF Hebrew work name |
| `work_code` / `קוד יצירה` | RDF work code |
| `work_uri` / `RDF URI` | RDF work identity |
| `work_nli_authority_ids` / `NLI authority IDs` | NLI work authority IDs from the RDF |
| `evidence` / `עדות מקור` | Original segment from source column G |
| `matched_alias` / `כינוי שנמצא` | Normalized RDF alias found in the source segment |
| `source_field` / `שדה מקור` | Currently always `חיבורים - טור זמני` |
| `relation_status` / `סטטוס קשר` | `source_claim` or `uncertain` |
| `match_method` / `שיטת התאמה` | Currently always `rdf_alias_in_source_text` |

### 9.3 Assertion uncertainty

After a segment has matched an RDF work, it is marked `uncertain` if the source
segment contains any of:

```text
?
לפני בירור
לא מוכר
אנתולוג
מקצת
```

Otherwise it is marked `source_claim`.

These values describe the status of the source assertion, not the scholarly
type of relationship. Categories such as complete text, fragment, adaptation,
catalog identification, or disputed identification have not been implemented;
this is the later work assigned to Avi.

### 9.4 Assertion results and unmatched descriptions

The pipeline produced 464 RDF-linked assertions. Eleven matched assertions
were mechanically flagged as uncertain.

Seventy unmatched evidence segments occur across 61 manuscript rows. For each
one, the manuscript row is preserved, no RDF assertion is created for that
segment, and a `manuscript_work_match` review item retains the original
evidence.

| Unmatched evidence text | Review items |
| --- | ---: |
| `אנתולוגיות לא מוכרות` | 31 |
| `ברייתא דר' אלעזר בן יוסי הגלילי` | 11 |
| `מסכתות קטנות` | 10 |
| `תלמוד תורה` | 6 |
| `מדרשי ר' שמואל מסנות` | 6 |
| `בריתא דמלאכת המשכן` | 5 |
| `מדרש פנים אחרת נוסח ב (אסתר)` | 1 |
| **Total** | **70** |

A manuscript row can produce both successful assertions and unmatched review
items. Another 62 manuscript rows have no value in column G; these rows remain
in the manuscript dataset but produce no Work Assertions and receive a
`missing_work_description` review item.

### 9.5 Missing or invalid manuscript MMS IDs

Four source rows in `Midrash Mss` lack a usable MMS ID:

| Source row | Project ID | Source MMS value | Effect |
| ---: | --- | --- | --- |
| 53 | 52 | blank | Essentially empty placeholder; no assertions and no MARC retrieval |
| 87 | 87 | blank | Essentially empty placeholder; no assertions and no MARC retrieval |
| 92 | 92 | blank | Essentially empty placeholder; no assertions and no MARC retrieval |
| 306 | blank | `מדרש עשרת הדברות, מדרש ויושע, אנתולוגיות לא מוכרות` | Text appears in the MMS column; four RDF assertions were still created, but no MARC could be retrieved |

An invalid MMS ID does not prevent Work Assertions because assertions are
linked to the generated manuscript source-row ID. It does prevent NLI MARC,
parent, and sibling retrieval and leaves the assertion's `mms_id` empty.

### 9.6 Manuscripts review-workbook columns

| Column | Heading | Source or derivation |
| --- | --- | --- |
| A | `לשונית מקור` | `Midrash Mss` or `Minor Mss` |
| B | `שורת מקור` | Original spreadsheet row number |
| C | `מזהה פרויקט` | Original A |
| D | `מספר מערכת NLI` | Validated original D |
| E | `כינוי כתב היד` | Original F |
| F | `חיבורים במקור` | Original G |
| G | `הערות חיבורים` | Original H |
| H | `כותרת NLI` | First normalized NLI title |
| I | `רשומות אב` | Parent IDs extracted from MARC `773 $w` |
| J | `מספר קשרי חיבור` | Count of Work Assertions linked to the source row |
| K | `רשומת NLI נמצאה` | Whether normalized MARC exists for the row's MMS ID |
| L | `הערות` | Original I |
| M | `קישור מקור` | Original N |

`manuscripts.csv` is the initial source extraction and is used as input to NLI
retrieval. `manuscripts_enriched.csv` is the preferable review table after NLI
metadata has been attached. Manuscript/work relationships remain in the
separate `manuscript_work_assertions.csv` table.

## 10. Stage 6: manuscript MARC retrieval

`tools/nli/nli_sru.py` reads the distinct valid MMS IDs from `manuscripts.csv`.
It queries exact records in batches of 40 using:

```text
alma.mms_id=<MMS ID>
```

Duplicate source rows sharing one MMS ID are requested only once. The tool
normalizes selected fields for convenience while retaining the complete MARC
record. It also follows parent chains until no new `773 $w` parent identifiers
are found.

The initial manuscript retrieval contains:

| Metric | Count |
| --- | ---: |
| Requested unique MMS IDs | 372 |
| Requested plus discovered parent records | 451 |
| Retrieval errors | 0 |

Because 395 source rows contain valid MMS IDs but only 372 IDs are unique,
there are 23 duplicate source-row occurrences of already requested MMS IDs.
All 372 unique valid IDs were found; consequently 395 of the 399 manuscript
source rows can be associated with an NLI record.

### 10.1 Normalized manuscript MARC fields

Each normalized record contains:

| Output field | MARC source or construction |
| --- | --- |
| `mms_id` | Control field `001` |
| `record_kind` | `analytic_child` if `773 $w` exists; otherwise `manuscript` |
| `parent_mms_ids` | `773 $w` |
| `title` | `245 $a` |
| `alternative_titles` | `740 $a` |
| `date_display`, `production_place_display` | `260 $c`, `260 $a` |
| `places` | Structured values from `751` |
| `extent` | `300 $a` |
| `languages` | `041 $a` |
| `script_styles` | `958 $a` |
| `physical_notes` | `340 $a` |
| `contents` | `505 $a` |
| `general_notes` | `500 $a` |
| `provenance_notes` | `561 $a` |
| `colophon_notes` | `957 $a` |
| `current_owners` | `710` entries whose role is `current owner` / `בעלים נוכחיים` |
| `shelfmarks` | `942` with first indicator `1` |
| `catalog_references` | `942` with first indicator `3` |
| `rights` | Full `903` fields |
| `digital_services` | Full `AVE` fields |
| `digital_objects` | Structured `907` data plus candidate IIIF URLs |
| `sfardata_ids` | `024 $a` where `024 $2` is `Sfardata` |
| `resolver_url`, `public_record_url` | Constructed NLI access URLs |
| `source_modified`, `fixed_field_008` | Control fields `005` and `008` |
| `marc` | Complete leader, control fields, data fields, indicators, and subfields |

## 11. Stage 7: parents, siblings, and related MARC

`nli_related_export.py` expands the manuscript records and automatically
accepted print records into record families.

For each requested record:

1. Extract parent MMS IDs from `773 $w`.
2. Retrieve missing parent records by exact MMS ID.
3. Search `alma.other_system_number=<parent MMS ID>` for possible children.
4. Retain only records whose own `773 $w` explicitly equals that parent. This
   filter is necessary because the SRU index can include identifiers from MARC
   fields other than `773`.
5. Deduplicate all records by MMS ID.
6. Assign record roles.

Roles are:

| Role | Meaning |
| --- | --- |
| `requested` | MMS ID came from the source dataset or an accepted print match |
| `parent` | MMS ID was referenced as a parent by a requested record |
| `sibling` | Non-requested record points to one of the discovered parent IDs |
| `related` | Retrieved record that does not fall into the first three labels, for example a further parent in a chain |

A record may have more than one role; role counts therefore do not necessarily
sum to the number of unique records.

| Dataset | Unique records | Requested-role labels | Parent-role labels | Sibling-role labels | Related-role labels | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Manuscripts | 1,515 | 372 | 88 | 1,067 | 6 | 0 |
| Reviewed print selections | 168 | 118 | 8 | 50 | 0 | 0 |

For prints, family expansion covers 118 explicitly selected MMS IDs from the
reviewed decision layer, including parent, volume, digital, and included
candidate records. It does not fabricate record selections for the 169 rows
that remain `needs_research`.

The relation structure is stored in `nli_related_marc.json` as:

```json
{
  "manuscripts": {
    "requested_mms_ids": [],
    "parent_mms_ids": [],
    "record_roles": {
      "<mms-id>": ["requested", "parent", "sibling", "related"]
    },
    "records": [
      {
        "mms_id": "...",
        "parent_mms_ids": ["..."]
      }
    ]
  },
  "prints": {}
}
```

There is not yet a flat CSV or dedicated workbook table with one row per
`MMS ID → parent MMS ID → role` relationship. The `Manuscripts` worksheet shows
the parents of requested source rows but not the complete sibling-family
structure.

## 12. Stage 8: assembly and review queue

`assemble_dataset.py` joins the source/RDF dataset, print search results, and
related MARC data.

For every print row it adds or updates:

- NLI status.
- Accepted MMS ID, if any.
- Candidate count.
- Ordered candidate MMS IDs.
- Leading candidate title and score.

For every manuscript row it adds:

- Whether its NLI record was found.
- First normalized NLI title.
- Parent MMS IDs.
- Number of linked Work Assertions.

Every non-accepted print search becomes a review item. Existing RDF and
manuscript review items remain present.

### 12.1 Review queue composition

| Review kind | Count | Details |
| --- | ---: | --- |
| `print_nli_match` | 280 | 245 `needs_review`; 35 `not_found`; duplicate rows are excluded |
| `manuscript_work_match` | 132 | 70 unmatched segments; 62 missing descriptions |
| `print_work_match` | 68 | 55 unmatched; 13 ambiguous; inactive duplicates and confirmed human decisions are excluded |
| `manuscript_work_assertion` | 11 | Matched assertion contains a mechanical uncertainty marker |
| `manuscript_identifier` | 4 | Missing or invalid MMS ID |
| **Total** | **495** | |

A source row can produce more than one review item because work identity,
bibliographic identity, and relationship certainty are separate questions.

## 13. Generated files

### 13.1 Base and enriched datasets

| File | Purpose |
| --- | --- |
| `data/derived/occurrences/dataset.json` | Schema 0.1.0 base document containing source provenance, 159 RDF works, print rows, manuscript rows, assertions, and initial review items |
| `data/derived/occurrences/dataset_enriched.json` | Schema 0.2.0 combined document after NLI results and review items are attached |
| `data/derived/occurrences/summary.json` | Counts immediately after source/RDF ingestion |
| `data/derived/occurrences/summary_enriched.json` | Final counts after NLI assembly |
| `data/source/print_work_decisions.json` | Version-controlled human print-to-RDF decisions with reviewer, date, and rationale |
| `data/source/print_nli_decisions.json` | Version-controlled human print-to-NLI record-family decisions and candidate dispositions |

### 13.2 Review CSV files

| File | Purpose |
| --- | --- |
| `prints.csv` | Initial print source extraction and RDF mapping |
| `prints_enriched.csv` | Print rows after NLI candidates, statuses, and accepted IDs are attached; primary print review table |
| `manuscripts.csv` | Initial manuscript extraction; also the MMS-ID input to NLI retrieval |
| `manuscripts_enriched.csv` | Manuscript rows with NLI titles, parents, retrieval coverage, and assertion counts; primary manuscript review table |
| `manuscript_work_assertions.csv` | One row per recognized manuscript/work source assertion |
| `review_queue.csv` | Review items created during source/RDF ingestion |
| `review_queue_enriched.csv` | Combined RDF, manuscript, and print-NLI review queue |
| `print_nli_review.csv` | One row per print with automatic evidence and editable final NLI policy fields |
| `print_nli_candidates.csv` | One row per print/candidate pair: 2,830 candidate associations plus no-result/duplicate placeholders |
| `print_corrections.csv` | Applied row-level corrections with provenance and Daniel's source wording |
| `print_correction_questions.csv` | Eight unresolved scholarly/policy question groups |
| `print_nli_review.json` | Workbook-ready form of both review tables and their controlled vocabularies |

CSV files are written as UTF-8 with BOM for spreadsheet compatibility. List
values are serialized with ` | ` separators.

### 13.3 MARC files

| File | Records and role |
| --- | --- |
| `nli_manuscript_marc.json` | 372 requested manuscript IDs plus discovered parents; 451 normalized records with complete MARC |
| `nli_print_matches.json` | 317 row-level match results and 867 unique candidate print MARC records |
| `nli_related_marc.json` | 1,515 manuscript-family records and 168 reviewed-print-family records, with role mappings |

Raw SRU XML is cached under:

- `data/raw/nli_sru`: exact ID batches and parent-child searches.
- `data/raw/nli_sru_editions`: print title/year and fallback title-only searches.

### 13.4 Review workbook

The generated workbook `midrash_occurrences_review.xlsx` is an editable
print-review interface. Yellow cells are human-input fields; controlled fields
have dropdown validation. It contains:

| Worksheet | Contents |
| --- | --- |
| `Guide` | Review procedure, field definitions, record-level meanings, and multivolume policy |
| `Summary` | Dataset counts and live completion counts derived from `Print Review` |
| `Print Review` | 317 print-level rows; selected MMS family, rationale, status, reviewer type/method, and date |
| `Print Candidates` | 2,875 rows; candidate disposition, note, reviewer type, and date |
| `Prints` | Generated source/RDF/NLI evidence, including automatic and human work-match methods |
| `Print Corrections` | Structured applied corrections with row number, duplicate link, source label, and Daniel's wording |
| `Open Questions` | Eight unresolved scholarly/policy question groups retaining Daniel's wording and proposed owner |
| `Manuscripts` | Source manuscript rows plus NLI coverage, title, parents, and assertion count |
| `Work Assertions` | Manuscript-to-RDF-work assertions and evidence |
| `Review Queue` | All unresolved or uncertain items |
| `RDF Works` | Projected 159-work authority table |
| `Sources` | Input roles, filenames, checksums, and RDF URL |

Reviewed decisions collected through the review process are written to
`print_nli_decisions.json` and applied whenever the review tables and workbook
are regenerated. Direct, workbook-only edits are not yet imported back into
that JSON file.

## 14. Reproduction commands

Run from the repository root.

### 14.1 Build the source/RDF dataset

```bash
python3 pipelines/midrash_occurrences/build_dataset.py \
  --rdf data/source/midrash-v5.jsonld \
  --prints-xlsx /path/to/mayim_all_categories.xlsx \
  --manuscripts-xlsx /path/to/רישום\ מדרשים.xlsx \
  --print-work-decisions data/source/print_work_decisions.json \
  --print-corrections data/source/print_source_corrections.json \
  --output-dir data/derived/occurrences
```

### 14.2 Search NLI for print candidates

```bash
python3 pipelines/midrash_occurrences/nli_print_search.py \
  --dataset data/derived/occurrences/dataset.json \
  --output data/derived/occurrences/nli_print_matches.json
```

### 14.3 Retrieve manuscript MARC and parents

```bash
python3 tools/nli/nli_sru.py \
  --csv data/derived/occurrences/manuscripts.csv \
  --csv-column mms_id \
  --related parents \
  --output data/derived/occurrences/nli_manuscript_marc.json
```

### 14.4 Retrieve siblings and assemble record families

```bash
python3 pipelines/midrash_occurrences/nli_related_export.py \
  --manuscript-marc data/derived/occurrences/nli_manuscript_marc.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --print-decisions data/source/print_nli_decisions.json \
  --output data/derived/occurrences/nli_related_marc.json
```

### 14.5 Assemble enriched JSON and CSV files

```bash
python3 pipelines/midrash_occurrences/assemble_dataset.py \
  --dataset data/derived/occurrences/dataset.json \
  --print-matches data/derived/occurrences/nli_print_matches.json \
  --related-marc data/derived/occurrences/nli_related_marc.json \
  --print-decisions data/source/print_nli_decisions.json \
  --output-dir data/derived/occurrences
```

### 14.6 Build the print-review tables and workbook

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

node pipelines/midrash_occurrences/build_review_workbook.mjs \
  data/derived/occurrences/dataset_enriched.json \
  data/derived/occurrences/print_nli_review.json \
  outputs/midrash_occurrences_review.xlsx \
  /tmp/midrash-atlas-review-previews
```

The Node process must be able to resolve `@oai/artifact-tool`. In the Codex
workspace it can instead be supplied through the `ARTIFACT_TOOL_PATH`
environment variable.

## 15. Verification performed

The pipeline has six unit tests covering:

1. Recovery of quoted Google Sheets fallback values.
2. Hebrew punctuation normalization.
3. Dependency-free reading of XLSX shared-string and numeric cells.
4. Acceptance scoring for a print candidate with title and year evidence.
5. Rejection of an unrelated title that only mentions the work as a subject.
6. Validation and application of the three human print-work decisions.

The tests passed. Generated JSON was parsed successfully, CSV row counts were
reconciled against the JSON summaries, the workbook had no detected formula
errors, and the XLSX ZIP structure passed an integrity check. The workbook XML
was also checked to ensure that 18-digit NLI identifiers are stored without
loss of digits.

## 16. Known limitations and required next work

### 16.1 Prints

1. Obtain Eliezer's option 1–4 decisions for the seven unmatched source labels
   (60 rows) and each of the 13 ambiguous collection rows. The two citation
   inferences and the `ספרי זוטא דברים` mapping are already confirmed.
2. Decide how the halakhic-midrash source labels should be represented when the
   authoritative RDF has no corresponding `mdr:Hibbur` entry.
3. Resolve the remaining 169 reviewed print rows marked `needs_research`,
   including the 35 no-result searches.
4. Apply the documented preferred-record and multivolume policy in the new
   review interface.
5. Protect future manually verified source NLI IDs from automatic overwrite.
6. Preserve the original source work-code column separately from the RDF code.
7. After the remaining decisions, rerun the parent/sibling MARC export; the
   current export already contains the families of all 118 explicitly selected
   MMS IDs.

### 16.2 Manuscripts and assertions

1. Resolve 70 unmatched descriptions and 62 missing work descriptions.
2. Correct the four invalid/missing MMS-ID rows.
3. Review the 11 mechanically uncertain matched assertions and identify
   uncertainty that is not signalled by the current keywords.
4. Add Avi's richer relationship type and identification assessment without
   replacing the preserved source assertion.
5. Preserve the currently omitted source workbook columns if the production
   dataset is intended to be a complete source archive.

### 16.3 Review workflow and exports

1. Add a workbook-import step for decisions entered directly in Excel. NLI
   decisions collected through the managed review process and print-to-RDF
   decisions already use structured correction files.
2. Export a flat MARC relation table with dataset, MMS ID, parent MMS ID, and
   requested/parent/sibling/related role.
3. Import and validate the now-separated automatic and human NLI statuses,
   reviewer, review time, decision, and rationale.

### 16.4 Full text

Full text was deferred. The available NLI identifiers primarily identify
catalog records and page-image services. A text phase requires a stable mapping
between work, edition or manuscript witness, digital representation, and text;
it also requires explicit provenance and rights rules and a decision about
whether OCR output qualifies as project text.
