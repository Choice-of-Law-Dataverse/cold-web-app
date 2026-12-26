<template>
  <section
    class="record-section"
    :class="[
      typeColorClass,
      {
        'record-section--typed': typeColorClass,
        'record-section--in-drawer': inDrawer,
      },
    ]"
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
  /** Entity type listed in the section, whose colour marks the card's edge */
  basePath?: string;
}>();

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);
const headingTag = inDrawer ? "h3" : "h2";
const typeColorClass = computed(() =>
  props.basePath ? getTypeColorClass(props.basePath) : "",
);
</script>

<style scoped>
.record-section {
  --card-padding: 1rem;
  position: relative;
}

@media (min-width: 640px) {
  .record-section {
    --card-padding: 1.5rem;
  }
}

.record-section--in-drawer {
  --card-padding: 1.25rem;
}

.record-section--typed::before {
  content: "";
  position: absolute;
  top: 0;
  bottom: 0;
  left: calc(-1 * var(--card-padding));
  width: 1px;
  background: color-mix(in srgb, var(--type-color) 60%, transparent);
}

.record-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.25rem;
  margin-bottom: 0.5rem;
  font-size: var(--small-size);
  line-height: 1.5;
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
