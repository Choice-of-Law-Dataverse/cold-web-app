import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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
  findSameDateDecisions: vi.fn(),
  compareWithCourtDecision: vi.fn(),
  updateCourtDecision: vi.fn(),
  reconcileCreation: vi.fn(),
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
const route = { params: { category: "case-analyzer", id: "1" } };
vi.stubGlobal("useRoute", () => route);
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
  searchText: "Home Ice Cream",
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
            template:
              "<div><slot name='header' /><slot /><slot name='footer' /></div>",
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
          UAlert: {
            props: ["title", "description"],
            template: "<div>{{ title }} {{ description }}</div>",
          },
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
    api.findSameDateDecisions.mockResolvedValue({
      jurisdiction: null,
      date: null,
      results: [],
    });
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

  function interruptedCreation(recordId: number | null) {
    return {
      ...ANALYSIS,
      pendingCourtDecision: {
        kind: "create",
        operationId: "creation",
        startedAt: "2026-12-01T13:00:00Z",
        recordId,
        fields: { Abstract: "Reviewed text" },
      },
    };
  }

  it("requires a verified record ID after a lost response and never repeats creation", async () => {
    const { wrapper, button, click } = await mountPage();
    api.createCourtDecision.mockRejectedValue(new Error("Timed out"));
    api.getSuggestionDetail.mockResolvedValue(interruptedCreation(null));
    await click("None of these");
    await click("Create New");
    expect(wrapper.text()).toContain("Check the Interrupted Creation");
    expect(wrapper.text()).toContain("Reviewed text");
    expect(wrapper.text()).not.toContain("Reject");
    expect(wrapper.text()).not.toContain("Delete");
    const approve = button("Approve Verified Record");
    expect(approve.attributes("disabled")).toBeDefined();
    await wrapper.get('input[value="created"]').setValue();
    const id = wrapper.get('input[inputmode="numeric"]');
    await id.setValue("CD-AUS-12");
    const verified = wrapper.get('input[type="checkbox"]');
    expect(verified.attributes("disabled")).toBeDefined();
    await id.setValue("12");
    await verified.setValue(true);
    await id.setValue("13");
    expect(approve.attributes("disabled")).toBeDefined();
    await verified.setValue(true);
    api.reconcileCreation.mockResolvedValue({
      status: "success",
      message: "Record verified",
    });
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      moderationStatus: "approved",
    });
    await click("Approve Verified Record");
    expect(api.reconcileCreation).toHaveBeenCalledWith(1, {
      operationId: "creation",
      recordId: 13,
    });
    expect(api.createCourtDecision).toHaveBeenCalledOnce();
    expect(wrapper.get("[role='dialog']").text()).toContain("Record verified");
  });

  it("returns to review only after an explicit check that no record was created", async () => {
    api.getSuggestionDetail.mockResolvedValue(interruptedCreation(null));
    const { wrapper, click } = await mountPage();
    await wrapper.get('input[value="absent"]').setValue();
    await wrapper.get('input[type="checkbox"]').setValue(true);
    api.reconcileCreation.mockResolvedValue({
      status: "pending",
      message: "None saved",
    });
    api.getSuggestionDetail.mockResolvedValue(ANALYSIS);
    await click("No Record Created");
    expect(api.reconcileCreation).toHaveBeenCalledWith(1, {
      operationId: "creation",
      recordId: null,
    });
    expect(wrapper.text()).toContain("None of these");
    expect(api.createCourtDecision).not.toHaveBeenCalled();
  });

  it("does not ask for another ID or create again after a confirmed insert", async () => {
    api.getSuggestionDetail.mockResolvedValue(interruptedCreation(77));
    const { wrapper, click } = await mountPage();
    expect(wrapper.text()).toContain("Check record 77");
    expect(wrapper.find('input[inputmode="numeric"]').exists()).toBe(false);
    await wrapper.get('input[type="checkbox"]').setValue(true);
    api.reconcileCreation.mockRejectedValue(new Error("Already resolved"));
    await click("Approve Verified Record");
    expect(api.reconcileCreation).toHaveBeenCalledWith(1, {
      operationId: "creation",
      recordId: 77,
    });
    expect(wrapper.text()).toContain("Already resolved");
    expect(api.createCourtDecision).not.toHaveBeenCalled();
  });

  it("returns to review once the record of a confirmed insert was deleted", async () => {
    api.getSuggestionDetail.mockResolvedValue(interruptedCreation(77));
    const { wrapper, click } = await mountPage();
    const verified = wrapper.get<HTMLInputElement>('input[type="checkbox"]');
    await verified.setValue(true);
    await wrapper.get('input[value="absent"]').setValue();
    expect(verified.element.checked).toBe(false);
    await verified.setValue(true);
    api.reconcileCreation.mockResolvedValue({
      status: "pending",
      message: "No new record",
    });
    api.getSuggestionDetail.mockResolvedValue(ANALYSIS);
    await click("Record Deleted");
    expect(api.reconcileCreation).toHaveBeenCalledWith(1, {
      operationId: "creation",
      recordId: null,
    });
    expect(wrapper.text()).toContain("None of these");
  });

  it("does not show recovery data as fields of an older analysis", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...interruptedCreation(77),
      payload: {
        abstract: "Older abstract",
        pending_court_decision: { operation_id: "creation" },
        reconciled_court_decisions: [{ operation_id: "earlier" }],
      },
    });
    const { wrapper } = await mountPage();
    expect(wrapper.html()).toContain("Older abstract");
    expect(wrapper.html()).not.toContain("operation_id");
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
    for (const label of ["None of these", "Reject", "Delete"]) {
      expect(button(label).attributes("disabled")).toBeUndefined();
    }
    expect(wrapper.get(".match").attributes("disabled")).toBeUndefined();
  });

  it.each([
    ["Create", api.createCourtDecision, ["None of these", "Create New"]],
    ["Reject", api.rejectSuggestion, ["Reject"]],
    ["Delete", api.deleteSuggestion, ["Delete"]],
  ])(
    "shows the interrupted update that blocked %s",
    async (action, request, clicks) => {
      const { wrapper, click } = await mountPage();
      request.mockRejectedValue(new Error("Check the unfinished update"));
      api.getSuggestionDetail.mockResolvedValue(INTERRUPTED);

      for (const label of clicks) await click(label);
      if (action === "Delete") {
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

  it.each([
    ["success", false],
    ["partial", true],
  ])(
    "warns after a %s save when something may be missing",
    async (status, warns) => {
      const { wrapper, click } = await mountPage();
      api.createCourtDecision.mockResolvedValue({
        status,
        message: "Outcome of the save",
      });

      await click("None of these");
      await click("Create New");

      const dialog = wrapper.get("[role='dialog']");
      expect(dialog.text()).toContain("Outcome of the save");
      expect(dialog.text().includes("Something May Be Missing")).toBe(warns);
      expect(dialog.text().includes("Success")).toBe(!warns);
    },
  );

  it("asks whether the decision is in CoLD before showing the analysis", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      proposedFields: [{ field: "Abstract", value: "Submitted abstract" }],
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toMatch(
      /Is This Decision Already in CoLD\?.*Submitted abstract/s,
    );
  });

  it("links to the submitted PDF, also once the analysis is decided", async () => {
    expect(
      (await mountPage()).wrapper.find("[data-testid=open-pdf]").exists(),
    ).toBe(false);

    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      moderationStatus: "approved",
      submittedPdfName: "judgment.pdf",
    });
    const { wrapper } = await mountPage();

    const link = wrapper.get("[data-testid=open-pdf]");
    expect(link.attributes("to")).toBe(
      "/api/proxy/suggestions/case-analyzer/1/pdf",
    );
    expect(link.attributes("target")).toBe("_blank");
  });

  it("lists what would be published instead of the stored analysis", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      payload: { obiter_dicta: "Not published in civil law" },
      proposedFields: [{ field: "Court's Position", value: "Held." }],
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("Held.");
    expect(wrapper.text()).not.toContain("Not published in civil law");
  });

  it("says why an analysis cannot be published and shows what is stored", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      payload: { courts_position: "Held." },
      proposedFields: null,
      unpublishableReason: "Abstract holds structured data instead of text",
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("Cannot Be Published");
    expect(wrapper.get("[data-testid=unpublishable]").text()).toContain(
      "Abstract holds structured data instead of text",
    );
    expect(wrapper.text()).toContain("Held.");
    expect(wrapper.text()).not.toContain("Create a new decision");
    expect(api.findCourtDecisions).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Reject");
  });

  it("shows the content of a list that cannot be published", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      payload: { abstract: [{ text: "Hidden cause" }] },
      proposedFields: null,
      unpublishableReason: "Abstract holds structured data instead of text",
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("Hidden cause");
    expect(wrapper.text()).not.toContain("[object Object]");
  });

  it("says when nothing would be published", async () => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      payload: { file_name: "scan.pdf" },
      proposedFields: [],
    });
    const { wrapper } = await mountPage();

    expect(wrapper.get("[data-testid=unpublishable]").text()).toContain(
      "Nothing in This Analysis Would Be Published",
    );
    expect(wrapper.text()).toContain("scan.pdf");
    expect(wrapper.text()).not.toContain("Create a new decision");
  });

  it.each([
    ["the text the backend proposes", "BGE 140 III 473", "BGE 140 III 473"],
    ["the row's citation without one", null, "Extracted citation"],
  ])("searches by %s", async (_, searchText, expected) => {
    api.getSuggestionDetail.mockResolvedValue({
      ...ANALYSIS,
      searchText,
      caseCitation: "Extracted citation",
    });
    await mountPage();

    expect(api.findCourtDecisions).toHaveBeenCalledWith(expected, 1);
  });
});

describe("submitted record moderation page", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    route.params.category = "literature";
    api.getSuggestionDetail.mockResolvedValue({
      id: 1,
      payload: { title: "A book", theme: "Party autonomy" },
    });
  });

  afterEach(() => {
    route.params.category = "case-analyzer";
  });

  it.each([
    ["success", false],
    ["partial", true],
  ])(
    "warns after a %s approval when fields were not saved",
    async (status, warns) => {
      const { wrapper, click } = await mountPage();
      api.approveSuggestion.mockResolvedValue({
        status,
        message: "Outcome of the approval",
      });

      await click("Approve");
      await wrapper
        .get("[role='dialog']")
        .findAll("button")
        .find((entry) => entry.text() === "Approve")!
        .trigger("click");
      await flushPromises();

      expect(api.approveSuggestion).toHaveBeenCalledWith("literature", 1);
      const dialog = wrapper.get("[role='dialog']");
      expect(dialog.text()).toContain("Outcome of the approval");
      expect(dialog.text().includes("Something May Be Missing")).toBe(warns);
      expect(dialog.text().includes("Success")).toBe(!warns);
    },
  );
});
