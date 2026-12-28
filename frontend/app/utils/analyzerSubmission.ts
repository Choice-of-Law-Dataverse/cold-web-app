import type {
  AnalysisStepPayload,
  CaseAnalyzerSuggestionPayload,
  EditedAnalysisValues,
  JurisdictionInfo,
} from "~/types/analyzer";

export function buildCaseAnalyzerPayload(
  editedPayload: EditedAnalysisValues,
  jurisdictionInfo: JurisdictionInfo | null,
  analysisResults: Record<string, AnalysisStepPayload>,
  draftId: number,
): CaseAnalyzerSuggestionPayload {
  const payload: CaseAnalyzerSuggestionPayload = {
    case_citation: sanitizeAnalyzerField(editedPayload.caseCitation),
    decision_date: sanitizeAnalyzerField(editedPayload.decisionDate),
    jurisdiction: sanitizeAnalyzerField(editedPayload.jurisdiction),
    choice_of_law_sections: sanitizeAnalyzerField(
      editedPayload.choiceOfLawSections,
    ),
    themes: sanitizeAnalyzerField(editedPayload.themes),
    abstract: sanitizeAnalyzerField(editedPayload.caseAbstract),
    relevant_facts: sanitizeAnalyzerField(editedPayload.caseRelevantFacts),
    legal_provisions: sanitizeAnalyzerField(editedPayload.casePILProvisions),
    choice_of_law_issue: sanitizeAnalyzerField(
      editedPayload.caseChoiceofLawIssue,
    ),
    courts_position: sanitizeAnalyzerField(editedPayload.caseCourtsPosition),
    obiter_dicta: sanitizeAnalyzerField(editedPayload.caseObiterDicta),
    dissenting_opinions: sanitizeAnalyzerField(
      editedPayload.caseDissentingOpinions,
    ),
    draft_id: draftId,
  };

  payload.raw_data = JSON.stringify({
    draftId,
    jurisdiction: jurisdictionInfo,
    analysisResults,
    editedFields: editedPayload,
  });

  return payload;
}

export function sanitizeAnalyzerField(
  value: string | null | undefined,
): string | undefined {
  if (!value) {
    return undefined;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : undefined;
}

export function extractErrorMessage(err: unknown): string | null {
  if (err && typeof err === "object") {
    const data = (err as { data?: { detail?: unknown } }).data;
    if (data && typeof data === "object" && "detail" in data) {
      const detail = data.detail;
      if (typeof detail === "string") {
        return detail;
      }
    }
    if (
      "message" in err &&
      typeof (err as { message?: unknown }).message === "string"
    ) {
      return (err as { message: string }).message;
    }
  }
  return null;
}
