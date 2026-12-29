<template>
  <SearchResultsHeader
    :filters="props.filters"
    :total-matches="props.totalMatches"
    :loading="props.loading"
    :has-query="props.hasQuery"
    @update:filters="emit('update:filters', $event)"
  />

  <p
    v-if="props.correctedQuery && allResults.length"
    class="mt-2 break-words"
    role="status"
  >
    Showing results for <strong>{{ props.correctedQuery }}</strong>
  </p>

  <SearchResultsGrid
    :results="allResults"
    :loading="props.loading"
    :can-load-more="props.canLoadMore"
    :has-query="props.hasQuery"
    @load-more="emit('load-more')"
  />
</template>

<script setup lang="ts">
import { computed } from "vue";
import SearchResultsHeader from "@/components/search-results/SearchResultsHeader.vue";
import SearchResultsGrid from "@/components/search-results/SearchResultsGrid.vue";
import type { SearchFilters } from "@/types/api";
import type { AnySearchResult } from "@/types/search";

interface SearchData {
  tables: AnySearchResult[];
}

const props = withDefaults(
  defineProps<{
    data?: SearchData;
    filters: SearchFilters;
    totalMatches?: number;
    correctedQuery?: string;
    loading?: boolean;
    canLoadMore?: boolean;
    hasQuery?: boolean;
  }>(),
  {
    data: () => ({ tables: [] }),
    totalMatches: 0,
    correctedQuery: undefined,
    loading: false,
    canLoadMore: false,
    hasQuery: false,
  },
);

const emit = defineEmits<{
  "update:filters": [filters: SearchFilters];
  "load-more": [];
}>();

const allResults = computed((): AnySearchResult[] => {
  if (!props.data?.tables) return [];
  return props.data.tables;
});
</script>
