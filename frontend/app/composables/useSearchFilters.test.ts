import { flushPromises, mount } from "@vue/test-utils";
import createClient from "openapi-fetch";
import { describe, expect, it, vi } from "vitest";
import { defineComponent } from "vue";
import { createMemoryHistory, createRouter, parseQuery } from "vue-router";
import type { paths } from "@/types/api-schema";
import { searchQueryOptions } from "./useSearch";
import { searchParamsFromQuery, useSearchFilters } from "./useSearchFilters";

vi.mock("#imports", async () => {
  const { useRoute, useRouter } = await import("vue-router");
  return { useRoute, useRouter };
});

describe("search filters", () => {
  it("sends each selection as one API parameter, including names with commas", async () => {
    const fetch = vi.fn(async (_request: Request) =>
      Response.json({ results: [], totalMatches: 0 }),
    );
    const client = createClient<paths>({
      baseUrl: "https://example.org",
      fetch,
    });
    const params = searchParamsFromQuery(
      parseQuery(
        "?q=law&jurisdiction=Moldova%2C+Republic+of&type=Questions&type=Court+Decisions&theme=Public+policy,Party+autonomy&sortBy=date",
      ),
    );
    await searchQueryOptions(client, params).queryFn({ pageParam: 1 });
    const sent = new URL(fetch.mock.calls[0]![0].url).searchParams;
    expect(sent.getAll("jurisdictions")).toEqual(["Moldova, Republic of"]);
    expect(sent.getAll("tables")).toEqual(["Answers", "Court Decisions"]);
    expect(sent.getAll("themes")).toEqual(["Public policy", "Party autonomy"]);
    expect(sent.get("sort_by_date")).toBe("true");
    expect(sent.get("search_string")).toBe("law");
  });

  it("reads older links with multiple jurisdictions and embedded punctuation", () => {
    const { filters } = searchParamsFromQuery({
      jurisdiction: "France,Tanzania, United Republic of,Germany",
    });
    expect(filters.jurisdiction).toEqual([
      "France",
      "Tanzania, United Republic of",
      "Germany",
    ]);
  });

  it("makes one history entry per change and restores selections on Back", async () => {
    let state!: ReturnType<typeof useSearchFilters>;
    const Page = defineComponent({
      setup() {
        state = useSearchFilters();
        return () => null;
      },
    });
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: "/search", component: Page }],
    });
    await router.push("/search?q=party+autonomy&sortBy=date#results");
    const push = vi.spyOn(router, "push");
    const wrapper = mount(Page, { global: { plugins: [router] } });
    const empty = state.filters.value;
    const selected = {
      ...empty,
      jurisdiction: ["Moldova, Republic of"],
      type: ["Literature", "Court Decisions"],
    };
    state.filters.value = selected;
    await flushPromises();
    expect(push).toHaveBeenCalledOnce();
    expect(router.currentRoute.value.query.type).toEqual(selected.type);
    expect(state.filters.value).toEqual(selected);
    state.filters.value = empty;
    await flushPromises();
    expect(router.currentRoute.value.query).toEqual({
      q: "party autonomy",
      sortBy: "date",
    });
    expect(router.currentRoute.value.hash).toBe("#results");
    router.back();
    await flushPromises();
    expect(state.filters.value).toEqual(selected);
    expect(push).toHaveBeenCalledTimes(2);
    wrapper.unmount();
  });
});
