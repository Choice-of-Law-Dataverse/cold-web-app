import { computed, ref, watch, type WritableComputedRef } from "vue";
import type { LocationQuery, LocationQueryRaw } from "vue-router";
import { useRoute, useRouter } from "#imports";

export interface EntityListState {
  page: number;
  jurisdiction?: string;
  theme?: string;
  caseRank?: string;
  orderBy?: string;
  orderDir?: "asc" | "desc";
}

function firstValue(value: LocationQuery[string] | undefined) {
  return (Array.isArray(value) ? value[0] : value) || undefined;
}

/** The part of a list an address asks for. */
export function entityListStateFromQuery(
  query: LocationQuery,
): EntityListState {
  const page = Number(firstValue(query.page));
  const orderBy = firstValue(query.orderBy);
  const orderDir = firstValue(query.orderDir);
  return {
    page: Number.isInteger(page) && page > 0 ? page : 1,
    jurisdiction: firstValue(query.jurisdiction)?.toUpperCase(),
    theme: firstValue(query.theme),
    caseRank: firstValue(query.caseRank),
    orderBy,
    orderDir:
      orderDir === "asc" || orderDir === "desc"
        ? orderDir
        : orderBy
          ? "asc"
          : undefined,
  };
}

function toQuery({ page, ...filters }: EntityListState): LocationQueryRaw {
  return { ...filters, page: page > 1 ? String(page) : undefined };
}

/**
 * Keeps the filters, order and page of a list in its address, so a reader who
 * comes back from a record finds the list as they left it and can share it.
 */
export function useEntityListState() {
  const route = useRoute();
  const router = useRouter();
  const state = ref(entityListStateFromQuery(route.query));

  watch(
    () => route.query,
    (query) => {
      state.value = entityListStateFromQuery(query);
    },
  );

  watch(state, (current) => {
    void router.replace({
      query: { ...route.query, ...toQuery(current) },
      hash: route.hash,
    });
  });

  function field<K extends keyof EntityListState>(
    key: K,
    changes: Partial<EntityListState> = {},
  ): WritableComputedRef<EntityListState[K]> {
    return computed({
      get: () => state.value[key],
      set: (value) => {
        state.value = { ...state.value, ...changes, [key]: value };
      },
    });
  }

  return {
    page: field("page"),
    jurisdiction: field("jurisdiction", { page: 1 }),
    theme: field("theme", { page: 1 }),
    caseRank: computed(() => state.value.caseRank),
    orderBy: field("orderBy"),
    orderDir: field("orderDir"),
  };
}
