import createClient from "openapi-fetch";
import { createError } from "h3";
import type { paths } from "@/types/api-schema";

/**
 * Client for the public CoLD read API.
 *
 * It deliberately carries no `X-API-Key`: the MCP endpoint is open to anyone,
 * so it must not be able to reach more than an anonymous caller can.
 */
export function createPublicColdApi(apiBaseUrl: string | undefined) {
  return createClient<paths>({ baseUrl: String(apiBaseUrl ?? "") });
}

/**
 * Returns the payload, or throws an error that tells the agent what went wrong.
 */
export function unwrapColdApiResponse<T>(result: {
  data?: T;
  error?: unknown;
  response: Response;
}): T {
  if (result.response.ok && result.data !== undefined) return result.data;

  const detail = (result.error as { detail?: unknown } | undefined)?.detail;
  throw createError({
    statusCode: result.response.ok ? 502 : result.response.status,
    message:
      typeof detail === "string" ? detail : "The CoLD API request failed.",
  });
}
