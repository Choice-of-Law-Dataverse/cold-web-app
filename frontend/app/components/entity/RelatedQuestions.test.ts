import { beforeEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { computed, nextTick, ref } from "vue";
import RelatedQuestions from "./RelatedQuestions.vue";
import * as answersModule from "@/composables/useAnswers";
import * as entityDrawerModule from "@/composables/useEntityDrawer";

const questions = [
  { id: 1, coldId: "09-FoC", question: "May parties choose non-State law?" },
  { id: 2, coldId: "13-TC", question: "Can a choice of law be made tacitly?" },
];

describe("RelatedQuestions", () => {
  const openDrawer = vi.fn();
  const entity: ReturnType<
    typeof entityDrawerModule.useEntityDrawer
  >["entity"] = ref(null);

  beforeEach(() => {
    vi.clearAllMocks();
    entity.value = null;
    vi.spyOn(entityDrawerModule, "useEntityDrawer").mockReturnValue({
      isOpen: ref(true),
      entity,
      canGoBack: computed(() => false),
      listPosition: computed(() => null),
      openDrawer,
      closeDrawer: vi.fn(),
      goBack: vi.fn(),
      stepThroughList: vi.fn(),
    });
  });

  function mountWithAnswers(answers: [string, string][]) {
    vi.spyOn(answersModule, "useAnswersByJurisdictions").mockReturnValue({
      data: computed(() => new Map([["CHE", new Map(answers)]])),
      isLoading: computed(() => false),
      error: computed(() => undefined),
    });
    return mount(RelatedQuestions, {
      props: {
        questions,
        jurisdictionCode: "CHE",
        jurisdictionName: "Switzerland",
      },
    });
  }

  it("shows the country's answer and links to it", () => {
    const wrapper = mountWithAnswers([
      ["09-FoC", "No"],
      ["13-TC", "Yes"],
    ]);

    expect(wrapper.text()).toContain("Answers for Switzerland");
    const links = wrapper.findAll("a");
    expect(links.map((link) => link.attributes("href"))).toEqual([
      "/question/CHE_09-FoC",
      "/question/CHE_13-TC",
    ]);
    expect(links[0]!.text()).toContain("No");
  });

  it("waits for country answers before offering links to the drawer", async () => {
    const pending = ref(true);
    vi.spyOn(answersModule, "useAnswersByJurisdictions").mockReturnValue({
      data: computed(() =>
        pending.value
          ? new Map()
          : new Map([["CHE", new Map([["09-FoC", "Yes"]])]]),
      ),
      isLoading: computed(() => pending.value),
      error: computed(() => undefined),
    });
    const wrapper = mount(RelatedQuestions, {
      props: { questions, jurisdictionCode: "CHE" },
    });
    expect(wrapper.find("a").exists()).toBe(false);
    pending.value = false;
    await nextTick();
    expect(wrapper.findAll("a").map((link) => link.attributes("href"))).toEqual(
      ["/question/CHE_09-FoC", "/question/13-TC"],
    );
  });

  it("links to the general question when the country has no answer", () => {
    const wrapper = mountWithAnswers([["09-FoC", "No"]]);

    expect(wrapper.findAll("a")[1]!.attributes("href")).toBe("/question/13-TC");
  });

  it("opens the panel with the whole list and marks the open question", async () => {
    entity.value = {
      coldId: "CHE_13-TC",
      table: "Answers",
      basePath: "/question",
    };
    const wrapper = mountWithAnswers([
      ["09-FoC", "No"],
      ["13-TC", "Yes"],
    ]);
    const [first, second] = wrapper.findAll("a");

    expect(first!.attributes("aria-current")).toBeUndefined();
    expect(second!.attributes("aria-current")).toBe("true");

    await first!.trigger("click");
    expect(openDrawer).toHaveBeenCalledWith(
      "CHE_09-FoC",
      expect.any(String),
      "/question",
      expect.objectContaining({
        list: {
          label: "related questions",
          coldIds: ["CHE_09-FoC", "CHE_13-TC"],
        },
      }),
    );
  });
});
