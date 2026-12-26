import { describe, expect, it } from "vitest";
import { underlineSlide } from "./tabUnderline";

describe("underlineSlide", () => {
  it("starts under the previous tab and rests under the new one", () => {
    const [start, , end] = underlineSlide(
      { left: 0, width: 50 },
      { left: 200, width: 100 },
    );
    expect(start?.transform).toBe("translateX(-200px) scaleX(0.5)");
    expect(end?.transform).toBe("none");
  });

  it("reaches for the new tab first when moving right", () => {
    const [, middle] = underlineSlide(
      { left: 0, width: 100 },
      { left: 300, width: 100 },
    );
    expect(middle?.transform).toBe("translateX(-200px) scaleX(3)");
  });

  it("reaches for the new tab first when moving left", () => {
    const [, middle] = underlineSlide(
      { left: 300, width: 100 },
      { left: 0, width: 100 },
    );
    expect(middle?.transform).toBe("translateX(0px) scaleX(3)");
  });
});
