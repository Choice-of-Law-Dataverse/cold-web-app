<template>
  <svg
    class="logo-reels"
    viewBox="-29 -124 358 358"
    preserveAspectRatio="xMidYMid slice"
    aria-hidden="true"
  >
    <LogoLetters
      :offsets="reels.map((reel) => reel.offset)"
      :lit="LOGO_LETTERS.map((_, index) => index < landed)"
      show-copies
    />
  </svg>
</template>

<script setup lang="ts">
import { computed } from "vue";
import LogoLetters from "@/components/logo/LogoLetters.vue";
import { useLogoReels } from "@/composables/useLogoReels";
import { LOGO_LETTERS } from "@/utils/logoReels";

const props = defineProps<{
  /** How many letters, from the left, have landed for good. */
  landed: number;
  /** Rolls the letters that have not landed. */
  isRunning: boolean;
}>();

const reels = useLogoReels(
  computed(() =>
    LOGO_LETTERS.map((_, index) => props.isRunning && index >= props.landed),
  ),
  { speed: 1.8 },
);
</script>

<style scoped>
.logo-reels {
  --letter-lit: var(--color-cold-green);
  --letter-dim: color-mix(in srgb, white 32%, var(--color-cold-night));

  display: block;
  background: var(--color-cold-night);
}
</style>
