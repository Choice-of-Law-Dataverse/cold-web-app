import { mapRelationToItem } from "@/config/entityRegistry";
import type { components } from "@/types/api-schema";
import type { RecordRow } from "@/types/ui";
import { formatPartialDate } from "@/utils/partialDate";

const EMPTY_VALUES = new Set(["NA", "N/A"]);

/** Trims a value and drops the placeholders the data uses for "nothing". */
export function cleanValue(value: string | number | null | undefined): string {
  const text = String(value ?? "").trim();
  return EMPTY_VALUES.has(text) ? "" : text;
}

/** Rows for the records that can be opened, titled as everywhere else. */
export function toRecordRows<T extends { coldId?: string | null }>(
  records: T[],
  describe: (record: T) => Partial<RecordRow> = () => ({}),
): RecordRow[] {
  return records.flatMap((record) => {
    if (!record.coldId) return [];
    const { title, badge } = mapRelationToItem({ ...record });
    return {
      id: record.coldId,
      title: title.trim(),
      badge: badge?.label,
      ...describe(record),
    };
  });
}

/** Dated rows for court decisions in API order. */
export function toCourtDecisionRows(
  decisions: components["schemas"]["CourtDecisionRelation"][],
): RecordRow[] {
  return toRecordRows(decisions, (decision) => ({
    note: formatPartialDate(decision.date),
  }));
}
