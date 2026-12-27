<template>
  <RecordLayout :title="data.displayTitle" :byline="byline" :facts="facts">
    <template #actions>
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
    </template>

    <RecordText v-if="!hasSummary">
      CoLD has no summary of this case yet.
    </RecordText>
    <UAlert
      v-else-if="data.unreviewedAiSummary"
      icon="i-material-symbols:info-outline"
      color="warning"
      variant="subtle"
      title="AI-generated summary, not reviewed by a person"
      description="AI wrote the summary of this case and picked its quote and provisions from the judgment. They may contain errors, so check them against the judgment before relying on them."
      :ui="{ title: 'text-cold-night', description: 'text-cold-night' }"
    />

    <RecordSection
      v-if="text.issue"
      title="Choice of Law Issue"
      :tooltip="tooltips.choiceOfLawIssue"
    >
      <RecordText>{{ text.issue }}</RecordText>
    </RecordSection>

    <RecordSection
      v-if="text.position"
      title="Court's Position"
      :tooltip="tooltips.courtSPosition"
    >
      <RecordText class="case__position">{{ text.position }}</RecordText>
    </RecordSection>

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
      <RecordText>{{ text.abstract }}</RecordText>
    </RecordSection>

    <template v-if="!inDrawer">
      <RecordSection
        v-if="text.facts"
        title="Relevant Facts"
        :tooltip="tooltips.relevantFacts"
      >
        <RecordText>{{ text.facts }}</RecordText>
      </RecordSection>

      <RecordSection
        v-if="text.provisions"
        title="Text of the Relevant Legal Provisions"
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

      <RecordSection v-if="text.fullText" title="Full Text">
        <RecordText>{{ shownFullText }}</RecordText>
        <ShowMoreLess
          v-if="text.fullText.length > FULL_TEXT_PREVIEW_LENGTH"
          v-model:is-expanded="showFullText"
        />
      </RecordSection>
    </template>

    <EntityRelations base-path="/court-decision" :data="data" />
  </RecordLayout>
</template>

<script setup lang="ts">
import { computed, inject, ref } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordLayout from "@/components/entity/RecordLayout.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordText from "@/components/entity/RecordText.vue";
import RelatedQuestions from "@/components/entity/RelatedQuestions.vue";
import SourceExternalLink from "@/components/sources/SourceExternalLink.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import ShowMoreLess from "@/components/ui/ShowMoreLess.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { tooltips } from "@/config/tooltips";
import type { CourtDecision } from "@/types/entities/court-decision";
import { primaryJurisdictionAlpha3 } from "@/utils/jurisdictionParser";
import { fieldText } from "@/utils/recordFields";
import { cleanValue } from "@/utils/recordRows";

const FULL_TEXT_PREVIEW_LENGTH = 400;
const REPEATED_BLANK_LINES = /(?:\r?\n[^\S\n]*){3,}/g;

const props = defineProps<{
  data: CourtDecision;
}>();

/** The side panel previews a case; its full page has the long texts. */
const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const showEnglishQuote = ref(true);
const showFullText = ref(false);

const text = computed(() => ({
  issue: cleanValue(props.data.choiceOfLawIssue),
  position: cleanValue(props.data.courtSPosition),
  abstract: cleanValue(props.data.abstract),
  facts: cleanValue(props.data.relevantFacts),
  provisions: cleanValue(props.data.textOfTheRelevantLegalProvisions),
  quote: cleanValue(props.data.quote),
  translatedQuote: cleanValue(props.data.translatedExcerpt),
  fullText: cleanValue(props.data.originalText).replace(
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
  [cleanValue(props.data.instance), fieldText(props.data, "dateOfJudgment")]
    .filter(Boolean)
    .join(", "),
);

const facts = computed(() => {
  const citation = cleanValue(props.data.caseCitation);
  const { publicationDateIso, dateOfJudgment } = props.data;
  return [
    {
      key: "citation",
      label: "Suggested citation",
      value: citation === props.data.displayTitle ? "" : citation,
      tooltip: tooltips.caseCitation,
    },
    {
      key: "published",
      label: "Published",
      value:
        publicationDateIso === dateOfJudgment
          ? ""
          : fieldText(props.data, "publicationDateIso"),
      tooltip: tooltips.publicationDateIso,
    },
    {
      key: "pilProvisions",
      label: "PIL provisions",
      value: cleanValue(props.data.pilProvisions),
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
.case__position {
  max-width: none;
  padding: 1rem 1.125rem;
  border-radius: 0.5rem;
  background: color-mix(
    in srgb,
    var(--color-label-court-decision) 8%,
    transparent
  );
}

.case__translate {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
}

@container (min-width: 36rem) {
  .case__position {
    padding: 1.25rem 1.5rem;
  }
}
</style>
