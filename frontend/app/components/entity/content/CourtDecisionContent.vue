<template>
  <div class="case">
    <header>
      <component :is="inDrawer ? 'h2' : 'h1'" class="case__title">{{
        data.displayTitle
      }}</component>
      <p v-if="byline" class="case__byline">{{ byline }}</p>
      <div class="case__actions">
        <PdfLink
          :pdf-field="data.officialSourcePdf"
          :record-id="String(data.coldId || '')"
          folder-name="court-decisions"
          label="Read judgment (PDF)"
        />
        <SourceExternalLink
          :source-url="data.officialSourceUrl"
          label="Official source"
        />
      </div>
    </header>

    <dl v-if="facts.length > 0" class="case__facts">
      <div v-for="fact in facts" :key="fact.label">
        <dt>
          {{ fact.label }}
          <InfoPopover v-if="fact.tooltip" :text="fact.tooltip" />
        </dt>
        <dd>{{ fact.value }}</dd>
      </div>
    </dl>

    <p v-if="!hasSummary" class="case__text">
      CoLD has no summary of this case yet.
    </p>

    <section v-if="text.issue">
      <div class="case__label">
        <component :is="labelTag">Choice of law issue</component>
        <InfoPopover
          v-if="tooltips.choiceOfLawIssue"
          :text="tooltips.choiceOfLawIssue"
        />
      </div>
      <p class="case__issue">{{ text.issue }}</p>
    </section>

    <section v-if="text.position" class="case__position">
      <div class="case__label">
        <component :is="labelTag">Court's position</component>
        <InfoPopover
          v-if="tooltips.courtSPosition"
          :text="tooltips.courtSPosition"
        />
      </div>
      <p>{{ text.position }}</p>
    </section>

    <RelatedQuestions
      :questions="data.relations.questions"
      :jurisdiction-code="jurisdiction?.coldId ?? undefined"
      :jurisdiction-name="jurisdiction?.name ?? undefined"
    />

    <RecordSection
      v-if="text.abstract"
      title="Abstract"
      :tooltip="tooltips.abstract"
    >
      <p class="case__text">{{ text.abstract }}</p>
    </RecordSection>

    <template v-if="!inDrawer">
      <RecordSection
        v-if="text.facts"
        title="Relevant facts"
        :tooltip="tooltips.relevantFacts"
      >
        <p class="case__text">{{ text.facts }}</p>
      </RecordSection>

      <RecordSection
        v-if="text.provisions"
        title="Text of the relevant legal provisions"
        :tooltip="tooltips.textOfTheRelevantLegalProvisions"
      >
        <QuotedText>{{ text.provisions }}</QuotedText>
      </RecordSection>

      <RecordSection
        v-if="text.quote || text.translatedQuote"
        title="Quote"
        :tooltip="tooltips.quote"
      >
        <template v-if="text.quote && text.translatedQuote" #note>
          <label class="case__translate">
            Show in English
            <USwitch v-model="showEnglishQuote" size="sm" />
          </label>
        </template>
        <QuotedText>{{ shownQuote }}</QuotedText>
      </RecordSection>

      <RecordSection v-if="text.fullText" title="Full text">
        <p class="case__text">{{ shownFullText }}</p>
        <ShowMoreLess
          v-if="text.fullText.length > FULL_TEXT_PREVIEW_LENGTH"
          v-model:is-expanded="showFullText"
        />
      </RecordSection>
    </template>

    <EntityRelations base-path="/court-decision" :data="data" />
  </div>
</template>

<script setup lang="ts">
import { computed, inject, ref } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RelatedQuestions from "@/components/entity/RelatedQuestions.vue";
import SourceExternalLink from "@/components/sources/SourceExternalLink.vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import ShowMoreLess from "@/components/ui/ShowMoreLess.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { tooltips } from "@/config/tooltips";
import type { CourtDecision } from "@/types/entities/court-decision";
import { formatDate } from "@/utils/format";
import { primaryJurisdictionAlpha3 } from "@/utils/jurisdictionParser";

const FULL_TEXT_PREVIEW_LENGTH = 400;
const REPEATED_BLANK_LINES = /(?:\r?\n[^\S\n]*){3,}/g;

const props = defineProps<{
  data: CourtDecision;
}>();

/** The side panel previews a case; its full page has the long texts. */
const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);
const labelTag = inDrawer ? "h3" : "h2";

const showEnglishQuote = ref(true);
const showFullText = ref(false);

const EMPTY_VALUES = new Set(["NA", "N/A"]);

function clean(value: string | null | undefined): string {
  const trimmed = value?.trim() ?? "";
  return EMPTY_VALUES.has(trimmed) ? "" : trimmed;
}

const text = computed(() => ({
  issue: clean(props.data.choiceOfLawIssue),
  position: clean(props.data.courtSPosition),
  abstract: clean(props.data.abstract),
  facts: clean(props.data.relevantFacts),
  provisions: clean(props.data.textOfTheRelevantLegalProvisions),
  quote: clean(props.data.quote),
  translatedQuote: clean(props.data.translatedExcerpt),
  fullText: clean(props.data.originalText).replace(
    REPEATED_BLANK_LINES,
    "\n\n",
  ),
}));

const hasSummary = computed(
  () => !!(text.value.issue || text.value.position || text.value.abstract),
);

const shownQuote = computed(() => {
  const { quote, translatedQuote } = text.value;
  return showEnglishQuote.value
    ? translatedQuote || quote
    : quote || translatedQuote;
});

const shownFullText = computed(() => {
  const { fullText } = text.value;
  return showFullText.value || fullText.length <= FULL_TEXT_PREVIEW_LENGTH
    ? fullText
    : `${fullText.slice(0, FULL_TEXT_PREVIEW_LENGTH)}…`;
});

const byline = computed(() =>
  [clean(props.data.instance), formatDate(props.data.dateOfJudgment)]
    .filter(Boolean)
    .join(", "),
);

const facts = computed(() => {
  const citation = clean(props.data.caseCitation);
  const { publicationDateIso, dateOfJudgment } = props.data;
  return [
    {
      label: "Suggested citation",
      value: citation === props.data.displayTitle ? "" : citation,
      tooltip: tooltips.caseCitation,
    },
    {
      label: "Published",
      value:
        publicationDateIso === dateOfJudgment
          ? ""
          : (formatDate(publicationDateIso) ?? ""),
      tooltip: tooltips.publicationDateIso,
    },
    {
      label: "PIL provisions",
      value: clean(props.data.pilProvisions),
      tooltip: tooltips.pilProvisions,
    },
  ].filter((fact) => fact.value);
});

/** The deciding country, or none when a case spans several without a primary. */
const jurisdiction = computed(() => {
  const { jurisdictions } = props.data.relations;
  if (jurisdictions.length === 1) return jurisdictions[0];
  const primary = primaryJurisdictionAlpha3(props.data);
  return jurisdictions.find(({ coldId }) => coldId === primary);
});
</script>

<style scoped>
.case {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 2rem;
  width: 100%;
}

.case__title {
  font-size: 1.5rem;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: -0.015em;
  overflow-wrap: anywhere;
}

.case__byline {
  margin-top: 0.25rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.case__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 1rem;
}

.case__actions:not(:has(a)) {
  display: none;
}

.case__facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 3rem;
  padding-top: 1.25rem;
  border-top: 1px solid var(--color-cold-gray);
  font-size: 0.875rem;
}

.case__facts dt,
.case__label {
  display: flex;
  align-items: center;
  font-size: 0.875rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.case__facts dd {
  font-weight: 500;
  white-space: pre-line;
}

.case__label {
  font-weight: 600;
}

.case__issue {
  margin-top: 0.25rem;
  font-size: 1.125rem;
  font-weight: 500;
  line-height: 1.45;
  white-space: pre-line;
  text-wrap: pretty;
}

.case__position {
  padding: 1rem 1.125rem;
  border-radius: 0.5rem;
  background: color-mix(
    in srgb,
    var(--color-label-court-decision) 8%,
    transparent
  );
}

.case__position p {
  margin-top: 0.25rem;
  line-height: 1.6;
  white-space: pre-line;
}

.case__text {
  font-size: var(--prose-size, 0.9375rem);
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: break-word;
}

.case__translate {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
}

@container (min-width: 36rem) {
  .case__title {
    font-size: 2.25rem;
  }

  .case > * {
    --prose-size: 1.0625rem;
  }

  .case__byline {
    font-size: 1.0625rem;
  }

  .case__issue {
    font-size: 1.4375rem;
    line-height: 1.38;
  }

  .case__position {
    padding: 1.25rem 1.5rem;
  }

  .case__position p {
    font-size: 1.0625rem;
  }
}
</style>
