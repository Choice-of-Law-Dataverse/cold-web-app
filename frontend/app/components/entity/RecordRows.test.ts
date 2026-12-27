import { beforeEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import RecordRows from "./RecordRows.vue";
import { defineComponent } from "vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";

const rows = ["CD-1", "CD-2", "CD-3"].map((id) => ({ id, title: id }));

describe("RecordRows", () => {
  let drawer!: ReturnType<typeof useEntityDrawer>;
  mount(
    defineComponent({
      setup() {
        drawer = useEntityDrawer();
        return () => null;
      },
    }),
  );

  beforeEach(() => {
    drawer.closeDrawer();
    vi.stubGlobal("innerWidth", 1280);
  });

  it("shows the first rows until the reader asks for the rest", async () => {
    const wrapper = mount(RecordRows, {
      props: {
        rows,
        basePath: "/court-decision",
        label: "court decisions",
        limit: 2,
      },
    });
    expect(wrapper.findAll("li")).toHaveLength(2);

    await wrapper.get("button").trigger("click");
    expect(wrapper.findAll("li")).toHaveLength(3);
  });

  it("steps through every record, including the ones not shown yet", async () => {
    const wrapper = mount(RecordRows, {
      props: {
        rows,
        basePath: "/court-decision",
        label: "court decisions",
        limit: 2,
      },
    });

    await wrapper.findAll("a")[1]!.trigger("click");
    await vi.waitFor(() =>
      expect(drawer.listPosition.value).toEqual({
        index: 1,
        total: 3,
        label: "court decisions",
      }),
    );
    expect(wrapper.findAll("a")[1]!.attributes("aria-current")).toBe("true");
  });
});
