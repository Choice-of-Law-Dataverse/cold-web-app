<template>
  <div
    data-search-surface
    :data-surface-ready="(isInitialized && !loading) || undefined"
  >
    <h1 class="sr-only">Search Results</h1>
    <div v-if="apiError" role="alert" class="error-message">
      <p>
        We're sorry, but we encountered an error while processing your search.
        Please try again later.
      </p>
      <p class="error-details">{{ apiError }}</p>
    </div>
    <SearchResults
      v-else
      v-model:filters="filter"
      :data="{ tables: searchResults }"
      :total-matches="totalMatches"
      :corrected-query="correctedQuery"
      :loading="loading"
      :can-load-more="hasNextPage && !isFetchingNextPage"
      :has-query="!!searchQuery"
      @load-more="loadMoreResults"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import SearchResults from "@/components/search-results/SearchResults.vue";
import { useSearch } from "@/composables/useSearch";
import { useSearchFilters } from "@/composables/useSearchFilters";
import { useServerPrefetch } from "@/composables/useServerPrefetch";
import { useHead, useSeoMeta } from "#imports";

useSeoMeta({
  robots: "noindex, follow",
});

const { params, filters: filter } = useSearchFilters();
const searchQuery = computed(() => params.value.query);
useHead(() => ({
  title: searchQuery.value.trim()
    ? `${searchQuery.value} — CoLD`
    : "Search — CoLD",
}));

const renderingMarkdown =
  import.meta.server && useRequestEvent()?.context.renderingMarkdown === true;
const isInitialized = ref(renderingMarkdown);

onMounted(() => {
  isInitialized.value = true;
});

const searchParams = computed(() =>
  isInitialized.value
    ? params.value
    : { ...params.value, enabledOverride: false },
);

const {
  data: searchData,
  isEnabled,
  suspense,
  isLoading,
  error,
  fetchNextPage,
  hasNextPage,
  isFetchingNextPage,
} = useSearch(searchParams);

if (renderingMarkdown && isEnabled.value) {
  useServerPrefetch(suspense, () => {
    throw createError({ statusCode: 502, statusMessage: "Search unavailable" });
  });
}

const searchResults = computed(() => {
  if (!searchData.value?.pages) return [];
  return searchData.value.pages.flatMap((page) => page.results);
});

const totalMatches = computed(() => {
  return searchData.value?.pages?.[0]?.totalMatches || 0;
});

const correctedQuery = computed(
  () => searchData.value?.pages?.[0]?.correctedQuery,
);

const loading = computed(() => isLoading.value || isFetchingNextPage.value);
const apiError = computed(() => error.value?.message || null);

function loadMoreResults() {
  if (hasNextPage.value && !isFetchingNextPage.value) {
    void fetchNextPage();
  }
}
</script>

<style scoped>
.error-message {
  padding: 2rem;
  margin: 2rem;
  background-color: var(--color-cold-red-light);
  border: 1px solid var(--color-cold-red);
  border-radius: 0.5rem;
  color: var(--color-cold-red);
}

.error-details {
  margin-top: 1rem;
  font-size: 0.875rem;
  opacity: 0.8;
}
</style>
