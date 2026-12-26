<template>
  <section
    class="record-section"
    :class="[typeColorClass, { 'record-section--typed': typeColorClass }]"
  >
    <div class="record-section__head">
      <component :is="headingTag" class="record-section__title">
        {{ title }}
      </component>
      <InfoPopover v-if="tooltip" :text="tooltip" />
      <span v-if="$slots.note" class="record-section__note">
        <slot name="note" />
      </span>
    </div>
    <div class="record-section__body">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { getTypeColorClass } from "@/config/entityRegistry";

const props = defineProps<{
  title: string;
  tooltip?: string;
  /** Entity type listed in the section, whose colour marks the title */
  basePath?: string;
}>();

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);
const headingTag = inDrawer ? "h3" : "h2";
const typeColorClass = computed(() =>
  props.basePath ? getTypeColorClass(props.basePath) : "",
);
</script>

<style scoped>
.record-section__head {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.25rem;
  margin-bottom: 0.5rem;
  font-size: var(--small-size);
  line-height: 1.5;
}

/*
 * The bar hangs in the card's padding, so titles stay in line with the text. It
 * is as tall as one line, also beside a title that wraps.
 */
.record-section--typed .record-section__head::before {
  content: "";
  position: absolute;
  top: 0.15em;
  left: -0.625rem;
  width: 3px;
  height: 1.2em;
  border-radius: 1px;
  background: var(--type-color);
}

.record-section__title {
  font-weight: 600;
}

.record-section__note {
  margin-left: auto;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

/*
 * A card wide enough for both sets the title beside the text, so the text keeps
 * a comfortable line length without leaving the card half empty.
 */
@container (min-width: 50rem) {
  .record-section {
    display: grid;
    grid-template-columns: 12rem minmax(0, 1fr);
    column-gap: 2.5rem;
    align-items: baseline;
  }

  .record-section__head {
    display: block;
  }

  .record-section__title {
    display: inline;
  }

  .record-section__note {
    display: block;
    margin-top: 0.25rem;
  }
}
</style>
