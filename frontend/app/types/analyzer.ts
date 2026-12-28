import type { SSEEventStatus } from "~/utils/sseStream";

export interface JurisdictionInfo {
  legal_system_type: string;
  precise_jurisdiction: string;
  jurisdiction_code: string;
  confidence: string;
  reasoning: string;
}

export interface JurisdictionOption {
  id?: number;
  name: string;
  label: string;
  avatar?: string;
  coldId?: string;
  answerCoverage?: number;
}

export interface EditedAnalysisValues {
  caseCitation: string;
  decisionDate: string;
  jurisdiction: string;
  choiceOfLawSections: string;
  themes: string;
  caseAbstract: string;
  caseRelevantFacts: string;
  casePILProvisions: string;
  caseChoiceofLawIssue: string;
  caseCourtsPosition: string;
  caseObiterDicta: string;
  caseDissentingOpinions: string;
}

export interface CaseAnalyzerSuggestionPayload {
  draft_id?: number;
  username?: string;
  user_email?: string;
  model?: string;
  case_citation?: string;
  case_title?: string;
  court_name?: string;
  jurisdiction?: string;
  decision_date?: string;
  source_url?: string;
  is_common_law?: boolean;
  ratio_decidendi?: string;
  obiter_dicta?: string;
  dissenting_opinions?: string;
  courts_position?: string;
  relevant_facts?: string;
  legal_provisions?: string;
  choice_of_law_issue?: string;
  choice_of_law_sections?: string;
  themes?: string;
  abstract?: string;
  notes?: string;
  raw_data?: string | Record<string, unknown>;
}

export interface AnalysisStep {
  name: string;
  label: string;
  status: SSEEventStatus;
  confidence: string | null;
  reasoning: string | null;
  error: string | null;
}

export type AnalysisStepPayload = Record<string, unknown>;

/**
 * The analysis step that produces each form field, and the key holding the
 * field's value in that step's result. The jurisdiction field comes from
 * jurisdiction detection instead, and the user enters the decision date.
 */
export const ANALYZER_FIELD_SOURCES = {
  caseCitation: { step: "case_citation", key: "case_citation" },
  choiceOfLawSections: { step: "col_extraction", key: "col_sections" },
  themes: { step: "theme_classification", key: "themes" },
  caseAbstract: { step: "abstract", key: "abstract" },
  caseRelevantFacts: { step: "relevant_facts", key: "relevant_facts" },
  casePILProvisions: { step: "pil_provisions", key: "pil_provisions" },
  caseChoiceofLawIssue: { step: "col_issue", key: "col_issue" },
  caseCourtsPosition: { step: "courts_position", key: "courts_position" },
  caseObiterDicta: { step: "obiter_dicta", key: "obiter_dicta" },
  caseDissentingOpinions: {
    step: "dissenting_opinions",
    key: "dissenting_opinions",
  },
} as const satisfies Record<
  Exclude<keyof EditedAnalysisValues, "jurisdiction" | "decisionDate">,
  { step: string; key: string }
>;

export type AnalyzerResultField = keyof typeof ANALYZER_FIELD_SOURCES;

export const ANALYZER_RESULT_FIELDS = Object.keys(
  ANALYZER_FIELD_SOURCES,
) as AnalyzerResultField[];

export function emptyAnalyzerValues(): EditedAnalysisValues {
  return {
    caseCitation: "",
    decisionDate: "",
    jurisdiction: "",
    choiceOfLawSections: "",
    themes: "",
    caseAbstract: "",
    caseRelevantFacts: "",
    casePILProvisions: "",
    caseChoiceofLawIssue: "",
    caseCourtsPosition: "",
    caseObiterDicta: "",
    caseDissentingOpinions: "",
  };
}
