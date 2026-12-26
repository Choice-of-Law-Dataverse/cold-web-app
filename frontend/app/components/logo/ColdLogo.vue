<template>
  <svg class="cold-logo" viewBox="0 0 300.98 103.07" aria-hidden="true">
    <LogoLetters
      :offsets="reels.map((reel) => reel.offset)"
      :lit="reels.map((reel) => !isSpinning(reel))"
      :show-copies="reels.some(isSpinning)"
    />
  </svg>
</template>

<script setup lang="ts">
import { computed } from "vue";
import LogoLetters from "@/components/logo/LogoLetters.vue";
import { useLogoReels } from "@/composables/useLogoReels";
import { LOGO_LETTERS, isSpinning } from "@/utils/logoReels";

const props = defineProps<{
  /** Rolls the letters like reels until it turns false. */
  isRolling?: boolean;
}>();

const reels = useLogoReels(
  computed(() => LOGO_LETTERS.map(() => props.isRolling)),
  { speed: 7, stagger: 90 },
);
</script>

<style scoped>
.cold-logo {
  --letter-lit: var(--color-cold-night);
  --letter-dim: color-mix(in srgb, var(--color-cold-purple) 26%, white);

  display: block;
  overflow: visible;
  clip-path: inset(-1rem 0);
}

@media (prefers-reduced-motion: no-preference) {
  .cold-logo :deep(.letter) {
    transition: transform 620ms var(--motion-spring);
  }

  .cold-logo :deep(.letter:nth-child(4)) {
    transition-delay: 60ms;
  }

  a:is(:hover, :focus-visible) .cold-logo :deep(.letter:nth-child(2)) {
    transform: translateY(20.4px);
  }

  a:is(:hover, :focus-visible) .cold-logo :deep(.letter:nth-child(4)) {
    transform: translateY(-21.7px);
  }
}
</style>
