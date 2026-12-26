import { describe, expect, it, vi } from "vitest";
import { readingOrderDelay } from "./readingOrder";

function elementAt(top: number, height = 40) {
  const element = document.createElement("div");
  vi.spyOn(element, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, top, 100, height),
  );
  return element;
}

describe("readingOrderDelay", () => {
  it("lets higher elements go first", () => {
    const upper = readingOrderDelay(elementAt(100));
    const lower = readingOrderDelay(elementAt(400));
    expect(upper).toBeGreaterThan(0);
    expect(lower).toBeGreaterThan(upper!);
  });

  it("does not keep an element waiting that is cut off at the top", () => {
    expect(readingOrderDelay(elementAt(-20))).toBe(0);
  });

  it("leaves out what nobody can see", () => {
    expect(readingOrderDelay(elementAt(-100))).toBeNull();
    expect(readingOrderDelay(elementAt(window.innerHeight))).toBeNull();
    expect(readingOrderDelay(elementAt(100, 0))).toBeNull();
  });
});
