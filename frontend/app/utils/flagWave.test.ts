import { describe, expect, it } from "vitest";
import { waveFlag } from "./flagWave";

const points = (path: string) =>
  [...path.matchAll(/(-?[\d.]+) (-?[\d.]+)/g)].map(
    ([, x, y]) => [Number(x), Number(y)] as const,
  );

describe("waveFlag", () => {
  const path = "M8 30C100 40 200 50 380 30Z";

  it("returns the drawing unchanged without wind", () => {
    expect(waveFlag(path, 1234, 0)).toBe(path);
  });

  it("holds the cloth at the pole and bends its free end", () => {
    const bent = points(waveFlag(path, 300, 1));
    expect(bent[0]).toEqual([8, 30]);
    const [x, y] = bent.at(-1) ?? [0, 0];
    expect(Math.hypot(x - 380, y - 30)).toBeGreaterThan(5);
  });

  it("keeps the commands of the path", () => {
    expect(waveFlag(path, 300, 1).replace(/[^A-Z]/g, "")).toBe("MCZ");
  });
});
