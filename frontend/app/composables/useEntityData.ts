import {
  computed,
  toValue,
  type ComputedRef,
  type MaybeRefOrGetter,
  type Ref,
} from "vue";
import { useQuery } from "@tanstack/vue-query";
import { useRequestEvent } from "#imports";
import { setResponseStatus } from "h3";
import { useApiClient } from "@/composables/useApiClient";
import { useServerPrefetch } from "@/composables/useServerPrefetch";
import {
  getEntityConfig,
  type EntityBasePath,
  type EntityConfig,
  type ProcessedEntity,
  type ProcessedEntityMap,
} from "@/config/entityRegistry";
import { toApiError } from "@/utils/apiError";
import type { TableName } from "@/types/api";

/** Raised when the backend has no record for the requested id. */
export class EntityNotFoundError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "EntityNotFoundError";
  }
}

type ApiClient = ReturnType<typeof useApiClient>["client"];

function tableOfRecord(
  config: EntityConfig | undefined,
  coldId: string,
): TableName | undefined {
  if (config?.table === "Answers" && !coldId.includes("_")) return "Questions";
  return config?.table;
}

/** Loads one record, for the page or panel showing it and ahead of opening it. */
export function entityQueryOptions(
  client: ApiClient,
  basePath: string | undefined,
  coldId: string,
) {
  const config = basePath ? getEntityConfig(basePath) : undefined;
  const table = tableOfRecord(config, coldId);

  return {
    queryKey: ["entity", table, coldId],
    queryFn: async (): Promise<ProcessedEntity | null> => {
      if (!config || !table) return null;
      const { data, error, response } = await client.GET("/search/details", {
        params: { query: { table, id: coldId } },
      });
      if (error) {
        const failure = toApiError(
          error,
          "Failed to load entity",
          response.status,
        );
        if (response.status === 404) {
          throw new EntityNotFoundError(failure.message);
        }
        throw failure;
      }
      return config.process(data) as ProcessedEntity;
    },
    retry: (failureCount: number, err: Error) => {
      if (err instanceof EntityNotFoundError) return false;
      if (import.meta.server) return failureCount < 1;
      if (import.meta.dev) return false;
      return failureCount < 3;
    },
    enabled: Boolean(coldId && table),
  };
}

interface EntityDataResult<T> {
  data: ComputedRef<T | null>;
  isLoading: Ref<boolean>;
  error: Ref<Error | null>;
  config: ComputedRef<EntityConfig | undefined>;
}

export function useEntityData<T extends EntityBasePath>(
  basePath: MaybeRefOrGetter<T>,
  coldId: MaybeRefOrGetter<string>,
): EntityDataResult<ProcessedEntityMap[T]>;
export function useEntityData(
  basePath: MaybeRefOrGetter<string | undefined>,
  coldId: MaybeRefOrGetter<string>,
): EntityDataResult<ProcessedEntity>;
export function useEntityData(
  basePath: MaybeRefOrGetter<string | undefined>,
  coldId: MaybeRefOrGetter<string>,
): EntityDataResult<ProcessedEntity> {
  const { client } = useApiClient();

  const config = computed(() => {
    const bp = toValue(basePath);
    return bp ? getEntityConfig(bp) : undefined;
  });

  const {
    data: rawData,
    isLoading,
    error,
    suspense,
  } = useQuery(
    computed(() =>
      entityQueryOptions(client, toValue(basePath), toValue(coldId)),
    ),
  );

  /**
   * Captured during setup: the prefetch callback runs in a detached async
   * context where `useRequestEvent` can no longer find the Nuxt instance.
   *
   * Only the status code is changed. `showError` is deliberately not used —
   * `onServerPrefetch` runs after the layout has rendered, so it produces a
   * stripped error page. Letting the page render its own not-found state keeps
   * the navigation and gives crawlers a correct 404 either way.
   */
  const requestEvent = import.meta.server ? useRequestEvent() : null;

  useServerPrefetch(suspense, (err) => {
    if (!(err instanceof EntityNotFoundError)) return;
    if (requestEvent) setResponseStatus(requestEvent, 404);
  });

  const data = computed(() => rawData.value ?? null);

  return { data, isLoading, error, config };
}
