import { describe, expect, it } from "vitest";
import { ApiError, toApiError } from "./apiError";

describe("toApiError", () => {
  it("uses the reason the backend gave", () => {
    const body = { detail: "Suggestion already approved" };

    const error = toApiError(body, "Failed to approve suggestion", 409);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      message: "Suggestion already approved",
      detail: "Suggestion already approved",
      statusCode: 409,
      cause: body,
    });
  });

  it.each([
    ["validation issues", { detail: [{ msg: "Field required" }] }],
    ["an empty detail", { detail: "" }],
    ["a text body", "Bad Gateway"],
    ["no body", undefined],
  ])("falls back to the given message for %s", (_case, body) => {
    expect(toApiError(body, "Failed to load").message).toBe("Failed to load");
  });

  it("returns an existing error unchanged", () => {
    const original = new Error("Unavailable");

    expect(toApiError(original, "Failed to load")).toBe(original);
  });
});
