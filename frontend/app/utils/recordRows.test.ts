import { describe, expect, it } from "vitest";
import { toCourtDecisionRows, toLegalBasis } from "./recordRows";

describe("toLegalBasis", () => {
  it("puts articles under their act and keeps the others apart", () => {
    const basis = toLegalBasis({
      domesticInstruments: [
        {
          id: 1,
          coldId: "DI-CHE-10",
          titleInEnglish: "PILA",
          abbreviation: "NA",
        },
      ],
      domesticLegalProvisions: [
        {
          id: 3,
          coldId: "DI-CHE-10 Art. 19",
          article: "Art. 19",
          rankingDisplayOrder: 2,
        },
        {
          id: 2,
          coldId: "DI-CHE-10 Art. 15",
          article: "Art. 15",
          rankingDisplayOrder: 1,
        },
        { id: 4, coldId: "DI-FRA-1 Art. 3", article: "Art. 3" },
      ],
    });

    expect(basis.instruments).toEqual([
      expect.objectContaining({ id: "DI-CHE-10", title: "PILA", note: "" }),
    ]);
    expect(
      basis.provisionsByInstrument.get("DI-CHE-10")?.map(({ title }) => title),
    ).toEqual(["Art. 15", "Art. 19"]);
    expect(basis.looseProvisions.map(({ title }) => title)).toEqual(["Art. 3"]);
  });
});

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
