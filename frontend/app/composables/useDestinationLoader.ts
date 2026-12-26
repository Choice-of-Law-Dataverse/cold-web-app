import { useQueryClient } from "@tanstack/vue-query";
import { useNuxtApp } from "#imports";
import { useApiClient } from "@/composables/useApiClient";
import { entityQueryOptions } from "@/composables/useEntityData";
import {
  entityListQueryOptions,
  type EntitySlug,
} from "@/composables/useEntityList";
import { entityListStateFromQuery } from "@/composables/useEntityListState";
import {
  searchFiltersFromQuery,
  searchQueryOptions,
} from "@/composables/useSearch";
import { getEntityConfig } from "@/config/entityRegistry";

const LONGEST_WAIT_MS = 2500;

/**
 * Loads a page and what it shows while the reader is still on the current one,
 * with the logo rolling meanwhile. The loader answers whether everything was
 * there in time; a slow page should then open as it is.
 */
export function useDestinationLoader() {
  const nuxtApp = useNuxtApp();
  const queryClient = useQueryClient();
  const { client } = useApiClient();

  function loadData(url: URL): Promise<unknown> {
    const query = Object.fromEntries(url.searchParams);
    if (url.pathname === "/search") {
      return queryClient.prefetchInfiniteQuery(
        searchQueryOptions(client, {
          filters: searchFiltersFromQuery(query),
          pageSize: 10,
          query: query.q ?? "",
        }),
      );
    }

    const [entity, coldId] = url.pathname.split("/").filter(Boolean);
    const basePath = `/${entity}`;
    if (coldId) {
      return queryClient.prefetchQuery(
        entityQueryOptions(client, basePath, coldId),
      );
    }

    const slug = getEntityConfig(basePath)?.collection as
      EntitySlug | undefined;
    if (!slug) return Promise.resolve();
    return queryClient.prefetchQuery(
      entityListQueryOptions(client, slug, entityListStateFromQuery(query)),
    );
  }

  return async function loadDestination(url: URL): Promise<boolean> {
    void nuxtApp.callHook("page:loading:start");
    const loaded = Promise.allSettled([
      preloadRouteComponents(url.pathname),
      loadData(url),
    ]).then(() => true);
    const tooSlow = new Promise<boolean>((resolve) => {
      window.setTimeout(() => resolve(false), LONGEST_WAIT_MS);
    });
    return Promise.race([loaded, tooSlow]);
  };
}
