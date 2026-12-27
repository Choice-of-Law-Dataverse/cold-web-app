import { entityRegistry, type EntityBasePath } from "@/config/entityRegistry";

interface EntryType {
  /** What the records are and, if search does not return them, where their IDs are. */
  contents: string;
  exampleId: string;
}

/** What each kind of record is, for assistants that have not seen the website. */
const ENTRY_TYPES: Record<EntityBasePath, EntryType> = {
  "/court-decision": {
    contents: "judgments on choice of law, with facts, issue and position",
    exampleId: "CD-CHE-1025",
  },
  "/question": {
    contents:
      "one jurisdiction's answer to one item of the CoLD questionnaire. Drop the jurisdiction prefix, as in 03-PA, for the question itself with its related records from all jurisdictions",
    exampleId: "CHE_03-PA",
  },
  "/hcch-answer": {
    contents: "how the HCCH Principles answer the same questionnaire",
    exampleId: "HCCH-03-PA",
  },
  "/domestic-instrument": {
    contents: "national statutes and codes",
    exampleId: "DI-CHE-148",
  },
  "/regional-instrument": {
    contents: "supranational rules, such as the Rome I Regulation",
    exampleId: "RI-Rom-5",
  },
  "/international-instrument": {
    contents: "conventions, principles and model laws",
    exampleId: "II-Pri-1",
  },
  "/literature": {
    contents: "academic and practitioner publications",
    exampleId: "L-21",
  },
  "/arbitral-award": {
    contents: "awards on the law applicable to the merits",
    exampleId: "AA-10",
  },
  "/arbitral-rule": {
    contents: "rules of arbitral institutions",
    exampleId: "AR-5",
  },
  "/jurisdiction": {
    contents:
      "a country or territory and its related records. The ID is its three-letter code",
    exampleId: "CHE",
  },
  "/domestic-legal-provision": {
    contents:
      "articles of a domestic instrument. IDs are in the instrument's relations",
    exampleId: "DI-CHE-148 Art. 116",
  },
  "/regional-legal-provision": {
    contents:
      "articles of a regional instrument. IDs are in the instrument's relations",
    exampleId: "RI-Rom-5 Art. 3",
  },
  "/international-legal-provision": {
    contents:
      "articles of an international instrument. IDs are in the instrument's relations",
    exampleId: "II-Pri-1 Art. 3",
  },
  "/arbitral-institution": {
    contents:
      "bodies that administer arbitration. IDs are in the relations of awards, rules and jurisdictions",
    exampleId: "AI-33",
  },
  "/specialist": {
    contents:
      "choice of law experts. IDs are in the relations of jurisdictions and instruments",
    exampleId: "SP-3",
  },
};

function isSearchable(basePath: string): boolean {
  return entityRegistry[basePath]?.searchCard !== undefined;
}

function describeEntryTypes(searchable: boolean): string {
  return Object.entries(ENTRY_TYPES)
    .filter(([basePath]) => isSearchable(basePath) === searchable)
    .map(
      ([basePath, { contents, exampleId }]) =>
        `- ${basePath} (${entityRegistry[basePath]?.table}, e.g. ${exampleId}): ${contents}`,
    )
    .join("\n");
}

/** Tables search returns records from, as named by a result's `sourceTable`. */
export const SEARCHABLE_TABLES = Object.entries(entityRegistry)
  .filter(([basePath]) => isSearchable(basePath))
  .map(([, { table }]) => table);

/** Which section holds each kind of record, and how to find an ID in it. */
export const ENTRY_TYPE_GUIDE = `Section of the record, listed with the sourceTable of its search results and an example ID.
Returned by search:
${describeEntryTypes(true)}
Never returned by search, open by ID:
${describeEntryTypes(false)}`;
