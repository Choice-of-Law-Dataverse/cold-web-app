import { enableAutoUnmount, mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import EntityListTable from "./EntityListTable.vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";

vi.mock("@/composables/useSurfaceNavigation", () => ({
  useSurfaceNavigation: () => ({ navigateFromElement: vi.fn() }),
}));
vi.mock("@/utils/surfaceTransition", () => ({
  transitionSurface: async (_source: unknown, update: () => unknown) =>
    update(),
}));

const UTable = {
  props: ["data"],
  template: `<table><tbody><tr v-for="row in data" :key="row.coldId"><td>
    <slot name="title-cell" :row="{ original: row }" />
  </td></tr></tbody></table>`,
};

const rowsOf = (...ids: string[]) =>
  ids.map((coldId) => ({ coldId, title: `Case ${coldId}` }));

async function openFirstRow(total: number) {
  const table = mount(EntityListTable, {
    props: {
      columns: [{ key: "title", header: "Title" }],
      rows: rowsOf("A", "B", "C"),
      linkBase: "/court-decision",
      total,
    },
    global: { stubs: { UTable, EntityListPagination: true } },
  });
  await table.find("a").trigger("click");
  return table;
}

enableAutoUnmount(afterEach);

describe("EntityListTable", () => {
  let drawer: ReturnType<typeof useEntityDrawer>;

  beforeEach(() => {
    window.innerWidth = 1280;
    mount(() => {
      drawer = useEntityDrawer();
      return null;
    });
    drawer.closeDrawer();
  });
  afterEach(() => vi.restoreAllMocks());

  it.each([
    [120, 2],
    [100, 1],
    [0, 1],
  ])(
    "corrects a stale page once the total of %i is known",
    async (total, lastPage) => {
      const table = mount(EntityListTable, {
        props: {
          columns: [],
          rows: [],
          linkBase: "/court-decision",
          page: 3,
          total: 8,
          loading: true,
        },
        global: { stubs: { UTable, EntityListPagination: true } },
      });
      expect(table.emitted("update:page")).toBeUndefined();
      await table.setProps({ total, loading: false });
      expect(table.emitted("update:page")).toEqual([[lastPage]]);
    },
  );

  it("lets the side panel step through its rows", async () => {
    await openFirstRow(3);
    expect(drawer.listPosition.value).toEqual({
      index: 0,
      total: 3,
      label: "court decisions",
    });

    drawer.stepThroughList(1);
    expect(drawer.entity.value?.coldId).toBe("B");
  });

  it("keeps the row in sight while the panel steps, not when it opens", async () => {
    const scrolledTo: string[] = [];
    vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(function (
      this: Element,
    ) {
      scrolledTo.push(this.textContent?.trim() ?? "");
    });

    await openFirstRow(3);
    expect(scrolledTo).toEqual([]);

    drawer.stepThroughList(1);
    await nextTick();
    expect(scrolledTo).toEqual(["Case B"]);
  });

  it("says that the position is one within the page of a longer list", async () => {
    await openFirstRow(450);
    expect(drawer.listPosition.value?.label).toBe("on this page");
  });

  it("keeps the panel's position in step when the rows are sorted", async () => {
    const table = await openFirstRow(3);

    await table.setProps({ rows: rowsOf("C", "B", "A") });
    expect(drawer.listPosition.value?.index).toBe(2);

    await table.setProps({ rows: rowsOf("X", "Y") });
    expect(drawer.listPosition.value).toBeNull();
  });
});
