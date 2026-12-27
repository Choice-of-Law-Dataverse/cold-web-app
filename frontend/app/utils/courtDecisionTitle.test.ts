import { describe, expect, it } from "vitest";
import { courtDecisionTitle } from "./courtDecisionTitle";

describe("courtDecisionTitle", () => {
  it.each([null, "  ", "NA", "N/A", "Not found"])(
    "uses the citation for title %s",
    (title) => {
      expect(courtDecisionTitle(title, "REsp 1.280.218")).toBe(
        "REsp 1.280.218",
      );
    },
  );

  it("prefers a title and skips placeholder citations", () => {
    expect(courtDecisionTitle("Case A", "ABC")).toBe("Case A");
    expect(courtDecisionTitle("NA", "Not found")).toBe("");
  });
});
