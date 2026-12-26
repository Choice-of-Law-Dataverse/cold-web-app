<template>
  <g v-for="(letter, index) in LOGO_LETTERS" :key="index" class="letter">
    <g :transform="`translate(0 ${(offsets[index] ?? 0) * letter.pitch})`">
      <Transition name="letter-copies">
        <g v-if="showCopies" class="letter__copies">
          <path
            v-for="place in COPIES"
            :key="place"
            :d="letter.path"
            :transform="`translate(0 ${place * letter.pitch})`"
          />
        </g>
      </Transition>
      <path
        :d="letter.path"
        class="letter__shape"
        :class="{ 'letter__shape--lit': lit[index] }"
      />
    </g>
  </g>
</template>

<script setup lang="ts">
import { LOGO_LETTERS } from "@/utils/logoReels";

/** Enough letters above and below to fill the square logo at any offset. */
const COPIES = [-3, -2, -1, 1, 2, 3, 4, 5];

defineProps<{
  /** How far each letter is from its place, counted in letters. */
  offsets: number[];
  lit: boolean[];
  showCopies: boolean;
}>();
</script>

<style scoped>
.letter__copies,
.letter__shape {
  fill: var(--letter-dim);
}

.letter__shape {
  transition: fill 260ms ease;
}

.letter__shape--lit {
  fill: var(--letter-lit);
}

.letter-copies-enter-active,
.letter-copies-leave-active {
  transition: opacity 260ms ease;
}

.letter-copies-enter-from,
.letter-copies-leave-to {
  opacity: 0;
}
</style>
