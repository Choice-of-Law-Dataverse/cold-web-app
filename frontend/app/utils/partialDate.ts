const DAY_FIRST = /^(\d{2})\.(\d{2})\.(\d{4})$/;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}/;
const YEAR = /^\d{4}$/;

const dayFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/**
 * Normalises the date formats found on related records (`13.03.2026`,
 * `2026-03-13`, `2026`) to an ISO prefix that sorts chronologically. Empty when
 * the value is not a date, such as `NA`.
 */
export function toSortableDate(value: string | null | undefined): string {
  const text = value?.trim() ?? "";
  const dayFirst = DAY_FIRST.exec(text);
  if (dayFirst) return `${dayFirst[3]}-${dayFirst[2]}-${dayFirst[1]}`;
  return ISO_DAY.exec(text)?.[0] ?? (YEAR.test(text) ? text : "");
}

/** Shows a related record's date as precisely as it is known. */
export function formatPartialDate(value: string | null | undefined): string {
  const sortable = toSortableDate(value);
  if (!ISO_DAY.test(sortable)) return sortable;
  const date = new Date(sortable);
  return Number.isNaN(date.getTime()) ? "" : dayFormat.format(date);
}
