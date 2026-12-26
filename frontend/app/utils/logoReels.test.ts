import { describe, expect, it } from "vitest";
import {
  advanceReel,
  landReel,
  landedLetters,
  restingReel,
  type Reel,
} from "./logoReels";

const FRAME = 1 / 60;

function run(reel: Reel, seconds: number, topSpeed = 7) {
  const frames: Reel[] = [];
  let current = reel;
  for (let time = 0; time < seconds; time += FRAME) {
    current = advanceReel(current, topSpeed, FRAME);
    frames.push(current);
  }
  return frames;
}

const rolling: Reel = { ...restingReel(), phase: "rolling" };

describe("a logo reel", () => {
  it("rolls up to its speed without drifting away", () => {
    const frames = run(rolling, 2);
    expect(frames.at(-1)?.speed).toBeCloseTo(7, 1);
    for (const { offset } of frames) {
      expect(offset).toBeGreaterThanOrEqual(0);
      expect(offset).toBeLessThan(1);
    }
  });

  it.each([0.05, 0.3, 0.9, 1.7])(
    "lands at rest after rolling for %f seconds",
    (seconds) => {
      const landing = landReel(run(rolling, seconds).at(-1) ?? rolling);
      expect(landing.offset).toBeGreaterThan(-2);
      expect(landing.offset).toBeLessThanOrEqual(0);

      const frames = run(landing, 1.5);
      expect(frames.at(-1)).toEqual(restingReel());
      for (const { offset } of frames) expect(offset).toBeLessThan(0.3);
    },
  );

  it("lands even when frames are slow", () => {
    let reel = landReel(run(rolling, 1).at(-1) ?? rolling);
    for (let count = 0; count < 40; count += 1) {
      reel = advanceReel(reel, 7, 0.05);
    }
    expect(reel).toEqual(restingReel());
  });

  it("stays put when it never got to move", () => {
    expect(landReel(rolling)).toEqual(restingReel());
  });

  it("leaves a resting reel alone", () => {
    expect(landReel(restingReel())).toEqual(restingReel());
    expect(advanceReel(restingReel(), 7, 1)).toEqual(restingReel());
  });
});

describe("landedLetters", () => {
  it("completes the logo only with the last step", () => {
    const counts = Array.from({ length: 11 }, (_, done) =>
      landedLetters(done, 10),
    );
    expect(counts).toEqual([0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4]);
  });

  it("has nothing to land without steps", () => {
    expect(landedLetters(0, 0)).toBe(0);
  });
});
