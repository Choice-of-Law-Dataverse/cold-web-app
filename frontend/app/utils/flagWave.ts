const POINT = /(-?[\d.]+) (-?[\d.]+)/g;

const CLOTH_WIDTH = 372;
const POLE_LEAN = 0.21;
const RIPPLES = 6.4;
const RIPPLE_SPEED = 0.0085;
const RISE = 46;
const PULL = 11;

/**
 * Bends the cloth of the CoLD flag as wind of the given strength (0 to 1)
 * would at `time` in milliseconds. Every point moves further the further it is
 * from the pole, and no wind returns the drawing as it is.
 */
export function waveFlag(path: string, time: number, wind: number): string {
  if (wind === 0) return path;
  return path.replace(POINT, (_, rawX: string, rawY: string) => {
    const x = Number(rawX);
    const y = Number(rawY);
    const fromPole = (x - 8 - (y - 30) * POLE_LEAN) / CLOTH_WIDTH;
    const along = Math.min(1, Math.max(0, fromPole));
    const reach = along ** 0.8 * wind;
    const phase = along * RIPPLES - time * RIPPLE_SPEED;
    const bentX = x + Math.cos(phase) * PULL * reach;
    const bentY = y + Math.sin(phase) * RISE * reach;
    return `${bentX.toFixed(1)} ${bentY.toFixed(1)}`;
  });
}
