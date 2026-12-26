import { getEntityConfig } from "@/config/entityRegistry";
import { camelCaseToLabel } from "@/utils/camelCaseToLabel";
import { formatDate } from "@/utils/format";
import { cleanValue } from "@/utils/recordRows";

const DATE_FIELDS = new Set([
  "date",
  "dateOfJudgment",
  "entryIntoForce",
  "inForceFrom",
  "publicationDate",
  "publicationDateIso",
]);
const ISO_DATE = /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2})?/;

/** A record's field as readers see it; empty when the record has no value. */
export function fieldText(data: object, key: string): string {
  const value = (data as Record<string, unknown>)[key];
  if (typeof value !== "string" && typeof value !== "number") return "";
  const text = cleanValue(value);
  return DATE_FIELDS.has(key) && ISO_DATE.test(text)
    ? (formatDate(text) ?? "")
    : text;
}

/** Spells a camel case name as words: `journalArticle` is "Journal article". */
export function sentenceCase(name: string): string {
  const label = camelCaseToLabel(name);
  return label.charAt(0) + label.slice(1).toLowerCase();
}

/** Label of a field, from its name unless the registry gives one. */
export function fieldLabel(basePath: string, key: string): string {
  return getEntityConfig(basePath)?.labelOverrides?.[key] ?? sentenceCase(key);
}

/** The title a record carries on its page, in the side panel and in feedback. */
export function recordTitle(basePath: string, data: object): string {
  const config = getEntityConfig(basePath);
  return (
    (config && fieldText(data, config.titleKey)) ||
    config?.untitled ||
    fieldText(data, "displayTitle") ||
    fieldText(data, "coldId")
  );
}
