<template>
  <component
    :is="rootTag"
    :to="to || undefined"
    :style="{ '--schip-color': tone }"
    :class="['schip', isStatic && 'schip--static', compact && 'schip--compact']"
  >
    <slot />
  </component>
</template>

<script setup lang="ts">
import { computed, resolveComponent } from "vue";

const props = withDefaults(
  defineProps<{
    to?: string;
    isStatic?: boolean;
    compact?: boolean;
    tone?: string;
  }>(),
  {
    to: "",
    isStatic: false,
    compact: false,
    tone: "var(--color-cold-purple)",
  },
);

const rootTag = computed(() =>
  props.to ? resolveComponent("NuxtLink") : "span",
);
</script>

<style>
@reference "@/assets/styles.css";

.schip {
  --schip-pad-x: 9px;
  --schip-pad-y: 2px;
  --schip-gap: 5px;
  --schip-font-size: 11px;
  --schip-icon-size: 11px;

  @apply inline-flex items-center rounded-full border border-transparent font-mono font-semibold tracking-wider whitespace-nowrap uppercase no-underline transition-[background,border-color,color] duration-150;
  gap: var(--schip-gap);
  padding: var(--schip-pad-y) var(--schip-pad-x);
  font-size: var(--schip-font-size);
  background: color-mix(in srgb, var(--schip-color) 8%, white);
  color: color-mix(in srgb, var(--schip-color) 80%, black);
}

.schip--compact {
  --schip-pad-x: 7px;
  --schip-pad-y: 1px;
  --schip-gap: 4px;
  --schip-font-size: 10px;
  --schip-icon-size: 10px;

  letter-spacing: 0.04em;
}

.schip:not(.schip--static):hover {
  background: color-mix(in srgb, var(--schip-color) 14%, white);
  border-color: color-mix(in srgb, var(--schip-color) 30%, white);
  color: color-mix(in srgb, var(--schip-color) 95%, black);
}

.schip--static {
  @apply cursor-default;
}

.schip-tag,
.schip-affordance {
  @apply inline-flex flex-shrink-0 items-center justify-center overflow-hidden transition-[width,opacity] duration-150;
  width: var(--schip-icon-size);
  font-size: var(--schip-icon-size);
}

.schip-tag {
  @apply opacity-65;
}

.schip-affordance {
  @apply opacity-0;
  width: 0;
}

.schip:not(.schip--static):hover .schip-tag {
  @apply opacity-0;
  width: 0;
}

.schip:not(.schip--static):hover .schip-affordance {
  @apply opacity-90;
  width: var(--schip-icon-size);
}
</style>
