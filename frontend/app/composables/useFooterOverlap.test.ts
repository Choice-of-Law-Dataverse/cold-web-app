import { afterEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, nextTick, ref } from "vue";
import { mount } from "@vue/test-utils";
import { useFooterOverlap } from "./useFooterOverlap";

const overlap = () =>
  document.documentElement.style.getPropertyValue("--footer-overlap");

function mountFooter() {
  const active = ref(false);
  const wrapper = mount(
    defineComponent({
      setup() {
        const footer = ref<HTMLElement | null>(null);
        useFooterOverlap(footer, active);
        return () => h("footer", { ref: footer });
      },
    }),
  );
  const moveTo = (top: number) =>
    vi
      .spyOn(wrapper.element, "getBoundingClientRect")
      .mockReturnValue({ top });
  return { active, moveTo, wrapper };
}

describe("useFooterOverlap", () => {
  afterEach(() => vi.restoreAllMocks());

  it("follows the footer while active and cleans up", async () => {
    const { active, moveTo, wrapper } = mountFooter();
    moveTo(window.innerHeight + 500);
    window.dispatchEvent(new Event("scroll"));
    expect(overlap()).toBe("");

    active.value = true;
    await nextTick();
    expect(overlap()).toBe("0px");

    moveTo(window.innerHeight - 200);
    window.dispatchEvent(new Event("scroll"));
    expect(overlap()).toBe("200px");

    active.value = false;
    await nextTick();
    moveTo(window.innerHeight - 300);
    window.dispatchEvent(new Event("scroll"));
    expect(overlap()).toBe("200px");

    wrapper.unmount();
    expect(overlap()).toBe("");
  });
});
