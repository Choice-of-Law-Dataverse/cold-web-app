import { describe, expect, it } from "vitest";
import { formatPartialDate, toSortableDate } from "./partialDate";

describe("partial dates of related records", () => {
  it.each([
    ["13.03.2026", "2026-03-13", "13 Mar 2026"],
    ["2025-02-25", "2025-02-25", "25 Feb 2025"],
    ["2018", "2018", "2018"],
    ["NA", "", ""],
    [null, "", ""],
  ])("reads %s", (value, sortable, label) => {
    expect(toSortableDate(value)).toBe(sortable);
    expect(formatPartialDate(value)).toBe(label);
  });

  it("shows nothing for a day that does not exist", () => {
    expect(formatPartialDate("45.13.2020")).toBe("");
  });
});
