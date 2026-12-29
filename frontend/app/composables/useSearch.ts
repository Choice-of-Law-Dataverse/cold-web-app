import { computed, type Ref } from "vue";
import { useInfiniteQuery } from "@tanstack/vue-query";
import type createClient from "openapi-fetch";
import { useApiClient } from "@/composables/useApiClient";
import { toApiError } from "@/utils/apiError";
import { hasSearchFilters } from "@/composables/useSearchFilters";
import type { SearchParams, SearchResponse } from "@/types/api";
import type { paths } from "@/types/api-schema";

const PAGE_SIZE = 10;

type ApiClient = ReturnType<typeof createClient<paths>>;

const TYPE_FILTER_MAPPING: Record<string, string> = {
  Questions: "Answers",
  "Legal Instruments": "Domestic Instruments",
};

const fetchSearchResults = async (
  client: ApiClient,
  { query, filters, page = 1, pageSize = PAGE_SIZE }: SearchParams,
): Promise<SearchResponse> => {
  const types = filters.type.map((type) => TYPE_FILTER_MAPPING[type] || type);

  const { data, error } = await client.GET("/search/", {
    params: {
      query: {
        search_string: query || "",
        page,
        page_size: pageSize,
        sort_by_date: filters.sortBy === "date",
        jurisdictions: filters.jurisdiction,
        themes: filters.theme,
        tables: types,
      },
    },
  });

  if (error) throw toApiError(error, "Search failed");

  return {
    results: data.results,
    totalMatches: data.totalMatches || 0,
    correctedQuery: data.correctedQuery ?? undefined,
  };
};

/** Loads search results, for the results page and ahead of opening it. */
export function searchQueryOptions(client: ApiClient, params: SearchParams) {
  return {
    queryKey: ["search", params],
    queryFn: ({ pageParam }: { pageParam: number }) =>
      fetchSearchResults(client, { ...params, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (
      lastPage: SearchResponse,
      _allPages: SearchResponse[],
      lastPageParam: number,
    ) => {
      const totalPages = Math.ceil(
        lastPage.totalMatches / (params.pageSize || PAGE_SIZE),
      );
      return lastPageParam < totalPages ? lastPageParam + 1 : undefined;
    },
  };
}

export function useSearch(searchParams: Ref<SearchParams>) {
  const { client } = useApiClient();

  return useInfiniteQuery(
    computed(() => {
      const params = searchParams.value;
      return {
        ...searchQueryOptions(client, params),
        enabled:
          params.enabledOverride ??
          Boolean(params.query.trim() || hasSearchFilters(params.filters)),
      };
    }),
  );
}
