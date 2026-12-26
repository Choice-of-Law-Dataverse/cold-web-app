import { mapRelationToItem } from "@/config/entityRegistry";
import type { components } from "@/types/api-schema";
import type { RecordRow, RelatedItem } from "@/types/ui";
import { formatPartialDate, toSortableDate } from "@/utils/partialDate";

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

/** Dated rows for court decisions, newest first. */
export function toCourtDecisionRows(
  decisions: components["schemas"]["CourtDecisionRelation"][],
): RecordRow[] {
  const newestFirst = [...decisions].sort((a, b) =>
    toSortableDate(b.date).localeCompare(toSortableDate(a.date)),
  );
  return toRecordRows(newestFirst, (decision) => ({
    note: formatPartialDate(decision.date),
  }));
}

/** A provision's id is its instrument's id followed by the article. */
function instrumentIdOf(provisionId: string): string {
  return provisionId.split(" ")[0] ?? "";
}

/**
 * Lists each act once with its articles below it. Provisions whose act is not
 * among the related records keep a list of their own.
 */
export function toLegalBasis(
  relations: Pick<
    components["schemas"]["EntityRelations"],
    "domesticInstruments" | "domesticLegalProvisions"
  >,
) {
  const instruments = toRecordRows(
    relations.domesticInstruments,
    ({ abbreviation }) => ({ note: cleanValue(abbreviation) }),
  );
  const provisions = toRecordRows(
    [...relations.domesticLegalProvisions].sort(
      (a, b) =>
        (Number(a.rankingDisplayOrder) || 0) -
        (Number(b.rankingDisplayOrder) || 0),
    ),
  );
  const instrumentIds = new Set(instruments.map(({ id }) => id));
  const provisionsByInstrument = new Map<string, RelatedItem[]>();
  const looseProvisions: RecordRow[] = [];
  for (const provision of provisions) {
    const instrumentId = instrumentIdOf(provision.id);
    if (!instrumentIds.has(instrumentId)) {
      looseProvisions.push(provision);
      continue;
    }
    const group = provisionsByInstrument.get(instrumentId) ?? [];
    group.push({ id: provision.id, title: provision.title });
    provisionsByInstrument.set(instrumentId, group);
  }
  return { instruments, provisionsByInstrument, looseProvisions };
}
