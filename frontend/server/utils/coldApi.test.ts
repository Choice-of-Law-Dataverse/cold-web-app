import { describe, it, expect } from "vitest";
import { unwrapColdApiResponse } from "./coldApi";

describe("unwrapColdApiResponse", () => {
  it("returns the payload of a successful response", () => {
    const data = { totalMatches: 0 };
    expect(unwrapColdApiResponse({ data, response: new Response(null) })).toBe(
      data,
    );
  });

  it("keeps the API's status and explanation for the agent", () => {
    expect(() =>
      unwrapColdApiResponse({
        error: { detail: "No record found for X" },
        response: new Response(null, { status: 404 }),
      }),
    ).toThrow(
      expect.objectContaining({
        statusCode: 404,
        message: "No record found for X",
      }),
    );
  });

  it("does not leak unstructured upstream errors", () => {
    expect(() =>
      unwrapColdApiResponse({
        error: "stack trace",
        response: new Response(null, { status: 500 }),
      }),
    ).toThrow("The CoLD API request failed.");
  });
});
