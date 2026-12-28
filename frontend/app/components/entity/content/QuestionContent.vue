<template>
  <RecordLayout :title="data.question ?? ''" sentence>
    <template v-if="answer" #quick-look>
      <div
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
    </template>

    <AnswerDistribution
      v-if="!answer"
      :key="questionSuffix"
      :question-suffix="questionSuffix"
    />

    <RecordText v-if="answer && !isUnanswered && !hasSupport">
      CoLD records no explanation or source for this answer yet.
    </RecordText>

    <RecordSection v-if="explanation" title="More Information">
      <RecordText>{{ explanation }}</RecordText>
    </RecordSection>

    <RecordSection
      v-if="quote"
      title="OUP Book Quote"
      :tooltip="tooltips.oupBookQuote"
    >
      <QuotedText>{{ quote }}</QuotedText>
    </RecordSection>

    <EntityRelations base-path="/question" :data="data" />

    <AnswerDistribution
      v-if="inDrawer && answer"
      :key="questionSuffix"
      :question-suffix="questionSuffix"
      :answer="data.answer ?? undefined"
    />
  </RecordLayout>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordLayout from "@/components/entity/RecordLayout.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordText from "@/components/entity/RecordText.vue";
import AnswerDistribution from "@/components/jurisdiction/AnswerDistribution.vue";
import InfoPopover from "@/components/ui/InfoPopover.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import { processAnswerText } from "@/composables/useAnswers";
import { useDrawerList } from "@/composables/useDrawerList";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import {
  questionSuffixOf,
  useQuestionJurisdictions,
} from "@/composables/useQuestionJurisdictions";
import { tooltips } from "@/config/tooltips";
import type { Question } from "@/types/entities/question";
import { UNANSWERED } from "@/utils/answerComparison";
import { cleanValue } from "@/utils/recordRows";
import { toRelationSections } from "@/utils/relationSections";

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
  const group = groups?.get(props.data.answer ?? "");
  const country = jurisdiction.value?.coldId;
  if (!groups || !country || !group?.some(({ code }) => code === country))
    return "";
  const same = group.length;
  const total = [...groups.values()].reduce((sum, all) => sum + all.length, 0);
  return same === 1
    ? `The only one of ${total} jurisdictions with this answer`
    : `Same answer in ${same} of ${total} jurisdictions`;
});

const hasSupport = computed(
  () =>
    !!(explanation.value || quote.value) ||
    toRelationSections("/question", props.data.relations).some(
      ({ key }) => key !== "jurisdictions",
    ),
);
</script>

<style scoped>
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
  font-size: var(--small-size);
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
  font-size: 1.125rem;
  line-height: 1.4;
  letter-spacing: normal;
}

@container (min-width: 36rem) {
  .question__answer {
    padding: 1.25rem 1.5rem;
  }
}
</style>
