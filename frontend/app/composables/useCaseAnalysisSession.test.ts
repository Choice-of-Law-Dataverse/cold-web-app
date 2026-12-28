import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  streamSSE,
  type SSEEvent,
  type SSEStreamOptions,
} from "~/utils/sseStream";
import { ApiError } from "@/utils/apiError";

type ScriptItem = SSEEvent | (() => void) | Error;

let script: ScriptItem[] = [];

vi.mock("~/utils/sseStream", () => ({
  streamSSE: vi.fn(async (options: SSEStreamOptions<unknown>) => {
    for (const item of script) {
      if (item instanceof Error) throw item;
      if (typeof item === "function") item();
      else options.onEvent?.(item);
    }
    return { completedSteps: new Set(), lastEvent: null };
  }),
}));

const addToast = vi.fn();

vi.stubGlobal("useToast", () => ({ add: addToast }));

const getDraft = vi.fn();
const postSubmission = vi.fn();

vi.mock("@/composables/useApiClient", () => ({
  useApiClient: () => ({ client: { GET: getDraft, POST: postSubmission } }),
}));

const { useCaseAnalysisSession } = await import("./useCaseAnalysisSession");

const completed = (step: string, data: Record<string, unknown>): SSEEvent => ({
  step,
  status: "completed",
  data,
});

function startedSession() {
  const session = useCaseAnalysisSession();
  session.draftId.value = 7;
  return session;
}

describe("useCaseAnalysisSession", () => {
  beforeEach(() => {
    script = [];
    vi.restoreAllMocks();
    vi.clearAllMocks();
  });

  it("fills the form as steps complete", async () => {
    const session = startedSession();
    script = [
      completed("case_citation", { case_citation: "Smith v Jones" }),
      completed("theme_classification", {
        themes: ["Party autonomy", "Tacit"],
      }),
    ];

    await session.analyze();

    expect(session.stage.value).toBe("analyzing");
    expect(session.editableForm.caseCitation).toBe("Smith v Jones");
    expect(session.editableForm.themes).toBe("Party autonomy, Tacit");
    expect(session.getFieldStatus("caseCitation")?.status).toBe("completed");
  });

  it("keeps a user's edit while later steps stream in", async () => {
    const session = startedSession();
    script = [
      completed("case_citation", { case_citation: "Smith v Jones" }),
      () => {
        session.editableForm.caseCitation = "Smith v. Jones [2024] UKSC 1";
      },
      completed("relevant_facts", { relevant_facts: "A contract." }),
      completed("abstract", { abstract: "Summary." }),
    ];

    await session.analyze();

    expect(session.editableForm.caseCitation).toBe(
      "Smith v. Jones [2024] UKSC 1",
    );
    expect(session.editableForm.caseRelevantFacts).toBe("A contract.");
    expect(session.editableForm.caseAbstract).toBe("Summary.");
  });

  it("keeps a field the user cleared", async () => {
    const session = startedSession();
    script = [
      completed("case_citation", { case_citation: "Smith v Jones" }),
      () => {
        session.editableForm.caseCitation = "";
      },
      completed("abstract", { abstract: "Summary." }),
    ];

    await session.analyze();

    expect(session.editableForm.caseCitation).toBe("");
  });

  it("forgets edits when re-analysing with a chosen jurisdiction", async () => {
    const session = startedSession();
    script = [completed("case_citation", { case_citation: "First" })];
    await session.analyze();
    session.editableForm.caseCitation = "Edited";

    script = [completed("case_citation", { case_citation: "Second" })];
    await session.reAnalyze("Common-law", {
      name: "England",
      label: "England",
      coldId: "GBR",
    });

    expect(session.editableForm.caseCitation).toBe("Second");
    expect(session.editableForm.jurisdiction).toBe("England");
    expect(session.isCommonLawJurisdiction.value).toBe(true);
  });

  it("submits the decision date the user entered", async () => {
    postSubmission.mockResolvedValue({ data: { draftId: 7 } });
    const session = startedSession();
    script = [
      () => {
        session.editableForm.decisionDate = "2025-12-11";
      },
      completed("case_citation", { case_citation: "Smith v Jones" }),
    ];
    await session.analyze();

    await session.submit();

    expect(session.isSubmitted.value).toBe(true);
    expect(postSubmission).toHaveBeenCalledWith("/case-analyzer/submit", {
      body: {
        draftId: 7,
        submittedData: expect.objectContaining({
          case_citation: "Smith v Jones",
          decision_date: "2025-12-11",
        }),
      },
    });
  });

  it("submits no decision date when the user enters none", async () => {
    postSubmission.mockResolvedValue({ data: { draftId: 7 } });
    const session = startedSession();
    await session.analyze();

    await session.submit();

    expect(postSubmission).toHaveBeenLastCalledWith("/case-analyzer/submit", {
      body: {
        draftId: 7,
        submittedData: expect.objectContaining({ decision_date: undefined }),
      },
    });
  });

  it("reports a failed analysis and marks running steps as failed", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const session = startedSession();
    script = [
      { step: "col_issue", status: "in_progress" },
      new Error("Stream dropped"),
    ];

    await session.analyze();

    expect(session.error.value).toBe("Stream dropped");
    expect(session.getFieldStatus("caseChoiceofLawIssue")?.status).toBe(
      "error",
    );
    expect(session.isAnalyzing.value).toBe(false);
  });

  it("retries the confirmed jurisdiction as a fresh run before allowing submission", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const session = startedSession();
    script = [completed("abstract", { abstract: "Old" })];
    await session.analyze();
    script = [
      new ApiError("Could not start", { code: "analysis_not_started" }),
    ];
    await session.reAnalyze("Common-law jurisdiction", {
      name: "India",
      label: "India",
      coldId: "IND",
    });

    expect(session.needsRetry.value).toBe(true);
    await session.submit();
    expect(postSubmission).not.toHaveBeenCalled();

    script = [completed("abstract", { abstract: "New" })];
    await session.retryAnalysis();
    expect(streamSSE).toHaveBeenLastCalledWith(
      expect.objectContaining({
        body: expect.objectContaining({
          resume: false,
          jurisdiction_confirmed: true,
          jurisdiction: expect.objectContaining({
            precise_jurisdiction: "India",
          }),
        }),
      }),
    );
    expect(session.needsRetry.value).toBe(false);
    expect(session.editableForm.caseAbstract).toBe("New");
  });

  it.each([
    ["a step fails", new ApiError("Step failed")],
    ["the connection drops", new TypeError("Failed to fetch")],
  ])(
    "blocks submission until a restart that stopped because %s has finished",
    async (_reason, failure) => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      postSubmission.mockResolvedValue({ data: { draftId: 7 } });
      const session = startedSession();
      script = [completed("abstract", { abstract: "Old" })];
      await session.analyze();

      script = [completed("case_citation", { case_citation: "New" }), failure];
      await session.reAnalyze("Common-law jurisdiction", {
        name: "India",
        label: "India",
        coldId: "IND",
      });
      script = [failure];
      await session.retryAnalysis();

      expect(session.needsRetry.value).toBe(true);
      await session.submit();
      expect(postSubmission).not.toHaveBeenCalled();

      script = [completed("abstract", { abstract: "Summary" })];
      await session.retryAnalysis();
      expect(streamSSE).toHaveBeenLastCalledWith(
        expect.objectContaining({
          body: expect.objectContaining({
            resume: true,
            jurisdiction_confirmed: true,
          }),
        }),
      );
      expect(session.editableForm.caseCitation).toBe("New");
      await session.submit();
      expect(postSubmission).toHaveBeenCalledOnce();
    },
  );

  it.each([404, 403])(
    "offers no retry when a restart is refused with %i",
    async (statusCode) => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      const session = startedSession();
      script = [new ApiError("Draft not found", { statusCode })];

      await session.reAnalyze("Common-law jurisdiction", undefined);

      expect(session.error.value).toBe("Draft not found");
      expect(session.needsRetry.value).toBe(false);
    },
  );

  it.each(["analysis_failed", "draft_submitted"])(
    "ignores an abandoned run that ends with %s while the next draft is analyzed",
    async (code) => {
      postSubmission.mockResolvedValue({ data: { draftId: 8 } });
      const abandoned = Promise.withResolvers<undefined>();
      const next = Promise.withResolvers<undefined>();
      vi.mocked(streamSSE)
        .mockImplementationOnce(async (options) => {
          await abandoned.promise;
          options.onEvent?.(
            completed("case_citation", { case_citation: "Old" }),
          );
          throw new ApiError("Old run ended", { code });
        })
        .mockImplementationOnce(async (options) => {
          await next.promise;
          options.onEvent?.(completed("abstract", { abstract: "New" }));
          return { completedSteps: new Set(), lastEvent: null };
        });
      const session = startedSession();
      const abandonedRun = session.analyze();
      session.reset();
      session.draftId.value = 8;
      const nextRun = session.analyze();

      abandoned.resolve(undefined);
      await abandonedRun;

      expect(session.isAnalyzing.value).toBe(true);
      expect(session.isSubmitted.value).toBe(false);
      expect(session.needsRetry.value).toBe(false);
      expect(session.error.value).toBeNull();

      next.resolve(undefined);
      await nextRun;
      await session.submit();

      expect(session.editableForm.caseCitation).toBe("");
      expect(postSubmission).toHaveBeenCalledWith(
        "/case-analyzer/submit",
        expect.objectContaining({
          body: expect.objectContaining({ draftId: 8 }),
        }),
      );
    },
  );

  it.each([
    ["succeeds", { data: { draftId: 7 } }, "Submission Successful"],
    [
      "is refused",
      { error: { code: "draft_submitted", detail: "Already submitted" } },
      "Submission Failed",
    ],
  ])(
    "keeps the next draft open when an abandoned submission %s",
    async (_outcome, response, notification) => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      const abandoned = Promise.withResolvers<typeof response>();
      const next = Promise.withResolvers<{ data: { draftId: number } }>();
      postSubmission
        .mockReturnValueOnce(abandoned.promise)
        .mockReturnValueOnce(next.promise);
      const session = startedSession();
      const abandonedSubmission = session.submit();
      session.reset();
      session.draftId.value = 8;
      const nextSubmission = session.submit();

      abandoned.resolve(response);
      await abandonedSubmission;

      expect(session.isSubmitting.value).toBe(true);
      expect(session.isSubmitted.value).toBe(false);
      expect(session.error.value).toBeNull();
      expect(addToast).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({
          title: notification,
          description: expect.stringContaining("#7"),
        }),
      );

      next.resolve({ data: { draftId: 8 } });
      await nextSubmission;

      expect(session.isSubmitting.value).toBe(false);
      expect(session.isSubmitted.value).toBe(true);
    },
  );

  it("resumes saved results after a write fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const session = startedSession();
    script = [
      completed("case_citation", { case_citation: "Saved" }),
      new ApiError("Failed", { code: "analysis_failed" }),
    ];
    await session.analyze();
    expect(session.needsRetry.value).toBe(true);
    script = [completed("abstract", { abstract: "New" })];
    await session.retryAnalysis();
    expect(streamSSE).toHaveBeenLastCalledWith(
      expect.objectContaining({ body: { draft_id: 7, resume: true } }),
    );
    expect(session.editableForm.caseCitation).toBe("Saved");
    expect(session.needsRetry.value).toBe(false);
  });

  it.each(["analysis", "submission"])(
    "locks the form if %s discovers a submission in another tab",
    async (action) => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      const session = startedSession();
      const code = "draft_submitted";
      if (action === "analysis") {
        script = [
          { step: "abstract", status: "in_progress" },
          new ApiError("Already submitted", { code }),
        ];
        await session.analyze();
      } else {
        postSubmission.mockResolvedValueOnce({
          error: { code, detail: "Already submitted" },
        });
        await session.submit();
      }
      expect(session.isSubmitted.value).toBe(true);
      expect(session.error.value).toBe("Already submitted");
      vi.clearAllMocks();
      await session.retryAnalysis();
      await session.submit();
      expect(streamSSE).not.toHaveBeenCalled();
      expect(postSubmission).not.toHaveBeenCalled();
    },
  );

  it("does nothing without a draft", async () => {
    const session = useCaseAnalysisSession();

    await session.analyze();

    expect(session.stage.value).toBe("upload");
  });

  it("opens a completed draft for review without re-running it", async () => {
    getDraft.mockResolvedValue({
      data: {
        draftId: 12,
        status: "completed",
        fileName: "judgment.pdf",
        jurisdictionInfo: {
          preciseJurisdiction: "Switzerland",
          jurisdictionCode: "CHE",
          legalSystemType: "Civil-law jurisdiction",
          confidence: "high",
          reasoning: "Swiss court",
        },
        analyzerData: {
          case_citation: { case_citation: "BGE 1" },
          abstract: { abstract: "Summary." },
        },
      },
    });
    script = [new Error("must not stream")];
    const session = useCaseAnalysisSession();

    const recovered = await session.recover("12");

    expect(recovered).toBe(true);
    expect(session.stage.value).toBe("analyzing");
    expect(session.draftId.value).toBe(12);
    expect(session.selectedFile.value?.name).toBe("judgment.pdf");
    expect(session.editableForm.caseCitation).toBe("BGE 1");
    expect(session.editableForm.caseAbstract).toBe("Summary.");
    expect(session.editableForm.jurisdiction).toBe("Switzerland");
    expect(session.getFieldStatus("caseCitation")?.status).toBe("completed");
    expect(session.error.value).toBeNull();
  });

  it("resumes an unfinished draft and keeps its earlier results", async () => {
    getDraft.mockResolvedValue({
      data: {
        draftId: 13,
        status: "analyzing",
        fileName: "judgment.pdf",
        jurisdictionInfo: null,
        analyzerData: { case_citation: { case_citation: "BGE 2" } },
      },
    });
    script = [completed("abstract", { abstract: "Later summary." })];
    const session = useCaseAnalysisSession();

    await session.recover("13");

    expect(session.stage.value).toBe("analyzing");
    expect(session.editableForm.caseCitation).toBe("BGE 2");
    expect(session.editableForm.caseAbstract).toBe("Later summary.");
  });

  it("returns to upload with an error when a draft cannot be loaded", async () => {
    getDraft.mockResolvedValue({ error: { detail: "nope" } });
    const session = useCaseAnalysisSession();

    const recovered = await session.recover("99");

    expect(recovered).toBe(false);
    expect(session.stage.value).toBe("upload");
    expect(session.error.value).toBeTruthy();
  });

  it("returns every part of the run to the upload stage on reset", async () => {
    const session = startedSession();
    script = [completed("case_citation", { case_citation: "Smith v Jones" })];
    await session.analyze();
    session.error.value = "old";

    session.reset();

    expect(session.stage.value).toBe("upload");
    expect(session.error.value).toBeNull();
    expect(session.draftId.value).toBeNull();
    expect(session.editableForm.caseCitation).toBe("");
    expect(
      session.analysisSteps.value.every((step) => step.status === "pending"),
    ).toBe(true);
  });
});
