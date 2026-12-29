import { beforeEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { computed, ref } from "vue";
import SearchResultCard from "./SearchResultCard.vue";
import * as entityDrawerModule from "@/composables/useEntityDrawer";
import type { AnySearchResult } from "@/types/search";

const BRAZIL = { name: "Brazil", coldId: "BRA" };

vi.mock("@/composables/useJurisdictions", () => ({
  useJurisdictionLookup: () => ({
    findJurisdictionByCode: (code: string) =>
      code === "BRA" ? BRAZIL : undefined,
    findJurisdictionByName: (name: string) =>
      name === "Brazil" ? BRAZIL : undefined,
  }),
}));

type DrawerState = ReturnType<typeof entityDrawerModule.useEntityDrawer>;

const openDrawer = vi.fn();

function mountCard(
  result: Record<string, unknown>,
  current: DrawerState["entity"]["value"] = null,
) {
  vi.spyOn(entityDrawerModule, "useEntityDrawer").mockReturnValue({
    isOpen: ref(current !== null),
    entity: ref(current),
    canGoBack: computed(() => false),
    listPosition: computed(() => null),
    stepThroughList: vi.fn(),
    closeDrawer: vi.fn(),
    goBack: vi.fn(),
    openDrawer,
  });
  return mount(SearchResultCard, {
    props: { result: result as AnySearchResult },
    global: {
      stubs: {
        NuxtLink: { props: ["to"], template: '<a :href="to"><slot /></a>' },
        PdfLink: true,
        UIcon: true,
      },
    },
  });
}

const DECISION = {
  id: "CD-BRA-1",
  sourceTable: "Court Decisions",
  caseTitle: "Not found",
  caseCitation: "REsp 1.280.218",
  instance: "Superior Court",
  publicationDateIso: "2016-06-21",
  choiceOfLawIssue: "Is the choice of law valid?",
  jurisdictions: "Brazil",
  themes: "Party autonomy, Tacit choice",
};

describe("SearchResultCard", () => {
  beforeEach(() => {
    openDrawer.mockClear();
  });

  it("preserves dates at the start of titles and summaries", () => {
    const title = "2024-01-15 judgment on party autonomy";
    const literature = mountCard({
      id: "L-1",
      sourceTable: "Literature",
      title,
    });
    expect(literature.get("h2").text()).toBe(title);

    const choiceOfLawIssue = "2024-01-15 was the effective date.";
    const decision = mountCard({ ...DECISION, choiceOfLawIssue });
    expect(decision.get(".result__text").text()).toBe(choiceOfLawIssue);
  });

  it("marks a text that AI wrote and nobody reviewed", () => {
    const marked = mountCard({ ...DECISION, unreviewedAiSummary: true });
    expect(marked.get(".result__ai-note").text()).toBe(
      "Written by AI, not reviewed by a person",
    );

    const unmarked = [
      DECISION,
      { ...DECISION, unreviewedAiSummary: false },
      { ...DECISION, unreviewedAiSummary: true, choiceOfLawIssue: null },
    ];
    for (const result of unmarked) {
      expect(mountCard(result).find(".result__ai-note").exists()).toBe(false);
    }
  });

  it("sets a court decision like the record it opens", () => {
    const wrapper = mountCard(DECISION);

    const title = wrapper.get("h2 a");
    expect(title.text()).toBe("REsp 1.280.218");
    expect(title.attributes("href")).toBe("/court-decision/CD-BRA-1");
    expect(wrapper.get(".result__kind").text()).toContain("Court Decision");
    expect(wrapper.get(".result__kind").text()).toContain("Brazil");
    expect(wrapper.get(".result__byline").text()).toBe("Superior Court, 2016");
    expect(wrapper.get(".result__text").text()).toBe(
      "Is the choice of law valid?",
    );
    expect(wrapper.get(".result__themes").text()).toContain("Tacit choice");
  });

  it("shows the answer to a question and falls back to the quoted book", () => {
    const wrapper = mountCard({
      id: "BRA_15-TC",
      sourceTable: "Answers",
      question: "Can a choice of law be made tacitly?",
      answer: "Unclear, Yes",
      moreInformation: "",
      oupBookQuote: "Tacit choice is debated.",
      jurisdictions: "Brazil",
    });

    expect(wrapper.get("h2").text()).toBe(
      "Can a choice of law be made tacitly?",
    );
    expect(wrapper.get(".result__answer").text()).toBe("Unclear; Yes");
    expect(wrapper.get(".result__text").text()).toBe(
      "Tacit choice is debated.",
    );
  });

  it.each([
    ["True", true],
    ["true", true],
    ["False", false],
    [null, false],
  ] as const)(
    "shows the open access badge for %s only when granted",
    (openAccess, visible) => {
      const wrapper = mountCard({
        id: "L-1",
        sourceTable: "Literature",
        title: "A book",
        openAccess,
      });
      expect(wrapper.find('img[alt="Open access"]').exists()).toBe(visible);
    },
  );

  it("names an arbitral award without a case number", () => {
    const wrapper = mountCard({
      id: "AA-1",
      sourceTable: "Arbitral Awards",
      arbitralInstitutions: "International Chamber of Commerce",
      year: "1999",
      awardSummary: "The tribunal applied the lex mercatoria.",
    });

    expect(wrapper.get("h2").text()).not.toBe("");
    expect(wrapper.get("h2").text()).not.toBe("AA-1");
    expect(wrapper.get(".result__byline").text()).toBe(
      "International Chamber of Commerce, 1999",
    );
    expect(wrapper.get(".result__text").text()).toBe(
      "The tribunal applied the lex mercatoria.",
    );
  });

  it("opens the record in the panel, and leaves modified clicks to the browser", async () => {
    const wrapper = mountCard(DECISION);
    const title = wrapper.get("h2 a");

    await title.trigger("click", { metaKey: true });
    expect(openDrawer).not.toHaveBeenCalled();

    await title.trigger("click");
    expect(openDrawer).toHaveBeenCalledWith(
      "CD-BRA-1",
      "Court Decisions",
      "/court-decision",
      expect.objectContaining({ forceDrawer: false }),
    );
  });

  it("always opens a record without a page of its own in the panel", async () => {
    const wrapper = mountCard({
      id: "HCCH-1",
      sourceTable: "HCCH Answers",
      adaptedQuestion: "Should a choice of law be made expressly?",
      position: "No",
    });

    expect(wrapper.get(".result__answer").text()).toBe("No");
    await wrapper.get("h2 a").trigger("click");
    expect(openDrawer).toHaveBeenCalledWith(
      "HCCH-1",
      "HCCH Answers",
      "/hcch-answer",
      expect.objectContaining({ forceDrawer: true }),
    );
  });

  it("marks the result whose record is open", () => {
    const wrapper = mountCard(DECISION, {
      coldId: "CD-BRA-1",
      table: "Court Decisions",
      basePath: "/court-decision",
    });

    expect(wrapper.get("h2 a").attributes("aria-current")).toBe("true");
  });
});
