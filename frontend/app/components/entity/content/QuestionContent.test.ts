import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { ref } from "vue";
import QuestionContent from "./QuestionContent.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import * as comparisonModule from "@/composables/useQuestionJurisdictions";
import { NO_RELATIONS } from "@/utils/relationFixtures";
import type { Question } from "@/types/entities/question";

const country = (code: string) => ({ code, name: code, region: "Europe" });

const switzerland = {
  id: 249,
  coldId: "CHE",
  name: "Switzerland",
};

function mountQuestion(
  overrides: Partial<Question> = {},
  { inDrawer = false, relations = {} } = {},
) {
  vi.spyOn(comparisonModule, "useQuestionJurisdictions").mockReturnValue({
    data: ref({
      questionTitle: "",
      answers: ["Yes", "No"],
      answerGroups: new Map([
        ["No", [country("KEN")]],
        ["Yes", [country("CHE"), country("FRA")]],
      ]),
    }),
  } as unknown as ReturnType<typeof comparisonModule.useQuestionJurisdictions>);

  return mount(QuestionContent, {
    props: {
      data: {
        coldId: "CHE_03-PA",
        question: "Is party autonomy accepted?",
        answer: "Yes",
        relations: {
          ...NO_RELATIONS,
          jurisdictions: [switzerland],
          ...relations,
        },
        ...overrides,
      } as unknown as Question,
    },
    global: {
      provide: { [IN_ENTITY_DRAWER_KEY as symbol]: inDrawer },
      stubs: { InfoPopover: true, Icon: true, JurisdictionLink: true },
    },
  });
}

describe("QuestionContent", () => {
  afterEach(() => vi.restoreAllMocks());

  it("leads with the answer, its country and how many agree", () => {
    const text = mountQuestion().find(".question__answer").text();

    expect(text).toContain("Switzerland");
    expect(text).toContain("Yes");
    expect(text).toContain("Same answer in 2 of 3 jurisdictions");
  });

  it("claims exclusivity only for the country in the comparison group", () => {
    const claim = "The only one of 3 jurisdictions with this answer";
    expect(mountQuestion({ answer: "No" }).text()).not.toContain(claim);
    const kenya = { id: 1, coldId: "KEN", name: "Kenya" };
    expect(
      mountQuestion(
        { answer: "No", coldId: "KEN_03-PA" },
        {
          relations: { jurisdictions: [kenya] },
        },
      ).text(),
    ).toContain(claim);
  });

  it("says when an answer stands alone, and not when it has a source", () => {
    const notice = "CoLD records no explanation or source";

    expect(mountQuestion().text()).toContain(notice);
    expect(
      mountQuestion({ oupBookQuote: "Freely chosen." }).text(),
    ).not.toContain(notice);
  });

  it("does not present a missing answer as a finding", () => {
    const wrapper = mountQuestion({ answer: "No data" });

    expect(wrapper.find(".question__answer--missing").exists()).toBe(true);
    expect(wrapper.text()).not.toContain("jurisdictions with this answer");
    expect(wrapper.text()).not.toContain("CoLD records no explanation");
  });

  it("compares jurisdictions inside the panel, most common answer first", () => {
    const comparison = "Answers in 3 Jurisdictions";
    const panel = mountQuestion({}, { inDrawer: true });

    expect(mountQuestion().text()).not.toContain(comparison);
    expect(panel.text()).toContain(comparison);
    expect(
      panel.findAll(".distribution__answer").map((row) => row.text()),
    ).toEqual(["Yes", "No"]);
  });

  it("answers the general question with the comparison", () => {
    const wrapper = mountQuestion(
      { coldId: "03-PA", answer: undefined },
      { relations: { jurisdictions: [] } },
    );

    expect(wrapper.find(".question__answer").exists()).toBe(false);
    expect(wrapper.text()).toContain("Answers in 3 Jurisdictions");
  });
});
