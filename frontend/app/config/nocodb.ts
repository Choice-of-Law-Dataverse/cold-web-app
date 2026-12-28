import type { TableName } from "@/types/api";

/** The base with CoLD's data. `nc` stands for the workspace of a self-hosted NocoDB. */
const NOCODB_BASE_URL = "https://nocodb.cold.global/nc/p1q5x3pj29vkrdr";

/** NocoDB's own IDs of the tables whose records have a page. */
const NOCODB_TABLE_IDS: Partial<Record<TableName, string>> = {
  Answers: "mudy1ub49dz8668",
  "Arbitral Awards": "mnfcs9kdmenquqk",
  "Arbitral Institutions": "mqhdu4scajg86ly",
  "Arbitral Rules": "ma0p45juoq4tqnu",
  "Court Decisions": "mdmls7kc3a3w1vu",
  "Domestic Instruments": "m0zcgxuqv7uhm2s",
  "International Instruments": "mr7yf97jrnsmfds",
  Jurisdictions: "mifmhrp3j91oao8",
  Literature: "mrm3qvksduoesrq",
  Questions: "m1q6nuvzbiiy3as",
  "Regional Instruments": "mif3qcog3dwk16s",
  Specialists: "mw9xjcx67dej9i5",
};

/**
 * Where a record can be edited in NocoDB, which asks for its own sign-in.
 *
 * Takes the record as the API returns it. Its `sourceTable` decides the table,
 * because a question page shows either an answer or the question itself.
 */
export function getNocoDbRecordUrl(record: {
  sourceTable?: unknown;
  id?: unknown;
}): string | undefined {
  const tableId = NOCODB_TABLE_IDS[record.sourceTable as TableName];
  if (!tableId || !/^\d+$/.test(String(record.id))) return undefined;
  return `${NOCODB_BASE_URL}/${tableId}?rowId=${record.id}`;
}
