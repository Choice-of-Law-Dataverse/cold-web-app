import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import JurisdictionContent from "./JurisdictionContent.vue";
import RecordRows from "@/components/entity/RecordRows.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import type { Jurisdiction } from "@/types/entities/jurisdiction";

const relations = {
  courtDecisions: [
    { id: 1, coldId: "CD-1", caseTitle: "Undated", date: "NA" },
    { id: 2, coldId: "CD-2", caseTitle: "Older", date: "28.05.2018" },
    { id: 3, coldId: "CD-3", caseTitle: "Newest", date: "2025-02-25" },
    { id: 4, coldId: "CD-4", caseTitle: "Year only", date: "2020" },
  ],
  domesticInstruments: [
    {
      id: 1,
      coldId: "DI-CHE-148",
      titleInEnglish: "Private International Law Act",
      abbreviation: "PILA",
    },
  ],
  domesticLegalProvisions: [
    {
      id: 2,
      coldId: "DI-CHE-148 Art. 17",
      article: "Art. 17",
      rankingDisplayOrder: 2,
    },
    {
      id: 1,
      coldId: "DI-CHE-148 Art. 116",
      article: "Art. 116",
      rankingDisplayOrder: 1,
    },
    { id: 3, coldId: "DI-DEU-68 Art. 5", article: "Art. 5" },
  ],
  arbitralAwards: [{ id: 1, coldId: "AA-64", caseNumber: "NA", year: 2018 }],
  arbitralInstitutions: [],
  literature: [],
  specialists: [],
};

function mountCountry(inDrawer = false, overrides: Partial<Jurisdiction> = {}) {
  return mount(JurisdictionContent, {
    props: {
      data: {
        coldId: "CHE",
        name: "Switzerland",
        region: "Europe",
        legalFamily: "Hybrid,Common Law",
        jurisdictionalDifferentiator: "N/A",
        relations,
        ...overrides,
      } as unknown as Jurisdiction,
    },
    global: {
      provide: { [IN_ENTITY_DRAWER_KEY as symbol]: inDrawer },
      stubs: { EntityRelations: true, InfoPopover: true, KeyAnswers: true },
    },
  });
}

type Wrapper = ReturnType<typeof mountCountry>;

function rowsOf(wrapper: Wrapper, basePath: string) {
  return wrapper
    .findAllComponents(RecordRows)
    .find((list) => list.props("basePath") === basePath)!;
}

describe("JurisdictionContent", () => {
  it("lists dated court decisions newest first and undated ones last", () => {
    const list = rowsOf(mountCountry(), "/court-decision");

    expect(list.props("rows").map(({ title, note }) => [title, note])).toEqual([
      ["Newest", "25 Feb 2025"],
      ["Year only", "2020"],
      ["Older", "28 May 2018"],
      ["Undated", ""],
    ]);
  });

  it("puts provisions under their instrument in ranking order", () => {
    const list = rowsOf(mountCountry(), "/domestic-instrument");

    expect(
      list
        .findAll('a[href^="/domestic-legal-provision/"]')
        .map((link) => link.text()),
    ).toEqual(["Art. 116", "Art. 17"]);
  });

  it("still lists a provision whose instrument the country does not have", () => {
    const list = rowsOf(mountCountry(), "/domestic-legal-provision");

    expect(list.props("rows").map((row) => row.title)).toEqual(["Art. 5"]);
  });

  it("names an award that has no case number", () => {
    expect(rowsOf(mountCountry(), "/arbitral-award").text()).toContain(
      "Award without a case number",
    );
  });

  it("links to each section on the page but not in the side panel", () => {
    const page = mountCountry();
    const targets = page
      .findAll("nav a")
      .map((link) => link.attributes("href"));

    expect(page.get("h1").text()).toBe("Choice of law in Switzerland");
    expect(page.text()).toContain("Europe, Hybrid, Common Law");
    expect(targets).toContain("#court-decisions");
    expect(targets).not.toContain("#literature");
    expect(page.find("#court-decisions").exists()).toBe(true);

    const panel = mountCountry(true);
    expect(panel.find("nav").exists()).toBe(false);
    expect(panel.find("h1").exists()).toBe(false);
  });

  it("adds a second column only when there is text to put beside the records", () => {
    const split = ".country__columns--split";

    expect(mountCountry().find(split).exists()).toBe(false);
    expect(
      mountCountry(false, { jurisdictionSummary: "Governed by the PILA." })
        .find(split)
        .exists(),
    ).toBe(true);
  });
});
