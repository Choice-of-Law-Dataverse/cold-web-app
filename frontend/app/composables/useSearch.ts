import { computed, type Ref } from "vue";
import { useInfiniteQuery } from "@tanstack/vue-query";
import type createClient from "openapi-fetch";
import { useApiClient } from "@/composables/useApiClient";
import { toApiError } from "@/utils/apiError";
import type { LocationQuery } from "vue-router";
import type { SearchFilters, SearchParams, SearchResponse } from "@/types/api";
import type { paths } from "@/types/api-schema";

const PAGE_SIZE = 10;

type ApiClient = ReturnType<typeof createClient<paths>>;

const TYPE_FILTER_MAPPING: Record<string, string> = {
  Questions: "Answers",
  "Court Decisions": "Court Decisions",
  "Legal Instruments": "Domestic Instruments",
  "Domestic Instruments": "Domestic Instruments",
  "Regional Instruments": "Regional Instruments",
  "International Instruments": "International Instruments",
  Literature: "Literature",
  "Arbitral Awards": "Arbitral Awards",
  "Arbitral Rules": "Arbitral Rules",
};

const splitCsv = (value: string | undefined): string[] | undefined =>
  value ? value.split(",").filter(Boolean) : undefined;

const fetchSearchResults = async (
  client: ApiClient,
  { query, filters, page = 1, pageSize = PAGE_SIZE }: SearchParams,
): Promise<SearchResponse> => {
  const types = splitCsv(filters.type)?.map(
    (type) => TYPE_FILTER_MAPPING[type] || type,
  );

  const { data, error } = await client.GET("/search/", {
    params: {
      query: {
        search_string: query || "",
        page,
        page_size: pageSize,
        sort_by_date: filters.sortBy === "date",
        jurisdictions: splitCsv(filters.jurisdiction),
        themes: splitCsv(filters.theme),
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

/** The filters an address asks for. */
export function searchFiltersFromQuery(query: LocationQuery): SearchFilters {
  const filters: SearchFilters = {};
  if (query.jurisdiction) filters.jurisdiction = String(query.jurisdiction);
  if (query.sortBy)
    filters.sortBy = String(query.sortBy) as SearchFilters["sortBy"];
  if (query.theme) filters.theme = String(query.theme);
  if (query.type) filters.type = String(query.type);
  return filters;
}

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
          Boolean(
            params.query?.trim() ||
            params.filters.jurisdiction ||
            params.filters.theme ||
            params.filters.type,
          ),
      };
    }),
  );
}
