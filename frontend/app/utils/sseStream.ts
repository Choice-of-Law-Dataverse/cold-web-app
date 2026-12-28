import { ApiError, toApiError } from "@/utils/apiError";

export type SSEEventStatus = "pending" | "in_progress" | "completed" | "error";

export interface SSEEvent<T = Record<string, unknown>> {
  step: string;
  status: SSEEventStatus;
  data?: T;
  error?: string;
  code?: string;
  terminal?: boolean;
}

export interface SSEStreamOptions<T> {
  url: string;
  method?: "GET" | "POST";
  body?: unknown;
  onEvent?: (event: SSEEvent<T>) => void;
  onStepComplete?: (step: string, data?: T) => void;
  onError?: (error: string) => void;
}

export interface SSEStreamResult<T> {
  completedSteps: Set<string>;
  lastEvent: SSEEvent<T> | null;
}

/**
 * Streams SSE events from an endpoint. A terminal error event, or any error thrown
 * by a handler, rejects the returned promise; malformed lines are skipped. A
 * refused request rejects with the reason the backend gave.
 */
export async function streamSSE<T = Record<string, unknown>>(
  options: SSEStreamOptions<T>,
): Promise<SSEStreamResult<T>> {
  const {
    url,
    method = "POST",
    body,
    onEvent,
    onStepComplete,
    onError,
  } = options;
  const completedSteps = new Set<string>();
  let lastEvent: SSEEvent<T> | null = null;

  const response = await fetch(url, {
    method,
    headers: {
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const reason: unknown = await response.json().catch(() => undefined);
    throw toApiError(reason, "Request failed", response.status);
  }

  const reader = response.body?.getReader();
  const decoder = new TextDecoder();

  if (!reader) {
    throw new Error("No response body");
  }

  let buffer = "";

  function processEvent(event: SSEEvent<T>) {
    lastEvent = event;

    if (event.step === "heartbeat") return;

    onEvent?.(event);

    if (event.status === "error" && event.terminal !== false) {
      const errorMsg = event.error || "Operation failed";
      onError?.(errorMsg);
      throw new ApiError(errorMsg, { code: event.code });
    }

    if (event.status === "completed" && !completedSteps.has(event.step)) {
      completedSteps.add(event.step);
      onStepComplete?.(event.step, event.data);
    }
  }

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n");
    buffer = parts.pop() ?? "";

    for (const line of parts) {
      if (!line.startsWith("data: ")) continue;
      let event: SSEEvent<T>;
      try {
        event = JSON.parse(line.slice(6)) as SSEEvent<T>;
      } catch {
        continue;
      }
      processEvent(event);
    }
  }

  return { completedSteps, lastEvent };
}
