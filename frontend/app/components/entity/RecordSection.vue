<template>
  <section class="record-section">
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
import { inject } from "vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";

defineProps<{
  title: string;
  tooltip?: string;
}>();

const headingTag = inject(IN_ENTITY_DRAWER_KEY, false) ? "h3" : "h2";
</script>

<style scoped>
.record-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.25rem;
  margin-bottom: 0.5rem;
}

.record-section__title {
  font-size: 1.125rem;
  font-weight: 600;
  line-height: 1.35;
}

.record-section__note {
  margin-left: auto;
  font-size: 0.875rem;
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
  }

  .record-section__head {
    align-content: start;
  }

  .record-section__note {
    width: 100%;
    margin-left: 0;
  }
}
</style>
