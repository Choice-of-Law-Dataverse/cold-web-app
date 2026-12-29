import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { useLogoWaits } from "@/composables/useLogoWait";
import CourtDecisionReviewPanel from "./CourtDecisionReviewPanel.vue";
import CourtDecisionRecovery from "./CourtDecisionRecovery.vue";

const api = vi.hoisted(() => ({
  findCourtDecisions: vi.fn(),
  findSameDateDecisions: vi.fn(),
  reconcileCourtDecision: vi.fn(),
  compareWithCourtDecision: vi.fn(),
  updateCourtDecision: vi.fn(),
  previewCourtDecision: vi.fn(),
  createCourtDecision: vi.fn(),
}));

vi.mock("#imports", async () => {
  const { ref } = await import("vue");
  const waits = ref(0);
  return { useState: () => waits };
});
vi.mock("@/composables/useModerationApi", () => ({
  useModerationApi: () => api,
}));

const COMPARISON = {
  coldId: "CD-AUS-12",
  caseCitation: "Home Ice Cream v McNabb",
  version: "v1",
  changes: [
    { field: "Abstract", current: null, proposed: "New abstract" },
    { field: "Quote", current: "Curated quote", proposed: "Generated quote" },
  ],
};

async function mountPanel() {
  const wrapper = mount(CourtDecisionReviewPanel, {
    props: { suggestionId: 1, citation: "Home Ice Cream" },
    global: {
      plugins: [
        [
          VueQueryPlugin,
          {
            queryClient: new QueryClient({
              defaultOptions: { queries: { retry: false } },
            }),
          },
        ],
      ],
      stubs: {
        UInput: true,
        UBadge: { template: "<span><slot /></span>" },
        UButton: {
          props: ["disabled"],
          template: "<button :disabled='disabled'><slot /></button>",
        },
        UAlert: {
          props: ["title"],
          template: "<div role='alert'>{{ title }}</div>",
        },
      },
    },
  });
  await flushPromises();
  return wrapper;
}

async function mountWithComparison() {
  const wrapper = await mountPanel();
  await wrapper.get(".match").trigger("click");
  await flushPromises();
  return wrapper;
}

describe("CourtDecisionReviewPanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.findCourtDecisions.mockResolvedValue({
      totalMatches: 1,
      results: [{ coldId: "CD-AUS-12", caseTitle: "Home Ice Cream" }],
    });
    api.compareWithCourtDecision.mockResolvedValue(COMPARISON);
    api.findSameDateDecisions.mockResolvedValue({
      jurisdiction: "Australia",
      date: "13.07.2018",
      results: [],
    });
  });

  describe("decisions with the same jurisdiction and date", () => {
    const sameDate = (results: { coldId: string; caseTitle: string }[]) =>
      api.findSameDateDecisions.mockResolvedValue({
        jurisdiction: "Australia",
        date: "13.07.2018",
        results,
      });

    it("offers those the search does not list", async () => {
      sameDate([
        { coldId: "CD-AUS-12", caseTitle: "Home Ice Cream" },
        { coldId: "CD-AUS-30", caseTitle: "McNabb" },
      ]);
      const wrapper = await mountPanel();
      const suggested = wrapper.get("[data-testid='same-date']");
      expect(api.findSameDateDecisions).toHaveBeenCalledWith(1);
      expect(suggested.text()).toContain("From Australia and dated 13.07.2018");
      expect(suggested.findAll(".match")).toHaveLength(1);

      await suggested.get(".match").trigger("click");
      await flushPromises();

      expect(api.compareWithCourtDecision).toHaveBeenCalledWith(1, "CD-AUS-30");
      expect(wrapper.get("[data-testid='review']").text()).toContain(
        "McNabb is changed in CoLD",
      );
    });

    it("offers them when the search finds nothing", async () => {
      api.findCourtDecisions.mockResolvedValue({
        totalMatches: 0,
        results: [],
      });
      sameDate([{ coldId: "CD-AUS-30", caseTitle: "McNabb" }]);
      const wrapper = await mountPanel();

      expect(wrapper.get("li .match").text()).toContain("McNabb");
      expect(wrapper.get("[data-testid='choose-new']").text()).toContain(
        "None of these",
      );
    });

    it("adds nothing when the search already lists them all", async () => {
      sameDate([{ coldId: "CD-AUS-12", caseTitle: "Home Ice Cream" }]);
      const wrapper = await mountPanel();

      expect(wrapper.get("[data-testid='same-date']").text()).toBe("");
    });

    it("says when there are none", async () => {
      const wrapper = await mountPanel();

      expect(wrapper.get("[data-testid='same-date']").text()).toContain(
        "CoLD has no decision from Australia dated 13.07.2018",
      );
    });

    it.each([
      ["Australia", null, "a full judgment date"],
      [null, "13.07.2018", "a jurisdiction that CoLD knows"],
      [null, null, "a jurisdiction that CoLD knows or a full judgment date"],
    ])(
      "says what the analysis lacks to look them up (%s, %s)",
      async (jurisdiction, date, missing) => {
        api.findSameDateDecisions.mockResolvedValue({
          jurisdiction,
          date,
          results: [],
        });
        const wrapper = await mountPanel();

        expect(wrapper.get("[data-testid='same-date']").text()).toContain(
          `does not have ${missing}, so`,
        );
      },
    );

    it("leaves the search usable when the lookup fails", async () => {
      api.findSameDateDecisions.mockRejectedValue(new Error("Lookup failed"));
      const wrapper = await mountPanel();

      expect(wrapper.text()).toContain("Lookup failed");
      expect(wrapper.findAll("li .match")).toHaveLength(1);
    });
  });

  it("looks for the submitted citation among court decisions", async () => {
    const wrapper = await mountPanel();

    expect(api.findCourtDecisions).toHaveBeenCalledWith("Home Ice Cream", 1);
    expect(wrapper.get(".match").text()).toContain("CD-AUS-12");
    await wrapper.get("form").trigger("submit");
    await flushPromises();
    expect(api.findCourtDecisions).toHaveBeenCalledTimes(2);
  });

  it("lets the moderator compare the sixth result without dropping earlier matches", async () => {
    api.findCourtDecisions
      .mockResolvedValueOnce({
        totalMatches: 6,
        results: Array.from({ length: 5 }, (_, i) => ({
          coldId: `CD-AUS-${i}`,
        })),
      })
      .mockResolvedValueOnce({
        totalMatches: 6,
        results: [{ coldId: "CD-AUS-12" }],
      });
    const wrapper = await mountPanel();
    expect(wrapper.text()).toContain("Showing 5 of 6");
    await wrapper
      .findAll("button")
      .find((button) => button.text() === "Load More")!
      .trigger("click");
    await flushPromises();
    expect(api.findCourtDecisions).toHaveBeenLastCalledWith(
      "Home Ice Cream",
      2,
    );
    expect(wrapper.text()).toContain("Showing 6 of 6");
    expect(wrapper.text()).not.toContain("Load More");
    await wrapper.findAll("li .match")[5]!.trigger("click");
    await flushPromises();
    expect(api.compareWithCourtDecision).toHaveBeenCalledWith(1, "CD-AUS-12");
  });

  it("keeps the loaded matches when loading more fails", async () => {
    api.findCourtDecisions
      .mockResolvedValueOnce({
        totalMatches: 2,
        results: [{ coldId: "CD-AUS-12" }],
      })
      .mockRejectedValueOnce(new Error("Search is unavailable"));
    const wrapper = await mountPanel();
    await wrapper
      .findAll("button")
      .find((button) => button.text() === "Load More")!
      .trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("Search is unavailable");
    expect(wrapper.findAll("li .match")).toHaveLength(1);
    expect(wrapper.text()).toContain("Load More");
  });

  it("does not search again when the moderator returns to the tab", async () => {
    const wrapper = await mountPanel();

    window.dispatchEvent(new Event("visibilitychange"));
    await flushPromises();

    expect(api.findCourtDecisions).toHaveBeenCalledTimes(1);
    expect(wrapper.findAll("li .match")).toHaveLength(1);
  });

  it("writes only the empty fields unless the moderator selects more", async () => {
    api.updateCourtDecision.mockResolvedValue({
      status: "success",
      message: "CD-AUS-12 was updated successfully",
    });
    const wrapper = await mountWithComparison();

    await wrapper.get("[data-testid='submit-decision']").trigger("click");
    await flushPromises();

    expect(api.updateCourtDecision).toHaveBeenCalledWith(1, "CD-AUS-12", {
      fields: ["Abstract"],
      version: "v1",
    });
    expect(wrapper.emitted("updated")).toEqual([
      [{ status: "success", message: "CD-AUS-12 was updated successfully" }],
    ]);
  });

  it("writes a field that has a value once it is selected", async () => {
    api.updateCourtDecision.mockResolvedValue({ status: "success" });
    const wrapper = await mountWithComparison();

    await wrapper.get("input[value='Quote']").setValue(true);
    await wrapper.get("[data-testid='submit-decision']").trigger("click");

    expect(api.updateCourtDecision.mock.calls[0]?.[2].fields).toEqual([
      "Abstract",
      "Quote",
    ]);
  });

  describe("creating a new decision", () => {
    beforeEach(() => {
      api.previewCourtDecision.mockResolvedValue({
        version: "p1",
        fields: [
          { field: "Abstract", value: "New abstract" },
          { field: "Quote", value: "Generated quote" },
        ],
      });
    });

    async function mountNew() {
      const wrapper = await mountPanel();
      await wrapper.get("[data-testid='choose-new']").trigger("click");
      await flushPromises();
      return wrapper;
    }

    it("creates a record from the fields left selected", async () => {
      api.createCourtDecision.mockResolvedValue({ message: "Created" });
      const wrapper = await mountNew();
      const submit = wrapper.get("[data-testid='submit-decision']");
      expect(wrapper.text()).toContain("2 of 2 fields selected");
      expect(wrapper.text()).not.toContain("In CoLD now");

      await wrapper.get("input[value='Abstract']").setValue(false);
      await wrapper.get("input[value='Quote']").setValue(false);
      expect(submit.attributes("disabled")).toBeDefined();

      await wrapper.get("input[value='Abstract']").setValue(true);
      await submit.trigger("click");
      await flushPromises();

      expect(api.createCourtDecision).toHaveBeenCalledWith(1, {
        fields: ["Abstract"],
        version: "p1",
      });
      expect(api.updateCourtDecision).not.toHaveBeenCalled();
      expect(wrapper.emitted("updated")).toEqual([[{ message: "Created" }]]);
    });

    it("says which of the two the moderator is about to do", async () => {
      const wrapper = await mountNew();
      const review = () => wrapper.get("[data-testid='review']").text();
      const submit = () =>
        wrapper.get("[data-testid='submit-decision']").text();
      expect(review()).toContain("You Are Creating a New Decision");
      expect(submit()).toBe("Create New Decision");

      await wrapper.get(".match").trigger("click");
      await flushPromises();

      expect(review()).toContain("You Are Updating CD-AUS-12");
      expect(review()).not.toContain("New Decision");
      expect(submit()).toBe("Update CD-AUS-12");
    });

    it("is possible when the search finds nothing or fails", async () => {
      api.findCourtDecisions.mockRejectedValue(new Error("Unavailable"));
      const wrapper = await mountNew();

      expect(wrapper.find("[data-testid='submit-decision']").exists()).toBe(
        true,
      );
    });

    it("shows why the analysis cannot be published", async () => {
      api.previewCourtDecision.mockRejectedValue(new Error("Not publishable"));
      const wrapper = await mountNew();

      expect(wrapper.text()).toContain("Not publishable");
      expect(wrapper.find("[data-testid='submit-decision']").exists()).toBe(
        false,
      );
    });
  });

  it("writes nothing before the moderator chooses", async () => {
    const wrapper = await mountPanel();

    expect(wrapper.find("[data-testid='review']").exists()).toBe(false);
    expect(wrapper.find("[data-testid='submit-decision']").exists()).toBe(
      false,
    );
  });

  it("shows why an update failed and compares again", async () => {
    api.updateCourtDecision.mockRejectedValue(new Error("Record has changed"));
    const wrapper = await mountWithComparison();

    await wrapper.get("[data-testid='submit-decision']").trigger("click");
    await flushPromises();

    expect(wrapper.get("[role='alert']").text()).toBe("Record has changed");
    expect(api.compareWithCourtDecision).toHaveBeenCalledTimes(2);
    expect(wrapper.emitted("updated")).toBeUndefined();
  });

  it("unlocks the page before it reports a failed update", async () => {
    api.updateCourtDecision.mockRejectedValue(new Error("Interrupted"));
    const wrapper = await mountWithComparison();
    api.compareWithCourtDecision.mockReturnValue(new Promise(() => {}));

    await wrapper.get("[data-testid='submit-decision']").trigger("click");
    await flushPromises();

    expect(wrapper.emitted("failed")).toEqual([["Interrupted"]]);
    expect(wrapper.emitted("update:updating")).toEqual([[true], [false]]);
    wrapper.unmount();
  });

  it("keeps the error visible when the refreshed comparison is empty", async () => {
    api.updateCourtDecision.mockRejectedValue(new Error("Already approved"));
    const wrapper = await mountWithComparison();
    api.compareWithCourtDecision.mockResolvedValue({
      ...COMPARISON,
      changes: [],
    });
    await wrapper.get("[data-testid='submit-decision']").trigger("click");
    await flushPromises();
    expect(wrapper.emitted("failed")).toEqual([["Already approved"]]);
    expect(wrapper.get("[role='alert']").text()).toBe("Already approved");
    expect(wrapper.text()).not.toContain("reject this submission");
  });

  it("rolls the logo while it compares", async () => {
    let finish = (_: typeof COMPARISON) => {};
    api.compareWithCourtDecision.mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    const wrapper = await mountWithComparison();
    expect(useLogoWaits().value).toBe(1);

    finish(COMPARISON);
    await flushPromises();
    expect(useLogoWaits().value).toBe(0);
    wrapper.unmount();
  });

  it("offers no update when the record already has everything", async () => {
    api.compareWithCourtDecision.mockResolvedValue({
      ...COMPARISON,
      changes: [],
    });
    const wrapper = await mountWithComparison();

    expect(wrapper.text()).toContain("No changes are available");
    expect(wrapper.find("[data-testid='submit-decision']").exists()).toBe(
      false,
    );
  });
});

describe("CourtDecisionRecovery", () => {
  it.each([true, false])(
    "records only verified fields without another PATCH (saved=%s)",
    async (saved) => {
      vi.resetAllMocks();
      api.reconcileCourtDecision.mockResolvedValue({ message: "Recorded" });
      const wrapper = mount(CourtDecisionRecovery, {
        props: {
          suggestionId: 1,
          pending: {
            ...COMPARISON,
            kind: "update",
            operationId: "op",
            recordId: 12,
          },
        },
        global: {
          stubs: {
            UButton: { template: "<button><slot /></button>" },
            UAlert: true,
          },
        },
      });
      expect(wrapper.get("button").attributes("disabled")).toBeDefined();
      if (saved) await wrapper.get("input[value='Abstract']").setValue(true);
      await wrapper.get("input:not([value])").setValue(true);
      await wrapper.get("button").trigger("click");
      await flushPromises();
      expect(api.reconcileCourtDecision).toHaveBeenCalledWith(1, {
        operationId: "op",
        savedFields: saved ? ["Abstract"] : [],
      });
      expect(api.updateCourtDecision).not.toHaveBeenCalled();
      expect(wrapper.emitted("resolved")).toEqual(
        saved ? [["Recorded"]] : undefined,
      );
      expect(wrapper.emitted("returned")).toEqual(
        saved ? undefined : [["Recorded"]],
      );
    },
  );
});
