interface ListedRecord {
  coldId: string;
  basePath: string;
  list?: { coldIds: string[] };
}

/**
 * Which way a reader moves through a list: 1 down to a later record, -1 up to
 * an earlier one, 0 when the two records are not in one list.
 */
export function listStep(
  from: ListedRecord | null | undefined,
  to: ListedRecord,
): -1 | 0 | 1 {
  if (!from || !to.list || from.basePath !== to.basePath) return 0;
  const start = to.list.coldIds.indexOf(from.coldId);
  const end = to.list.coldIds.indexOf(to.coldId);
  if (start === -1 || end === -1 || start === end) return 0;
  return end > start ? 1 : -1;
}
