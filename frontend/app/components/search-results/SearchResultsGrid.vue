<template>
  <div class="results-content mt-4" aria-live="polite" :aria-busy="loading">
    <div v-if="loading && !results.length" class="results-grid">
      <LoadingCard v-for="n in 6" :key="`loading-${n}`" />
    </div>

    <EmptySearchState v-else-if="!loading && !results.length && !hasQuery" />

    <NoSearchResults v-else-if="!loading && !results.length" />

    <template v-else>
      <div class="results-grid">
        <SearchResultCard
          v-for="(result, index) in results"
          :key="index"
          :result="result"
        />
        <LoadingCard v-if="loading" />
      </div>

      <div v-if="canLoadMore && !loading" class="mt-16 mb-4 text-center">
        <UButton
          native-type="button"
          variant="link"
          size="lg"
          icon="i-material-symbols:arrow-cool-down"
          :disabled="loading"
          @click.prevent="$emit('load-more')"
        >
          Load More Results
        </UButton>
      </div>

      <div v-if="!loading" class="result-value-small pt-4 text-center">
        <UButton to="/learn/technical-documentation#search" variant="link">
          Learn How the Search Works
        </UButton>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import SearchResultCard from "@/components/search-results/SearchResultCard.vue";
import NoSearchResults from "@/components/search-results/NoSearchResults.vue";
import EmptySearchState from "@/components/search-results/EmptySearchState.vue";
import LoadingCard from "@/components/layout/LoadingCard.vue";
import type { AnySearchResult } from "@/types/search";

defineProps<{
  results: AnySearchResult[];
  loading: boolean;
  canLoadMore: boolean;
  hasQuery: boolean;
}>();

defineEmits<{
  (e: "load-more"): void;
}>();
</script>

<style scoped>
.results-grid {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
</style>
