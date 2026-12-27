const EXCLUDED_TITLES = new Set(["na", "not found", "n/a"]);

export function courtDecisionTitle(
  caseTitle?: string | null,
  caseCitation?: string | null,
): string {
  for (const value of [caseTitle, caseCitation]) {
    const text = value?.trim();
    if (text && !EXCLUDED_TITLES.has(text.toLowerCase())) return text;
  }
  return "";
}
