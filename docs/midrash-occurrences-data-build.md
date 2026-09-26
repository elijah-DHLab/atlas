# Midrash occurrence metadata dataset

Current state: 26 September 2026

## 1. Objective

The project is building a metadata dataset for occurrences of midrashic works
in printed editions and manuscripts.

The current phase has four requirements:

1. Use [Midrashic Compositions RDF Dataset](https://kashi-noam.github.io/midrash-rdf-v5/) as the authority for work
   identity, canonical Hebrew
   names, work codes, aliases, and NLI authority identifiers.
2. Reconcile the print list and manuscript register against that authority
   without erasing the wording of either source.
3. Identify the relevant NLI bibliographic records and export
   their complete MARC, including parents and siblings.
4. Preserve uncertain or competing claims for review.

Full text of the manuscripts and prints, when available, remains a later enhancement.
The current dataset integrates bibliographic metadata and stable identifiers.
Some records contain links to external digitized material, but page images and full text have not been ingested.

## 2. Deliverables

The repository publishes five CSVs and one complete MARC JSON document. These
are the project results; candidate-search files and workbook-building files are
reproducible working data and are not committed as parallel deliverables.

| Result                                                                                       | Contents                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |                                         Current size |
|----------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------:|
| [prints.csv](../data/derived/occurrences/prints.csv)                                         | One row per retained print source occurrence; preserves source values, amendments, canonical duplicate links, and reviewed NLI selection | 316 rows |
| [print_work_assertions.csv](../data/derived/occurrences/print_work_assertions.csv)             | One row per evidence-bearing print-to-RDF-work claim; several rows may target one canonical print | 243 rows |
| [manuscripts.csv](../data/derived/occurrences/manuscripts.csv)                               | One row per retained manuscript source row, with validated MMS ID and normalized NLI metadata                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |                                             396 rows |
| [manuscript_work_assertions.csv](../data/derived/occurrences/manuscript_work_assertions.csv) | One row per recognized manuscript-to-RDF-work claim                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |                                             464 rows |
| [marc_relationships.csv](../data/derived/occurrences/marc_relationships.csv)                 | Flat index of requested, parent, sibling, and related MARC records                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |                                           1,920 rows |
| [marc_records.json](../data/derived/occurrences/marc_records.json)                           | Complete normalized MARC and role mappings for manuscript and print families; missing some of the print MARCs (see below)                                                                                                                                                                                                                                                                                                                                                                                                                                                    | 1,515 manuscript-family and 405 print-family records |
| [summary.json](../data/derived/occurrences/summary.json)                                     | Machine-readable counts for automated checks and downstream consumers                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |                             15 current build metrics |

The generated review workbook is an interface, not an additional authority.
It is built on demand from the same data and remains under the ignored
`outputs/` directory.

## 3. Sources and authority order

| Source                                                    | Role                                                                       | Authority rule                                                                                     | Link                                                                                                                                            |
|-----------------------------------------------------------|----------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------|
| Midrashic Compositions RDF Dataset                        | Work identity and work metadata                                            | Authoritative for `mdr:Hibbur`, canonical labels, codes, aliases, and work-level NLI authority IDs | [link](https://kashi-noam.github.io/midrash-rdf-v5/)                                                                                            |
| `mayim_all_categories.xlsx`, sheet `רשימת דפוסים`         | Print-occurrence evidence                                                  | Authoritative for the original row wording; corrections are stored separately and never erase it   | [link](https://docs.google.com/spreadsheets/d/1ku78J63okYlM-oqTgFjjLCyPj-3R4ePg/edit?usp=sharing&ouid=108686595960598491921&rtpof=true&sd=true) |                                                                                                                                                                                                                                                       
| `רישום מדרשים.xlsx`, sheets `Midrash Mss` and `Minor Mss` | Manuscript-occurrence and claimed-work evidence                            | Authoritative for the original manuscript rows and relationship wording                            | [link](https://docs.google.com/spreadsheets/d/1lf-vO76S_I_crnAsOVsWaIDKDswVVzzPJmZ-qBBd8z8/edit?usp=sharing)                                    |
| NLI Alma SRU                                              | Bibliographic records and MARC relationships                               | Authoritative for MMS IDs, titles, MARC fields, parent links, and sibling discovery                |                                                                                                                                                 |
| Daniel Caine corrections document                         | Curated corrections and additions by Daniel Caine                          | Applied after automatic matching; each decision records provenance                                 | [link](https://docs.google.com/document/d/1HGllJf8yuc-v4CkF1j4SxrCavSxtrF82/edit?usp=sharing&ouid=108686595960598491921&rtpof=true&sd=true)     |
| Human and LLM decision manifests                          | Curated corrections and selections compiled during the work on the dataset | Applied after automatic matching; each decision records provenance                                 |                                                                                                                                                 |

The older Google
Sheet [רשימת חיבורים מדרשיים](https://docs.google.com/spreadsheets/d/1ojqpf2AoMeF8eVE-XQCzVjIlbPUA-go-M3rgjeWe7Oc/edit?usp=sharing)
is not used for work metadata.

The source/decision manifests are:

| File                                                 | Purpose                                                                               |
|------------------------------------------------------|---------------------------------------------------------------------------------------|
| `data/source/print_work_decisions.json`              | Confirmed print-to-RDF mappings and explicit non-work dispositions                     |
| `data/source/rdf_work_exclusions.json`               | Curated exclusions from the effective RDF work projection                             |
| `data/source/print_source_corrections.json`          | Applied print corrections and the two question groups still open for Daniel Caine      |
| `data/source/daniel_caine_corrections_email.md`      | Daniel Caine's complete dicument, unchanged                                           |
| `data/source/print_nli_catalogue_verifications.json` | Explicit Codex catalogue verifications after direct record inspection                 |
| `data/source/print_nli_decisions.json`               | Current preferred NLI records, family inclusions, status, reviewer, and audit history |
| `data/source/manuscript_source_corrections.json`     | One MMS repair and three documented placeholder exclusions                            |

## 4. Design

### 4.1 Evidence and decisions remain separate

The model distinguishes three layers:

1. **Source evidence:** the exact spreadsheet value or MARC field.
2. **Normalized evidence:** punctuation/spacing normalization used for lookup,
   or a corrected effective value supported by a named correction.
3. **Decision:** the selected RDF work or NLI record family, with reviewer and
   rationale.

This distinction matters when a correction changes a year, place, citation, or
work label. For example, `prints.csv` retains both `source_year` and `year`, and
both `source_work_label` and `work_label_for_matching`.

#### 4.2.1 Print-list inclusion and bibliographic normalization

- Digital databases (`מאגרים דיגיטליים`) are outside the print-edition
  occurrence list for the current phase. Their exclusion is recorded in the
  correction manifest rather than erasing the source evidence.
- When an edition records both an edition/publication place and a printer's
  place, the edition/publication place is primary; the printing place remains
  source evidence. This is the rule applied to Buber's *Liqutim mi-Midrash
  Elleh ha-Devarim Zuta*.
- The editorial prefix `דפוס ראשון:` is omitted from effective citations. The
  original spreadsheet wording remains in `source_citation`.
- Every edition by Shlomo Buber is classified effectively as
  `מהדורה ביקורתית`; `source_print_type` continues to preserve the original
  cell and `print_type` carries the effective classification.

### 4.2 Stable entities

| Entity                       | Stable key     | Meaning                                                                    |
|------------------------------|----------------|----------------------------------------------------------------------------|
| RDF work                     | `work_uri`     | A canonical `mdr:Hibbur` from the RDF                                      |
| Print source occurrence      | `print_id`     | An imported row such as `print:44`, or a documented addition               |
| Print/work claim             | `assertion_id` | A claim connecting one canonical print to one RDF work                     |
| Manuscript source occurrence | `source_id`    | A sheet-and-row key such as `manuscript-row:Midrash Mss:49`                |
| Manuscript/work claim        | `assertion_id` | A recognized claim that one source row contains one RDF work               |
| NLI record                   | `mms_id`       | A particular bibliographic, manuscript, parent, volume, or analytic record |

A printed edition can contain several works, a manuscript can contain several
works, and a printed edition can relate to several NLI records. Work links are
therefore stored in assertion tables rather than embedded in occurrence rows.
`print_work_assertions.print_id` identifies the canonical print, while
`source_print_id` preserves which source row supplied the evidence.

### 4.3 NLI family policy

For a multivolume or hierarchical edition:

- one record may be marked `preferred`;
- parent, volume, analytic-child, and digital records remain distinct;
- additional selected family members are marked `include`;
- unresolved families receive no preferred MMS ID;
- the MARC export includes the selected records, their parents, and siblings.

This is why `prints.csv` contains the preferred MMS ID while
`marc_relationships.csv` and `marc_records.json` preserve the wider family.

## 5. Pipeline

| Stage                      | Implementation                                             | Output or decision                                                                                     |
|----------------------------|------------------------------------------------------------|--------------------------------------------------------------------------------------------------------|
| RDF projection             | `rdf_authority.py`                                         | 157 matchable `mdr:Hibbur` dictionaries after two curated collection exclusions                        |
| Source ingestion           | `build_dataset.py`                                         | Source-preserving print/manuscript rows and work assertions                                             |
| Print catalogue search     | `nli_print_search.py`                                      | Conservative title/year candidates from NLI                                                            |
| Deeper unresolved search   | `nli_print_deep_search.py`                                 | Bounded creator/citation evidence plus exact retrieval of every selected or explicitly verified MMS ID |
| NLI review                 | `recommend_print_nli_decisions.py` plus decision manifests | Preferred records, included family members, or `needs_research`                                        |
| Exact manuscript retrieval | `tools/nli/nli_sru.py`                                     | Complete MARC for supplied MMS IDs and parents                                                         |
| Family expansion           | `nli_related_export.py`                                    | Parents and verified siblings for manuscripts and resolved prints                                      |
| Publication                | `assemble_dataset.py`                                      | The five result CSVs, summary, and working review dataset                                              |
| Review interface           | `build_print_review.py` and `build_review_workbook.mjs`    | Generated Excel workbook under `outputs/`                                                              |

Network responses are cached under `data/raw`. The large joined candidate file
and workbook intermediates are written under the ignored
`data/derived/occurrences/_work` directory. They are reproducible and are not
project deliverables.

## 6. Prints

### 6.1 Source-column mapping

| Original column    | Heading               | Final field                       | Handling                                                               |
|--------------------|-----------------------|-----------------------------------|------------------------------------------------------------------------|
| A                  | `דפוס`                | `source_citation`                 | Preserved exactly after formula-fallback recovery and trimming         |
| A plus corrections | —                     | `citation`                        | Effective citation used by the pipeline                                |
| B                  | `סוג דפוס`            | `source_print_type`, `print_type` | Original and effective classification; neither is the duplicate relation |
| C                  | `יצירה`               | `source_work_label`               | Original work name, preserved                                          |
| C plus corrections | —                     | `work_label_for_matching`         | Effective name used for RDF lookup                                     |
| D                  | `קוד יצירה`           | —                                 | Not used as authority; the RDF value is exported as `work_code`        |
| E                  | `place`               | `source_place`, `place`           | Original and effective values                                          |
| F                  | `year`                | `source_year`, `year`, `year_end` | Original start year plus corrected/range values                        |
| G                  | `digital editions`    | `digital_editions`                | Preserved text                                                         |
| H                  | `NLI-ID`              | `source_nli_mms_id`               | Preserved source value; used only when it is a valid digit-only MMS ID |
| I                  | `NLI-Scanned text`    | `nli_scanned_text`                | Preserved text                                                         |
| J                  | `Sefaria JSON Name`   | `sefaria_json_name`               | Preserved text                                                         |
| K                  | `Sefaria JSON - LINK` | `sefaria_json_link`               | Preserved text                                                         |

The canonical RDF fields `work_label_he`, `work_code`, `work_uri`, and
`work_nli_authority_ids` are exported in `print_work_assertions.csv`, not in
`prints.csv`. Thus `source_work_label` answers “what the print spreadsheet
said,” while each assertion records one canonical RDF work selected from that
evidence. `source_nli_mms_id` preserves column H and `nli_mms_id` holds the
reviewed preferred NLI record.

In JSON and internal pipeline data, NLI identifiers remain canonical digit-only
values. Published CSVs and the generated review workbook prefix them with
`NNL_ALEPH` (for example, `NNL_ALEPH990001929610205171`). This is the standard
catalogue-facing form and prevents Excel and similar software from coercing an
18-digit identifier to an imprecise number. The NLI retrieval tool accepts both
forms.

### 6.2 Name normalization and RDF matching

Normalization is deliberately restrictive:

1. Unicode NFKD normalization.
2. Removal of combining marks, including vocalization.
3. Standardization of Hebrew and ASCII quotation marks and hyphens.
4. Replacement of punctuation and repeated whitespace with one space.
5. Trimming and Unicode case-folding.

It does not use edit distance, embeddings, or semantic inference.

The matching sequence is:

1. Compare the normalized effective source label with every Hebrew RDF alias.
2. If exactly one work matches, assign `exact_rdf_alias`.
3. Otherwise search the citation for a complete RDF alias, preferring longer
   aliases and suppressing redundant shorter matches.
4. A unique citation match is provisional until confirmed.
5. Multiple candidates become `ambiguous`; no candidate becomes `unmatched`.
6. Apply the confirmed mappings and explicit non-work dispositions in
   `print_work_decisions.json`.

Current work assignment:

| Population                       | Rows | Source rows with assertions | Without assertions |
|----------------------------------|-----:|----------------------------:|-------------------:|
| All retained print rows          |  316 |                         243 |                 73 |
| Canonical occurrences            |  268 |                         202 |                 66 |
| Duplicate evidence rows          |   48 |                          41 |                  7 |

The canonical assignments comprise 196 exact RDF-alias matches, four
Daniel-confirmed work mappings, one Mia-confirmed citation inference, and one
active row covered by the confirmed `ספרי זוטא דברים` → `דברים זוטא` label
rule. Of the 66 active rows without an RDF work, 53 have the explicit disposition
`outside_scope` because they concern halakhic midrash, and 13 have the explicit
disposition `bibliographic_container` because they are multi-work anthologies.

### 6.3 Corrections and duplicates

The current correction layer contains 99 applied row corrections. It covers:

- Daniel Caine's definite year, place, citation, work-label, and duplicate
  corrections;
- full publication ranges that the original single-year column truncated;
- the verified correction of Buber's *Midrash Mishle* to 1893 (תרנ"ג), rather
  than the conflicting proposed value 1813;
- the added 2013 Milikowsky critical edition of *Seder Olam*, NLI MMS
  `990035651390205171`;
- duplicate links confirmed by the source's `כפולה` label and matching work,
  editor, year, and place;
- Daniel's later decisions on digital-resource exclusion, Buber edition type,
  effective citations, primary place, and work classification.

A duplicate remains in `prints.csv` and points to its canonical `print_id`
through `duplicate_of`. This is the sole canonical duplicate signal; active
rows are derived by testing that `duplicate_of` is empty. `source_print_type`
preserves labels such as `כפולה` but is not interpreted downstream.

The duplicate audit resolved the two formerly unmatched `כפולה` labels. Row
143 is the same 1512 Constantinople *Midrash Rabbah* printing as row 126; its
distinct Numbers Rabbah claim targets row 126 through
`print_work_assertions.csv`. Row 217 is not a duplicate: it is the distinct
2005 Mossad Bialik edition, whereas row 45 is Shapira-Lavi's 1997/1998 thesis.
Rows 43 and 144 are now also linked as duplicate evidence for one Buber 1885
edition, with row 144 canonical.

### 6.4 NLI search and review

The first search uses canonical RDF title plus publication year. If it returns
no candidates, the pipeline tries the title without the year. A source-provided
MMS ID is queried exactly.

Candidate scoring is:

| Evidence                                                  | Contribution |
|-----------------------------------------------------------|-------------:|
| Whole-title similarity or work-token overlap              |   up to 0.45 |
| Exact four-digit year in publication fields or MARC `008` |         0.35 |
| Citation-token overlap with title/publication/creators    |   up to 0.18 |
| Digital service present                                   |         0.02 |

Automatic acceptance requires score ≥ 0.85, a lead ≥ 0.12 over the next
candidate, and both title and year evidence. A work phrase buried in an
unrelated title does not pass the title gate.

The later citation-aware review score combines 55% of that candidate score,
35% citation-token overlap, and 10% normalized sequence similarity. Outside
the explicit catalogue-verification list, it resolves only a unique leader
with score ≥ 0.55 and margin ≥ 0.07. Otherwise the row remains
`needs_research` without an asserted MMS ID.

The reproducible deep pass executes 739 unique bounded or exact queries across
270 selected/open rows in the recorded search run. In the current normalized
result, 101 retained rows remain unresolved; the exact-query
part guarantees that every selected family member is present even when a broad
title search does not return it. Direct inspection produced 36 explicit Codex
catalogue verifications. Rejected search paths remain recoverable from cached
evidence and Git history; the current decision manifest retains only
preferred, included, and still-open choices.

Current NLI outcome:

| Status                         |    Rows | Meaning                                                               |
|--------------------------------|--------:|-----------------------------------------------------------------------|
| Resolved with preferred MMS ID |     167 | A record family is selected                                           |
| Resolved duplicate             |      48 | Preserved evidence row; canonical occurrence carries the NLI decision |
| Needs research                 |     101 | No preferred MMS ID is asserted                                       |
| **Total**                      | **316** |                                                                       |

Reviewer provenance is one decision by Mia, one duplicate decision by Eliezer,
and 314 reviewed rows by Codex. `Codex` is explicitly marked as
`reviewer_type=ai`.

## 7. Manuscripts

### 7.1 Source-column mapping

| Original column | Meaning                         | Final field                                 |
|-----------------|---------------------------------|---------------------------------------------|
| A               | Project manuscript ID           | `project_manuscript_id`                     |
| B               | Priority group                  | `priority_group`                            |
| C               | Priority                        | `priority`                                  |
| D               | NLI MMS ID                      | `source_mms_value`, validated into `mms_id` |
| F               | Shelfmark/display label         | `shelfmark_label`                           |
| G               | Temporary work list             | `source_work_labels`                        |
| H               | Notes about those relationships | `source_work_notes`                         |
| I               | General notes                   | `notes`                                     |
| N               | Source record link              | `source_record_url`                         |

The importer reads 347 source rows from `Midrash Mss` and 54 from `Minor Mss`.
Three sequence/category-only placeholders are excluded, and two source rows can
refer to the same manuscript. The retained result contains 396 rows and 372
unique valid MMS IDs.

### 7.2 Manuscript-to-work assertions

One manuscript can contain several works, so the relationship is stored in
`manuscript_work_assertions.csv`, not as one selected work on the manuscript.

For each source row, the pipeline:

1. splits column G on semicolons, commas, and newlines;
2. searches each segment for complete normalized RDF aliases;
3. creates one assertion per recognized work while retaining the exact segment
   as `evidence` and the matching alias as `matched_alias`;
4. marks `relation_status=uncertain` when the segment contains `?`,
   `לפני בירור`, `לא מוכר`, `אנתולוג`, or `מקצת`;
5. retains unmatched segments for later curation without inventing a work.

Current assertion outcome:

| Result                                      |                        Count |
|---------------------------------------------|-----------------------------:|
| RDF-linked assertions                       |                          464 |
| Source claims without an uncertainty marker |                          453 |
| Mechanically uncertain assertions           |                           11 |
| Unmatched source segments                   | 70 across 61 manuscript rows |
| Manuscript rows with no work description    |                           59 |

The uncertainty keywords are a triage rule, not a scholarly determination.
Avi still needs to describe the nature of the relationship, after which the
11 uncertain assertions and any relevant unmatched segments can be presented
to Eliezer as concrete accept/reject questions.

### 7.3 Resolved MMS problems

The four former invalid-ID cases are closed:

|               Source row | Resolution                                                                                                |
|-------------------------:|-----------------------------------------------------------------------------------------------------------|
| `Midrash Mss` 53, 87, 92 | Excluded as spreadsheet-only placeholders with no substantive manuscript fields                           |
|        `Midrash Mss` 306 | Repaired to MMS `990000726390205171` from the duplicate shelfmark `Cod. Parm. 2269` in `Minor Mss` row 24 |

The malformed original row-306 value remains in `source_mms_value`; the repair
has correction ID, label, and evidence. Every retained manuscript row now has
a retrievable NLI record.

## 8. MARC retrieval and relationships

Exact manuscript MMS IDs are requested in batches of 40. Complete MARC is
normalized for convenient fields but retained in full. Parent MMS IDs come
from MARC `773 $w`.

For every discovered parent, sibling search uses
`alma.other_system_number=<parent MMS ID>`. A result is accepted as a sibling
only if its own `773 $w` explicitly points to that parent; this prevents other
identifiers indexed in the same search field from creating false siblings.

| Role        | Meaning                                                             |
|-------------|---------------------------------------------------------------------|
| `requested` | Directly supplied manuscript MMS ID or selected print-family record |
| `parent`    | Record referenced by a requested record's `773 $w`                  |
| `sibling`   | Non-requested record whose `773 $w` points to a discovered parent   |
| `related`   | Another retained record in the retrieved hierarchy                  |

| Scope           | Family records |               Requested | Parents | Siblings | Other related | Errors |
|-----------------|---------------:|------------------------:|--------:|---------:|--------------:|-------:|
| Manuscripts     |          1,515 |                     372 |      88 |    1,067 |             6 |      0 |
| Resolved prints |            405 | 168 selected family IDs |      16 |      234 |             0 |      0 |

Role counts can overlap because one MARC record can be both requested and a
parent. The flat relationship CSV therefore stores the full role list and
separate boolean flags rather than forcing one role.

## 9. Eliezer's decisions and Daniel Caine follow-up

The answers below are preserved as decision evidence. Sections 9.1 and 9.2
have been applied to the manifests and published data. Section 9.3 has been
turned into a self-contained questionnaire for Daniel Caine.

### 9.1 Seven halakhic-midrash labels absent from this RDF

No current RDF `mdr:Hibbur` has a Hebrew label or alias containing these
halakhic-midrash names. For each label, choose:

- **A:** it is an existing RDF work; provide its URI.
- **B:** add it as a new RDF work under the displayed canonical Hebrew name.
- **C:** map it to another/broader RDF entity; provide the URI.
- **D:** it is intentionally outside this dataset; leave it unresolved.

| Source label                 | Active rows | Eliezer answer: A–D | URI or replacement canonical name |
|------------------------------|------------:|---------------------|-----------------------------------|
| `מכילתא דרבי ישמעאל`         |          12 | D                   | —                                 |
| `מכילתא דרבי שמעון בר יוחאי` |           4 | D                   | —                                 |
| `מכילתא דברים`               |           2 | D                   | —                                 |
| `ספרא - תורת כהנים`          |          10 | D                   | —                                 |
| `ספרי במדבר`                 |          10 | D                   | —                                 |
| `ספרי דברים`                 |          11 | D                   | —                                 |
| `ספרי זוטא במדבר`            |           5 | D                   | —                                 |

One answer applies to all active rows carrying that label.

**Eliezer Answer:**

> All seven labels refer to halakhic midrashim, whereas the RDF is scoped to aggadic midrashim. They are therefore intentionally outside the scope of the dataset.
> 
> **Decision:** Select **D** for all seven labels. Leave them unresolved and do not link them to any RDF entity.

Exported as `work_mapping_status=outside_scope`. These rows are intentionally
unlinked, not pending work-identification review.


### 9.2 Twelve collection rows

For each row choose:

- **A:** map to `אוצר המדרשים` (`mdr:Hibbur_OtzarHamidrashim`).
- **B:** map to `בתי מדרשות` (`mdr:Hibbur_BateiMidrashot`).
- **C:** create a separate collection work using the cited title.
- **D:** treat it only as a bibliographic container; do not assign one RDF work.

| Row | Citation                                                               | Working recommendation | Eliezer answer: A–D |
|----:|------------------------------------------------------------------------|------------------------|---------------------|
| 218 | א' ילינק, בית המדרש א–ו, לייפציג תרי"ג–תרל"ח                           | C                      | D                   |
| 219 | ח"מ הורוויץ, אגדת אגדות, ברלין תרמ"א                                   | C                      | D                   |
| 220 | ח"מ הורוויץ, בית עקד האגדות, פרנקפורט תרמ"א–תרמ"ב                      | C                      | D                   |
| 221 | ח"מ הורוויץ, ספר תוספתא עתיקתא, פרנקפורט תר"ן                          | C                      | D                   |
| 223 | ש"א ורטהימר, ספר לקט מדרשים, ירושלים תרס"ג                             | C                      | D                   |
| 224 | ש"א ורטהימר, ספר אוצר מדרשים כתבי יד, ירושלים (?) תרע"ג                | C                      | D                   |
| 225 | ש"א ורטהימר, ספר מדרשים כתבי יד, ירושלים תרפ"ג                         | C                      | D                   |
| 226 | א' גרינהוט, ספר הלקוטים, ירושלים תרנ"ח–תרס"ד                           | C                      | D                   |
| 227 | י"ד אייזנשטיין, אוצר מדרשים, ניו יורק תרע"ה                            | A                      | D                   |
| 228 | ל' גינצבורג, גנזי שכטר א, ניו יורק תרפ"ח                               | C                      | D                   |
| 229 | ע' דשא־הלוי, ספר ילקוט מדרשים, צפת תשס"ג–תשס"ז                         | C                      | D                   |
| 230 | Mann, *The Bible as Read and Preached in the Old Synagogue*, 1940–1966 | D                      | D                   |

Row 317 is closed as a duplicate of row 227. Eliezer's answer also reverses the
earlier assignment of row 222 to `בתי מדרשות`.

**Eliezer Answer:**

> All of these rows refer to modern anthologies or collections containing multiple distinct works, often several dozen or more. Many of the works they contain are minor works. These collections should therefore be treated as bibliographic containers rather than as individual RDF works.
>
> **Decision:** Select **D** for all rows. Do not assign a single RDF work to any of these citations. The relevant assertions should eventually be assigned to the individual works contained within each collection. We do not currently have RDF entities for all of these individual works, particularly the minor works, so these mappings will need to be added later.
>
> This also affects rows 222 and 227:
>
> * **Row 222** should not be mapped to `mdr:Hibbur_BateiMidrashot`, since *Batei Midrashot* is itself a collection of multiple works rather than a single work.
> * **Row 227** should likewise not be mapped to `mdr:Hibbur_OtzarHamidrashim`, for the same reason.
>
> More generally, `mdr:Hibbur_BateiMidrashot` and `mdr:Hibbur_OtzarHamidrashim` should be removed from the RDF as works, since they represent collections of multiple works rather than individual works.

These rows now have `work_mapping_status=unresolved`: they intentionally lack a
single embedded work, and individual contained-work claims can be added to
`print_work_assertions.csv`. This applies to every row carrying the source
label `ספרי אסופות של מדרשים`, including row 222. The two collection
URIs are excluded from the effective RDF projection by
`data/source/rdf_work_exclusions.json`; the imported JSON-LD remains unchanged
as source evidence.

### 9.3 Specific bibliographic/work questions

| Question                                                                                                         | Options                                                                                                                      | Working recommendation | Daniel answer |
|------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------|------------------------|----------------|
| Rebecca Ulmer, Atlanta 1997 (row 18): which work?                                                                | A `פסיקתא רבתי`; B keep `תנחומא - ילמדנו`; C other URI; D unresolved                                                         | A                      | A — row 18 and the already matching row 168 are `פסיקתא רבתי` |
| Do the Atzmon dissertation rows 35–36 and Atzmon–Tabory synopsis row 190 each cover both parts of Esther Rabbah? | A all cover both; B retain part-specific mapping; C dissertation part-specific/synopsis both; D provide mapping              | C                      | D — row 35 `אסתר רבה ב`; row 36 `אסתר רבה`; exclude digital row 190 |
| Primary place when publication and printing places differ                                                        | A publication/edition place, retain printing place separately; B reverse; C no primary, retain both                          | A                      | A — use the edition place (`מקום ההדרה`) |
| Prefix `דפוס ראשון:` (all occurrences, including rows 113, 143, 172, 176, 191, 194, 197, 233, and 297)             | A remove from source and normalized citation; B retain in both; C preserve source citation but omit from normalized citation | C                      | Remove it from every effective citation; preserve the untouched source cell as evidence |

For the four *Deuteronomy Zuta* rows, please answer each line:

|        Row | Exact decision requested                                        | Options                                                                                              | Answer |
|-----------:|-----------------------------------------------------------------|------------------------------------------------------------------------------------------------------|--------|
| 43 and 144 | Are these one Buber 1885 edition?                               | A yes, keep row 144 as canonical; B yes, keep row 43; C no, explain distinction                      | A      |
|        152 | Is the Vienna 1865 entry erroneous?                             | A merge into the Buber 1885 edition; B keep as a separate `תנחומא - ילמדנו` occurrence; C exclude it |        |
|        206 | The cell contains Buber 1885 and Amos Geula's 2007 dissertation | A split and keep both; B keep only Buber; C keep only Geula; D exclude both                          |        |

For edition inclusion, please choose the requested code:

|     Row(s) | Resource                                           | Options                                                                                                          | Working recommendation | Answer |
|-----------:|----------------------------------------------------|------------------------------------------------------------------------------------------------------------------|------------------------|--------|
|         81 | אוצר עדי הנוסח לספרות התנאית                       | A edition of Mekhilta only; B resource for all covered Tannaitic works; C exclude from print occurrences         | C                      | C      |
|         87 | חומש תורה שלמה                                     | A edition of Mekhilta de-Rabbi Shimon only; B resource for every embedded work; C exclude from print occurrences | C                      |        |
|         92 | Malbim, התורה והמצוה                               | A edition of Sifra only; B resource for every embedded work; C exclude from print occurrences                    | C                      |        |
|        153 | Buber's Tanhuma, Vilna 1883                        | A classify as critical edition; B retain without that classification                                             | A                      | A; the rule applies to every Buber edition |
| 41 and 205 | Kadari thesis and later article on מדרש תשובת יונה | A keep both occurrences; B keep article only; C keep thesis only                                                 | B                      | A; retain both as critical editions |

Row 95 is not open: Daniel's explicit classification as a critical edition is
already applied. The 1893 year correction and the Milikowsky addition are also
closed and therefore do not appear above.

**Eliezer Answer:**

> These questions should be referred to Daniel Caine, who is the expert on these editions and can provide the appropriate bibliographic and work-level decisions.

Daniel's follow-up answers above are applied. The remaining open decisions are
rows 152 and 206 (the unresolved Deuteronomy Zuta records) and rows 87 and 92
(broad resources that may not belong in the occurrence list). The original
self-contained handoff remains at [Questions for Daniel Caine about the
print-edition list](questions-for-daniel-caine.md) as provenance.


## 10. Work remaining after Eliezer

| Owner              | Work                                                                                                                                                                  |                                       Current population |
|--------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------:|
| Daniel Caine       | Answer the remaining bibliographic and work-level questions (rows 87, 92, 152, and 206)                                                                                |                                     4 specific decisions |
| Mia/Codex          | Apply Daniel's answers and rerun affected print-to-NLI searches                                                                                                        |                         Depends on Daniel's answers |
| Catalogue review   | Resolve remaining print NLI families                                                                                                                                  |                                                 103 rows |
| Eliezer/Avi (?)    | Classify the nature and certainty of each manuscript–work claim (for example, full identification, probable identification, excerpt, related material, or unresolved) |        70 unmatched segments and 11 uncertain assertions |
| Eliezer/Avi (?)    | Supply work descriptions where column G is empty                                                                                                                      |                                       59 manuscript rows |
| Eliezer/others (?) | Review all relationships once the work is done                                                                                                                        |                     Not yet ready as an answerable batch |

## 11. Reproduction

Run from the repository root. Working files go under the ignored `_work`
directory; published results go directly under `data/derived/occurrences`.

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

The workbook builder then reads `_work/dataset_enriched.json` and
`_work/print_nli_review.json` and writes the XLSX under `outputs/`.

## 12. Verification

The current pipeline passes eight unit tests covering spreadsheet formula
fallbacks, Hebrew normalization, XLSX parsing, print scoring safeguards,
correction loading, and application of human work decisions.

The published build is checked for:

- exact row-count agreement between JSON and CSV outputs;
- spreadsheet-safe `NNL_ALEPH` identifiers in published CSVs, with the
  underlying 18 digits preserved exactly;
- zero missing MMS IDs among retained manuscript rows;
- zero NLI retrieval/family-expansion errors;
- complete preferred-ID references to candidate evidence;
- valid XLSX ZIP structure and no detected formula errors in the review
  workbook.
