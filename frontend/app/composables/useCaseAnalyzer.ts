import { ref, type Ref, type ComputedRef } from "vue";
import type {
  JurisdictionInfo,
  AnalysisStepPayload,
  EditedAnalysisValues,
  AnalysisStep,
} from "~/types/analyzer";
import {
  buildCaseAnalyzerPayload,
  extractErrorMessage,
} from "~/utils/analyzerPayloadParser";
import { useApiClient } from "@/composables/useApiClient";
import { ApiError, toApiError } from "@/utils/apiError";
import { streamSSE, type SSEEvent } from "~/utils/sseStream";

export interface DraftRecoveryData {
  draftId: number;
  status: string;
  fileName: string | null;
  jurisdictionInfo: JurisdictionInfo | null;
  analyzerData: Record<string, AnalysisStepPayload>;
}

export interface AnalysisOutcome {
  success: boolean;
  error?: string;
  errorCode?: string;
  statusCode?: number;
}

export function useCaseAnalyzer(
  analysisSteps: Ref<AnalysisStep[]>,
  stepsMap: ComputedRef<Map<string, AnalysisStep>>,
  analysisResults: Ref<Record<string, AnalysisStepPayload>>,
  onStepUpdate?: (stepName: string, data: AnalysisStepPayload) => void,
) {
  const { client } = useApiClient();
  const isAnalyzing = ref(false);
  const isSubmitting = ref(false);
  const isSubmitted = ref(false);
  const isRecovering = ref(false);
  const toast = useToast();
  let resetCount = 0;

  /** Returns a check for whether `reset()` was called since this call. */
  function trackReset() {
    const startedAt = resetCount;
    return () => startedAt !== resetCount;
  }

  function recordRefusal(error: unknown) {
    if (error instanceof ApiError && error.code === "draft_submitted") {
      isSubmitted.value = true;
    }
  }

  /**
   * Streams one analysis run into the steps and results. Null when `reset()`
   * abandoned the run: it may still finish on the server, but no longer
   * changes anything here.
   */
  async function startAnalysis(
    draftId: number,
    jurisdictionInfo: JurisdictionInfo | null,
    resume = false,
    onJurisdictionDetected?: (jurisdiction: JurisdictionInfo) => void,
    jurisdictionConfirmed = false,
  ): Promise<AnalysisOutcome | null> {
    const isAbandoned = trackReset();
    isAnalyzing.value = true;

    try {
      const body: Record<string, unknown> = { draft_id: draftId, resume };
      if (jurisdictionInfo) {
        body.jurisdiction = jurisdictionInfo;
        body.jurisdiction_confirmed = jurisdictionConfirmed;
      }

      await streamSSE<AnalysisStepPayload>({
        url: "/api/proxy/case-analyzer/analyze",
        method: "POST",
        body,
        onEvent: (event: SSEEvent<AnalysisStepPayload>) => {
          if (isAbandoned()) return;
          if (
            event.step === "jurisdiction_detection" &&
            event.status === "completed" &&
            event.data
          ) {
            onJurisdictionDetected?.(event.data as unknown as JurisdictionInfo);
          }

          const step = stepsMap.value.get(event.step);
          if (step) {
            step.status = event.status;
            if (event.data) {
              step.confidence =
                (event.data.confidence as string | null) || null;
              step.reasoning = (event.data.reasoning as string | null) || null;
              analysisResults.value[event.step] = event.data;
              onStepUpdate?.(event.step, event.data);
            }
            if (event.error) {
              step.error = event.error;
            }
          }
        },
      });

      return isAbandoned() ? null : { success: true };
    } catch (err: unknown) {
      if (isAbandoned()) return null;
      recordRefusal(err);
      console.error("Analysis failed:", err);
      // Mark any in_progress steps as error
      for (const step of analysisSteps.value) {
        if (step.status === "in_progress") {
          step.status = "error";
          step.error = "Analysis interrupted";
        }
      }
      const errorMessage =
        err instanceof Error
          ? err.message
          : "Analysis failed. Please try again.";
      return {
        success: false,
        error: errorMessage,
        errorCode: err instanceof ApiError ? err.code : undefined,
        statusCode: err instanceof ApiError ? err.statusCode : undefined,
      };
    } finally {
      if (!isAbandoned()) isAnalyzing.value = false;
    }
  }

  /**
   * Submits a draft for review. Null when `reset()` abandoned the submission:
   * the author still gets a notification of how it ended, but nothing else
   * changes here.
   */
  async function submitSuggestion(
    draftId: number,
    jurisdictionInfo: JurisdictionInfo | null,
    analysisResults: Record<string, AnalysisStepPayload>,
    editableForm: EditedAnalysisValues,
  ): Promise<{
    success: boolean;
    error?: string;
    suggestionId?: number;
  } | null> {
    const isAbandoned = trackReset();
    isSubmitting.value = true;

    try {
      const submittedData = buildCaseAnalyzerPayload(
        { ...editableForm },
        jurisdictionInfo,
        analysisResults,
        draftId,
      );

      const { data: response, error } = await client.POST(
        "/case-analyzer/submit",
        {
          body: {
            draftId,
            submittedData: submittedData as Record<string, unknown>,
          },
        },
      );

      if (error || !response)
        throw toApiError(error, "Failed to submit suggestion");

      if (!isAbandoned()) isSubmitted.value = true;
      toast.add({
        title: "Submission Successful",
        description: `Suggestion #${response.draftId} has been submitted for review.`,
        color: "info",
        icon: "i-heroicons-check-circle",
        duration: 5000,
      });

      return isAbandoned()
        ? null
        : { success: true, suggestionId: response.draftId };
    } catch (err) {
      console.error("Suggestion submission failed:", err);
      const errorMessage =
        extractErrorMessage(err) || "Failed to submit the analyzer suggestion.";
      if (isAbandoned()) {
        toast.add({
          title: "Submission Failed",
          description: `Suggestion #${draftId}: ${errorMessage}`,
          color: "error",
          icon: "i-heroicons-exclamation-circle",
          duration: 5000,
        });
        return null;
      }
      recordRefusal(err);
      return { success: false, error: errorMessage };
    } finally {
      if (!isAbandoned()) isSubmitting.value = false;
    }
  }

  async function recoverDraft(
    draftIdParam: string,
  ): Promise<{ success: boolean; data?: DraftRecoveryData; error?: string }> {
    const draftIdNum = parseInt(draftIdParam, 10);
    if (isNaN(draftIdNum)) {
      return { success: false, error: "Invalid draft ID" };
    }

    isRecovering.value = true;

    try {
      const {
        data: draft,
        error,
        response,
      } = await client.GET("/case-analyzer/draft/{draft_id}", {
        params: { path: { draft_id: draftIdNum } },
      });

      if (error || !draft)
        throw toApiError(error, "Failed to recover draft", response?.status);

      if (draft.analyzerData && Object.keys(draft.analyzerData).length > 0) {
        analysisResults.value = draft.analyzerData as Record<
          string,
          AnalysisStepPayload
        >;
      }

      const ji = draft.jurisdictionInfo;
      const jurisdictionInfo: JurisdictionInfo | null = ji
        ? {
            precise_jurisdiction: ji.preciseJurisdiction || "",
            jurisdiction_code: ji.jurisdictionCode || "",
            legal_system_type: ji.legalSystemType || "",
            confidence: ji.confidence || "",
            reasoning: ji.reasoning || "",
          }
        : null;

      return {
        success: true,
        data: {
          draftId: draft.draftId,
          status: draft.status,
          fileName: draft.fileName ?? null,
          jurisdictionInfo,
          analyzerData: (draft.analyzerData ?? {}) as Record<
            string,
            AnalysisStepPayload
          >,
        },
      };
    } catch (err: unknown) {
      const { statusCode, detail } =
        err instanceof ApiError
          ? err
          : { statusCode: undefined, detail: undefined };

      let errorMessage: string;
      if (statusCode === 400) {
        errorMessage =
          detail ||
          "This draft has already been submitted for review. Start a new analysis.";
      } else if (statusCode === 403) {
        errorMessage = "You can only access your own drafts.";
      } else if (statusCode === 404) {
        errorMessage = "Draft not found.";
      } else {
        errorMessage =
          err instanceof Error ? err.message : "Failed to recover draft";
      }

      return { success: false, error: errorMessage };
    } finally {
      isRecovering.value = false;
    }
  }

  function reset() {
    resetCount++;
    isAnalyzing.value = false;
    isSubmitting.value = false;
    isSubmitted.value = false;
    isRecovering.value = false;
  }

  return {
    isAnalyzing,
    isSubmitting,
    isSubmitted,
    isRecovering,
    startAnalysis,
    submitSuggestion,
    recoverDraft,
    reset,
  };
}
