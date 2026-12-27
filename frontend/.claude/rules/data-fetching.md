---
paths: ["app/composables/**/*.ts"]
---

Data fetching uses TanStack Query (`@tanstack/vue-query`) via typed composables:

- `useRecordDetails(table, id, process?)` — single record by table name and ID
- `useFullTable(table, filters?)` — paginated table data with typed filters
- Entity-specific composables are convenience wrappers (e.g., `useCourtDecision(id)`)

Retries are disabled in dev mode for faster feedback.

The API client returns the parsed response body as `error`, not an `Error`. Throw it through
`toApiError(error, "Fallback message")` from `@/utils/apiError`, so the page can show the backend's
message.
