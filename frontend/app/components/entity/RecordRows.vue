<template>
  <div class="record-rows" :class="getTypeColorClass(basePath)">
    <ul class="record-rows__list">
      <li v-for="row in visibleRows" :key="row.id">
        <a
          :href="`${basePath}/${row.id}`"
          class="record-rows__row"
          :aria-current="isCurrent(row.id) ? 'true' : undefined"
          @click="open($event, row.id)"
        >
          <span>
            <JurisdictionFlag
              v-if="row.flag"
              :iso3="row.flag"
              alt=""
              size="xs"
              class="mr-1 inline-block align-[-0.1em]"
            />
            {{ row.title }}
            <span v-if="row.badge" class="record-rows__badge">{{
              row.badge
            }}</span>
            <span v-if="row.detail" class="record-rows__detail">{{
              row.detail
            }}</span>
          </span>
          <span v-if="row.note" class="record-rows__note">{{ row.note }}</span>
        </a>
        <slot name="after-row" :row="row" />
      </li>
    </ul>
    <ShowMoreLess
      v-if="rows.length > limit"
      v-model:is-expanded="isExpanded"
      :label="label"
      class="mt-3"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import ShowMoreLess from "@/components/ui/ShowMoreLess.vue";
import { useDrawerList } from "@/composables/useDrawerList";
import { getTypeColorClass } from "@/config/entityRegistry";
import type { RecordRow } from "@/types/ui";

const props = withDefaults(
  defineProps<{
    rows: RecordRow[];
    basePath: string;
    /** Plural name of the records, as in "3 of 9 court decisions" */
    label: string;
    /** Rows shown before the reader asks for the rest */
    limit?: number;
  }>(),
  { limit: Number.POSITIVE_INFINITY },
);

const isExpanded = ref(false);

const visibleRows = computed(() =>
  isExpanded.value ? props.rows : props.rows.slice(0, props.limit),
);

const { isCurrent, open } = useDrawerList(props.basePath, props.label, () =>
  props.rows.map((row) => row.id),
);
</script>

<style scoped>
.record-rows__list > li + li {
  border-top: 1px solid var(--color-cold-gray);
}

/*
 * The highlight reaches past the text on both sides, so the text itself stays
 * in line with the paragraphs above and below the list.
 */
.record-rows__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 1rem;
  padding: 0.625rem 0.75rem;
  margin-inline: -0.75rem;
  border-radius: 0.25rem;
  font-size: var(--small-size);
  font-weight: 500;
  line-height: 1.5;
  color: var(--color-cold-night);
  overflow-wrap: break-word;
}

.record-rows__row:hover {
  background: var(--gradient-subtle);
}

.record-rows__row[aria-current] {
  background: color-mix(in srgb, var(--type-color) 10%, transparent);
  color: var(--type-color);
}

.record-rows__detail,
.record-rows__note {
  font-weight: 400;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.record-rows__detail {
  display: block;
}

.record-rows__note {
  max-width: 10rem;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.record-rows__badge {
  margin-left: 0.25rem;
  padding: 0.125rem 0.4rem;
  border-radius: 9999px;
  background: var(--color-label-oup-alpha);
  font-size: 0.6875rem;
  font-weight: 600;
  color: var(--color-label-oup);
}
</style>
