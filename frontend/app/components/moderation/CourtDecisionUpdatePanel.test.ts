import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { useLogoWaits } from "@/composables/useLogoWait";
import CourtDecisionUpdatePanel from "./CourtDecisionUpdatePanel.vue";

const api = vi.hoisted(() => ({
  search: vi.fn(),
  compareWithCourtDecision: vi.fn(),
  updateCourtDecision: vi.fn(),
}));

vi.mock("@/composables/useApiClient", () => ({
  useApiClient: () => ({ client: { GET: api.search } }),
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
  const wrapper = mount(CourtDecisionUpdatePanel, {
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
        UButton: { template: "<button><slot /></button>" },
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

describe("CourtDecisionUpdatePanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.search.mockResolvedValue({
      data: {
        totalMatches: 1,
        results: [{ coldId: "CD-AUS-12", caseTitle: "Home Ice Cream" }],
      },
    });
    api.compareWithCourtDecision.mockResolvedValue(COMPARISON);
  });

  it("looks for the submitted citation among court decisions", async () => {
    const wrapper = await mountPanel();

    expect(api.search.mock.calls[0]?.[1].params.query).toMatchObject({
      search_string: "Home Ice Cream",
      tables: ["Court Decisions"],
    });
    expect(wrapper.get(".match").text()).toContain("CD-AUS-12");
  });

  it("writes only the empty fields unless the moderator selects more", async () => {
    api.updateCourtDecision.mockResolvedValue({
      status: "success",
      message: "CD-AUS-12 was updated successfully",
    });
    const wrapper = await mountWithComparison();

    await wrapper.get("[data-testid='update-court-decision']").trigger("click");
    await flushPromises();

    expect(api.updateCourtDecision).toHaveBeenCalledWith(1, "CD-AUS-12", {
      fields: ["Abstract"],
      version: "v1",
    });
    expect(wrapper.emitted("updated")).toEqual([
      ["CD-AUS-12 was updated successfully"],
    ]);
  });

  it("writes a field that has a value once it is selected", async () => {
    api.updateCourtDecision.mockResolvedValue({ status: "success" });
    const wrapper = await mountWithComparison();

    await wrapper.get("input[value='Quote']").setValue(true);
    await wrapper.get("[data-testid='update-court-decision']").trigger("click");

    expect(api.updateCourtDecision.mock.calls[0]?.[2].fields).toEqual([
      "Abstract",
      "Quote",
    ]);
  });

  it("shows why an update failed and compares again", async () => {
    api.updateCourtDecision.mockRejectedValue(new Error("Record has changed"));
    const wrapper = await mountWithComparison();

    await wrapper.get("[data-testid='update-court-decision']").trigger("click");
    await flushPromises();

    expect(wrapper.get("[role='alert']").text()).toBe("Record has changed");
    expect(api.compareWithCourtDecision).toHaveBeenCalledTimes(2);
    expect(wrapper.emitted("updated")).toBeUndefined();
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

    expect(wrapper.text()).toContain("already contains everything");
    expect(wrapper.find("[data-testid='update-court-decision']").exists()).toBe(
      false,
    );
  });
});
