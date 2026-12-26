import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import RollingPercentage from "./RollingPercentage.vue";

function shownDigits(wrapper: ReturnType<typeof mount>) {
  return wrapper
    .findAll<HTMLElement>(".digit__strip")
    .map((strip) => strip.element.style.getPropertyValue("--digit"))
    .join("");
}

describe("RollingPercentage", () => {
  it("reads out the number once and hides the reels", () => {
    const wrapper = mount(RollingPercentage, { props: { value: 73 } });
    expect(wrapper.get(".sr-only").text()).toBe("73%");
    expect(wrapper.find("[aria-hidden] .digit").exists()).toBe(true);
    expect(shownDigits(wrapper)).toBe("73");
  });

  it("keeps the same reels when the number changes, so they can roll", async () => {
    const wrapper = mount(RollingPercentage, { props: { value: 73 } });
    const reels = wrapper.findAll(".digit__strip").map((reel) => reel.element);
    await wrapper.setProps({ value: 41 });
    expect(
      wrapper.findAll(".digit__strip").map((reel) => reel.element),
    ).toEqual(reels);
    expect(shownDigits(wrapper)).toBe("41");
  });

  it.each([
    [100, "100"],
    [5, "5"],
    [0, "0"],
  ])("shows %i with as many digits as it needs", (value, digits) => {
    const wrapper = mount(RollingPercentage, { props: { value } });
    expect(shownDigits(wrapper)).toBe(digits);
  });
});
