import { describe, expect, it } from "vitest";
import { toCourtDecisionRows } from "./recordRows";

describe("toCourtDecisionRows", () => {
  it("lists dated decisions newest first and drops those without a page", () => {
    const rows = toCourtDecisionRows([
      { id: 1, coldId: "CD-1", caseTitle: "Older\n", date: "1985" },
      { id: 2, coldId: "CD-2", caseTitle: "Newer", date: "13.03.2026" },
      { id: 3, coldId: null, caseTitle: "Unlinked" },
    ]);

    expect(rows.map(({ title, note }) => [title, note])).toEqual([
      ["Newer", "13 Mar 2026"],
      ["Older", "1985"],
    ]);
  });
});
