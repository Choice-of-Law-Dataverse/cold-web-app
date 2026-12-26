import {
  getEntityConfig,
  RELATION_RENDERERS,
  UNTITLED_AWARD,
  type RelationKey,
} from "@/config/entityRegistry";
import type { components } from "@/types/api-schema";
import { provisionArticle } from "@/types/entities/legal-provision";
import type { RecordRow, RelatedItem } from "@/types/ui";
import { formatPartialDate } from "@/utils/partialDate";
import {
  cleanValue,
  toCourtDecisionRows,
  toRecordRows,
} from "@/utils/recordRows";

type Relations = components["schemas"]["EntityRelations"];

export interface RelationSection {
  key: RelationKey;
  /** Anchor of the section on the record's page */
  id: string;
  title: string;
  /** Plural name of the records, as in "3 of 9 court decisions" */
  label: string;
  basePath: string;
  tooltip?: string;
  rows: RecordRow[];
  /** Articles listed under the row of the act they belong to */
  articles: Map<string, RelatedItem[]>;
}

/** What a list says about each related record besides its title. */
const TO_ROWS: {
  [K in RelationKey]: (records: Relations[K]) => RecordRow[];
} = {
  jurisdictions: (records) =>
    toRecordRows(records, ({ coldId }) => ({ flag: coldId ?? undefined })),
  questions: (records) => toRecordRows(records),
  domesticInstruments: (records) =>
    toRecordRows(records, ({ abbreviation }) => ({
      note: cleanValue(abbreviation),
    })),
  domesticLegalProvisions: (records) => toRecordRows(inArticleOrder(records)),
  regionalInstruments: (records) =>
    toRecordRows(records, ({ abbreviation }) => ({
      note: cleanValue(abbreviation),
    })),
  regionalLegalProvisions: (records) =>
    toRecordRows(inArticleOrder(records), ({ provision }) => ({
      note: cleanValue(provisionArticle(provision)),
    })),
  internationalInstruments: (records) =>
    toRecordRows(records, ({ abbreviation }) => ({
      note: cleanValue(abbreviation),
    })),
  internationalLegalProvisions: (records) =>
    toRecordRows(inArticleOrder(records), ({ provision }) => ({
      note: cleanValue(provisionArticle(provision)),
    })),
  courtDecisions: toCourtDecisionRows,
  arbitralAwards: (records) =>
    toRecordRows(records, ({ caseNumber, seatTown, year }) => ({
      title: cleanValue(caseNumber) || UNTITLED_AWARD,
      detail: cleanValue(seatTown),
      note: cleanValue(year),
    })),
  arbitralInstitutions: (records) =>
    toRecordRows(records, ({ abbreviation }) => ({
      note: cleanValue(abbreviation),
    })),
  arbitralRules: (records) =>
    toRecordRows(records, ({ inForceFrom }) => ({
      note: formatPartialDate(inForceFrom),
    })),
  literature: (records) =>
    toRecordRows(records, ({ author, publicationYear }) => ({
      detail: cleanValue(author),
      note: cleanValue(publicationYear),
    })),
  specialists: (records) =>
    toRecordRows(records, ({ affiliation }) => ({
      detail: cleanValue(affiliation),
    })),
};

interface Provision {
  provision?: string | null;
  rankingDisplayOrder?: string | number | null;
}

/** Orders provisions as ranked; where nobody ranked them, by article. */
function inArticleOrder<T extends Provision>(provisions: T[]): T[] {
  const rank = ({ rankingDisplayOrder }: T) => Number(rankingDisplayOrder) || 0;
  const article = ({ provision }: T) =>
    provision?.replace(/^Preamble/, "0") ?? "";
  return [...provisions].sort(
    (a, b) =>
      rank(a) - rank(b) ||
      article(a).localeCompare(article(b), "en", { numeric: true }),
  );
}

/** A provision's id is its instrument's id followed by the article. */
function instrumentIdOf(provisionId: string): string {
  return provisionId.split(" ")[0] ?? "";
}

/**
 * Moves articles under the row of their act. Provisions whose act is not among
 * the related records keep a list of their own.
 */
function nestArticles(
  instruments: RelationSection,
  provisions: RelationSection,
) {
  const instrumentIds = new Set(instruments.rows.map(({ id }) => id));
  provisions.rows = provisions.rows.filter(({ id, title }) => {
    const instrumentId = instrumentIdOf(id);
    if (!instrumentIds.has(instrumentId)) return true;
    const articles = instruments.articles.get(instrumentId) ?? [];
    instruments.articles.set(instrumentId, [...articles, { id, title }]);
    return false;
  });
}

/** Leaves out a note that only repeats the title, as for a preamble. */
function withoutRepetition(row: RecordRow): RecordRow {
  return row.note === row.title ? { ...row, note: "" } : row;
}

function toSection<K extends RelationKey>(
  key: K,
  relations: Relations,
  tooltip?: string,
): RelationSection {
  const { label, noun, basePath } = RELATION_RENDERERS[key];
  return {
    key,
    id: label.toLowerCase().replaceAll(" ", "-"),
    title: label,
    label: noun,
    basePath,
    tooltip,
    rows: TO_ROWS[key](relations[key]).map(withoutRepetition),
    articles: new Map(),
  };
}

/**
 * The lists of related records shown on a record's page and in the side panel.
 * An excluded country still shows when the record has several.
 */
export function toRelationSections(
  basePath: string,
  relations: Relations,
): RelationSection[] {
  const { excludeRelations = [], relationTooltips = {} } =
    getEntityConfig(basePath) ?? {};
  const keys = Object.keys(RELATION_RENDERERS) as RelationKey[];
  const sections = Object.fromEntries(
    keys.map((key) => [key, toSection(key, relations, relationTooltips[key])]),
  ) as Record<RelationKey, RelationSection>;
  nestArticles(sections.domesticInstruments, sections.domesticLegalProvisions);
  return keys
    .map((key) => sections[key])
    .filter(({ key, rows }) =>
      excludeRelations.includes(key)
        ? key === "jurisdictions" && rows.length > 1
        : rows.length > 0,
    );
}
