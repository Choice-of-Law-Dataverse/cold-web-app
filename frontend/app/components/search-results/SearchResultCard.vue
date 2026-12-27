<template>
  <article
    ref="card"
    data-record-entry
    class="result"
    :class="[typeColorClass, { 'result--current': isCurrent }]"
  >
    <div class="result__body">
      <div class="result__main">
        <p class="result__kind">
          <RecordKind :type="type" :jurisdictions="jurisdictions" />
        </p>
        <h2 class="result__title">
          <a
            :href="href"
            :aria-current="isCurrent ? 'true' : undefined"
            data-record-title
            @click="open"
            >{{ title }}</a
          >
        </h2>
        <p v-if="byline || isOpenAccess" class="result__byline">
          {{ byline }}
          <img
            v-if="isOpenAccess"
            :src="OPEN_ACCESS_LOGO"
            alt="Open access"
            class="result__open-access"
          />
        </p>
        <p
          v-if="answer"
          class="result__answer"
          :class="{ 'result__answer--none': UNANSWERED.has(answer) }"
        >
          {{ answer }}
        </p>
        <p v-if="text" class="result__text">{{ text }}</p>
        <p v-if="text && isUnreviewedAiText" class="result__ai-note">
          Written by AI, not reviewed by a person
        </p>
      </div>

      <div class="result__aside">
        <PdfLink
          v-if="searchCard?.pdf"
          :pdf-field="pdfField"
          :record-id="coldId"
          :folder-name="searchCard.pdf.folderName"
        />
        <div
          v-if="themes.length > 0"
          class="result__themes"
          role="group"
          aria-label="Themes"
        >
          <SchipTheme
            v-for="theme in themes"
            :key="theme"
            :to="themeSearchPath(theme)"
            compact
          >
            {{ theme }}
          </SchipTheme>
        </div>
      </div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import RecordKind from "@/components/entity/RecordKind.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import SchipTheme from "@/components/ui/SchipTheme.vue";
import { processAnswerText } from "@/composables/useAnswers";
import { useEntityDrawer } from "@/composables/useEntityDrawer";
import { useOpenRecord } from "@/composables/useOpenRecord";
import { UNANSWERED } from "@/composables/useQuestionJurisdictions";
import { themeSearchPath, useRecordTags } from "@/composables/useRecordTags";
import { ASSET_BASE_URL } from "@/config/assets";
import {
  getBasePathForTable,
  getEntityConfig,
  getTypeColorClass,
} from "@/config/entityRegistry";
import { searchResultField, type AnySearchResult } from "@/types/search";
import { extractYear } from "@/utils/format";
import { fieldText, recordTitle } from "@/utils/recordFields";

const OPEN_ACCESS_LOGO = `${ASSET_BASE_URL}/Open_Access_logo_PLoS_transparent.svg`;

/**
 * One search result, set like the record it opens: kind, title and byline, then
 * the text that helps to judge it, with its document and themes beside it. What
 * each kind of record shows is chosen in the registry's `searchCard`.
 */
const props = defineProps<{
  result: AnySearchResult;
}>();

const card = ref<HTMLElement | null>(null);
const { openDrawer } = useEntityDrawer();
const { isOpenRecord } = useOpenRecord();

const table = computed(() => String(props.result.sourceTable ?? ""));
const basePath = computed(() => getBasePathForTable(table.value) ?? "");
const config = computed(() => getEntityConfig(basePath.value));
const searchCard = computed(() => config.value?.searchCard);
const typeColorClass = computed(() => getTypeColorClass(basePath.value));

const coldId = computed(() => String(props.result.id ?? ""));
const href = computed(() => `${basePath.value}/${coldId.value}`);

const data = computed<AnySearchResult>(
  () => searchCard.value?.processData?.(props.result) ?? props.result,
);

const { type, jurisdictions, themes } = useRecordTags(() => ({
  data: data.value,
  cardType: table.value,
}));

const title = computed(
  () =>
    searchCard.value?.title?.(data.value) ||
    recordTitle(basePath.value, data.value),
);

const byline = computed(() =>
  (searchCard.value?.byline ?? [])
    .map(({ key, format }) => {
      const value = fieldText(data.value, key);
      return format === "year" && value
        ? extractYear(String(searchResultField(data.value, key)))
        : value;
    })
    .filter((value) => value && value !== title.value)
    .join(", "),
);

const answer = computed(() => {
  const key = searchCard.value?.answer;
  return key ? processAnswerText(fieldText(data.value, key)) : "";
});

const text = computed(
  () =>
    (searchCard.value?.text ?? [])
      .map((key) => fieldText(data.value, key))
      .find(Boolean) ?? "",
);

const isUnreviewedAiText = computed(() => {
  const key = searchCard.value?.unreviewedAiText;
  return !!key && searchResultField(data.value, key) === true;
});

const isOpenAccess = computed(() => {
  const value = searchResultField(data.value, "openAccess");
  return typeof value === "string" && value.trim().toLowerCase() === "true";
});

const pdfField = computed(() =>
  searchCard.value?.pdf?.sourceFields
    .map((key) => searchResultField(data.value, key))
    .find(Boolean),
);

const isCurrent = computed(() => isOpenRecord(basePath.value, coldId.value));

function open(event: MouseEvent) {
  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
  if (!config.value) return;
  event.preventDefault();
  return openDrawer(coldId.value, config.value.table, basePath.value, {
    forceDrawer: config.value.hasDetailPage === false,
    source: card.value,
  });
}
</script>

<style scoped>
.result {
  position: relative;
  container-type: inline-size;
  border-radius: 0.5rem;
  background: white;
  transition: box-shadow 0.2s ease;
}

.result:hover {
  box-shadow: 0 4px 12px rgb(0 0 0 / 0.08);
}

.result--current {
  background: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 6%,
    white
  );
}

.result__body {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  padding: 1rem;
}

.result__main {
  min-width: 0;
}

.result__kind {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.8125rem;
}

.result__title {
  margin-top: 0.375rem;
  max-width: 44rem;
  font-size: 1.125rem;
  font-weight: 600;
  line-height: 1.4;
  overflow-wrap: anywhere;
  text-wrap: pretty;
}

/*
 * The whole card opens the record: the title's link covers it, which needs the
 * link itself unpositioned (links are `relative` site-wide). Links inside the
 * card stay above this layer.
 */
.result__title a {
  position: static;
}

.result__title a:hover {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.result__title a::after {
  content: "";
  position: absolute;
  inset: 0;
  border-radius: 0.5rem;
}

.result__title a:focus-visible {
  outline: none;
}

.result__title a:focus-visible::after {
  outline: 2px solid var(--color-cold-purple);
}

.result__kind :deep(a),
.result__aside :deep(a) {
  position: relative;
  z-index: 1;
}

.result__byline {
  margin-top: 0.125rem;
  max-width: 44rem;
  font-size: 0.9375rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.result__open-access {
  display: inline-block;
  width: 0.625rem;
  margin-left: 0.25rem;
}

.result__answer {
  margin-top: 0.5rem;
  max-width: 44rem;
  font-size: 0.9375rem;
  font-weight: 600;
}

.result__answer--none {
  font-weight: 400;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.result__text {
  display: -webkit-box;
  margin-top: 0.5rem;
  max-width: 44rem;
  overflow: hidden;
  font-size: 0.9375rem;
  line-height: 1.6;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
}

.result__ai-note {
  margin-top: 0.25rem;
  font-size: 0.8125rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.result__answer + .result__text {
  margin-top: 0.125rem;
}

.result__aside {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}

.result__aside:not(:has(a)) {
  display: none;
}

.result__themes {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

/* As on a record, a card wide enough has the short facts beside the text */
@container (min-width: 50rem) {
  .result__body {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 15rem;
    column-gap: 3rem;
    padding: 1.25rem 1.5rem;
  }

  .result__aside {
    flex-direction: column;
    flex-wrap: nowrap;
    align-items: flex-start;
  }
}
</style>
