#!/usr/bin/env node
/** Build the human-review workbook from the generated occurrence dataset. */

import fs from "node:fs/promises";
import path from "node:path";

const artifactTool = await import(process.env.ARTIFACT_TOOL_PATH || "@oai/artifact-tool");
const { SpreadsheetFile, Workbook } = artifactTool;

function columnName(index) {
  let result = "";
  for (let value = index + 1; value > 0; value = Math.floor((value - 1) / 26)) {
    result = String.fromCharCode(65 + ((value - 1) % 26)) + result;
  }
  return result;
}

function spreadsheetNliIdentifier(value) {
  if (value === undefined || value === null || value === "") return value;
  const text = String(value);
  if (text.startsWith("NNL_ALEPH")) return text;
  return /^\d+$/.test(text) ? `NNL_ALEPH${text}` : text;
}

function flat(value, prefixNliIdentifier = false) {
  if (Array.isArray(value)) {
    return value
      .map((item) => prefixNliIdentifier ? spreadsheetNliIdentifier(item) : item)
      .join(" | ");
  }
  if (value === undefined || value === null) return "";
  return prefixNliIdentifier ? spreadsheetNliIdentifier(value) : value;
}

function headerStyle(range) {
  range.format.fill = "#1F4E78";
  range.format.font = { bold: true, color: "#FFFFFF", size: 10 };
  range.format.wrapText = true;
  range.format.verticalAlignment = "center";
  range.format.rowHeight = 32;
}

function addDataSheet(workbook, name, fields, rows, options = {}) {
  const sheet = workbook.worksheets.add(name);
  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(1);
  if (options.freezeColumns) sheet.freezePanes.freezeColumns(options.freezeColumns);
  const nliIdentifierFields = new Set(options.nliIdentifierFields || []);
  const matrix = [
    fields,
    ...rows.map((row) => fields.map((field) => flat(row[field], nliIdentifierFields.has(field)))),
  ];
  const lastColumn = columnName(fields.length - 1);
  const lastRow = matrix.length;
  sheet.getRange(`A1:${lastColumn}${lastRow}`).values = matrix;
  headerStyle(sheet.getRange(`A1:${lastColumn}1`));
  sheet.getRange(`A2:${lastColumn}${lastRow}`).format.font = { size: 9, color: "#222222" };
  sheet.getRange(`A2:${lastColumn}${lastRow}`).format.verticalAlignment = "top";
  sheet.getRange(`A1:${lastColumn}${lastRow}`).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D9E2F3",
  };
  sheet.tables.add(`A1:${lastColumn}${lastRow}`, true, `${name.replace(/[^A-Za-z0-9]/g, "")}Table`);
  for (const [field, width] of Object.entries(options.widths || {})) {
    const index = fields.indexOf(field);
    if (index >= 0) sheet.getRange(`${columnName(index)}:${columnName(index)}`).format.columnWidth = width;
  }
  for (const field of options.wrapFields || []) {
    const index = fields.indexOf(field);
    if (index >= 0) sheet.getRange(`${columnName(index)}2:${columnName(index)}${lastRow}`).format.wrapText = true;
  }
  for (const field of options.textFields || []) {
    const index = fields.indexOf(field);
    if (index >= 0) sheet.getRange(`${columnName(index)}2:${columnName(index)}${lastRow}`).setNumberFormat("@");
  }
  for (const field of options.identifierFormulaFields || []) {
    const index = fields.indexOf(field);
    if (index < 0) continue;
    const formulas = rows.map((row) => {
      const value = flat(row[field], nliIdentifierFields.has(field));
      return [value === "" ? "" : `="${String(value).replaceAll('"', '""')}"`];
    });
    sheet.getRange(`${columnName(index)}2:${columnName(index)}${lastRow}`).formulas = formulas;
    sheet.getRange(`${columnName(index)}2:${columnName(index)}${lastRow}`).setNumberFormat("@");
  }
  return { sheet, lastRow, lastColumn };
}

function colorInputColumns(sheet, fields, rowCount, inputFields) {
  for (const field of inputFields) {
    const index = fields.indexOf(field);
    if (index < 0) continue;
    sheet.getRange(`${columnName(index)}2:${columnName(index)}${rowCount}`).format.fill = "#FFF2CC";
  }
}

function addStatusFormatting(range) {
  range.conditionalFormats.add("containsText", {
    text: "resolved",
    format: { fill: "#E2F0D9", font: { color: "#375623", bold: true } },
  });
  range.conditionalFormats.add("containsText", {
    text: "needs_research",
    format: { fill: "#FCE4D6", font: { color: "#9C0006", bold: true } },
  });
  range.conditionalFormats.add("containsText", {
    text: "in_progress",
    format: { fill: "#DDEBF7", font: { color: "#1F4E78", bold: true } },
  });
}

async function main() {
  const datasetPath = process.argv[2];
  const reviewPath = process.argv[3];
  const outputPath = process.argv[4];
  const previewDir = process.argv[5];
  if (!datasetPath || !reviewPath || !outputPath || !previewDir) {
    throw new Error("usage: build_review_workbook.mjs DATASET_JSON REVIEW_JSON OUTPUT_XLSX PREVIEW_DIR");
  }

  const dataset = JSON.parse(await fs.readFile(datasetPath, "utf8"));
  const review = JSON.parse(await fs.readFile(reviewPath, "utf8"));
  const workbook = Workbook.create();

  const guide = workbook.worksheets.add("Guide");
  guide.showGridLines = false;
  guide.getRange("A1:H1").merge();
  guide.getRange("A1").values = [["Midrash Atlas — print NLI review interface"]];
  guide.getRange("A1:H1").format.fill = "#17365D";
  guide.getRange("A1:H1").format.font = { bold: true, color: "#FFFFFF", size: 18 };
  guide.getRange("A1:H1").format.rowHeight = 34;
  guide.getRange("A3:B3").values = [["Workflow", "What to do"]];
  headerStyle(guide.getRange("A3:B3"));
  guide.getRange("A4:B8").values = [
    ["1", "Filter Print Review to review_status = needs_research for the remaining open cases."],
    ["2", "Use print_id to inspect all matching rows in Print Candidates."],
    ["3", "Review Codex dispositions and change candidates to preferred, include, reject, or needs_research as needed."],
    ["4", "Return to Print Review and update the yellow policy columns when evidence changes the result."],
    ["5", "Set review_status to resolved only when the selected record family is complete; record yourself as the reviewer."],
  ];
  guide.getRange("A10:B10").values = [["Record level", "Meaning"]];
  headerStyle(guide.getRange("A10:B10"));
  const recordLevels = Object.entries(review.record_level_values);
  guide.getRange(`A11:B${10 + recordLevels.length}`).values = recordLevels;
  guide.getRange("D3:E3").values = [["Field", "Meaning"]];
  headerStyle(guide.getRange("D3:E3"));
  guide.getRange("D4:E14").values = [
    ["preferred_mms_id", "Principal NLI record chosen for the print edition. NLI identifiers use the NNL_ALEPH prefix so Excel preserves every digit."],
    ["preferred_record_level", "Structural level of the preferred record; use the definitions at left."],
    ["parent_mms_id", "Host/parent record, when the preferred record is a child or volume."],
    ["volume_mms_ids", "All volume records belonging to the edition, separated by |."],
    ["digital_mms_ids", "Digitized manifestations to retain, separated by |."],
    ["selection_reason", "Short evidence-based explanation for the choice."],
    ["review_status", "unreviewed, in_progress, resolved, or needs_research."],
    ["reviewer", "Reviewer name; Codex identifies the AI catalogue-review pass."],
    ["reviewer_type", "human or ai; preserves who performed the review."],
    ["review_method", "manual or the named reproducible review policy."],
    ["reviewed_at", "Review date in YYYY-MM-DD format."],
  ];
  guide.getRange("D16:E16").values = [["Multivolume policy", "Meaning"]];
  headerStyle(guide.getRange("D16:E16"));
  guide.getRange("D17:E20").values = [
    ["Keep the edition together", "Select one preferred record and explicitly list its parent, volumes, and digital records."],
    ["Do not collapse hierarchy", "A parent, edition record, volume, and analytic child remain distinct records with distinct roles."],
    ["Include evidence", "Keep the automatic candidates and scores even when the reviewed selection differs."],
    ["Uncertain cases", "Use needs_research; do not force a single MMS ID when the hierarchy remains unclear."],
  ];
  guide.getRange("A3:E20").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
  guide.getRange("A4:E20").format.wrapText = true;
  guide.getRange("A:A").format.columnWidth = 20;
  guide.getRange("B:B").format.columnWidth = 58;
  guide.getRange("C:C").format.columnWidth = 3;
  guide.getRange("D:D").format.columnWidth = 26;
  guide.getRange("E:E").format.columnWidth = 66;

  const summary = workbook.worksheets.add("Summary");
  summary.showGridLines = false;
  summary.getRange("A1:D1").merge();
  summary.getRange("A1").values = [["Dataset and review status"]];
  summary.getRange("A1:D1").format.fill = "#17365D";
  summary.getRange("A1:D1").format.font = { bold: true, color: "#FFFFFF", size: 16 };
  summary.getRange("A3:B3").values = [["Metric", "Value"]];
  headerStyle(summary.getRange("A3:B3"));
  const correctionDoc = dataset.print_source_corrections || { row_corrections: [], open_questions: [] };
  const printAssertionIds = new Set((dataset.print_work_assertions || []).map((row) => row.print_id));
  summary.getRange("A4:B16").values = [
    ["RDF works", dataset.works.length],
    ["Print rows", dataset.prints.length],
    ["Active canonical prints", dataset.prints.filter((row) => !row.duplicate_of).length],
    ["Inactive duplicate rows", dataset.prints.filter((row) => row.duplicate_of).length],
    ["Prints with RDF work", printAssertionIds.size],
    ["Open active work mappings", dataset.prints.filter((row) => !row.duplicate_of && !printAssertionIds.has(row.print_id)).length],
    ["NLI accepted automatically", dataset.prints.filter((row) => row.automatic_nli_match_status === "accepted").length],
    ["NLI needs review automatically", dataset.prints.filter((row) => row.automatic_nli_match_status === "needs_review").length],
    ["NLI not found automatically", dataset.prints.filter((row) => row.automatic_nli_match_status === "not_found").length],
    ["Candidate associations", review.print_candidates.filter((row) => row.candidate_mms_id).length],
    ["Manuscript source rows", dataset.manuscripts.length],
    ["All review-queue items", dataset.review_queue.length],
    ["Open Daniel correction questions", correctionDoc.open_questions.filter((row) => row.status !== "resolved").length],
  ];
  summary.getRange("A18:B18").values = [["Review completion", "Live value"]];
  headerStyle(summary.getRange("A18:B18"));
  summary.getRange("A19:A22").values = [["Resolved prints"], ["In-progress prints"], ["Needs research"], ["Unreviewed prints"]];
  const reviewLastRow = review.print_review.length + 1;
  summary.getRange("A3:B22").format.borders = { preset: "all", style: "thin", color: "#D9E2F3" };
  summary.getRange("A:A").format.columnWidth = 34;
  summary.getRange("B:B").format.columnWidth = 18;

  const printReview = addDataSheet(workbook, "Print Review", review.print_review_fields, review.print_review, {
    freezeColumns: 2,
    widths: {
      print_id: 14, source_row: 10, citation: 56, source_work_label: 24,
      work_label_he: 24, work_code: 12, work_uri: 34, work_match_method: 28,
      work_decision_id: 34, place: 18, year: 10, automatic_nli_status: 18,
      automatic_mms_id: 22, candidate_count: 12, top_candidate_mms_id: 22,
      top_candidate_title: 48, top_candidate_score: 12, preferred_mms_id: 22,
      preferred_record_level: 22, parent_mms_id: 22, volume_mms_ids: 34,
      digital_mms_ids: 34, selection_reason: 48, review_status: 18,
      reviewer: 16, reviewer_type: 14, review_method: 28, reviewed_at: 14,
    },
    wrapFields: ["citation", "top_candidate_title", "selection_reason"],
    textFields: ["automatic_mms_id", "top_candidate_mms_id", "preferred_mms_id", "parent_mms_id", "volume_mms_ids", "digital_mms_ids"],
    identifierFormulaFields: ["automatic_mms_id", "top_candidate_mms_id"],
    nliIdentifierFields: ["automatic_mms_id", "top_candidate_mms_id", "preferred_mms_id", "parent_mms_id", "volume_mms_ids", "digital_mms_ids"],
  });
  colorInputColumns(printReview.sheet, review.print_review_fields, printReview.lastRow, [
    "preferred_mms_id", "preferred_record_level", "parent_mms_id", "volume_mms_ids",
    "digital_mms_ids", "selection_reason", "review_status", "reviewer", "reviewer_type", "review_method", "reviewed_at",
  ]);
  const printReviewColumn = (field) => columnName(review.print_review_fields.indexOf(field));
  printReview.sheet.getRange(`${printReviewColumn("preferred_record_level")}2:${printReviewColumn("preferred_record_level")}${printReview.lastRow}`).dataValidation = {
    rule: { type: "list", values: Object.keys(review.record_level_values) },
  };
  printReview.sheet.getRange(`${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${printReview.lastRow}`).dataValidation = {
    rule: { type: "list", values: Object.keys(review.review_status_values) },
  };
  addStatusFormatting(printReview.sheet.getRange(`${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${printReview.lastRow}`));
  summary.getRange("B19:B22").formulas = [
    [`=COUNTIF('Print Review'!${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${reviewLastRow},"resolved")`],
    [`=COUNTIF('Print Review'!${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${reviewLastRow},"in_progress")`],
    [`=COUNTIF('Print Review'!${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${reviewLastRow},"needs_research")`],
    [`=COUNTIF('Print Review'!${printReviewColumn("review_status")}2:${printReviewColumn("review_status")}${reviewLastRow},"unreviewed")`],
  ];

  const candidates = addDataSheet(workbook, "Print Candidates", review.candidate_review_fields, review.print_candidates, {
    freezeColumns: 2,
    widths: {
      print_id: 14, source_row: 10, citation: 54, work_label_he: 24, work_code: 12,
      candidate_rank: 12, candidate_mms_id: 22, candidate_title: 48,
      candidate_publication: 44, candidate_creators: 34, candidate_parent_mms_ids: 28,
      automatic_record_level: 22, has_digital_service: 16, score: 10,
      score_reasons: 42, candidate_decision: 18, candidate_note: 44,
      reviewer: 16, reviewer_type: 14, reviewed_at: 14,
    },
    wrapFields: ["citation", "candidate_title", "candidate_publication", "candidate_creators", "score_reasons", "candidate_note"],
    textFields: ["candidate_mms_id", "candidate_parent_mms_ids"],
    identifierFormulaFields: ["candidate_mms_id", "candidate_parent_mms_ids"],
    nliIdentifierFields: ["candidate_mms_id", "candidate_parent_mms_ids"],
  });
  colorInputColumns(candidates.sheet, review.candidate_review_fields, candidates.lastRow, [
    "candidate_decision", "candidate_note", "reviewer", "reviewer_type", "reviewed_at",
  ]);
  const candidateDecisionColumn = columnName(review.candidate_review_fields.indexOf("candidate_decision"));
  candidates.sheet.getRange(`${candidateDecisionColumn}2:${candidateDecisionColumn}${candidates.lastRow}`).dataValidation = {
    rule: { type: "list", values: Object.keys(review.candidate_decision_values) },
  };

  const printFields = [
    "print_id", "source_row", "source_citation", "citation", "source_print_type", "print_type", "source_work_label",
    "work_label_for_matching", "work_mapping_status", "place",
    "year", "year_end", "duplicate_of", "source_correction_id",
    "source_correction_label", "source_correction_text", "digital_editions", "source_nli_mms_id", "nli_mms_id", "nli_match_status", "nli_candidate_count",
    "nli_candidate_mms_ids", "nli_top_candidate_title", "nli_top_candidate_score",
  ];
  addDataSheet(workbook, "Prints", printFields, dataset.prints, {
    freezeColumns: 2,
    widths: { citation: 56, source_print_type: 20, print_type: 20, source_work_label: 24, work_mapping_status: 20, digital_editions: 34, nli_candidate_mms_ids: 42, nli_top_candidate_title: 48 },
    wrapFields: ["citation", "source_correction_text", "digital_editions", "nli_candidate_mms_ids", "nli_top_candidate_title"],
    textFields: ["source_nli_mms_id", "nli_mms_id", "nli_candidate_mms_ids"],
    identifierFormulaFields: ["source_nli_mms_id", "nli_mms_id", "nli_candidate_mms_ids"],
    nliIdentifierFields: ["source_nli_mms_id", "nli_mms_id", "nli_candidate_mms_ids"],
  });

  const printAssertionFields = [
    "assertion_id", "print_id", "source_print_id", "work_label_he", "work_code",
    "work_uri", "work_nli_authority_ids", "evidence", "matched_alias", "source_field",
    "relation_status", "match_method", "automatic_match_method", "decision_id",
    "decided_by", "decided_at", "decision_note",
  ];
  addDataSheet(workbook, "Print Work Assertions", printAssertionFields, dataset.print_work_assertions || [], {
    freezeColumns: 3,
    widths: { assertion_id: 34, print_id: 16, source_print_id: 16, work_label_he: 28, work_uri: 38, work_nli_authority_ids: 34, evidence: 48, matched_alias: 28, source_field: 20, relation_status: 18, match_method: 30, automatic_match_method: 28, decision_id: 34, decision_note: 48 },
    wrapFields: ["evidence", "decision_note"],
    textFields: ["work_nli_authority_ids"],
    identifierFormulaFields: ["work_nli_authority_ids"],
    nliIdentifierFields: ["work_nli_authority_ids"],
  });

  addDataSheet(workbook, "Print Corrections", ["correction_id", "source_row", "status", "duplicate_of", "updates", "source_label", "source_text"], correctionDoc.row_corrections.map((row) => ({ ...row, updates: JSON.stringify(row.updates || {}) })), {
    freezeColumns: 2,
    widths: { correction_id: 30, source_row: 10, status: 12, duplicate_of: 12, updates: 40, source_label: 24, source_text: 80 },
    wrapFields: ["updates", "source_text"],
  });
  addDataSheet(workbook, "Open Questions", ["question_id", "source_rows", "topic", "owner", "question", "answer_options", "note", "source_text"], correctionDoc.open_questions.map((row) => ({
    ...row,
    answer_options: JSON.stringify(row.answer_options || {}),
  })), {
    freezeColumns: 2,
    widths: { question_id: 30, source_rows: 18, topic: 28, owner: 20, question: 64, answer_options: 64, note: 50, source_text: 80 },
    wrapFields: ["question", "answer_options", "source_text", "note"],
  });

  const manuscriptFields = [
    "source_id", "source_sheet", "source_row", "project_manuscript_id", "priority_group",
    "priority", "mms_id", "source_mms_value", "shelfmark_label", "source_work_labels",
    "source_work_notes", "notes", "source_record_url", "nli_record_found", "nli_title",
    "parent_mms_ids", "work_assertion_count", "source_correction_id",
    "source_correction_label", "source_correction_evidence",
  ];
  addDataSheet(workbook, "Manuscripts", manuscriptFields, dataset.manuscripts, {
    freezeColumns: 2,
    widths: { shelfmark_label: 38, source_work_labels: 42, source_work_notes: 42, notes: 42, source_record_url: 44, nli_title: 48, parent_mms_ids: 32 },
    wrapFields: ["shelfmark_label", "source_work_labels", "source_work_notes", "notes", "nli_title"],
    textFields: ["mms_id", "source_mms_value", "parent_mms_ids"],
    identifierFormulaFields: ["mms_id", "source_mms_value", "parent_mms_ids"],
    nliIdentifierFields: ["mms_id", "source_mms_value", "parent_mms_ids"],
  });

  const marcRelationshipFields = [
    "scope", "mms_id", "roles", "is_requested", "is_parent", "is_sibling",
    "parent_mms_ids", "record_kind", "title", "source_print_ids",
  ];
  addDataSheet(workbook, "MARC Relationships", marcRelationshipFields, dataset.nli_marc_relationships || [], {
    freezeColumns: 2,
    widths: { scope: 14, mms_id: 22, roles: 22, parent_mms_ids: 30, record_kind: 20, title: 56, source_print_ids: 40 },
    wrapFields: ["title", "source_print_ids"],
    textFields: ["mms_id", "parent_mms_ids"],
    identifierFormulaFields: ["mms_id", "parent_mms_ids"],
    nliIdentifierFields: ["mms_id", "parent_mms_ids"],
  });

  const assertionFields = [
    "assertion_id", "manuscript_source_id", "mms_id", "work_label_he", "work_code",
    "work_uri", "evidence", "matched_alias", "relation_status", "match_method",
  ];
  addDataSheet(workbook, "Work Assertions", assertionFields, dataset.manuscript_work_assertions, {
    freezeColumns: 2,
    widths: { assertion_id: 34, manuscript_source_id: 28, mms_id: 22, work_label_he: 28, work_uri: 36, evidence: 48, matched_alias: 28, relation_status: 18, match_method: 24 },
    wrapFields: ["evidence"],
    textFields: ["mms_id"],
    identifierFormulaFields: ["mms_id"],
    nliIdentifierFields: ["mms_id"],
  });

  const queueFields = [
    "review_id", "kind", "entity_id", "source_sheet", "source_row", "status",
    "reason", "evidence", "candidate_work_uris",
  ];
  addDataSheet(workbook, "Review Queue", queueFields, dataset.review_queue, {
    freezeColumns: 2,
    widths: { review_id: 36, kind: 26, entity_id: 28, source_sheet: 20, status: 16, reason: 34, evidence: 58, candidate_work_uris: 48 },
    wrapFields: ["reason", "evidence", "candidate_work_uris"],
  });

  const workFields = ["uri", "code", "label_he", "label_en", "aliases_he", "nli_authority_ids"];
  addDataSheet(workbook, "RDF Works", workFields, dataset.works, {
    widths: { uri: 40, code: 16, label_he: 28, label_en: 34, aliases_he: 58, nli_authority_ids: 34 },
    wrapFields: ["aliases_he", "label_en"],
    textFields: ["nli_authority_ids"],
    identifierFormulaFields: ["nli_authority_ids"],
    nliIdentifierFields: ["nli_authority_ids"],
  });

  const sourceFields = ["role", "name", "sha256", "url"];
  addDataSheet(workbook, "Sources", sourceFields, dataset.sources, {
    widths: { role: 26, name: 34, sha256: 68, url: 76 },
    wrapFields: ["url"],
    textFields: ["sha256"],
  });

  workbook.recalculate();
  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.mkdir(previewDir, { recursive: true });
  const previews = [
    ["Guide", "A1:E20", "guide.png"],
    ["Summary", "A1:B22", "summary.png"],
    ["Print Review", "A1:Z18", "print-review.png"],
    ["Print Candidates", "A1:S18", "print-candidates.png"],
    ["Prints", "A1:S18", "prints.png"],
    ["Print Corrections", "A1:G18", "print-corrections.png"],
    ["Open Questions", "A1:H10", "open-questions.png"],
    ["Manuscripts", "A1:T18", "manuscripts.png"],
    ["MARC Relationships", "A1:J18", "marc-relationships.png"],
    ["Work Assertions", "A1:J18", "work-assertions.png"],
    ["Review Queue", "A1:I18", "review-queue.png"],
    ["RDF Works", "A1:F18", "rdf-works.png"],
    ["Sources", "A1:D6", "sources.png"],
  ];
  for (const [sheetName, range, filename] of previews) {
    const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
    await fs.writeFile(path.join(previewDir, filename), new Uint8Array(await preview.arrayBuffer()));
  }
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(outputPath);
  const inspection = await workbook.inspect({
    kind: "sheet,table,formula",
    maxChars: 8000,
    tableMaxRows: 3,
    tableMaxCols: 6,
    options: { maxResults: 80 },
  });
  console.log(inspection.ndjson);
  const formulaErrors = await workbook.inspect({
    kind: "match",
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
    options: { useRegex: true, maxResults: 300 },
    summary: "final formula error scan",
  });
  console.log(formulaErrors.ndjson);
}

await main();
