import { z } from "zod";
import {
  isNavigationFailure,
  NavigationFailureType,
  type Router,
} from "vue-router";
import type { useApiClient } from "@/composables/useApiClient";
import { entityRegistry } from "@/config/entityRegistry";
import { toApiError } from "@/utils/apiError";
import {
  getColdRecordTool,
  readColdGuideTool,
  searchColdTool,
} from "@/utils/coldReadTools";

export interface WebMcpTool {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  annotations: { readOnlyHint: boolean };
  execute: (input: unknown) => Promise<unknown>;
}

export interface WebMcpContext {
  registerTool: (
    tool: WebMcpTool,
    options: { signal: AbortSignal },
  ) => Promise<unknown>;
}

export function getWebMcpContext(): WebMcpContext | undefined {
  const current = (document as Document & { modelContext?: WebMcpContext })
    .modelContext;
  if (typeof current?.registerTool === "function") return current;
  const legacy = (navigator as Navigator & { modelContext?: WebMcpContext })
    .modelContext;
  return typeof legacy?.registerTool === "function" ? legacy : undefined;
}

export function registerWebMcpTools(
  context: WebMcpContext,
  tools: WebMcpTool[],
): () => void {
  const controller = new AbortController();
  for (const tool of tools) {
    void (async () => {
      try {
        await context.registerTool(tool, { signal: controller.signal });
      } catch (error) {
        if (!controller.signal.aborted) {
          console.warn(`WebMCP: could not register ${tool.name}`, error);
        }
      }
    })();
  }
  return () => controller.abort();
}

export function createWebMcpTools(
  client: ReturnType<typeof useApiClient>["client"],
  router: Pick<Router, "push">,
): WebMcpTool[] {
  const navigationSchema = getColdRecordTool.schema.extend({
    entityPath: getColdRecordTool.schema.shape.entityPath.describe(
      "Entity section for the record. Legal provisions and HCCH answers have no page to open; read them with get_cold_record",
    ),
    coldId: getColdRecordTool.schema.shape.coldId
      .regex(/^[A-Za-z0-9][A-Za-z0-9_.-]*$/)
      .describe(
        "CoLD identifier for a record page, such as CD-CHE-42 or 30.2-AoC",
      ),
  });

  return [
    {
      name: searchColdTool.name,
      description: searchColdTool.description,
      inputSchema: z.toJSONSchema(searchColdTool.schema, { io: "input" }),
      annotations: { readOnlyHint: true },
      async execute(input) {
        const { data, error } = await searchColdTool.request(
          client,
          searchColdTool.schema.parse(input),
        );
        if (error) throw toApiError(error, "CoLD search failed");
        return data;
      },
    },
    {
      name: getColdRecordTool.name,
      description: getColdRecordTool.description,
      inputSchema: z.toJSONSchema(getColdRecordTool.schema),
      annotations: { readOnlyHint: true },
      async execute(input) {
        const { data, error } = await getColdRecordTool.request(
          client,
          getColdRecordTool.schema.parse(input),
        );
        if (error) throw toApiError(error, "Failed to load CoLD record");
        return data;
      },
    },
    {
      name: readColdGuideTool.name,
      description: readColdGuideTool.description,
      inputSchema: z.toJSONSchema(readColdGuideTool.schema),
      annotations: { readOnlyHint: true },
      async execute(input) {
        return readColdGuideTool.request(
          (path) => fetch(path),
          readColdGuideTool.schema.parse(input),
        );
      },
    },
    {
      name: "open_cold_record",
      description:
        "Navigate the browser to a CoLD record so the user can read it. Use an entity section and a CoLD identifier found in search results.",
      inputSchema: z.toJSONSchema(navigationSchema),
      annotations: { readOnlyHint: true },
      async execute(input) {
        const { entityPath, coldId } = navigationSchema.parse(input);
        if (entityRegistry[entityPath]?.hasDetailPage === false) {
          throw new Error(
            "This entity has no detail page. Use get_cold_record instead.",
          );
        }
        const path = `${entityPath}/${encodeURIComponent(coldId)}`;
        const failure = await router.push(path);
        const isAlreadyThere: boolean = isNavigationFailure(
          failure,
          NavigationFailureType.duplicated,
        );
        if (failure && !isAlreadyThere) throw failure;
        return { path };
      },
    },
  ];
}
