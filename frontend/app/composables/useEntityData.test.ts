import { describe, expect, it, vi } from "vitest";
import createClient from "openapi-fetch";
import { entityQueryOptions, EntityNotFoundError } from "./useEntityData";
import type { paths } from "@/types/api-schema";

vi.mock("#imports", () => ({ useRequestEvent: vi.fn() }));

function loadFailure(status: number) {
  const client = createClient<paths>({
    baseUrl: "https://example.org",
    fetch: async () => Response.json({ detail: "Unavailable" }, { status }),
  });
  return entityQueryOptions(client, "/court-decision", "CD-1").queryFn();
}

describe("entityQueryOptions", () => {
  it("keeps the API status and body for failed requests", async () => {
    await expect(loadFailure(503)).rejects.toMatchObject({
      message: "Unavailable",
      statusCode: 503,
      cause: { detail: "Unavailable" },
    });
  });

  it("still identifies missing records", async () => {
    await expect(loadFailure(404)).rejects.toBeInstanceOf(EntityNotFoundError);
  });
});
