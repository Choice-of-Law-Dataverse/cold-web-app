import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { computed, ref } from "vue";
import InternationalInstrumentComparisonTable from "./InternationalInstrumentComparisonTable.vue";
import * as answersModule from "@/composables/useAnswers";
import * as comparedModule from "@/composables/useComparedJurisdictions";
import * as jurisdictionsModule from "@/composables/useJurisdictions";
import type { JurisdictionOption } from "@/types/analyzer";

vi.mock("@/composables/useEntityDrawer", () => ({
  useEntityDrawer: () => ({ openDrawer: vi.fn() }),
}));
vi.mock("@/composables/useOpenRecord", () => ({
  useOpenRecord: () => ({ isOpenRecord: () => false }),
}));

const QUESTION_IDS = ["03-PA", "04-PA", "09-FoC"];

function mountComparison(positions: string[], answers: string[]) {
  vi.spyOn(jurisdictionsModule, "useJurisdictions").mockReturnValue({
    data: ref([]),
    isLoading: ref(false),
    error: ref(null),
  } as unknown as ReturnType<typeof jurisdictionsModule.useJurisdictions>);
  vi.spyOn(comparedModule, "useComparedJurisdictions").mockReturnValue(
    ref([
      { coldId: "BBB", name: "BBB", label: "BBB" },
    ] as unknown as JurisdictionOption[]),
  );
  vi.spyOn(answersModule, "useAnswersByJurisdictions").mockReturnValue({
    data: computed(
      () =>
        new Map([
          [
            "BBB",
            new Map(
              QUESTION_IDS.map((id, index) => [id, answers[index] ?? ""]),
            ),
          ],
        ]),
    ),
    isLoading: computed(() => false),
    error: computed(() => undefined),
  });
  return mount(InternationalInstrumentComparisonTable, {
    props: {
      instrumentName: "HCCH Principles",
      instrumentColdId: "II-Pri-1",
      hcchAnswers: QUESTION_IDS.map((id, index) => ({
        id: index,
        coldId: `HCCH-${id}`,
        adaptedQuestion: `Q ${id}`,
        position: positions[index],
      })),
    },
    global: {
      stubs: {
        UCard: { template: "<div><slot name='header' /><slot /></div>" },
        UTooltip: { template: "<div><slot /></div>" },
        JurisdictionSelectMenu: true,
        GradientTopBorder: true,
      },
    },
  });
}

describe("InternationalInstrumentComparisonTable", () => {
  afterEach(() => vi.restoreAllMocks());

  it("counts a missing answer next to the instrument's position as a mismatch", () => {
    const wrapper = mountComparison(
      ["Yes", "No provision", "Yes"],
      ["Yes", "Not applicable", "No data"],
    );

    expect(wrapper.find(".comparison-match-stats").text()).toMatch(
      /67%\s*matching answers\s*\(2 of 3\s+questions\)/,
    );
  });

  it("says so when neither side has an answer", () => {
    const wrapper = mountComparison(
      ["", "", ""],
      ["No data", "No data", "No data"],
    );

    expect(wrapper.find(".comparison-match-stats").text()).toContain(
      "Nothing to compare yet",
    );
    expect(wrapper.text()).not.toContain("%");
  });
});
