import type { Client } from "openapi-fetch";
import { z } from "zod";
import { entityRegistry } from "@/config/entityRegistry";
import { ENTRY_TYPE_GUIDE, SEARCHABLE_TABLES } from "@/config/entryTypes";
import type { paths } from "@/types/api-schema";

type ColdApiClient = Pick<Client<paths>, "GET">;

const searchSchema = z.strictObject({
  query: z
    .string()
    .trim()
    .min(1)
    .max(1000)
    .describe("Search words, such as party autonomy or public policy"),
  entryType: z
    .enum(SEARCHABLE_TABLES)
    .optional()
    .describe(
      "Only return this kind of record, named as in the sourceTable of a result. Other kinds cannot be searched; the entityPath of get_cold_record explains every kind and how to reach it",
    ),
  jurisdiction: z
    .string()
    .max(200)
    .optional()
    .describe(
      "Jurisdiction name, such as Switzerland. Has no effect on HCCH Answers, Regional Instruments, International Instruments, and Arbitral Rules, which are returned for every jurisdiction",
    ),
  theme: z
    .string()
    .max(200)
    .optional()
    .describe(
      "Choice of law theme to filter by. Has no effect on Domestic Instruments, Regional Instruments, International Instruments, and Arbitral Rules, which are returned for every theme",
    ),
  page: z
    .number()
    .int()
    .min(1)
    .default(1)
    .describe("Result page, starting at 1"),
  pageSize: z
    .number()
    .int()
    .min(1)
    .max(100)
    .default(10)
    .describe("Maximum records per page"),
});

const recordSchema = z.strictObject({
  entityPath: z
    .enum(Object.keys(entityRegistry) as [string, ...string[]])
    .describe(ENTRY_TYPE_GUIDE),
  coldId: z
    .string()
    .trim()
    .min(1)
    .max(128)
    .describe(
      "Complete CoLD identifier, such as CD-CHE-42, 30.2-AoC, or DI-CHE-1 Art. 116(2)",
    ),
});

const guideSchema = z.strictObject({
  guide: z
    .enum(["glossary", "methodology"])
    .describe(
      "glossary defines the private international law terms CoLD uses; methodology explains how CoLD collects its data and lists the questionnaire behind the jurisdiction answers",
    ),
});

/**
 * Read-only CoLD tools offered both in the browser through WebMCP and to remote
 * clients through the MCP server, so the two never describe or query the
 * database differently.
 */
export const searchColdTool = {
  name: "search_cold",
  description:
    "Search the Choice of Law Dataverse for court decisions, legal instruments, literature, arbitral awards and rules, and jurisdiction answers, all together or one kind at a time. Returns structured records and the total match count.",
  schema: searchSchema,
  request(client: ColdApiClient, input: z.output<typeof searchSchema>) {
    const { query, entryType, jurisdiction, theme, page, pageSize } = input;
    return client.GET("/search/", {
      params: {
        query: {
          search_string: query,
          tables: entryType ? [entryType] : undefined,
          jurisdictions: jurisdiction ? [jurisdiction] : undefined,
          themes: theme ? [theme] : undefined,
          page,
          page_size: pageSize,
        },
      },
    });
  },
};

export const getColdRecordTool = {
  name: "get_cold_record",
  description:
    "Retrieve a CoLD record and its related entities as structured data. Use the entity section that matches a search result's sourceTable, and its coldId. Records that search does not return, such as jurisdictions and legal provisions, open by ID; see entityPath.",
  schema: recordSchema,
  request(client: ColdApiClient, input: z.output<typeof recordSchema>) {
    const { entityPath, coldId } = input;
    const configuredTable = entityRegistry[entityPath]?.table;
    if (!configuredTable) {
      throw new Error(`Unknown entity section ${entityPath}`);
    }
    const table =
      configuredTable === "Answers" && !coldId.includes("_")
        ? "Questions"
        : configuredTable;
    return client.GET("/search/details", {
      params: { query: { table, id: coldId } },
    });
  },
};

/**
 * Reads the Markdown version of a published page, so an agent gets the same
 * text as a reader and there is no second copy to keep up to date.
 */
export const readColdGuideTool = {
  name: "read_cold_guide",
  description:
    "Read the CoLD glossary or methodology in full as Markdown. Use the glossary to define a term such as party autonomy, dépeçage, or tacit choice, and the methodology to explain how CoLD produces its data or what its questionnaire asks.",
  schema: guideSchema,
  async request(
    fetchPage: (path: string) => Promise<Response>,
    { guide }: z.output<typeof guideSchema>,
  ) {
    const response = await fetchPage(`/learn/${guide}.md`);
    if (!response.ok) throw new Error(`The CoLD ${guide} is unavailable.`);
    return response.text();
  },
};
