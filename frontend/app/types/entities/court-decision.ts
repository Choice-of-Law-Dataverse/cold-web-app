import { courtDecisionTitle } from "@/utils/courtDecisionTitle";
import type { components } from "@/types/api-schema";

export type CourtDecisionResponse =
  components["schemas"]["CourtDecisionRecord"];
export type CourtDecisionDetailResponse =
  components["schemas"]["CourtDecisionDetail"];

export type CourtDecision = CourtDecisionDetailResponse & {
  hasEnglishQuoteTranslation: boolean;
  displayTitle: string;
};

export function processCourtDecision(
  raw: CourtDecisionDetailResponse,
): CourtDecision {
  const caseTitle =
    raw.caseTitle === "Not found" ? raw.caseCitation : raw.caseTitle;
  const displayTitle =
    courtDecisionTitle(raw.caseTitle, raw.caseCitation) || String(raw.id || "");

  return {
    ...raw,
    caseTitle,
    hasEnglishQuoteTranslation: Boolean(
      raw.translatedExcerpt && raw.translatedExcerpt.trim() !== "",
    ),
    displayTitle,
  };
}
