/** Recorded when nobody has answered the question for a jurisdiction. */
export const UNANSWERED = new Set([
  "No data",
  "Nothing found",
  "No information",
]);

/**
 * Answers that tables show as a dash and treat as equal. "No data" stays out:
 * a jurisdiction nobody has studied would otherwise agree with every "Not
 * applicable" of another.
 */
const DASH_ANSWERS = new Set([
  "Not applicable",
  "Jurisdiction does not cover this question",
  "No information",
  "No provision",
]);

const DASH = "—";

const THEME_NAME_BY_CODE = new Map([
  ["P", "Codification"],
  ["PA", "Party Autonomy"],
  ["FoC", "Freedom of Choice"],
  ["TC", "Tacit Choice"],
  ["AoC", "Absence of Choice"],
  ["MR", "Overriding Mandatory Rules"],
  ["PP", "Public Policy"],
  ["Arb", "Arbitration"],
]);

const THEME_ORDER = [...THEME_NAME_BY_CODE.values()];

/** `na` marks a question that has nothing to compare and is not counted. */
export type MatchStatus = "match" | "mismatch" | "na";

export interface MatchStats {
  matching: number;
  total: number;
  percentage: number;
}

export function isUnanswered(answer: string | null | undefined): boolean {
  return !answer?.trim() || UNANSWERED.has(answer);
}

export function isShownAsDash(answer: string | null | undefined): boolean {
  return !answer || DASH_ANSWERS.has(answer);
}

/**
 * Whether all sides give the same answer to a question. Answers shown as a
 * dash equal each other, and a missing answer next to a real one is a
 * mismatch. A question that no side has answered is not compared at all.
 */
export function matchStatusOf(answers: string[]): MatchStatus {
  if (answers.length < 2 || answers.every(isUnanswered)) return "na";
  const shown = answers.map((answer) =>
    isShownAsDash(answer) ? DASH : answer,
  );
  return new Set(shown).size === 1 ? "match" : "mismatch";
}

/** The share of compared questions that match, or null if none was compared. */
export function matchStatsOf(
  rows: { matchStatus: MatchStatus }[],
): MatchStats | null {
  const compared = rows.filter((row) => row.matchStatus !== "na");
  if (compared.length === 0) return null;
  const matching = compared.filter((row) => row.matchStatus === "match").length;
  return {
    matching,
    total: compared.length,
    percentage: Math.round((matching / compared.length) * 100),
  };
}

/** The theme a question id such as `11.1-FoC` ends in, if tables compare it. */
export function themeOfQuestion(questionId: string): string | undefined {
  const code = questionId.match(/-([A-Za-z]+)$/)?.[1];
  return code ? THEME_NAME_BY_CODE.get(code) : undefined;
}

/** Rows by theme, with the themes in the order of the questionnaire. */
export function groupByTheme<Row extends { theme: string }>(
  rows: Row[],
): { theme: string; rows: Row[] }[] {
  return THEME_ORDER.map((theme) => ({
    theme,
    rows: rows.filter((row) => row.theme === theme),
  })).filter((group) => group.rows.length > 0);
}
