# Questions for Daniel Caine about the print-edition list

Daniel, we would appreciate your decisions on the bibliographic and work-level
questions below. Everything needed to answer is included here; you do not need
the project spreadsheets or repository.

For each question, please give the letter of the best answer. If none is
correct, write the correction in your own words. The row numbers are included
only so that we can apply your answers to the data accurately.

## 1. Rebecca Ulmer's 1997 Atlanta publication

The source list has this occurrence:

- **Row 18:** `ר' אולמר, 1997, אטלנטה`
- It is currently classified as a critical edition of `תנחומא–ילמדנו`.
- A duplicate entry elsewhere in the same source gives the fuller title:
  *Pesiqta rabbati: a synoptic edition of Pesiqta rabbati based upon all
  extant manuscripts and the editio princeps* (Atlanta, 1997).
- The matching National Library of Israel record is titled
  `פסיקתא רבתי: סינופסיס לפסיקתא רבתי`, edited by Rebecca Ulmer.

Which work should this occurrence represent?

- **A — פסיקתא רבתי:** reclassify it as an edition of *Pesiqta Rabbati*.
- **B — תנחומא–ילמדנו:** retain the present classification.
- **C — another work:** please give the work name.
- **D — unresolved:** do not assign a work until further evidence is found.

**Daniel's answer:**

`A` — classify row 18 as `פסיקתא רבתי`; row 168 is likewise
`פסיקתא רבתי`.

## 2. Scope of the Esther Rabbah resources

The RDF authority treats `אסתר רבה – חלק א` and `אסתר רבה – חלק ב` as
separate works. The source list currently assigns these three resources as
follows:

| Row | Resource as recorded | Date/place | Current work assignment |
|---:|---|---|---|
| 35 | A. Atzmon dissertation | Ramat Gan, 2006 | Esther Rabbah, part I only |
| 36 | J. Tabory and A. Atzmon | Jerusalem, 2014 | Esther Rabbah, part II only |
| 190 | J. Tabory and A. Atzmon (eds.), *Midrash Esther Rabbah: a synoptic edition* (formerly at `www.schechter.ac.il/raba.asp`) | Online, recorded as 2014 | Esther Rabbah, part I only |

The NLI record selected for row 190 is titled `מדרש אסתר רבה: מהדורה
ביקורתית על פי כתבי יד`, by Joseph Tabory and Arnon Atzmon. We need to know
whether each resource covers part I, part II, or both.

- **A — all three cover both parts:** assign rows 35, 36, and 190 to both
  Esther Rabbah parts.
- **B — keep the part-specific assignments:** row 35 is part I, while row 36
  is part II; please state whether row 190 is part I or part II.
- **C — dissertation part-specific, later synopsis both:** keep the
  dissertation row(s) part-specific and assign the Tabory–Atzmon synopsis to
  both parts. Please clarify which of rows 35 and 36 are dissertation records.
- **D — another mapping:** please list `row 35 = …`, `row 36 = …`, and
  `row 190 = …`.

If you know the current URL for the online synopsis, please add it.

**Daniel's answer:**

`D` — row 35 is `אסתר רבה ב`; row 36 is `אסתר רבה`. Remove row 190
because digital databases are outside the list for now.

## 3. Publication place versus printing place

Some editions name both a publisher's place and a printer's place. For
example, Buber's 1885 *Liqutim mi-Midrash Elleh ha-Devarim Zuta* is described
in the source material with Vienna and Pressburg in different places.

Which rule should the dataset use? In every option, both statements will be
preserved when the source provides them; the question is only which one should
fill the single primary `place` field.

- **A — publication place primary:** use the place of publication as the
  primary place and retain the printing place separately.
- **B — printing place primary:** use the printing place as primary and retain
  the publication place separately.
- **C — no primary place:** retain both with their roles and leave the primary
  place empty when they differ.

**Daniel's answer:**

Use the edition place (`מקום ההדרה`) rather than the printing place. This is
recorded operationally as option A, with the source wording preserved.

## 4. The label `דפוס ראשון:` (“first printing”)

Several citations begin with the editorial prefix `דפוס ראשון:`. The
underlying bibliographic title does not necessarily contain that phrase.
Examples in the list are:

- Row 113: `דפוס ראשון: ספרי דברים, ונציה ש"ה.`
- Row 143: `דפוס ראשון: מדרש רבה, קושטא רע"ב.`
- Row 176: `דפוס ראשון: מדרש חמש מגילות, קושטא ר"פ.`
- Row 191: `דפוס ראשון: א' ילינק, בית המדרש א, לייפציג תרי"ג.`
- Row 197: `דפוס ראשון: חבור המעשיות והמדרשות, קושטא רע"ט.`
- Row 233: `דפוס ראשון: פסיקתא זוטרתא או רבתי, ונציה ש"ו.`
- Row 297: `דפוס ראשון: תנא דבי אליהו, ונציה שנ"ח.`

Row 126 was also flagged in the earlier question list, but its current source
text is simply `מדרש רבה, קושטא רע"ב.` and contains no such prefix.

How should we handle the prefix?

- **A — remove it everywhere:** remove it from both the preserved source
  citation and the normalized citation.
- **B — retain it everywhere:** retain it in both fields.
- **C — preserve as evidence only:** keep it verbatim in the source citation,
  but omit it from the normalized citation used for matching and display.

If row 126 should in fact contain `דפוס ראשון:`, please say so explicitly.

**Daniel's answer:**

Remove `דפוס ראשון:` from every relevant effective citation. The original
spreadsheet cell remains preserved as source evidence.

## 5. Four records connected with Deuteronomy Zuta

### 5a. Are rows 43 and 144 the same Buber edition?

- **Row 43:** `ש' בובר, תרמ"ה`; the structured place was Lyck and the year was
  mistakenly entered as 1985. The year has already been corrected to 1885.
- **Row 144:** `ש' בובר, לקוטים ממדרש אלה הדברים זוטא, וינה תרמ"ה.`
- Both rows currently resolve to the same NLI edition record, whose title is
  `לקוטים ממדרש אלה הדברים רבה [צ"ל זוטא] ... שלמה באבער`.

- **A — same edition, row 144 canonical:** retain row 43 as duplicate evidence
  pointing to the fuller row 144.
- **B — same edition, row 43 canonical:** retain row 144 as duplicate evidence
  pointing to row 43.
- **C — distinct editions:** keep both and explain the bibliographic
  distinction, including the correct place(s).

**Daniel's answer:**

`A` — rows 43 and 144 are duplicates; keep row 144 as canonical.

### 5b. Vienna 1865 entry

- **Row 152:** `לקוטים ממדרש אלה הדברים זוטא, מהד' ש' בובר, וינה תרכ"ה.`
- It is dated 1865 and is currently classified under `תנחומא–ילמדנו`.
- This conflicts with the title and with the known Buber 1885 record above.

- **A — erroneous duplicate:** merge it into the Buber 1885 Deuteronomy Zuta
  edition and retain it only as corrected/duplicate evidence.
- **B — separate Tanhuma–Yelamdenu occurrence:** keep the 1865 Vienna record as
  a distinct occurrence under its current work.
- **C — exclude it:** treat the row as erroneous and do not retain it as a
  print occurrence.
- **D — another correction:** please supply the correct work, year, place, and
  title.

**Daniel's answer:**

### 5c. Combined Buber and Geula titles

Row 206 currently contains two publications in one cell:

1. `ש' בובר, ליקוטים ממדרש אלה הדברים רבה [זוטא], פרסבורג תרמ"ה.`
2. `ע' גאולה, מדרשי אגדה אבודים הידועים מאשכנז בלבד: אבכיר, אספה ודברים
   זוטא`, doctoral dissertation, Hebrew University of Jerusalem, 2007.

The row is currently represented as one 1885 Deuteronomy Zuta occurrence.

- **A — split and keep both:** create separate occurrences for Buber 1885 and
  Geula 2007.
- **B — keep only Buber:** retain the Buber edition and omit the dissertation.
- **C — keep only Geula:** retain the dissertation and omit Buber here.
- **D — exclude both.**

If you choose A, please also state whether Buber's item is the same edition as
rows 43/144, so that we can avoid three copies of one occurrence.

**Daniel's answer:**

## 6. What belongs in the print-edition occurrence list?

The dataset is intended to record editions or textual resources for individual
midrashic works. It should not automatically create one occurrence for every
work quoted or embedded in a broad reference resource. Please decide the five
cases below.

### 6a. *Otzar Edei ha-Nusaḥ le-Sifrut ha-Tannait*

- **Row 81:** Shamma Friedman and Leib Moscovitz, `אוצר עדי הנוסח לספרות
  התנאית`, an online textual-witness resource (recorded as 2004).
- It is currently listed under *Mekhilta de-Rabbi Ishmael*.

- **A:** keep it as an edition/resource for Mekhilta de-Rabbi Ishmael only.
- **B:** create occurrences for every Tannaitic work it covers.
- **C:** exclude it from the print-edition occurrence list.

**Daniel's answer:**

`C` — exclude row 81. Digital databases are outside the print-edition list
for now.

### 6b. *Ḥumash Torah Shelemah*

- **Row 87:** M. M. Kasher, `חומש תורה שלמה`, Jerusalem, recorded as 1992.
- It is currently listed under *Mekhilta de-Rabbi Shimon bar Yohai* even
  though the resource embeds material from multiple works.

- **A:** keep it as an edition/resource for Mekhilta de-Rabbi Shimon bar Yohai
  only.
- **B:** create occurrences for every midrashic work embedded in it.
- **C:** exclude it from the print-edition occurrence list.

**Daniel's answer:**

### 6c. Malbim, *Ha-Torah ve-ha-Mitzvah*

- **Row 92:** `פירוש המלבי"ם התורה והמצווה על חמישה חומשי תורה עם מכילתא
  ספרא וספרי, ורשה תרל"ה` (Warsaw, 1875).
- It is currently listed under *Sifra / Torat Kohanim* although the citation
  explicitly includes Mekhilta, Sifra, and Sifrei.

- **A:** keep it as an edition/resource for Sifra only.
- **B:** create occurrences for every embedded work.
- **C:** exclude it from the print-edition occurrence list.

**Daniel's answer:**

### 6d. Buber's 1883 Tanhuma

- **Row 153:** `מדרש תנחומא הקדום והישן, ש' בובר (מהדיר), וילנה תרמ"ג`
  (Vilna, 1883).
- It is retained as an occurrence of `תנחומא–ילמדנו`, but its edition type is
  currently not classified as critical.

- **A:** classify it as a critical edition.
- **B:** retain the occurrence without the critical-edition classification.

**Daniel's answer:**

`A` — classify this and every Buber edition as `מהדורה ביקורתית`.

### 6e. Tamar Kadari's thesis and later article

Two records concern `מדרש תשובת יונה הנביא` / *Midrash Jonah*:

- **Row 41:** Tamar Kadari thesis, Jerusalem, 1997; classified as a critical
  edition.
- **Row 205:** Tamar Kadari, `מדרש תשובת יונה הנביא`, *Kovetz Al Yad* 16
  (2002), pp. 67–84; also classified as a critical edition.

- **A:** keep both as separate occurrences.
- **B:** keep only the published 2002 article; omit the thesis.
- **C:** keep only the 1997 thesis; omit the article.

**Daniel's answer:**

`A` — keep both, and retain both classifications as `מהדורה ביקורתית`.

## Optional notes

Please add any broader rule that would help us handle similar cases
consistently (especially dissertations later published as articles, composite
anthologies, or reference resources containing many works).

**Daniel's notes:**
