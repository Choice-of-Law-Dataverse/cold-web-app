import { afterEach, describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { defineComponent } from "vue";
import RecordSubLinks from "./RecordSubLinks.vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";

describe("RecordSubLinks", () => {
  let drawer!: ReturnType<typeof useEntityDrawer>;
  mount(
    defineComponent({
      setup() {
        drawer = useEntityDrawer();
        return () => null;
      },
    }),
  );

  afterEach(() => drawer.closeDrawer());

  it("steps through an act's articles and marks the open one", async () => {
    const wrapper = mount(RecordSubLinks, {
      props: {
        items: ["Art. 15", "Art. 17", "Art. 18"].map((title) => ({
          id: `DI-CHE-148 ${title}`,
          title,
        })),
        basePath: "/domestic-legal-provision",
        label: "articles",
      },
    });
    const links = wrapper.findAll("a");

    await links[1]!.trigger("click");
    await vi.waitFor(() =>
      expect(drawer.listPosition.value).toEqual({
        index: 1,
        total: 3,
        label: "articles",
      }),
    );
    expect(links[1]!.attributes("aria-current")).toBe("true");

    drawer.stepThroughList(1);
    await wrapper.vm.$nextTick();
    expect(links[1]!.attributes("aria-current")).toBeUndefined();
    expect(links[2]!.attributes("aria-current")).toBe("true");
  });
});
