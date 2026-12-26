<template>
  <RecordSection
    v-if="rows.length > 0"
    title="Related Questions"
    base-path="/question"
  >
    <template v-if="showsAnswers" #note>
      Answers for {{ jurisdictionName }}
    </template>
    <RecordRows :rows="rows" base-path="/question" label="related questions" />
  </RecordSection>
</template>

<script setup lang="ts">
import { computed } from "vue";
import RecordRows from "@/components/entity/RecordRows.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import {
  processAnswerText,
  useAnswersByJurisdictions,
} from "@/composables/useAnswers";
import type { components } from "@/types/api-schema";

const props = withDefaults(
  defineProps<{
    questions: components["schemas"]["QuestionRelation"][];
    /** Alpha-3 code of the country whose answers are shown and opened */
    jurisdictionCode?: string;
    jurisdictionName?: string;
  }>(),
  { jurisdictionCode: "", jurisdictionName: "" },
);

const { data: answers, isLoading } = useAnswersByJurisdictions(
  computed(() => (props.jurisdictionCode ? [props.jurisdictionCode] : [])),
);

/** Questions the country has not answered still link to the general question. */
const rows = computed(() => {
  if (props.jurisdictionCode && isLoading.value) return [];
  const countryAnswers = answers.value.get(props.jurisdictionCode);
  return props.questions.flatMap(({ coldId, question }) => {
    if (!coldId || !question) return [];
    const answer = countryAnswers?.get(coldId);
    return {
      id: answer === undefined ? coldId : `${props.jurisdictionCode}_${coldId}`,
      title: question,
      note: processAnswerText(answer ?? ""),
    };
  });
});

const showsAnswers = computed(
  () => !!props.jurisdictionName && rows.value.some((row) => row.note),
);
</script>
