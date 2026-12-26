<template>
  <RecordSection
    v-if="groups.length > 0"
    :title="`Answers in ${total} jurisdictions`"
    base-path="/question"
  >
    <ul class="distribution">
      <li v-for="group in visibleGroups" :key="group.answer">
        <details>
          <summary
            class="distribution__row"
            :class="{ 'distribution__row--same': group.answer === answer }"
          >
            <span class="distribution__answer"
              ><Icon
                name="material-symbols:chevron-right"
                class="distribution__chevron"
              />{{ group.label }}</span
            >
            <span class="distribution__count">{{
              group.jurisdictions.length
            }}</span>
            <span class="distribution__bar" aria-hidden="true">
              <span
                :style="{
                  width: `${(100 * group.jurisdictions.length) / total}%`,
                }"
              />
            </span>
          </summary>
          <div class="distribution__jurisdictions">
            <JurisdictionLink
              v-for="jurisdiction in group.jurisdictions"
              :id="`${jurisdiction.code}${questionSuffix}`"
              :key="jurisdiction.code"
              :iso3="jurisdiction.code"
              :label="jurisdiction.name"
              base-path="/question"
            />
          </div>
        </details>
      </li>
    </ul>
    <ShowMoreLess
      v-if="groups.length > LIMIT"
      v-model:is-expanded="isExpanded"
      label="answers"
      class="mt-3"
    />
  </RecordSection>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import JurisdictionLink from "@/components/ui/JurisdictionLink.vue";
import ShowMoreLess from "@/components/ui/ShowMoreLess.vue";
import { processAnswerText } from "@/composables/useAnswers";
import { useQuestionJurisdictions } from "@/composables/useQuestionJurisdictions";

const LIMIT = 5;

const props = defineProps<{
  questionSuffix: string;
  /** Answer of the record being read, marked among the others */
  answer?: string;
}>();

const { data } = useQuestionJurisdictions(computed(() => props.questionSuffix));

const isExpanded = ref(false);

const groups = computed(() =>
  [...(data.value?.answerGroups ?? [])]
    .map(([answer, jurisdictions]) => ({
      answer,
      label: processAnswerText(answer),
      jurisdictions,
    }))
    .sort((a, b) => b.jurisdictions.length - a.jurisdictions.length),
);

const visibleGroups = computed(() =>
  isExpanded.value ? groups.value : groups.value.slice(0, LIMIT),
);

const total = computed(() =>
  groups.value.reduce((sum, group) => sum + group.jurisdictions.length, 0),
);
</script>

<style scoped>
.distribution__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.25rem 1rem;
  padding-block: 0.5rem;
  font-size: var(--small-size);
  line-height: 1.5;
  cursor: pointer;
  list-style: none;
}

.distribution__row::-webkit-details-marker {
  display: none;
}

.distribution__row:hover .distribution__answer {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.distribution__chevron {
  margin-right: 0.125rem;
  margin-left: -0.25rem;
  font-size: 1.125rem;
  vertical-align: -0.25em;
  color: color-mix(in srgb, var(--color-cold-night) 55%, white);
}

details[open] .distribution__chevron {
  transform: rotate(90deg);
}

.distribution__count {
  font-variant-numeric: tabular-nums;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.distribution__bar {
  grid-column: 1 / -1;
  height: 0.375rem;
  border-radius: 9999px;
  background: color-mix(in srgb, var(--color-cold-night) 6%, white);
}

.distribution__bar > span {
  display: block;
  min-width: 0.375rem;
  height: 100%;
  border-radius: inherit;
  background: color-mix(in srgb, var(--color-cold-night) 30%, white);
}

.distribution__row--same .distribution__answer {
  font-weight: 600;
}

.distribution__row--same .distribution__bar > span {
  background: var(--color-label-question);
}

.distribution__jurisdictions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1rem;
  padding-block: 0.25rem 0.75rem;
}
</style>
