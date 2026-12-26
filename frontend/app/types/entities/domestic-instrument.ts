import type { components } from "@/types/api-schema";

export type DomesticInstrumentResponse =
  components["schemas"]["DomesticInstrumentRecord"];
export type DomesticInstrumentDetailResponse =
  components["schemas"]["DomesticInstrumentDetail"];

export type DomesticInstrument = DomesticInstrumentDetailResponse & {
  displayTitle: string;
  /** Model texts the instrument is compatible with */
  compatibility: string;
  rankingDisplayOrder?: string;
};

function isTruthy(val: string | boolean | null | undefined): boolean {
  if (typeof val === "boolean") return val;
  return val === "true" || val === "1" || val === "Yes";
}

export function processDomesticInstrument(
  raw: DomesticInstrumentDetailResponse,
): DomesticInstrument {
  const compatibility = [
    isTruthy(raw.compatibleWithTheUncitralModelLaw) && "UNCITRAL Model Law",
    isTruthy(raw.compatibleWithTheHcchPrinciples) && "HCCH Principles",
  ]
    .filter(Boolean)
    .join(", ");

  const titleInEnglish = raw.titleInEnglish || raw.officialTitle || "";
  const displayTitle =
    raw.abbreviation || titleInEnglish || raw.officialTitle || String(raw.id);

  const provisions = raw.relations.domesticLegalProvisions;
  const rankingOrders = provisions
    .filter((p) => p.rankingDisplayOrder)
    .map((p) => `${p.coldId}:${p.rankingDisplayOrder}`)
    .join(",");

  return {
    ...raw,
    displayTitle,
    compatibility,
    rankingDisplayOrder: rankingOrders || undefined,
  };
}
