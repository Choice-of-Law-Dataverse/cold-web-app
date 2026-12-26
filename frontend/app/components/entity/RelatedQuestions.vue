<template>
  <RecordSection v-if="rows.length > 0" title="Related questions">
    <template v-if="showsAnswers" #note>
      Answers for {{ jurisdictionName }}
    </template>
    <ul class="related-questions__list">
      <li v-for="row in rows" :key="row.id">
        <a
          :href="`${BASE_PATH}/${row.id}`"
          class="related-questions__row"
          :aria-current="row.id === openId ? 'true' : undefined"
          @click="handleClick($event, row.id)"
        >
          <span>{{ row.question }}</span>
          <span v-if="row.answer" class="related-questions__answer">
            {{ row.answer }}
          </span>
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
import { useEntityDrawer } from "@/composables/useEntityDrawer";
import { getEntityConfig } from "@/config/entityRegistry";
import type { components } from "@/types/api-schema";

const BASE_PATH = "/question";

const props = withDefaults(
  defineProps<{
    questions: components["schemas"]["QuestionRelation"][];
    /** Alpha-3 code of the country whose answers are shown and opened */
    jurisdictionCode?: string;
    jurisdictionName?: string;
  }>(),
  { jurisdictionCode: "", jurisdictionName: "" },
);

const { isOpen, entity, openDrawer } = useEntityDrawer();

const { data: answers } = useAnswersByJurisdictions(
  computed(() => (props.jurisdictionCode ? [props.jurisdictionCode] : [])),
);

/** Questions the country has not answered still link to the general question. */
const rows = computed(() => {
  const countryAnswers = answers.value.get(props.jurisdictionCode);
  return props.questions.flatMap(({ coldId, question }) => {
    if (!coldId || !question) return [];
    const answer = countryAnswers?.get(coldId);
    return {
      id: answer === undefined ? coldId : `${props.jurisdictionCode}_${coldId}`,
      question,
      answer: processAnswerText(answer ?? ""),
    };
  });
});

const showsAnswers = computed(
  () => !!props.jurisdictionName && rows.value.some((row) => row.answer),
);

const openId = computed(() =>
  isOpen.value && entity.value?.basePath === BASE_PATH
    ? entity.value.coldId
    : undefined,
);

function handleClick(event: MouseEvent, id: string) {
  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
  const config = getEntityConfig(BASE_PATH);
  if (!config) return;
  event.preventDefault();
  return openDrawer(id, config.table, BASE_PATH, {
    source: event.currentTarget,
    list: {
      label: "related questions",
      coldIds: rows.value.map((row) => row.id),
    },
  });
}
</script>

<style scoped>
.related-questions__answer {
  max-width: 10rem;
  font-size: 0.875rem;
  font-weight: 400;
  text-align: right;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.related-questions__list {
  border-top: 1px solid var(--color-cold-gray);
}

.related-questions__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 1rem;
  padding: 0.625rem 0.75rem;
  border-bottom: 1px solid var(--color-cold-gray);
  font-size: 0.875rem;
  font-weight: 500;
  line-height: 1.5;
  color: var(--color-cold-night);
}

.related-questions__row:hover {
  background: var(--gradient-subtle);
}

.related-questions__row[aria-current] {
  background: var(--color-label-question-alpha);
  color: var(--color-label-question);
}
</style>
