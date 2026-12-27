import { computed } from "vue";
import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import AnalysisStepTracker from "./AnalysisStepTracker.vue";

vi.stubGlobal("computed", computed);

function mountWithFailedStep(isSubmitted: boolean) {
  return mount(AnalysisStepTracker, {
    props: {
      steps: [
        {
          name: "abstract",
          label: "Abstract",
          status: "error",
          confidence: null,
          reasoning: null,
          error: "Step failed",
        },
      ],
      isCommonLaw: false,
      isAnalyzing: false,
      isSubmitted,
    },
    global: {
      stubs: {
        UCard: { template: "<div><slot name='header' /><slot /></div>" },
        UButton: { template: "<button><slot /></button>" },
        UIcon: true,
      },
    },
  });
}

describe("AnalysisStepTracker", () => {
  it("offers to retry a failed step", async () => {
    const wrapper = mountWithFailedStep(false);

    await wrapper.get("button").trigger("click");

    expect(wrapper.emitted("retry")).toEqual([["abstract"]]);
  });

  it("offers no retry once the draft is submitted", () => {
    const wrapper = mountWithFailedStep(true);

    expect(wrapper.text()).toContain("Abstract");
    expect(wrapper.find("button").exists()).toBe(false);
  });
});
