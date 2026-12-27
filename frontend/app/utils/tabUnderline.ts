export interface TabSpot {
  left: number;
  width: number;
}

export const UNDERLINE_SLIDE_MS = 380;

const MOTION_EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
const STRETCH = 0.75;

function placeAt(spot: TabSpot, rest: TabSpot): string {
  return `translateX(${spot.left - rest.left}px) scaleX(${spot.width / rest.width})`;
}

/**
 * Keyframes that carry an underline resting at `to` over from `from`. On the
 * way it stretches over most of the distance between the two tabs, with its
 * leading edge arriving first.
 */
export function underlineSlide(from: TabSpot, to: TabSpot): Keyframe[] {
  const left = Math.min(from.left, to.left);
  const right = Math.max(from.left + from.width, to.left + to.width);
  const width = (right - left) * STRETCH;
  const stretched: TabSpot = {
    left: to.left < from.left ? left : right - width,
    width,
  };

  return [
    { transform: placeAt(from, to), easing: "cubic-bezier(0.4, 0, 1, 1)" },
    { transform: placeAt(stretched, to), offset: 0.38, easing: MOTION_EASE },
    { transform: "none" },
  ];
}
