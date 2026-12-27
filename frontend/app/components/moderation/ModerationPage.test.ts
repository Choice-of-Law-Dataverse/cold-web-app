import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { computed, defineComponent, ref } from "vue";

const api = vi.hoisted(() => ({
  getSuggestionDetail: vi.fn(),
  approveSuggestion: vi.fn(),
  previewCourtDecision: vi.fn(),
  createCourtDecision: vi.fn(),
  rejectSuggestion: vi.fn(),
  deleteSuggestion: vi.fn(),
  findCourtDecisions: vi.fn(),
  compareWithCourtDecision: vi.fn(),
  updateCourtDecision: vi.fn(),
  reconcileCourtDecision: vi.fn(),
}));
const toast = vi.hoisted(() => ({ add: vi.fn() }));

vi.mock("@/composables/useModerationApi", () => ({
  useModerationApi: () => api,
}));
vi.mock("@/composables/useEntityDrawer", () => ({
  useEntityDrawer: () => ({ openDrawer: vi.fn() }),
}));

vi.stubGlobal("computed", computed);
vi.stubGlobal("ref", ref);
vi.stubGlobal("definePageMeta", () => {});
vi.stubGlobal("useRoute", () => ({
  params: { category: "case-analyzer", id: "1" },
}));
vi.stubGlobal("useToast", () => toast);
vi.stubGlobal("navigateTo", vi.fn());
vi.stubGlobal(
  "useAsyncData",
  async (_key: string, load: () => Promise<unknown>) => {
    const data = ref<unknown>();
    const refresh = async () => {
      data.value = await load();
    };
    await refresh();
    return { data, refresh, pending: ref(false), error: ref(null) };
  },
);

const ANALYSIS = {
  id: 1,
  moderationStatus: "pending",
  payload: { case_citation: "Home Ice Cream" },
};
const CHANGES = [{ field: "Abstract", current: null, proposed: "New" }];
const INTERRUPTED = {
  ...ANALYSIS,
  pendingCourtDecision: {
    operationId: "op",
    recordId: 12,
    coldId: "CD-AUS-12",
    changes: CHANGES,
  },
};

const slotStub = { template: "<div><slot /></div>" };

async function mountPage() {
  const { default: Page } =
    await import("@/pages/moderation/[category]/[id].vue");
  const wrapper = mount(
    defineComponent({
      components: { Page },
      template: "<Suspense><Page /></Suspense>",
    }),
    {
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
          NuxtLink: slotStub,
          UIcon: true,
          UBadge: slotStub,
          UCard: {
            template: "<div><slot /><slot name='footer' /></div>",
          },
          DetailRow: slotStub,
          GradientTopBorder: true,
          UInput: {
            props: ["modelValue"],
            template: "<input data-testid='search' :value='modelValue' />",
          },
          UButton: {
            props: ["disabled", "loading"],
            template: "<button :disabled='disabled'><slot /></button>",
          },
          UAlert: { props: ["title"], template: "<div>{{ title }}</div>" },
          UModal: {
            props: ["open"],
            template:
              "<div v-if='open' role='dialog'><slot name='content' /></div>",
          },
        },
      },
    },
  );
  await flushPromises();
  const button = (label: string) =>
    wrapper.findAll("button").find((entry) => entry.text().includes(label))!;
  const click = async (label: string) => {
    await button(label).trigger("click");
    await flushPromises();
  };
  return { wrapper, button, click };
}

describe("case analysis moderation page", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.getSuggestionDetail.mockResolvedValue(ANALYSIS);
    api.findCourtDecisions.mockResolvedValue({
      totalMatches: 1,
      results: [{ coldId: "CD-AUS-12", caseTitle: "Home Ice Cream" }],
    });
    api.previewCourtDecision.mockResolvedValue({
      version: "p1",
      fields: [
        { field: "Abstract", value: "New" },
        { field: "Quote", value: "Generated quote" },
      ],
    });
    api.compareWithCourtDecision.mockResolvedValue({
      coldId: "CD-AUS-12",
      version: "v1",
      changes: CHANGES,
    });
  });

  it("returns to an unlocked review after an interrupted update", async () => {
    const { wrapper, button, click } = await mountPage();
    await wrapper.get(".match").trigger("click");
    await flushPromises();
    api.updateCourtDecision.mockRejectedValue(new Error("Interrupted"));
    api.getSuggestionDetail.mockResolvedValue(INTERRUPTED);
    api.compareWithCourtDecision.mockReturnValue(new Promise(() => {}));

    await click("Update CD-AUS-12");
    expect(wrapper.text()).toContain("Check the Interrupted Update");

    api.reconcileCourtDecision.mockResolvedValue({ message: "None saved" });
    api.getSuggestionDetail.mockResolvedValue(ANALYSIS);
    await wrapper.get("input:not([value])").setValue(true);
    await click("Nothing Saved");

    expect(wrapper.find("[role='dialog']").exists()).toBe(false);
    expect(toast.add).toHaveBeenCalledWith(
      expect.objectContaining({ description: "None saved" }),
    );
    for (const label of ["Approve as New Decision", "Reject", "Delete"]) {
      expect(button(label).attributes("disabled")).toBeUndefined();
    }
    expect(wrapper.get(".match").attributes("disabled")).toBeUndefined();
  });

  it.each([
    ["Approve", api.createCourtDecision, ["Approve as New Decision"]],
    ["Reject", api.rejectSuggestion, ["Reject"]],
    ["Delete", api.deleteSuggestion, ["Delete"]],
  ])(
    "shows the interrupted update that blocked %s",
    async (action, request, clicks) => {
      const { wrapper, click } = await mountPage();
      request.mockRejectedValue(new Error("Check the unfinished update"));
      api.getSuggestionDetail.mockResolvedValue(INTERRUPTED);

      for (const label of clicks) await click(label);
      if (action !== "Reject") {
        const dialog = wrapper.get("[role='dialog']");
        await dialog
          .findAll("button")
          .find((entry) => entry.text() === action)!
          .trigger("click");
        await flushPromises();
      }

      expect(request).toHaveBeenCalled();
      expect(wrapper.text()).toContain("Check the Interrupted Update");
    },
  );

  it("publishes only the fields left selected as a new decision", async () => {
    api.createCourtDecision.mockResolvedValue({ message: "Created" });
    const { wrapper, click } = await mountPage();
    await click("Approve as New Decision");

    const dialog = wrapper.get("[role='dialog']");
    const approve = dialog
      .findAll("button")
      .find((entry) => entry.text() === "Approve")!;
    const [abstract, quote] = dialog.findAll("input[type='checkbox']");
    expect(dialog.text()).toContain("2 of 2 selected");

    await abstract!.setValue(false);
    await quote!.setValue(false);
    expect(approve.attributes("disabled")).toBeDefined();

    await abstract!.setValue(true);
    await approve.trigger("click");
    await flushPromises();

    expect(api.createCourtDecision).toHaveBeenCalledWith(1, {
      fields: ["Abstract"],
      version: "p1",
    });
    expect(api.approveSuggestion).not.toHaveBeenCalled();
    expect(wrapper.get("[role='dialog']").text()).toContain("Created");
  });

  it("cannot approve an analysis whose fields did not load", async () => {
    api.previewCourtDecision.mockRejectedValue(new Error("Not publishable"));
    const { wrapper, click } = await mountPage();
    await click("Approve as New Decision");

    const dialog = wrapper.get("[role='dialog']");
    expect(dialog.text()).toContain("Not publishable");
    expect(
      dialog
        .findAll("button")
        .find((entry) => entry.text() === "Approve")!
        .attributes("disabled"),
    ).toBeDefined();
  });

  it("searches by the row's citation when the submission has none", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      payload: { abstract: "Abstract" },
      caseCitation: "Extracted citation",
    });
    await mountPage();

    expect(api.findCourtDecisions).toHaveBeenCalledWith(
      "Extracted citation",
      1,
    );
  });
});
