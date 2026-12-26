<template>
  <span class="rolling-percentage">
    <span class="sr-only">{{ value }}%</span>
    <span class="rolling-percentage__digits" aria-hidden="true">
      <span v-for="digit in digits" :key="digit.place" class="digit">
        <span class="digit__width">{{ digit.value }}</span>
        <span
          class="digit__strip"
          :style="{
            '--digit': digit.value,
            '--digit-duration': `${700 + digit.place * 120}ms`,
          }"
        >
          <span v-for="(number, index) in STRIP" :key="index">{{
            number
          }}</span>
        </span>
      </span>
      <span>%</span>
    </span>
  </span>
</template>

<script setup lang="ts">
import { computed } from "vue";

/** The neighbours of 0 and 9 keep the window filled when a digit overshoots. */
const STRIP = [9, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0];

const props = defineProps<{ value: number }>();

const digits = computed(() => {
  const characters = [...String(props.value)];
  return characters.map((character, index) => ({
    place: characters.length - 1 - index,
    value: Number(character),
  }));
});
</script>

<style scoped>
.rolling-percentage {
  position: relative;
}

.rolling-percentage__digits {
  display: inline-flex;
  line-height: 1.25;
}

.digit {
  position: relative;
  height: 1.25em;
  overflow: hidden;
}

.digit__width {
  visibility: hidden;
}

.digit__strip {
  position: absolute;
  top: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  transform: translateY(calc((var(--digit) + 1) * -1.25em));
}

@media (prefers-reduced-motion: no-preference) {
  .digit__strip {
    transition: transform var(--digit-duration) 200ms
      cubic-bezier(0.3, 1.15, 0.5, 1);
  }
}
</style>
