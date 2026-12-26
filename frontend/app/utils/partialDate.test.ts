import { describe, expect, it } from "vitest";
import { formatPartialDate } from "./partialDate";

describe("partial dates of related records", () => {
  it.each([
    ["13.03.2026", "13 Mar 2026"],
    ["2025-02-25", "25 Feb 2025"],
    ["2018", "2018"],
    ["29.02.2024", "29 Feb 2024"],
    ["29.02.2023", ""],
    ["2025-04-31", ""],
    ["NA", ""],
    [null, ""],
  ])("reads %s", (value, label) => {
    expect(formatPartialDate(value)).toBe(label);
  });

  it("shows nothing for a day that does not exist", () => {
    expect(formatPartialDate("45.13.2020")).toBe("");
  });
});
