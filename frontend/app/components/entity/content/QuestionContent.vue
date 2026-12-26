<template>
  <div class="question">
    <component :is="inDrawer ? 'h2' : 'h1'" class="question__title">{{
      data.question
    }}</component>

    <div
      v-if="answer"
      class="question__answer"
      :class="{ 'question__answer--missing': isUnanswered }"
    >
      <p v-if="jurisdiction?.name" class="question__context">
        Answer for
        <a
          :href="`/jurisdiction/${jurisdiction.coldId}`"
          @click="openJurisdiction($event, jurisdiction.coldId ?? '')"
          >{{ jurisdiction.name }}</a
        >
        <InfoPopover v-if="tooltips.answer" :text="tooltips.answer" />
      </p>
      <p
        class="question__value"
        :class="{
          'question__value--long':
            isUnanswered || answer.length > SHORT_ANSWER_LENGTH,
        }"
      >
        {{ answer }}
      </p>
      <p v-if="agreement" class="question__context">{{ agreement }}</p>
    </div>

    <AnswerDistribution
      v-if="!answer"
      :key="questionSuffix"
      :question-suffix="questionSuffix"
    />

    <p v-if="answer && !isUnanswered && !hasSupport" class="question__text">
      CoLD records no explanation or source for this answer yet.
    </p>

    <RecordSection v-if="explanation" title="More information">
      <p class="question__text">{{ explanation }}</p>
    </RecordSection>

    <RecordSection
      v-if="quote"
      title="OUP book quote"
      :tooltip="tooltips.oupBookQuote"
    >
      <QuotedText>{{ quote }}</QuotedText>
    </RecordSection>

    <RecordSection
      v-for="section in sources"
      :key="section.basePath"
      :title="section.title"
      :base-path="section.basePath"
      :tooltip="section.tooltip"
    >
      <RecordRows
        :rows="section.rows"
        :base-path="section.basePath"
        :label="section.label"
        :limit="inDrawer ? 5 : 8"
      >
        <template #after-row="{ row }">
          <RecordSubLinks
            v-if="legalBasis.provisionsByInstrument.has(row.id)"
            :items="legalBasis.provisionsByInstrument.get(row.id) ?? []"
            base-path="/domestic-legal-provision"
            label="articles"
          />
        </template>
      </RecordRows>
    </RecordSection>

    <EntityRelations base-path="/question" :data="data" />

    <AnswerDistribution
      v-if="inDrawer && answer"
      :key="questionSuffix"
      :question-suffix="questionSuffix"
      :answer="data.answer ?? undefined"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordRows from "@/components/entity/RecordRows.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordSubLinks from "@/components/entity/RecordSubLinks.vue";
import AnswerDistribution from "@/components/jurisdiction/AnswerDistribution.vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import { processAnswerText } from "@/composables/useAnswers";
import { useDrawerList } from "@/composables/useDrawerList";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import {
  questionSuffixOf,
  UNANSWERED,
  useQuestionJurisdictions,
} from "@/composables/useQuestionJurisdictions";
import { tooltips } from "@/config/tooltips";
import type { Question } from "@/types/entities/question";
import {
  cleanValue,
  toCourtDecisionRows,
  toLegalBasis,
} from "@/utils/recordRows";

const SHORT_ANSWER_LENGTH = 24;

const props = defineProps<{
  data: Question;
}>();

/** The page compares jurisdictions in a card of its own. */
const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const answer = computed(() => processAnswerText(cleanValue(props.data.answer)));
const isUnanswered = computed(() => UNANSWERED.has(answer.value));
const explanation = computed(() => cleanValue(props.data.moreInformation));
const quote = computed(() => cleanValue(props.data.oupBookQuote));

const jurisdiction = computed(() => props.data.relations.jurisdictions[0]);
const { open: openJurisdiction } = useDrawerList(
  "/jurisdiction",
  "jurisdictions",
  () => [jurisdiction.value?.coldId ?? ""],
);

const questionSuffix = computed(() =>
  questionSuffixOf(props.data.coldId ?? ""),
);
const { data: comparison } = useQuestionJurisdictions(questionSuffix);

const agreement = computed(() => {
  const groups = comparison.value?.answerGroups;
  const same = groups?.get(props.data.answer ?? "")?.length;
  if (!groups || !same) return "";
  const total = [...groups.values()].reduce((sum, all) => sum + all.length, 0);
  return same === 1
    ? `The only one of ${total} jurisdictions with this answer`
    : `Same answer in ${same} of ${total} jurisdictions`;
});

const legalBasis = computed(() => toLegalBasis(props.data.relations));

const sources = computed(() =>
  [
    {
      title: "Domestic instruments",
      label: "domestic instruments",
      basePath: "/domestic-instrument",
      rows: legalBasis.value.instruments,
    },
    {
      title: "Domestic legal provisions",
      label: "domestic legal provisions",
      tooltip: tooltips.domesticLegalProvisions,
      basePath: "/domestic-legal-provision",
      rows: legalBasis.value.looseProvisions,
    },
    {
      title: "Court decisions",
      label: "court decisions",
      tooltip: tooltips.courtDecisionsId,
      basePath: "/court-decision",
      rows: toCourtDecisionRows(props.data.relations.courtDecisions),
    },
  ].filter((section) => section.rows.length > 0),
);

const hasSupport = computed(
  () => !!(explanation.value || quote.value) || sources.value.length > 0,
);
</script>

<style scoped>
.question {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 1.75rem;
  width: 100%;
}

.question__title {
  font-size: 1.125rem;
  font-weight: 600;
  line-height: 1.4;
  text-wrap: pretty;
}

.question__answer {
  padding: 1rem 1.125rem;
  border-radius: 0.5rem;
  background: color-mix(in srgb, var(--color-label-question) 8%, transparent);
}

.question__answer--missing {
  background: color-mix(in srgb, var(--color-cold-night) 4%, white);
}

.question__context {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.875rem;
  color: color-mix(in srgb, var(--color-cold-night) 75%, white);
}

.question__context a {
  font-weight: 500;
  color: var(--color-label-question);
}

.question__context a:hover {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.question__value {
  margin-block: 0.125rem 0.25rem;
  font-size: 2.25rem;
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: -0.015em;
  overflow-wrap: break-word;
}

.question__value--long {
  margin-block: 0.25rem 0.5rem;
  font-size: 1.25rem;
  line-height: 1.4;
  letter-spacing: normal;
}

.question__text {
  max-width: 38em;
  font-size: var(--prose-size, 0.9375rem);
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: break-word;
}

@container (min-width: 36rem) {
  .question > * {
    --prose-size: 1.0625rem;
  }

  .question__title {
    font-size: 1.75rem;
    line-height: 1.3;
    letter-spacing: -0.01em;
  }

  .question__answer {
    padding: 1.25rem 1.5rem;
  }
}
</style>
