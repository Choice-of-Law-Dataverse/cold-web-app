/** A failed backend call, carrying the reason the backend gave when it gave one. */
export class ApiError extends Error {
  readonly detail: string | undefined;
  readonly statusCode: number | undefined;

  constructor(
    message: string,
    options: { cause?: unknown; detail?: string; statusCode?: number } = {},
  ) {
    super(message, { cause: options.cause });
    this.name = "ApiError";
    this.detail = options.detail;
    this.statusCode = options.statusCode;
  }
}

/**
 * Converts the `error` of an `openapi-fetch` result into something to throw.
 *
 * `openapi-fetch` returns the parsed response body, not an `Error`. Thrown as
 * is, it fails every `instanceof Error` check and the backend's `detail` never
 * reaches the user.
 */
export function toApiError(
  error: unknown,
  fallbackMessage: string,
  statusCode?: number,
): Error {
  if (error instanceof Error) return error;
  const body =
    typeof error === "object" && error !== null
      ? (error as { detail?: unknown })
      : {};
  const detail = typeof body.detail === "string" ? body.detail : undefined;
  return new ApiError(detail || fallbackMessage, {
    cause: error,
    detail,
    statusCode,
  });
}
