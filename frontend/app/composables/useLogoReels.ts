import { onBeforeUnmount, ref, watch } from "vue";
import type { Ref } from "vue";
import {
  LOGO_LETTERS,
  advanceReel,
  isSpinning,
  landReel,
  restingReel,
} from "@/utils/logoReels";
import type { Reel } from "@/utils/logoReels";
import { prefersReducedMotion } from "@/utils/reducedMotion";

const LONGEST_FRAME_SECONDS = 0.05;

/** Slightly uneven, so that the letters do not move as one block. */
const UNEVENNESS = [0.92, 1.08, 0.98, 1.03];

interface ReelOptions {
  /** Letters that pass per second. */
  speed: number;
  /** Milliseconds by which each letter lands after the one before it. */
  stagger?: number;
}

/**
 * Rolls the letters of the logo for which `rolling` is true and lands each one
 * when it turns false. With reduced motion every letter stays at rest.
 */
export function useLogoReels(
  rolling: Readonly<Ref<readonly boolean[]>>,
  { speed, stagger = 0 }: ReelOptions,
) {
  const reels = ref<Reel[]>(LOGO_LETTERS.map(restingReel));
  let frame = 0;
  let lastFrame = 0;
  let landings: ReturnType<typeof setTimeout>[] = [];

  function advance(now: number) {
    const elapsed = Math.max(0, (now - lastFrame) / 1000);
    const seconds = Math.min(LONGEST_FRAME_SECONDS, elapsed);
    lastFrame = now;
    reels.value = reels.value.map((reel, index) =>
      advanceReel(reel, speed * (UNEVENNESS[index] ?? 1), seconds),
    );
    const isMoving = reels.value.some((reel) => reel.phase !== "rest");
    frame = isMoving ? requestAnimationFrame(advance) : 0;
  }

  function setReel(index: number, change: (reel: Reel) => Reel) {
    reels.value = reels.value.map((reel, position) =>
      position === index ? change(reel) : reel,
    );
  }

  function stopTimers() {
    landings.forEach(clearTimeout);
    landings = [];
  }

  watch(
    () => [...rolling.value],
    (isRolling) => {
      if (import.meta.server) return;
      stopTimers();
      isRolling.forEach((shouldRoll, index) => {
        if (!shouldRoll) {
          const land = () => setReel(index, landReel);
          const reel = reels.value[index];
          const delay = reel && isSpinning(reel) ? index * stagger : 0;
          if (delay) landings.push(setTimeout(land, delay));
          else land();
        } else if (!prefersReducedMotion()) {
          setReel(index, (reel) =>
            reel.phase === "rolling"
              ? reel
              : { ...reel, phase: "rolling", speed: Math.max(0, reel.speed) },
          );
        }
      });
      if (!frame && reels.value.some((reel) => reel.phase !== "rest")) {
        lastFrame = performance.now();
        frame = requestAnimationFrame(advance);
      }
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    stopTimers();
    cancelAnimationFrame(frame);
  });

  return reels;
}
