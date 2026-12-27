Nuxt 4 frontend (Vue, TypeScript, TailwindCSS, Nuxt UI 4). Light mode only — never add dark-mode
styles.

## Gotchas

- Only Vue/Nuxt built-ins (`ref`, `computed`, `useRoute`, …) are auto-imported. Import custom
  composables, utils and third-party libraries explicitly.
- Type checking is disabled in `nuxt.config`, so the dev server and build do not catch type errors.
  Run `pnpm run typecheck`.
- `app/types/api-schema.d.ts` and `app/types/openapi.json` are generated. Never edit them; run
  `pnpm run generate:api` instead.
- No `console.log` in production code.

## Common Tasks

- **New detail page**: add `pages/[entity]/[coldId].vue` (detail routes read `route.params.coldId`)
  around `RecordPage`, add the entity type in `types/entities/`, and register it in `types/api.ts` and
  `config/entityRegistry.ts`. The registry's `collection`, `feedbackType` and page flags must match
  the page files; `config/entityRegistry.consistency.test.ts` fails when they disagree. Describe the
  entity for AI assistants in `config/entryTypes.ts`.
- **Change what records show**: every record page and the side panel share one layout. Fields and
  related records are chosen in `config/entityRegistry.ts` (`record`, `RELATION_RENDERERS`), type
  sizes, spacing and the quick look beside the text in `components/entity/RecordLayout.vue`, the
  details in lists of related records in `utils/relationSections.ts`, and the page width and docked
  panel in `assets/styles.css`.
- **Change what search results show**: `searchCard` in `config/entityRegistry.ts` chooses the byline,
  answer, text and PDF of each kind; `components/search-results/SearchResultCard.vue` lays them out.
- **New composable**: `composables/useFeatureName.ts`.
- **New component**: under `components/`, grouped by feature.

## Common Issues

- **Import errors after a pull**: run `pnpm install`, which also runs `nuxt prepare`.
- **Type errors in `api-schema.d.ts`**: run `pnpm run generate:api`.
