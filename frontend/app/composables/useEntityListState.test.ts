import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { defineComponent } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import {
  entityListStateFromQuery,
  useEntityListState,
} from "./useEntityListState";

vi.mock("#imports", async () => {
  const { useRoute, useRouter } = await import("vue-router");
  return { useRoute, useRouter };
});

async function openList(address: string) {
  let state!: ReturnType<typeof useEntityListState>;
  const List = defineComponent({
    setup() {
      state = useEntityListState();
      return () => null;
    },
  });
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/court-decision", component: List }],
  });
  await router.push(address);
  mount(List, { global: { plugins: [router] } });
  return { state, router, query: () => router.currentRoute.value.query };
}

describe("entityListStateFromQuery", () => {
  it("sorts an explicit column ascending when the direction is missing or invalid", () => {
    const query = { orderBy: "affiliation" };
    expect(entityListStateFromQuery(query).orderDir).toBe("asc");
    expect(
      entityListStateFromQuery({ ...query, orderDir: "sideways" }).orderDir,
    ).toBe("asc");
  });

  it("falls back to the first page and the default order", () => {
    expect(
      entityListStateFromQuery({ page: "-2", orderDir: "sideways" }),
    ).toMatchObject({ page: 1, orderDir: undefined });
    expect(entityListStateFromQuery({ page: "two" }).page).toBe(1);
  });
});

describe("useEntityListState", () => {
  it("opens a list as its address describes it", async () => {
    const { state } = await openList(
      "/court-decision?jurisdiction=che&theme=Party+autonomy&page=3&orderBy=caseTitle&orderDir=desc",
    );

    expect(state.jurisdiction.value).toBe("CHE");
    expect(state.theme.value).toBe("Party autonomy");
    expect(state.page.value).toBe(3);
    expect(state.orderBy.value).toBe("caseTitle");
    expect(state.orderDir.value).toBe("desc");
  });

  it("keeps changes made together in the address, in one step", async () => {
    const { state, router, query } = await openList("/court-decision?page=3");
    const replace = vi.spyOn(router, "replace");

    state.orderBy.value = "caseTitle";
    state.orderDir.value = "asc";
    state.page.value = 1;
    await flushPromises();

    expect(query()).toEqual({ orderBy: "caseTitle", orderDir: "asc" });
    expect(replace.mock.calls[0]?.[0]).toMatchObject({
      query: { orderBy: "caseTitle", orderDir: "asc", page: undefined },
    });
  });

  it("starts a filtered list on its first page and keeps other parameters", async () => {
    const { state, query } = await openList(
      "/court-decision?caseRank=10&page=3",
    );

    state.jurisdiction.value = "CHE";
    expect(state.page.value).toBe(1);
    await flushPromises();

    expect(query()).toEqual({ caseRank: "10", jurisdiction: "CHE" });
  });

  it("follows a link to the same list", async () => {
    const { state, router } = await openList(
      "/court-decision?jurisdiction=CHE&page=2",
    );

    await router.push("/court-decision?caseRank=10");
    await flushPromises();

    expect(state.jurisdiction.value).toBeUndefined();
    expect(state.caseRank.value).toBe("10");
    expect(state.page.value).toBe(1);
  });
});
