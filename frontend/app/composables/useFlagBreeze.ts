import { onBeforeUnmount, onMounted, ref } from "vue";
import type { Ref } from "vue";
import { prefersReducedMotion } from "@/utils/reducedMotion";

const GUST_MS = 900;
const RISING = 5;
const FALLING = 1.7;
const CALM = 0.012;
const LONGEST_FRAME_MS = 50;

/**
 * One gust of wind when `target` first comes into view, and another whenever
 * `gust` is called. The wind dies down by itself and then stops drawing.
 */
export function useFlagBreeze(target: Readonly<Ref<Element | null>>) {
  const wind = ref(0);
  const time = ref(0);
  let gustStart = 0;
  let lastFrame = 0;
  let frame = 0;
  let sight: IntersectionObserver | undefined;

  function blow(now: number) {
    const elapsed = Math.min(LONGEST_FRAME_MS, Math.max(0, now - lastFrame));
    lastFrame = now;
    const isGusting = now - gustStart < GUST_MS;
    const rate = isGusting ? RISING : FALLING;
    const pull = 1 - Math.exp((-elapsed / 1000) * rate);
    wind.value += ((isGusting ? 1 : 0) - wind.value) * pull;
    time.value += elapsed;
    if (!isGusting && wind.value < CALM) {
      wind.value = 0;
      frame = 0;
      return;
    }
    frame = requestAnimationFrame(blow);
  }

  function gust() {
    if (prefersReducedMotion()) return;
    gustStart = performance.now();
    if (frame) return;
    lastFrame = gustStart;
    frame = requestAnimationFrame(blow);
  }

  onMounted(() => {
    if (!target.value || typeof IntersectionObserver === "undefined") return;
    sight = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        sight?.disconnect();
        gust();
      },
      { threshold: 1 },
    );
    sight.observe(target.value);
  });

  onBeforeUnmount(() => {
    sight?.disconnect();
    cancelAnimationFrame(frame);
  });

  return { wind, time, gust };
}
