<template>
  <ul class="sub-links">
    <li v-for="item in items" :key="item.id">
      <a
        :href="`${basePath}/${item.id}`"
        class="sub-links__link"
        :aria-current="isCurrent(item.id) ? 'true' : undefined"
        @click="open($event, item.id)"
        >{{ item.title }}</a
      >
    </li>
  </ul>
</template>

<script setup lang="ts">
import { useDrawerList } from "@/composables/useDrawerList";
import type { RelatedItem } from "@/types/ui";

/** Parts of a record, such as an act's articles, listed under its row. */
const props = defineProps<{
  items: RelatedItem[];
  basePath: string;
  /** Plural name of the parts, as in "3 of 9 articles" */
  label: string;
}>();

const { isCurrent, open } = useDrawerList(props.basePath, props.label, () =>
  props.items.map((item) => item.id),
);
</script>

<style scoped>
.sub-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0 0.5rem;
  padding-bottom: 0.5rem;
  margin: -0.375rem -0.25rem 0;
  font-size: var(--small-size);
}

.sub-links__link {
  display: block;
  padding: 0.25rem;
  border-radius: 0.25rem;
  line-height: 1.5;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.sub-links__link:hover {
  color: var(--color-cold-night);
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.sub-links__link[aria-current] {
  background: color-mix(in srgb, var(--type-color) 10%, transparent);
  color: var(--type-color);
}
</style>
