import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { computed, defineComponent, ref } from "vue";

const listPendingSuggestions = vi.hoisted(() => vi.fn());
const route = vi.hoisted(() => ({ params: { category: "" } }));

vi.mock("@/composables/useModerationApi", () => ({
  useModerationApi: () => ({ listPendingSuggestions }),
}));
vi.mock("@/composables/useJurisdictions", () => ({
  useJurisdictionLookup: () => ({ getJurisdictionISO: () => undefined }),
}));

vi.stubGlobal("computed", computed);
vi.stubGlobal("definePageMeta", () => {});
vi.stubGlobal("useRoute", () => route);
vi.stubGlobal("navigateTo", vi.fn());
vi.stubGlobal(
  "useAsyncData",
  async (_key: string, load: () => Promise<unknown>) => ({
    data: ref(await load()),
    pending: ref(false),
    error: ref(null),
  }),
);

async function listText(category: string, suggestion: object) {
  route.params.category = category;
  listPendingSuggestions.mockResolvedValue([{ id: 1, ...suggestion }]);
  const { default: Page } =
    await import("@/pages/moderation/[category]/index.vue");
  const wrapper = mount(
    defineComponent({
      components: { Page },
      template: "<Suspense><Page /></Suspense>",
    }),
    {
      global: {
        stubs: {
          NuxtLink: true,
          UIcon: true,
          UBadge: true,
          UAlert: true,
          JurisdictionFlag: true,
        },
      },
    },
  );
  await flushPromises();
  return wrapper.get(".suggestion-list").text();
}

describe("moderation list page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lists an analysis by what it would publish, not by its stored fields", async () => {
    const text = await listText("case-analyzer", {
      caseCitation: "Corrected",
      jurisdiction: "India",
      decisionDate: "03.05.2020",
      payload: { jurisdiction: "Common law", date: "2020-05-03" },
    });

    expect(text).toContain("Corrected");
    expect(text).toContain("India");
    expect(text).toContain("03.05.2020");
    expect(text).not.toContain("Common law");
    expect(text).not.toContain("2020-05-03");
  });

  it("lists other suggestions by their submitted fields", async () => {
    const text = await listText("literature", {
      payload: {
        title: "A Title",
        jurisdiction: "Austria",
        publication_year: 2021,
      },
    });

    expect(text).toContain("A Title");
    expect(text).toContain("Austria");
    expect(text).toContain("2021");
  });
});
