import { describe, expect, it } from "vitest";
import type { Position } from "geojson";
import { arrivalDelay } from "./mapArrival";

const square = (lon: number, lat: number, size = 2): Position[] => [
  [lon - size, lat - size],
  [lon + size, lat - size],
  [lon + size, lat + size],
  [lon - size, lat + size],
];

describe("arrivalDelay", () => {
  it("starts in Switzerland and reaches farther countries later", () => {
    const delays = [square(8, 47), square(2, 47), square(-52, -10)].map(
      (outline) => arrivalDelay({ type: "Polygon", coordinates: [outline] }),
    );
    expect(delays[0]).toBeLessThan(20);
    expect(delays).toEqual([...delays].sort((a, b) => a - b));
    expect(new Set(delays).size).toBe(3);
  });

  it("measures a country from its mainland, not its islands", () => {
    const island = square(-149, -17).slice(0, 3);
    const mainland = square(2, 47);
    expect(
      arrivalDelay({
        type: "MultiPolygon",
        coordinates: [[island], [mainland]],
      }),
    ).toBe(arrivalDelay({ type: "Polygon", coordinates: [mainland] }));
  });

  it("does not wait for a shape without an outline", () => {
    expect(arrivalDelay({ type: "Point", coordinates: [0, 0] })).toBe(0);
  });
});
