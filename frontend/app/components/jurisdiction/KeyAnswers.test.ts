import { beforeEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { computed, ref } from "vue";
import KeyAnswers from "./KeyAnswers.vue";
import * as answersModule from "@/composables/useAnswers";
import * as fullTableModule from "@/composables/useFullTable";
import { KEY_QUESTION_IDS } from "@/config/keyQuestions";

function mountWithAnswers(answers: [string, string][]) {
  vi.spyOn(answersModule, "useAnswersByJurisdictions").mockReturnValue({
    data: computed(() => new Map([["CHE", new Map(answers)]])),
    isLoading: computed(() => false),
    error: computed(() => undefined),
  });
  return mount(KeyAnswers, { props: { jurisdictionCode: "CHE" } });
}

describe("KeyAnswers", () => {
  beforeEach(() => {
    vi.spyOn(fullTableModule, "useQuestions").mockReturnValue({
      data: ref(KEY_QUESTION_IDS.map((id) => ({ id, question: `Q ${id}` }))),
      isLoading: ref(false),
    } as unknown as ReturnType<typeof fullTableModule.useQuestions>);
  });

  it("links each key answer to the country's own record", () => {
    const wrapper = mountWithAnswers([
      ["09-FoC", "No"],
      ["03-PA", "Yes"],
      ["01-P", "Yes"],
    ]);

    expect(wrapper.findAll("a").map((link) => link.attributes("href"))).toEqual(
      ["/question/CHE_03-PA", "/question/CHE_09-FoC"],
    );
  });

  it("disappears when the country has no information on any of them", () => {
    const wrapper = mountWithAnswers([
      ["03-PA", "No data"],
      ["09-FoC", "Nothing found"],
      ["07-PA", "Not applicable"],
    ]);

    expect(wrapper.text()).toBe("");
  });
});
