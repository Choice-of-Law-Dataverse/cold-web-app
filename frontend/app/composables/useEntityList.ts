import { computed, type MaybeRefOrGetter, toValue } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { useApiClient } from "@/composables/useApiClient";
import { toApiError } from "@/utils/apiError";
import { useServerPrefetch } from "@/composables/useServerPrefetch";
import type { components } from "@/types/api-schema";

type Schemas = components["schemas"];

export type EntitySlug =
  | "arbitral-awards"
  | "arbitral-institutions"
  | "arbitral-rules"
  | "court-decisions"
  | "domestic-instruments"
  | "international-instruments"
  | "jurisdictions"
  | "literature"
  | "questions"
  | "regional-instruments"
  | "specialists";

export type EntityRelationMap = {
  "arbitral-awards": Schemas["ArbitralAwardRelation"];
  "arbitral-institutions": Schemas["ArbitralInstitutionRelation"];
  "arbitral-rules": Schemas["ArbitralRuleRelation"];
  "court-decisions": Schemas["CourtDecisionRelation"];
  "domestic-instruments": Schemas["DomesticInstrumentRelation"];
  "international-instruments": Schemas["InternationalInstrumentRelation"];
  jurisdictions: Schemas["JurisdictionRelation"];
  literature: Schemas["LiteratureRelation"];
  questions: Schemas["QuestionRelation"];
  "regional-instruments": Schemas["RegionalInstrumentRelation"];
  specialists: Schemas["SpecialistRelation"];
};

export interface EntityListPage<S extends EntitySlug> {
  items: EntityRelationMap[S][];
  total: number;
  page: number;
  pageSize: number;
}

export interface UseEntityListParams {
  jurisdiction?: MaybeRefOrGetter<string | null | undefined>;
  theme?: MaybeRefOrGetter<string | null | undefined>;
  caseRank?: MaybeRefOrGetter<string | null | undefined>;
  page?: MaybeRefOrGetter<number>;
  pageSize?: MaybeRefOrGetter<number>;
  orderBy?: MaybeRefOrGetter<string | null | undefined>;
  orderDir?: MaybeRefOrGetter<"asc" | "desc" | null | undefined>;
  enabled?: MaybeRefOrGetter<boolean>;
}

type ApiClient = ReturnType<typeof useApiClient>["client"];

export interface EntityListRequest {
  jurisdiction?: string | null;
  theme?: string | null;
  caseRank?: string | null;
  page?: number;
  pageSize?: number;
  orderBy?: string | null;
  orderDir?: "asc" | "desc" | null;
}

/** Loads one page of a list, for its table and ahead of opening the list. */
export function entityListQueryOptions<S extends EntitySlug>(
  client: ApiClient,
  slug: S,
  request: EntityListRequest = {},
) {
  return {
    queryKey: [
      "entityList",
      slug,
      request.jurisdiction || null,
      request.theme || null,
      request.caseRank || null,
      request.page ?? 1,
      request.pageSize ?? 100,
      request.orderBy || null,
      request.orderDir || null,
    ],
    queryFn: async (): Promise<EntityListPage<S>> => {
      const { data, error } = await client.GET("/entities/{slug}", {
        params: {
          path: { slug },
          query: {
            jurisdiction: request.jurisdiction || undefined,
            theme: request.theme || undefined,
            case_rank: request.caseRank || undefined,
            page: request.page || 1,
            page_size: request.pageSize || 100,
            order_by: request.orderBy || undefined,
            order_dir: request.orderDir || undefined,
          },
        },
      });
      if (error || !data) throw toApiError(error, "Empty entity list response");
      return {
        items: data.items,
        total: data.total,
        page: data.page,
        pageSize: data.pageSize,
      };
    },
  };
}

export function useEntityList<S extends EntitySlug>(
  slug: S,
  params: UseEntityListParams = {},
) {
  const { client } = useApiClient();
  const { enabled } = params;

  const query = useQuery(
    computed(() => ({
      ...entityListQueryOptions(client, slug, {
        jurisdiction: toValue(params.jurisdiction),
        theme: toValue(params.theme),
        caseRank: toValue(params.caseRank),
        page: toValue(params.page),
        pageSize: toValue(params.pageSize),
        orderBy: toValue(params.orderBy),
        orderDir: toValue(params.orderDir),
      }),
      placeholderData: keepPreviousData,
      enabled: enabled === undefined ? undefined : toValue(enabled),
    })),
  );

  useServerPrefetch(query.suspense);

  return query;
}
