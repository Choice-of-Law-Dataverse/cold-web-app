import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { computed, ref } from "vue";
import JurisdictionComparisonTable from "./JurisdictionComparisonTable.vue";
import * as answersModule from "@/composables/useAnswers";
import * as comparedModule from "@/composables/useComparedJurisdictions";
import * as fullTableModule from "@/composables/useFullTable";
import * as jurisdictionsModule from "@/composables/useJurisdictions";
import type { JurisdictionOption } from "@/types/analyzer";

vi.mock("@/composables/useEntityDrawer", () => ({
  useEntityDrawer: () => ({ openDrawer: vi.fn() }),
}));
vi.mock("@/composables/useOpenRecord", () => ({
  useOpenRecord: () => ({ isOpenRecord: () => false }),
}));

const QUESTION_IDS = ["01-P", "03-PA", "04-PA"];
const NOTHING_TO_COMPARE = "Nothing to compare yet";

const country = (coldId: string) =>
  ({ coldId, name: coldId, label: coldId }) as unknown as JurisdictionOption;

function mountComparison(
  first: string[],
  second: string[],
  { questionsLoaded = true } = {},
) {
  const answersOf = (answers: string[]) =>
    new Map(QUESTION_IDS.map((id, index) => [id, answers[index] ?? ""]));
  vi.spyOn(jurisdictionsModule, "useJurisdictions").mockReturnValue({
    data: ref([]),
    isLoading: ref(false),
    error: ref(null),
  } as unknown as ReturnType<typeof jurisdictionsModule.useJurisdictions>);
  vi.spyOn(comparedModule, "useComparedJurisdictions").mockReturnValue(
    ref([country("BBB")]),
  );
  vi.spyOn(fullTableModule, "useQuestions").mockReturnValue({
    data: ref(
      questionsLoaded
        ? QUESTION_IDS.map((id) => ({ id, question: `Q ${id}` }))
        : undefined,
    ),
    isLoading: ref(!questionsLoaded),
    error: ref(null),
  } as unknown as ReturnType<typeof fullTableModule.useQuestions>);
  vi.spyOn(answersModule, "useAnswersByJurisdictions").mockReturnValue({
    data: computed(
      () =>
        new Map([
          ["AAA", answersOf(first)],
          ["BBB", answersOf(second)],
        ]),
    ),
    isLoading: computed(() => false),
    error: computed(() => undefined),
  });
  return mount(JurisdictionComparisonTable, {
    props: { primaryJurisdiction: country("AAA") },
    global: {
      stubs: {
        UCard: { template: "<div><slot name='header' /><slot /></div>" },
        UTooltip: { template: "<div><slot /></div>" },
        RollingPercentage: {
          props: ["value"],
          template: "<span>{{ value }}%</span>",
        },
        MatchIndicator: {
          props: ["isMatch"],
          template: "<i data-verdict>{{ isMatch }}</i>",
        },
        JurisdictionSelectMenu: true,
        GradientTopBorder: true,
      },
    },
  });
}

describe("JurisdictionComparisonTable", () => {
  afterEach(() => vi.restoreAllMocks());

  it("leaves questions nobody answered out of the score", () => {
    const wrapper = mountComparison(
      ["Yes", "No data", "No"],
      ["Yes", "No data", "No data"],
    );

    expect(wrapper.find(".comparison-match-stats").text()).toMatch(
      /50%\s*matching answers\s*\(1 of 2\s+questions\)/,
    );
    expect(
      wrapper
        .findAll(".comparison-grid [data-verdict]")
        .map((verdict) => verdict.text()),
    ).toEqual(["true", "false"]);
    expect(wrapper.text()).not.toContain(NOTHING_TO_COMPARE);
  });

  it("says so when none of the jurisdictions has an answer", () => {
    const wrapper = mountComparison(
      ["No data", "No data", "No data"],
      ["No data", "No information", "Nothing found"],
    );

    expect(wrapper.find(".comparison-match-stats").text()).toContain(
      NOTHING_TO_COMPARE,
    );
    expect(wrapper.text()).not.toContain("%");
    expect(wrapper.find("[data-verdict]").exists()).toBe(false);
  });

  it("does not claim that before the questions have loaded", () => {
    const wrapper = mountComparison([], [], { questionsLoaded: false });

    expect(wrapper.text()).not.toContain(NOTHING_TO_COMPARE);
  });
});
