import { computed } from "vue";
import { useRoute, useRouter, type LocationQuery } from "vue-router";
import type { SearchFilters, SearchParams } from "@/types/api";

/** Older links joined selections with a bare comma. A comma followed by a space belongs to a name. */
function selections(value: LocationQuery[string] | undefined): string[] {
  if (Array.isArray(value))
    return value.filter((item): item is string => !!item);
  return value?.split(/,(?!\s)/).filter(Boolean) ?? [];
}

export function searchParamsFromQuery(query: LocationQuery): SearchParams {
  return {
    query: String(query.q ?? ""),
    filters: {
      jurisdiction: selections(query.jurisdiction),
      theme: selections(query.theme),
      type: selections(query.type),
      sortBy: query.sortBy === "date" ? "date" : "relevance",
    },
  };
}

export function hasSearchFilters(filters: SearchFilters) {
  return Boolean(
    filters.jurisdiction.length || filters.theme.length || filters.type.length,
  );
}

export function useSearchFilters() {
  const route = useRoute();
  const router = useRouter();
  const params = computed(() => searchParamsFromQuery(route.query));
  const filters = computed({
    get: () => params.value.filters,
    set: ({ jurisdiction, theme, type, sortBy }: SearchFilters) => {
      void router.push({
        path: route.path,
        hash: route.hash,
        query: {
          ...route.query,
          jurisdiction: jurisdiction.length ? jurisdiction : undefined,
          theme: theme.length ? theme : undefined,
          type: type.length ? type : undefined,
          sortBy: sortBy === "date" ? sortBy : undefined,
        },
      });
    },
  });

  return { params, filters };
}
