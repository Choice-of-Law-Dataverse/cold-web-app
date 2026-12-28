import { describe, expect, it } from "vitest";
import { buildCaseAnalyzerPayload } from "./analyzerSubmission";

describe("buildCaseAnalyzerPayload", () => {
  it("names every field as the backend reads it, trimmed and without the empty ones", () => {
    const values = {
      caseCitation: " Citation ",
      decisionDate: "2015-04-27",
      jurisdiction: "Australia",
      choiceOfLawSections: "Sections.",
      themes: "Themes",
      caseAbstract: "Abstract.",
      caseRelevantFacts: "Facts.",
      casePILProvisions: "Art. 3",
      caseChoiceofLawIssue: "Issue?",
      caseCourtsPosition: "Position.",
      caseObiterDicta: "Aside.",
      caseDissentingOpinions: " ",
    };

    const { raw_data, ...fields } = buildCaseAnalyzerPayload(
      values,
      null,
      {},
      1,
    );

    expect(fields).toEqual({
      case_citation: "Citation",
      decision_date: "2015-04-27",
      jurisdiction: "Australia",
      choice_of_law_sections: "Sections.",
      themes: "Themes",
      abstract: "Abstract.",
      relevant_facts: "Facts.",
      legal_provisions: "Art. 3",
      choice_of_law_issue: "Issue?",
      courts_position: "Position.",
      obiter_dicta: "Aside.",
      draft_id: 1,
    });
    expect(JSON.parse(String(raw_data))).toMatchObject({
      draftId: 1,
      editedFields: values,
    });
  });
});
