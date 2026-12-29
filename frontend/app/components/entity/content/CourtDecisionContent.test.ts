import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import CourtDecisionContent from "./CourtDecisionContent.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import {
  processCourtDecision,
  type CourtDecisionDetailResponse,
} from "@/types/entities/court-decision";

const record = {
  id: 1328,
  coldId: "CD-CHE-1328",
  sourceTable: "Court Decisions",
  caseTitle: "4A_543/2018",
  caseCitation: "Federal Court, 28.05.2019 - 4A_543/2018",
  instance: "Federal Court",
  dateOfJudgment: "2019-05-28",
  publicationDateIso: "2019-05-28",
  choiceOfLawIssue: "Does choosing Swiss law exclude the CISG?",
  courtSPosition: "No, the CISG is part of national law.",
  abstract: "The court applied the convention.",
  relevantFacts: "Two companies signed a sales contract.",
  quote: "Zitat",
  translatedExcerpt: "Quotation",
  relations: {
    jurisdictions: [{ id: 1, coldId: "CHE", name: "Switzerland" }],
    questions: [{ id: 9, coldId: "09-FoC", question: "Non-State law?" }],
  },
} as unknown as CourtDecisionDetailResponse;

function mountCase(
  overrides: Partial<CourtDecisionDetailResponse> = {},
  inDrawer = false,
) {
  return mount(CourtDecisionContent, {
    props: { data: processCourtDecision({ ...record, ...overrides }) },
    global: {
      provide: { [IN_ENTITY_DRAWER_KEY as symbol]: inDrawer },
      stubs: {
        EntityRelations: true,
        InfoPopover: true,
        PdfLink: true,
        RelatedQuestions: true,
        SourceExternalLink: true,
        UAlert: { props: ["title"], template: "<p>{{ title }}</p>" },
        USwitch: true,
      },
    },
  });
}

describe("CourtDecisionContent", () => {
  it("leads with the issue and the court's position under the case title", () => {
    const wrapper = mountCase();
    const text = wrapper.text();

    expect(wrapper.get("h1").text()).toBe("4A_543/2018");
    expect(text).toContain("Federal Court, 28 May 2019");
    expect(wrapper.get("h2").text()).toBe("Choice of Law Issue");
    expect(text.indexOf("exclude the CISG?")).toBeLessThan(
      text.indexOf("part of national law."),
    );
    expect(text.indexOf("part of national law.")).toBeLessThan(
      text.indexOf("applied the convention."),
    );
  });

  it("shows the publication date only when it differs from the judgment", () => {
    expect(mountCase().text()).not.toContain("Published");
    expect(mountCase({ publicationDateIso: "2019-07-01" }).text()).toContain(
      "Published",
    );
  });

  it("leaves out dates that are recorded as not available", () => {
    const text = mountCase({
      dateOfJudgment: "NA",
      publicationDateIso: "N/A",
    }).text();

    expect(text).not.toContain("Invalid Date");
    expect(text).not.toContain("Published");
  });

  it("previews the case in the side panel without its long texts", () => {
    const wrapper = mountCase({}, true);

    expect(wrapper.find("h1").exists()).toBe(false);
    expect(wrapper.get("h2").text()).toBe("4A_543/2018");
    expect(wrapper.text()).toContain("exclude the CISG?");
    expect(wrapper.text()).not.toContain("signed a sales contract.");
    expect(wrapper.text()).not.toContain("Quotation");
  });

  it("says so when the case has no summary", () => {
    const wrapper = mountCase({
      choiceOfLawIssue: null,
      courtSPosition: "NA",
      abstract: null,
    });

    expect(wrapper.text()).toContain("CoLD has no summary of this case yet.");
    expect(wrapper.text()).not.toContain("Court's Position");
    expect(mountCase().text()).not.toContain("has no summary");
  });

  it("says so on the page and in the side panel when AI wrote the summary and nobody reviewed it", () => {
    const note = "AI-generated summary, not reviewed by a person";

    expect(mountCase({ unreviewedAiSummary: true }).text()).toContain(note);
    expect(mountCase({ unreviewedAiSummary: true }, true).text()).toContain(
      note,
    );
    expect(mountCase({ unreviewedAiSummary: false }).text()).not.toContain(
      note,
    );
    expect(mountCase().text()).not.toContain(note);
  });

  it("asks for the answers of the deciding country", () => {
    const questions = mountCase().getComponent({ name: "RelatedQuestions" });

    expect(questions.props()).toMatchObject({
      jurisdictionCode: "CHE",
      jurisdictionName: "Switzerland",
    });
  });
});
