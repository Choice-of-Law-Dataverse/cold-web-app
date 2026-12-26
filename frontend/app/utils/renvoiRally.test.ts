import { describe, expect, it } from "vitest";
import { dropFrames, planRally, throwFrames } from "./renvoiRally";

describe.each([1, -1] as const)("a rally served towards %i", (server) => {
  const { throws, drop } = planRally(server);

  it("goes back and forth, a little lower each time", () => {
    const directions = [...throws, drop].map((leg) => leg.direction);
    expect(directions[0]).toBe(server);
    directions.slice(1).forEach((direction, index) => {
      expect(direction).toBe(-(directions[index] ?? 0));
    });
    const heights = throws.map((leg) => leg.height);
    expect(heights).toEqual([...heights].sort((a, b) => b - a));
  });

  it("starts every leg where the last one ended", () => {
    const legs = [
      ...throws.map((leg) => throwFrames(leg, 100)),
      dropFrames(drop, 100),
    ];
    legs.slice(1).forEach((frames, index) => {
      expect(frames[0]?.transform).toBe(legs[index]?.at(-1)?.transform);
    });
  });

  it("ends lying as the page is drawn at rest", () => {
    expect((drop.spinTo - 98) % 360).toBeCloseTo(0);
    expect(dropFrames(drop, 100).at(-1)?.transform).toContain(
      "translate(0.0px, 0.0px)",
    );
  });
});
