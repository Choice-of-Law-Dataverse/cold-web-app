import { describe, expect, it } from "vitest";
import { isInternalPath } from "./internalPath";

describe("isInternalPath", () => {
  it.each(["/", "/search?q=party%20autonomy", "/jurisdiction/CHE#answers"])(
    "accepts %j",
    (path) => {
      expect(isInternalPath(path)).toBe(true);
    },
  );

  it.each([
    "",
    "search",
    "https://attacker.example",
    "javascript:alert(1)",
    "//attacker.example",
    "/\\attacker.example",
    "/\t/attacker.example",
    "/\n/attacker.example",
    "/\u0000/attacker.example",
    "/.//attacker.example",
  ])("rejects %j", (path) => {
    expect(isInternalPath(path)).toBe(false);
  });
});
