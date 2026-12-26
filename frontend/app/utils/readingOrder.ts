const SWEEP_MS = 450;

/**
 * How long an element waits its turn when things change from the top of the
 * window to the bottom, or `null` when it is out of sight and need not move.
 */
export function readingOrderDelay(element: Element): number | null {
  const { top, bottom, height } = element.getBoundingClientRect();
  if (height === 0 || bottom <= 0 || top >= window.innerHeight) return null;
  return (Math.max(0, top) / window.innerHeight) * SWEEP_MS;
}
