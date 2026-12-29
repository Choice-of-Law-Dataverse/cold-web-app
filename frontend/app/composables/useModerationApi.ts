import { useApiClient } from "@/composables/useApiClient";
import { toApiError } from "@/utils/apiError";
import type { components } from "@/types/api-schema";

type StatusMessage = components["schemas"]["StatusMessage"];
type PendingSuggestionItem = components["schemas"]["PendingSuggestionItem"];
type SuggestionDetailItem = components["schemas"]["SuggestionDetailItem"];
type CourtDecisionComparison =
  components["schemas"]["CourtDecisionComparisonResponse"];
type NewCourtDecision = components["schemas"]["NewCourtDecisionResponse"];
type CourtDecisionCreateRequest =
  components["schemas"]["CourtDecisionCreateRequest"];
type CourtDecisionUpdateRequest =
  components["schemas"]["CourtDecisionUpdateRequest"];

export type CourtDecisionMatch = components["schemas"]["CourtDecisionMatch"];

export type PendingSuggestion = PendingSuggestionItem | SuggestionDetailItem;

export interface ModerationSummaryItem {
  category: string;
  label: string;
  pendingCount: number;
}

export type { StatusMessage as ModerationResponse };

export function useModerationApi() {
  const { client } = useApiClient();

  const getModerationSummary = async (): Promise<ModerationSummaryItem[]> => {
    const { data, error } = await client.GET(
      "/suggestions/moderation/summary" as never,
    );
    if (error || !data) throw toApiError(error, "Failed to fetch summary");
    return data;
  };

  const listPendingSuggestions = async (
    category: string,
    showAll = false,
  ): Promise<PendingSuggestionItem[]> => {
    const { data, error } = await client.GET(
      "/suggestions/pending/{category}",
      {
        params: {
          path: { category },
          query: showAll ? { show_all: true } : {},
        },
      },
    );
    if (error || !data) throw toApiError(error, "Failed to fetch suggestions");
    return data;
  };

  const getSuggestionDetail = async (
    category: string,
    id: number,
  ): Promise<SuggestionDetailItem> => {
    const { data, error } = await client.GET(
      "/suggestions/{category}/{suggestion_id}",
      {
        params: {
          path: { category, suggestion_id: id },
        },
      },
    );
    if (error || !data) throw toApiError(error, "Failed to fetch suggestion");
    return data;
  };

  const approveSuggestion = async (
    category: string,
    id: number,
  ): Promise<StatusMessage> => {
    const { data, error } = await client.POST(
      "/suggestions/{category}/{suggestion_id}/approve",
      {
        params: {
          path: { category, suggestion_id: id },
        },
      },
    );
    if (error || !data) throw toApiError(error, "Failed to approve suggestion");
    return data;
  };

  const previewCourtDecision = async (
    id: number,
  ): Promise<NewCourtDecision> => {
    const { data, error } = await client.GET(
      "/suggestions/case-analyzer/{suggestion_id}/court-decisions",
      { params: { path: { suggestion_id: id } } },
    );
    if (error || !data)
      throw toApiError(error, "Failed to load the fields of this analysis");
    return data;
  };

  const createCourtDecision = async (
    id: number,
    body: CourtDecisionCreateRequest,
  ): Promise<StatusMessage> => {
    const { data, error } = await client.POST(
      "/suggestions/case-analyzer/{suggestion_id}/court-decisions",
      { params: { path: { suggestion_id: id } }, body },
    );
    if (error || !data)
      throw toApiError(error, "Failed to create the court decision");
    return data;
  };

  const compareWithCourtDecision = async (
    id: number,
    coldId: string,
  ): Promise<CourtDecisionComparison> => {
    const { data, error } = await client.GET(
      "/suggestions/case-analyzer/{suggestion_id}/court-decisions/{cold_id}",
      { params: { path: { suggestion_id: id, cold_id: coldId } } },
    );
    if (error || !data)
      throw toApiError(error, "Failed to compare with the court decision");
    return data;
  };

  const findCourtDecisions = async (query: string, page: number) => {
    const { data, error } = await client.GET(
      "/suggestions/case-analyzer/court-decisions/search",
      { params: { query: { query, page, page_size: 5 } } },
    );
    if (error || !data)
      throw toApiError(error, "Failed to search court decisions");
    return data;
  };

  const findSameDateDecisions = async (id: number) => {
    const { data, error } = await client.GET(
      "/suggestions/case-analyzer/{suggestion_id}/same-date-decisions",
      { params: { path: { suggestion_id: id } } },
    );
    if (error || !data)
      throw toApiError(
        error,
        "Failed to look up decisions with the same jurisdiction and date",
      );
    return data;
  };

  const reconcileCreation = async (
    id: number,
    body: components["schemas"]["ReconcileCreationRequest"],
  ) => {
    const { data, error } = await client.POST(
      "/suggestions/case-analyzer/{suggestion_id}/reconcile-creation",
      { params: { path: { suggestion_id: id } }, body },
    );
    if (error || !data)
      throw toApiError(error, "Failed to record the outcome of creation");
    return data;
  };

  const reconcileCourtDecision = async (
    id: number,
    body: components["schemas"]["ReconcileCourtDecisionRequest"],
  ) => {
    const { data, error } = await client.POST(
      "/suggestions/case-analyzer/{suggestion_id}/reconcile",
      { params: { path: { suggestion_id: id } }, body },
    );
    if (error || !data)
      throw toApiError(error, "Failed to record the verified changes");
    return data;
  };

  const updateCourtDecision = async (
    id: number,
    coldId: string,
    body: CourtDecisionUpdateRequest,
  ): Promise<StatusMessage> => {
    const { data, error } = await client.PATCH(
      "/suggestions/case-analyzer/{suggestion_id}/court-decisions/{cold_id}",
      { params: { path: { suggestion_id: id, cold_id: coldId } }, body },
    );
    if (error || !data)
      throw toApiError(error, "Failed to update court decision");
    return data;
  };

  const rejectSuggestion = async (
    category: string,
    id: number,
  ): Promise<StatusMessage> => {
    const { data, error } = await client.POST(
      "/suggestions/{category}/{suggestion_id}/reject",
      {
        params: {
          path: { category, suggestion_id: id },
        },
      },
    );
    if (error || !data) throw toApiError(error, "Failed to reject suggestion");
    return data;
  };

  const deleteSuggestion = async (
    category: string,
    id: number,
  ): Promise<StatusMessage> => {
    const { data, error } = await client.DELETE(
      "/suggestions/{category}/{suggestion_id}",
      {
        params: {
          path: { category, suggestion_id: id },
        },
      },
    );
    if (error || !data) throw toApiError(error, "Failed to delete suggestion");
    return data;
  };

  return {
    getModerationSummary,
    listPendingSuggestions,
    getSuggestionDetail,
    approveSuggestion,
    previewCourtDecision,
    createCourtDecision,
    compareWithCourtDecision,
    findCourtDecisions,
    findSameDateDecisions,
    reconcileCreation,
    reconcileCourtDecision,
    updateCourtDecision,
    rejectSuggestion,
    deleteSuggestion,
  };
}
