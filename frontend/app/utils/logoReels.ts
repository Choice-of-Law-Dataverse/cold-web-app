/**
 * The letters of the CoLD logo. `pitch` is the distance to the next copy of a
 * letter when the logo is drawn as four reels, in the units of the logo.
 */
export const LOGO_LETTERS = [
  {
    pitch: 91,
    path: "M0,43.51C0,19.91,10.69,4.39,33.65,4.39c21.13,0,31.17,9,32.34,30.26h-18.52c-.65-10.17-4.7-14.74-13.82-14.74-12.52,0-15,9.13-15,23.6s2.48,23.6,15,23.6c9.65,0,13.17-4.43,13.82-14.61h18.52c-1.43,20.74-12.26,30.13-32.47,30.13C9.52,82.64,0,68.03,0,43.51Z",
  },
  {
    pitch: 70.5,
    path: "M79.55,30.39C79.55,7.04,96.63,0,111.37,0c15.91,0,31.82,6.65,31.82,30.39s-17.08,30.52-31.82,30.52c-15.91,0-31.82-6.78-31.82-30.52ZM125.06,30.39c0-11.61-4.96-16.17-13.69-16.17s-13.7,4.56-13.7,16.17,4.96,16.17,13.7,16.17,13.69-4.57,13.69-16.17Z",
  },
  {
    pitch: 91,
    path: "M162.23,5.82h18.13v60.38h38.73v15.13h-56.86V5.82Z",
  },
  {
    pitch: 91,
    path: "M240.47,27.56h24.91c25.3,0,35.61,12.65,35.61,37.69,0,23.47-10.56,37.82-35.61,37.82h-24.91V27.56ZM258.6,87.94h6.78c13.69,0,16.95-7.69,16.95-22.69s-3.26-22.56-16.95-22.56h-6.78v45.25Z",
  },
] as const;

/** A reel's distance from rest and its speed, both counted in letters. */
export interface Reel {
  phase: "rest" | "rolling" | "landing";
  offset: number;
  speed: number;
}

const RUN_UP = 6;
const SPRING = 260;
const DAMPING = 21;
const GLIDE_SECONDS = 0.13;
const SUBSTEP_SECONDS = 0.008;

export function restingReel(): Reel {
  return { phase: "rest", offset: 0, speed: 0 };
}

/**
 * Whether a reel is visibly rolling. A reel told to roll stays still while the
 * browser holds back frames, as it does during a view transition.
 */
export function isSpinning(reel: Reel): boolean {
  return reel.phase === "rolling" && reel.speed > 0;
}

/**
 * Lets a rolling reel land on the next letter it can reach smoothly, so its
 * offset is negative until that letter arrives.
 */
export function landReel(reel: Reel): Reel {
  if (reel.phase !== "rolling") return reel;
  if (!isSpinning(reel)) return restingReel();
  const target = Math.ceil(reel.offset + reel.speed * GLIDE_SECONDS);
  return { ...reel, phase: "landing", offset: reel.offset - target };
}

export function advanceReel(
  reel: Reel,
  topSpeed: number,
  seconds: number,
): Reel {
  if (reel.phase === "rest") return reel;
  let { offset, speed } = reel;

  if (reel.phase === "rolling") {
    speed += (topSpeed - speed) * (1 - Math.exp(-seconds * RUN_UP));
    offset += speed * seconds;
    return { ...reel, speed, offset: offset - Math.floor(offset) };
  }

  const substeps = Math.max(1, Math.ceil(seconds / SUBSTEP_SECONDS));
  const step = seconds / substeps;
  for (let count = 0; count < substeps; count += 1) {
    speed += (-SPRING * offset - DAMPING * speed) * step;
    offset += speed * step;
  }
  const hasLanded = Math.abs(offset) < 0.002 && Math.abs(speed) < 0.02;
  return hasLanded ? restingReel() : { ...reel, offset, speed };
}

/** How many letters have landed once `done` of `total` steps are complete. */
export function landedLetters(done: number, total: number): number {
  if (total === 0) return 0;
  return Math.floor((done / total) * LOGO_LETTERS.length);
}
