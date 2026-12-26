<template>
  <span class="match-indicator">
    <Transition :css="false" @enter="showVerdict" @leave="dropVerdict">
      <UIcon
        v-if="isMatch"
        key="match"
        name="i-material-symbols:check-circle-rounded"
        class="match-indicator__icon match-indicator__icon--match"
        :title="`All ${jurisdictionCount} jurisdictions agree`"
      />
      <UIcon
        v-else
        key="mismatch"
        name="i-material-symbols:remove-rounded"
        class="match-indicator__icon match-indicator__icon--mismatch"
        title="Answers differ"
      />
    </Transition>
  </span>
</template>

<script setup lang="ts">
import { readingOrderDelay } from "@/utils/readingOrder";
import { prefersReducedMotion } from "@/utils/reducedMotion";

defineProps<{
  isMatch: boolean;
  jurisdictionCount: number;
}>();

const SETTLE_MS = 160;

function play(
  icon: Element,
  keyframes: Keyframe[],
  duration: number,
  done: () => void,
) {
  const delay = readingOrderDelay(icon);
  if (delay === null || prefersReducedMotion()) return done();
  icon
    .animate(keyframes, {
      duration,
      delay: SETTLE_MS + delay,
      easing: "ease-out",
      fill: "both",
    })
    .finished.then((animation) => {
      done();
      animation.cancel();
    }, done);
}

function dropVerdict(icon: Element, done: () => void) {
  play(
    icon,
    [
      { opacity: 1, transform: "none" },
      { opacity: 1, transform: "scale(1.2)", offset: 0.35 },
      { opacity: 0, transform: "scale(0.5)" },
    ],
    380,
    done,
  );
}

function showVerdict(icon: Element, done: () => void) {
  play(
    icon,
    [
      { opacity: 0, transform: "scale(0.5)" },
      { opacity: 0, transform: "scale(0.5)", offset: 0.5 },
      { opacity: 1, transform: "none" },
    ],
    480,
    done,
  );
}
</script>

<style scoped>
.match-indicator {
  display: inline-grid;
  width: 1.125rem;
  height: 1.125rem;
}

.match-indicator__icon {
  grid-area: 1 / 1;
  width: 100%;
  height: 100%;
}

.match-indicator__icon--match {
  color: var(--color-emerald-500, #10b981);
}

.match-indicator__icon--mismatch {
  color: var(--color-amber-500, #f59e0b);
}
</style>
