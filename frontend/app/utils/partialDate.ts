const DAY_FIRST = /^(\d{2})\.(\d{2})\.(\d{4})$/;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}/;
const YEAR = /^\d{4}$/;

const dayFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** Shows a related record's date as precisely as it is known. */
export function formatPartialDate(value: string | null | undefined): string {
  const text = value?.trim() ?? "";
  if (YEAR.test(text)) return text;
  const dayFirst = DAY_FIRST.exec(text);
  const iso = dayFirst
    ? `${dayFirst[3]}-${dayFirst[2]}-${dayFirst[1]}`
    : ISO_DAY.exec(text)?.[0];
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== iso)
    return "";
  return dayFormat.format(date);
}
