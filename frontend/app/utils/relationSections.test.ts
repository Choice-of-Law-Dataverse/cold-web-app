import { describe, expect, it } from "vitest";
import { NO_RELATIONS } from "./relationFixtures";
import { toRelationSections } from "./relationSections";

function sectionsOf(basePath: string, relations: object) {
  return toRelationSections(basePath, {
    ...NO_RELATIONS,
    ...relations,
  });
}

const switzerland = { id: 1, coldId: "CHE", name: "Switzerland" };
const france = { id: 2, coldId: "FRA", name: "France" };

describe("toRelationSections", () => {
  it("puts articles under their act and keeps the others apart", () => {
    const [acts, articles] = sectionsOf("/question", {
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

    expect(acts?.rows).toEqual([
      expect.objectContaining({ id: "DI-CHE-10", title: "PILA", note: "" }),
    ]);
    expect(acts?.articles.get("DI-CHE-10")?.map(({ title }) => title)).toEqual([
      "Art. 15",
      "Art. 19",
    ]);
    expect(articles?.rows.map(({ title }) => title)).toEqual(["Art. 3"]);
  });

  it("orders unranked provisions by article, the preamble first", () => {
    const provisions = [
      "Art. 10",
      "Art. 3(2)(b)",
      "Preamble; para. 4",
      "Art. 3",
      "Art. 3(2)(a)",
    ].map((provision, id) => ({
      id,
      coldId: `II-1 ${provision}`,
      titleOfTheProvision: `Title ${id}`,
      provision,
    }));

    const [section] = sectionsOf("/international-instrument", {
      internationalLegalProvisions: provisions,
    });

    expect(section?.rows.map(({ note }) => note)).toEqual([
      "Preamble; para. 4",
      "Art. 3",
      "Art. 3(2)(a)",
      "Art. 3(2)(b)",
      "Art. 10",
    ]);
  });

  it("leaves out a note that repeats the title", () => {
    const [section] = sectionsOf("/regional-instrument", {
      regionalLegalProvisions: [
        {
          id: 1,
          coldId: "RI-1 Preamble",
          titleOfTheProvision: "Preamble",
          provision: "Preamble",
        },
      ],
    });

    expect(section?.rows[0]).toMatchObject({ title: "Preamble", note: "" });
  });

  it("lists the countries of a record only when it has several", () => {
    expect(
      sectionsOf("/arbitral-award", { jurisdictions: [switzerland] }),
    ).toEqual([]);

    const [section] = sectionsOf("/arbitral-award", {
      jurisdictions: [switzerland, france],
    });
    expect(section?.rows.map(({ flag }) => flag)).toEqual(["CHE", "FRA"]);
  });
});
