import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, shallowMount } from "@vue/test-utils";
import { ref, type Component } from "vue";
import SearchFilters from "@/components/search-results/SearchFilters.vue";

interface FormOptions {
  schema: {
    safeParse: (values: unknown) => {
      error?: { issues: { path: PropertyKey[] }[] };
    };
  };
  values: () => unknown;
  payload: () => Record<string, unknown>;
}

const useSuggestionForm = vi.hoisted(() => vi.fn());

vi.mock("@/composables/useSuggestionForm", () => ({ useSuggestionForm }));
vi.mock("#imports", () => ({ useHead: () => {} }));
vi.stubGlobal("definePageMeta", () => {});
vi.stubGlobal(
  "fetch",
  vi.fn(async () => Response.json([{ name: "Switzerland", coldId: "CHE" }])),
);

const slotStub = { template: "<div><slot /></div>" };

async function mountForm(load: () => Promise<{ default: Component }>) {
  const { default: Page } = await load();
  const wrapper = shallowMount(Page, {
    global: {
      stubs: {
        BaseDetailLayout: slotStub,
        UFormField: slotStub,
        ClientOnly: true,
        UInput: true,
        UPopover: true,
        UButton: true,
      },
    },
  });
  await flushPromises();
  const filters = wrapper.findComponent(SearchFilters);
  const choose = async (label: string) => {
    const options = filters.props("options") as { label: string }[];
    const option = options.find((entry) => entry.label === label);
    expect(option).toBeDefined();
    filters.vm.$emit("update:modelValue", [option]);
    await flushPromises();
  };
  const form = useSuggestionForm.mock.calls[0]![0] as FormOptions;
  return { choose, form };
}

const invalidFields = (form: FormOptions) =>
  form.schema
    .safeParse(form.values())
    .error?.issues.map((issue) => issue.path[0]) ?? [];

describe("jurisdiction of a suggested record", () => {
  beforeEach(() => {
    useSuggestionForm.mockReset().mockReturnValue({
      errors: ref({}),
      comments: ref(""),
      isSaveModalOpen: ref(false),
      isSubmitting: ref(false),
      submitError: ref(""),
      openSaveModal: vi.fn(),
      submit: vi.fn(),
      cancel: vi.fn(),
    });
  });

  it("leaves the dropdown's placeholder out of a literature suggestion", async () => {
    const { choose, form } = await mountForm(
      () => import("@/pages/literature/new.vue"),
    );

    await choose("Switzerland");
    expect(form.payload().jurisdiction).toBe("Switzerland");

    await choose("Select Jurisdiction");
    expect(form.payload().jurisdiction).toBeUndefined();
  });

  it("requires a real jurisdiction for a domestic instrument", async () => {
    const { choose, form } = await mountForm(
      () => import("@/pages/domestic-instrument/new.vue"),
    );

    await choose("Select Jurisdiction");
    expect(invalidFields(form)).toContain("jurisdiction_link");

    await choose("Switzerland");
    expect(invalidFields(form)).not.toContain("jurisdiction_link");
    expect(form.payload().jurisdiction_link).toBe("Switzerland");
  });
});
