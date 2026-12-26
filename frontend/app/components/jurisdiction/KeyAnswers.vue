<template>
  <RecordSection
    v-if="isLoading || rows.length > 0"
    title="Key Answers"
    base-path="/question"
  >
    <div v-if="isLoading" class="key-answers" aria-busy="true">
      <USkeleton
        v-for="id in KEY_QUESTION_IDS"
        :key="id"
        class="my-3.5 h-6 w-full"
      />
    </div>
    <ul v-else class="key-answers">
      <li v-for="row in rows" :key="row.id">
        <a
          :href="`/question/${row.id}`"
          class="key-answers__row"
          :aria-current="isCurrent(row.id) ? 'true' : undefined"
          @click="open($event, row.id)"
        >
          <span class="key-answers__question">{{ row.question }}</span>
          <strong class="key-answers__answer">{{ row.answer }}</strong>
        </a>
      </li>
    </ul>
  </RecordSection>
</template>

<script setup lang="ts">
import { computed } from "vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import {
  processAnswerText,
  useAnswersByJurisdictions,
} from "@/composables/useAnswers";
import { useDrawerList } from "@/composables/useDrawerList";
import { useQuestions } from "@/composables/useFullTable";
import { UNANSWERED } from "@/composables/useQuestionJurisdictions";
import { KEY_QUESTION_IDS } from "@/config/keyQuestions";

const NON_ANSWERS = new Set([
  "Not applicable",
  "Jurisdiction does not cover this question",
  ...UNANSWERED,
]);

const props = defineProps<{
  /** Alpha-3 code of the country */
  jurisdictionCode: string;
}>();

const { data: questions, isLoading: questionsLoading } = useQuestions();
const { data: answers, isLoading: answersLoading } = useAnswersByJurisdictions(
  computed(() => [props.jurisdictionCode]),
);

const isLoading = computed(
  () => questionsLoading.value || answersLoading.value,
);

const rows = computed(() => {
  const countryAnswers = answers.value.get(props.jurisdictionCode);
  return KEY_QUESTION_IDS.flatMap((id) => {
    const question = questions.value?.find((item) => item.id === id)?.question;
    const answer = countryAnswers?.get(id);
    if (!question || !answer || NON_ANSWERS.has(answer)) return [];
    return {
      id: `${props.jurisdictionCode}_${id}`,
      question,
      answer: processAnswerText(answer),
    };
  });
});

const { isCurrent, open } = useDrawerList("/question", "key questions", () =>
  rows.value.map((row) => row.id),
);
</script>

<style scoped>
.key-answers {
  padding: 0.375rem 1.125rem;
  border-radius: 0.5rem;
  background: color-mix(in srgb, var(--color-label-question) 6%, white);
}

.key-answers li + li {
  border-top: 1px solid
    color-mix(in srgb, var(--color-label-question) 14%, transparent);
}

.key-answers__row {
  display: flex;
  flex-direction: column-reverse;
  gap: 0.125rem;
  padding-block: 0.75rem;
  color: var(--color-cold-night);
}

.key-answers__question {
  font-size: var(--small-size);
  line-height: 1.5;
}

.key-answers__answer {
  font-size: var(--prose-size);
  font-weight: 600;
  line-height: 1.5;
}

.key-answers__row:hover .key-answers__question,
.key-answers__row[aria-current] {
  color: var(--color-label-question);
}

@container (min-width: 28rem) {
  .key-answers__row {
    display: grid;
    grid-template-columns: 6.5rem minmax(0, 1fr);
    gap: 1.25rem;
    align-items: baseline;
  }

  .key-answers__question {
    order: 1;
  }
}
</style>
