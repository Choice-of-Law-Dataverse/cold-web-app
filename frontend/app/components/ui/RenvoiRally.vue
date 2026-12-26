<template>
  <div ref="court" class="renvoi" :inert="isStill">
    <button
      v-for="side in sides"
      :key="side.iso3"
      ref="poles"
      type="button"
      class="renvoi__pole"
      :class="`renvoi__pole--${side.position}`"
      :aria-label="`Send the page to ${side.opponent}`"
      @click="rally(side.direction)"
    >
      <img :src="flagUrl(side.iso3)" alt="" class="renvoi__flag" />
    </button>
    <svg
      ref="page"
      class="renvoi__page"
      viewBox="0 0 34 44"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M3 1h20l10 10v30a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2z"
        class="renvoi__paper"
      />
      <path d="M23 1v10h10" class="renvoi__paper" />
      <path d="M8 20h18M8 27h18M8 34h11" class="renvoi__text" />
    </svg>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, useTemplateRef } from "vue";
import { flagUrl } from "@/config/assets";
import { dropFrames, planRally, throwFrames } from "@/utils/renvoiRally";
import type { Direction } from "@/utils/renvoiRally";
import { prefersReducedMotion } from "@/utils/reducedMotion";

const POLE_REACH = 92;

const sides = [
  { iso3: "FRA", position: "left", direction: 1, opponent: "Germany" },
  { iso3: "DEU", position: "right", direction: -1, opponent: "France" },
] as const;

const court = useTemplateRef<HTMLElement>("court");
const page = useTemplateRef<SVGElement>("page");
const poles = useTemplateRef<HTMLElement[]>("poles");

/** Without motion the flags are a picture, not buttons. */
const isStill = ref(false);

let current = 0;

function swat(direction: Direction) {
  poles.value?.[direction === 1 ? 0 : 1]?.animate(
    [0, -6, 13, -3, 0].map((degrees) => ({
      transform: `rotate(${degrees * direction}deg)`,
    })),
    { duration: 420, easing: "ease-out" },
  );
}

/** Bats the page between the flags until it drops, starting with one side. */
async function rally(server: Direction) {
  if (!court.value || !page.value || prefersReducedMotion()) return;
  current += 1;
  const own = current;
  page.value.getAnimations().forEach((animation) => animation.cancel());

  const { throws, drop } = planRally(server);
  const reach = court.value.clientWidth / 2 - POLE_REACH;
  try {
    for (const leg of throws) {
      swat(leg.direction);
      await page.value.animate(throwFrames(leg, reach), {
        duration: leg.duration,
        fill: "forwards",
      }).finished;
      if (own !== current) return;
    }
    swat(drop.direction);
    await page.value.animate(dropFrames(drop, reach), { duration: 720 })
      .finished;
  } catch {
    return;
  }
  if (own !== current) return;
  page.value?.getAnimations().forEach((animation) => animation.cancel());
}

onMounted(() => {
  isStill.value = prefersReducedMotion();
  void rally(1);
});

onBeforeUnmount(() => {
  current += 1;
});
</script>

<style scoped>
.renvoi {
  position: relative;
  width: min(26rem, 100%);
  height: 9.5rem;
}

.renvoi__pole {
  position: absolute;
  bottom: 0;
  width: 4.625rem;
  height: 7.375rem;
  cursor: pointer;
  border-radius: 2px;
  transform-origin: 50% 100%;
}

.renvoi__pole:focus-visible {
  outline: 2px solid var(--color-cold-purple);
  outline-offset: 4px;
}

.renvoi__pole::before {
  content: "";
  position: absolute;
  inset-block: 0;
  width: 4px;
  border-radius: 2px;
  background: var(--color-cold-night);
}

.renvoi__pole--left,
.renvoi__pole--left::before {
  left: 0;
}

.renvoi__pole--right,
.renvoi__pole--right::before {
  right: 0;
}

.renvoi__flag {
  position: absolute;
  top: 5px;
  width: 66px;
  height: 42px;
  object-fit: cover;
  box-shadow: 0 0 0 1px
    color-mix(in srgb, var(--color-cold-night) 10%, transparent);
}

.renvoi__pole--left .renvoi__flag {
  left: 4px;
}

.renvoi__pole--right .renvoi__flag {
  right: 4px;
}

.renvoi__page {
  position: absolute;
  bottom: 0;
  left: 50%;
  width: 34px;
  height: 44px;
  margin-left: -17px;
  overflow: visible;
  pointer-events: none;
  transform: rotate(98deg);
}

.renvoi__paper {
  fill: white;
  stroke: var(--color-cold-night);
  stroke-width: 2;
  stroke-linejoin: round;
}

.renvoi__text {
  stroke: var(--color-cold-purple);
  stroke-width: 2.5;
  stroke-linecap: round;
}
</style>
