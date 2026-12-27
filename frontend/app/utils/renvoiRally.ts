/** 1 sends the page to the right, -1 to the left. */
export type Direction = 1 | -1;

interface Throw {
  direction: Direction;
  height: number;
  duration: number;
  spinFrom: number;
  spinTo: number;
}

interface Drop {
  direction: Direction;
  spinFrom: number;
  spinTo: number;
}

const THROW_HEIGHTS = [84, 74, 62, 50];
const FLAG_HEIGHT = 46;
const SPIN = 200;
const STEPS = 12;
const LANDING = 0.64;

/** Angle at which the page lies on the ground. */
const LYING = 98;

const steps = Array.from({ length: STEPS + 1 }, (_, step) => step / STEPS);

const place = (x: number, y: number, degrees: number) =>
  `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${degrees.toFixed(1)}deg)`;

/**
 * Each throw is lower than the one before, and the drop turns the page on to
 * the nearest way of lying flat, so that it ends exactly as it is drawn.
 */
export function planRally(server: Direction): { throws: Throw[]; drop: Drop } {
  let direction = server;
  let spin = LYING;
  const throws = THROW_HEIGHTS.map((height) => {
    const leg: Throw = {
      direction,
      height,
      duration: 440 + height * 2.2,
      spinFrom: spin,
      spinTo: spin + SPIN * direction,
    };
    spin = leg.spinTo;
    direction = direction === 1 ? -1 : 1;
    return leg;
  });
  const spinTo = Math.round((spin - LYING) / 360) * 360 + LYING;
  return { throws, drop: { direction, spinFrom: spin, spinTo } };
}

export function throwFrames(leg: Throw, reach: number): Keyframe[] {
  const from = -leg.direction * reach;
  return steps.map((t) => ({
    transform: place(
      from - 2 * from * t,
      -FLAG_HEIGHT - 4 * (leg.height - 40) * t * (1 - t),
      leg.spinFrom + (leg.spinTo - leg.spinFrom) * t,
    ),
  }));
}

/** The page falls between the flags and bounces once. */
export function dropFrames(drop: Drop, reach: number): Keyframe[] {
  const from = -drop.direction * reach;
  const fall = steps.map((t) => ({
    offset: t * LANDING,
    transform: place(
      from * (1 - t),
      -FLAG_HEIGHT * (1 - t * t),
      drop.spinFrom + (drop.spinTo - drop.spinFrom) * t,
    ),
  }));
  return [
    ...fall,
    {
      offset: (1 + LANDING) / 2,
      transform: place(0, -12, drop.spinTo + 7),
      easing: "ease-in",
    },
    { offset: 1, transform: place(0, 0, drop.spinTo) },
  ];
}
