<template>
  <div class="record">
    <header>
      <div class="record__heading" :class="{ 'record__heading--long': isLong }">
        <slot name="before-title" />
        <component
          :is="inDrawer ? 'h2' : 'h1'"
          class="record__title"
          data-record-title
          >{{ title }}</component
        >
      </div>
      <p v-if="byline" class="record__byline">{{ byline }}</p>
      <RecordThemes :title="title" />
      <slot name="after-heading" />
    </header>

    <div class="record__body">
      <div class="record__quick-look">
        <div v-if="$slots.actions" class="record__actions">
          <slot name="actions" />
        </div>
        <slot name="quick-look" />
        <dl v-if="facts.length > 0" class="record__facts">
          <div v-for="fact in facts" :key="fact.key">
            <dt>
              {{ fact.label }}
              <InfoPopover v-if="fact.tooltip" :text="fact.tooltip" />
            </dt>
            <dd>
              <a
                v-if="WEB_ADDRESS.test(fact.value)"
                :href="fact.value"
                target="_blank"
                rel="noopener noreferrer"
                :aria-label="`${fact.value} (opens in new tab)`"
                class="record__link"
                >{{ fact.value }}</a
              >
              <template v-else>{{ fact.value }}</template>
            </dd>
          </div>
        </dl>
      </div>

      <div class="record__main">
        <slot />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import RecordThemes from "@/components/entity/RecordThemes.vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import type { RecordFact } from "@/types/ui";

const LONG_TITLE_LENGTH = 80;
const WEB_ADDRESS = /^https?:\/\/\S+$/;

/**
 * The frame every record is set in, on its page and in the side panel: title
 * and byline, then the sections with a quick look beside them. The quick look
 * holds links to the source, short facts and whatever a record adds in its
 * slot. Change type sizes, spacing and columns here to change them for all
 * records.
 */
const props = withDefaults(
  defineProps<{
    title: string;
    byline?: string;
    facts?: RecordFact[];
    /** Sets the title at the size of a sentence, as for a question */
    sentence?: boolean;
  }>(),
  { byline: "", facts: () => [], sentence: false },
);

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const isLong = computed(
  () => props.sentence || props.title.length > LONG_TITLE_LENGTH,
);
</script>

<style scoped>
/*
 * Besides the title, a record uses a small size for facts, lists and, in
 * semibold, section titles. Its texts have that size too in a narrow record,
 * and a slightly larger one on a wide page.
 */
.record {
  --prose-size: 0.875rem;
  --small-size: 0.875rem;
  container-type: inline-size;
  width: 100%;
}

.record,
.record__body,
.record__main {
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

.record__heading {
  display: flex;
  gap: 0.75rem;
  font-size: 1.5rem;
  line-height: 1.2;
  letter-spacing: -0.015em;
}

.record__heading--long {
  font-size: 1.125rem;
  line-height: 1.4;
  letter-spacing: normal;
}

.record__title {
  min-width: 0;
  font-weight: 600;
  overflow-wrap: anywhere;
  text-wrap: pretty;
}

.record__byline {
  margin-top: 0.25rem;
  font-size: var(--prose-size);
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

/*
 * The quick look is a container of its own, so what it holds adapts to its
 * width and not to the width of the record.
 */
.record__quick-look {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.record__quick-look:not(:has(> :not(.record__actions), a)) {
  display: none;
}

.record__main {
  min-width: 0;
}

.record__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.record__actions:not(:has(a)) {
  display: none;
}

.record__facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 3rem;
  font-size: var(--small-size);
}

.record__facts dt {
  display: flex;
  align-items: center;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.record__facts dd {
  max-width: 38em;
  font-weight: 500;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.record__link {
  color: var(--color-cold-purple);
}

.record__link:hover {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

@container (min-width: 36rem) {
  .record > * {
    --prose-size: 0.9375rem;
  }

  .record__heading {
    font-size: 2.25rem;
  }

  .record__heading--long {
    font-size: 1.75rem;
    line-height: 1.3;
    letter-spacing: -0.01em;
  }
}

/*
 * A record wide enough for both sets the quick look beside the text. One with
 * nothing to show there gives its sections the full width.
 */
@container (min-width: 50rem) {
  .record__body:has(> .record__quick-look > :not(.record__actions)),
  .record__body:has(> .record__quick-look a) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 15rem;
    column-gap: 3rem;
    align-items: start;
  }

  .record__quick-look {
    grid-row: 1;
    grid-column: 2;
  }

  .record__main {
    grid-row: 1;
    grid-column: 1;
  }
}
</style>
