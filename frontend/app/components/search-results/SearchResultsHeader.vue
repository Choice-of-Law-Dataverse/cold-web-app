<template>
  <div class="search-results-header">
    <div class="entity-filters">
      <div class="entity-filters__control">
        <JurisdictionSelectMenu
          v-if="jurisdictions"
          :jurisdictions="jurisdictions"
          :model-value="jurisdictionOption"
          placeholder="Jurisdiction"
          @update:model-value="onJurisdictionChange"
        />
      </div>

      <div class="entity-filters__control">
        <USelectMenu
          :model-value="filters.theme"
          multiple
          :items="themeOptions"
          placeholder="Theme"
          size="xl"
          class="w-56"
          :ui="{
            content:
              'max-h-(--reka-combobox-content-available-height) w-max min-w-(--reka-combobox-trigger-width)',
            item: 'data-highlighted:bg-transparent',
          }"
          @update:model-value="updateFilters({ theme: $event })"
        >
          <template #item-label="{ item }">
            <SchipTheme is-static>{{ item }}</SchipTheme>
          </template>
        </USelectMenu>
      </div>

      <div class="entity-filters__control">
        <USelectMenu
          :model-value="filters.type"
          multiple
          :items="typeOptions"
          placeholder="Type"
          size="xl"
          class="w-56"
          :ui="{
            content:
              'max-h-(--reka-combobox-content-available-height) w-max min-w-(--reka-combobox-trigger-width)',
            item: 'data-highlighted:bg-transparent',
          }"
          @update:model-value="updateFilters({ type: $event })"
        >
          <template #item-label="{ item }">
            <SchipType is-static :color-class="getLabelColorClass(item)">
              {{ item }}
            </SchipType>
          </template>
        </USelectMenu>
      </div>

      <div v-if="hasActiveFilters" class="entity-filters__reset">
        <UButton
          variant="ghost"
          size="sm"
          :icon="ICON_CLEAR"
          @click="resetFilters"
        >
          Clear filters
        </UButton>
      </div>
    </div>

    <div
      v-if="props.hasQuery || hasActiveFilters"
      class="result-value-small flex w-full items-center gap-2 whitespace-nowrap"
    >
      <template v-if="!props.loading">
        <template v-if="props.totalMatches > 1">
          <span class="mr-[-2px]">
            {{ formattedTotalMatches }} results sorted by
          </span>
          <span
            ref="measureRef"
            class="font-inherit pointer-events-none absolute text-base opacity-0 select-none"
            style="position: absolute; left: -9999px; top: 0; white-space: pre"
            aria-hidden="true"
          >
            {{ selectValue }}
          </span>
          <USelect
            variant="none"
            :items="['relevance', 'date']"
            :model-value="selectValue"
            :style="{
              color: 'var(--color-cold-purple)',
              width: selectWidth,
              textAlign: 'right',
              minWidth: 'unset',
              maxWidth: 'none',
              marginLeft: '0',
              paddingLeft: '0',
            }"
            class="flex-shrink-0 text-right"
            @update:model-value="handleSortChange"
          >
            <template #trailing>
              <UIcon
                name="i-material-symbols:keyboard-arrow-down"
                class="text-cold-purple h-5 w-5"
              />
            </template>
          </USelect>
        </template>
        <span v-else class="mr-0 pr-0">
          {{ formattedTotalMatches }} {{ resultLabel }}
        </span>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch, onMounted, nextTick } from "vue";
import { hasSearchFilters } from "@/composables/useSearchFilters";
import importedThemeOptions from "@/assets/themeOptions.json";
import importedTypeOptions from "@/assets/typeOptions.json";
import JurisdictionSelectMenu from "@/components/jurisdiction/JurisdictionSelectMenu.vue";
import SchipTheme from "@/components/ui/SchipTheme.vue";
import SchipType from "@/components/ui/SchipType.vue";
import {
  useJurisdictions,
  useJurisdictionLookup,
} from "@/composables/useJurisdictions";
import { useScreenAnnouncer } from "@/composables/useScreenAnnouncer";
import { getLabelColorClass } from "@/config/entityRegistry";
import type { SearchFilters as SearchFiltersType } from "@/types/api";
import type { JurisdictionOption } from "@/types/analyzer";

const ICON_CLEAR = "i-material-symbols:close";

const props = withDefaults(
  defineProps<{
    filters: SearchFiltersType;
    totalMatches?: number;
    loading?: boolean;
    hasQuery?: boolean;
  }>(),
  {
    totalMatches: 0,
    loading: false,
    hasQuery: false,
  },
);

const emit = defineEmits<{
  "update:filters": [filters: SearchFiltersType];
}>();

const hasActiveFilters = computed(() => hasSearchFilters(props.filters));
const selectValue = computed(() => props.filters.sortBy);

const selectWidth = ref("auto");
const measureRef = ref<HTMLElement | null>(null);

const themeOptions = importedThemeOptions;
const typeOptions = importedTypeOptions;

const formattedTotalMatches = computed(() =>
  props.totalMatches.toString().replace(/\B(?=(\d{3})+(?!\d))/g, "'"),
);
const resultLabel = computed(() =>
  props.totalMatches === 1 ? "result" : "results",
);

const { data: jurisdictions } = useJurisdictions();
const { findJurisdictionByName } = useJurisdictionLookup();
const { announce } = useScreenAnnouncer();

const jurisdictionOption = computed(() => {
  const first = props.filters.jurisdiction[0];
  return first ? findJurisdictionByName(first) : undefined;
});

function updateFilters(changes: Partial<SearchFiltersType>) {
  emit("update:filters", { ...props.filters, ...changes });
}

function onJurisdictionChange(jurisdiction: JurisdictionOption | undefined) {
  updateFilters({ jurisdiction: jurisdiction ? [jurisdiction.label] : [] });
}

function resetFilters() {
  updateFilters({ jurisdiction: [], theme: [], type: [] });
}

function handleSortChange(value: string) {
  updateFilters({ sortBy: value === "date" ? "date" : "relevance" });
}

watch(
  () => [props.totalMatches, props.loading],
  ([total, loading]) => {
    if (!loading && total !== undefined) {
      announce(`${total} ${total === 1 ? "result" : "results"} found`);
    }
  },
);

const updateSelectWidth = () => {
  void nextTick(() => {
    if (measureRef.value) {
      selectWidth.value = measureRef.value.offsetWidth + 36 + "px";
    }
  });
};

watch([selectValue, measureRef], updateSelectWidth);
onMounted(updateSelectWidth);
</script>

<style scoped>
.search-results-header {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  margin-top: -24px;
}

.entity-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 0.5rem;
}

.entity-filters__control {
  min-width: 14rem;
}

.entity-filters__reset {
  display: flex;
  align-items: center;
}

.result-value-small {
  font-weight: 600;
  margin-top: 0.5rem;
}
</style>
