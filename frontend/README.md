# Frontend — Nuxt 4 Application

Nuxt 4 frontend for the [Choice of Law Dataverse](https://cold.global), built with Vue.js, TypeScript, TailwindCSS, and Nuxt UI 4.

> **For AI coding agents**: See [AGENTS.md](AGENTS.md) for agent-specific instructions.

## Prerequisites

- **Node.js v24.22.1** (pinned in `.nvmrc`)
- **pnpm 12.15.0** (pinned in `packageManager`)

## Setup

```bash
pnpm install
```

## Development

```bash
pnpm run dev      # http://localhost:3000
```

## Production

```bash
pnpm run build    # Build for production
pnpm run preview  # Preview production build
```

## Before Committing

The root `pre-commit` hook formats and lints your staged files, so you do not need to. Type check
and test before every commit:

```bash
pnpm run typecheck     # vue-tsc
pnpm run test:run      # Vitest
```

Before pushing, run `pnpm run check:ci`, the read-only suite CI enforces.

Other commands:

```bash
pnpm run check         # Prettier, ESLint --fix, vue-tsc, Vitest — rewrites every file
pnpm run format        # Fix formatting
pnpm run lint:fix      # Fix lint issues
pnpm run build         # Verify build works
```

## API Type Generation

Types are generated from the backend's OpenAPI schema for end-to-end type safety:

```bash
pnpm run generate:api
```

This exports the backend's OpenAPI schema and generates `app/types/api-schema.d.ts`. Requires the backend Python environment. See [AGENTS.md](AGENTS.md) for details.

## Architecture

### Data Flow

1. Detail pages use `[coldId]` route params (e.g., `/court-decision/CD-CHE-42`)
2. Data is fetched via typed composables (`useRecordDetails`, `useFullTable`) backed by TanStack Query
3. Types flow end-to-end: backend Pydantic models → OpenAPI schema → generated TypeScript types → Vue components

### Key Directories

| Directory             | Purpose                                              |
| --------------------- | ---------------------------------------------------- |
| `app/pages/`          | File-based routing (`[coldId].vue` for detail pages) |
| `app/components/`     | Vue components organized by feature                  |
| `app/composables/`    | Shared logic (`useX.ts` pattern)                     |
| `app/types/`          | TypeScript types including generated API schema      |
| `app/types/entities/` | Per-entity types with processor functions            |
| `app/config/`         | Labels, tooltips, navigation, card configs           |
| `app/utils/`          | Pure utility functions                               |
| `content/`            | Markdown content rendered via Nuxt Content           |

## Agent Discovery

The app publishes its machine-readable entry points itself: the MCP server at `/mcp` with its Server
Card at `/mcp/server-card`, the Agent Skills index at `/.well-known/agent-skills/index.json`, the AI
catalog at `/.well-known/ai-catalog.json`, and a Markdown version of every page at the page's path
plus `.md`. Two parts depend on settings in the Cloudflare zone for `cold.global`.

### Publishing a Skill Update

Keep each release in `server/assets/agent-skills/<sha256>/<name>/SKILL.md`. Copy the skill into a
new directory when updating it, use the file's lowercase SHA-256 hex digest as the directory name,
and update its entry in `AGENT_SKILLS` in `server/utils/agentSkills.ts`. The tests verify every
version against its directory name.

The index is cached for an hour. Keep old versions bundled for at least an hour after the last
server using the old index leaves service. A client that receives a cached index must still be
able to fetch the exact bytes it lists. The unversioned URL serves the current release.

### Markdown for `Accept: text/markdown`

The rewrite matches a single `Accept` header whose entire value is `text/markdown`, ignoring case.
Requests with multiple headers, media lists, or parameters keep the HTML page. This includes
`Accept: text/html, text/markdown;q=0` and `Accept: text/html, text/markdown;q=0.5`. Clients that
send a preference list can request the `.md` URL directly.

The rewrite gives Markdown its own cache entry. The zone ignores `Vary` and origin cache lifetimes,
so serving both formats at the same origin URL could show a cached Markdown response to browsers.

- **When incoming requests match**:

  ```
  http.host eq "cold.global"
  and http.request.method in {"GET" "HEAD"}
  and len(http.request.headers["accept"]) eq 1
  and lower(http.request.headers["accept"][0]) eq "text/markdown"
  and not ends_with(http.request.uri.path, ".md")
  and not http.request.uri.path eq "/mcp"
  and not starts_with(http.request.uri.path, "/mcp/")
  and not starts_with(http.request.uri.path, "/api/")
  and not starts_with(http.request.uri.path, "/auth/")
  and not starts_with(http.request.uri.path, "/.well-known/")
  and not starts_with(http.request.uri.path, "/_")
  ```

- **Rewrite path to** (dynamic): `concat(http.request.uri.path, ".md")`
- **Query**: preserve

### DNS for AI Discovery (DNS-AID)

These records let agents find the MCP server and the AI catalog through DNS. `mcp.cold.global` only
names the agent and needs no address record, because its target is `cold.global`.

```dns
mcp.cold.global.             3600 IN SVCB 1 cold.global. alpn="h2,h3"
mcp.cold.global.             3600 IN TXT  "proto=mcp" "path=/mcp"
_mcp._agents.cold.global.    3600 IN SVCB 0 mcp.cold.global.
_index._agents.cold.global.  3600 IN SVCB 1 cold.global. alpn="h2,h3"
_index._agents.cold.global.  3600 IN TXT  "well-known=ai-catalog.json"
```

The TXT records carry the parameters that the
[DNS-AID draft](https://datatracker.ietf.org/doc/draft-mozleywilliams-dawn-dnsaid/) adds to SVCB. They
have no assigned key numbers yet, and the draft names TXT as the fallback until they do. Move them
into the SVCB records once DNS providers accept them by name.

## Code Standards

- **TypeScript only**: `.ts` and `.vue` with `<script setup lang="ts">`, never `.js`
- **Composition API**: Vue Composition API with composables
- **No barrel files**: Import directly from specific modules
- **Conventional commits**: `type(scope): description`

See [AGENTS.md](AGENTS.md) for detailed coding conventions.

## Docker (Production Only)

Docker is only used for production deployment. Local development should use pnpm directly.

```bash
docker build -t cold-nuxt-frontend .
docker run -p 3000:3000 cold-nuxt-frontend
```
