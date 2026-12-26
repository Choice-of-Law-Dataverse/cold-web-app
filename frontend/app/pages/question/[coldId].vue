<template>
  <div>
    <RecordPage
      base-path="/question"
      :cold-id="coldId"
      :data="data"
      :loading="isLoading"
      :error="error"
    >
      <div id="comparison" class="mt-8 scroll-mt-24">
        <QuestionAnswerMap :question-suffix="questionSuffix" />
      </div>
    </RecordPage>

    <PageSeoMeta
      :title-candidates="[questionTitle, data?.question]"
      fallback="Question"
      :description-candidates="descriptionCandidates"
      :breadcrumbs="breadcrumbs"
      :noindex="isJurisdictionAnswer"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import RecordPage from "@/components/entity/RecordPage.vue";
import QuestionAnswerMap from "@/components/jurisdiction/QuestionAnswerMap.vue";
import PageSeoMeta from "@/components/seo/PageSeoMeta.vue";
import { useEntityData } from "@/composables/useEntityData";
import { questionSuffixOf } from "@/composables/useQuestionJurisdictions";

const route = useRoute();
const coldId = ref(route.params.coldId as string);

const { data, isLoading, error } = useEntityData("/question", coldId);

const soleJurisdiction = computed(() => {
  const jurisdictions = data.value?.relations.jurisdictions;
  if (jurisdictions?.length !== 1) return null;
  return jurisdictions[0];
});

/**
 * Jurisdiction-specific answers are ~15k near-identical pages built from the
 * same 60 questions. They are kept crawlable so link equity reaches the
 * jurisdiction reports that aggregate them, but excluded from the index (and
 * from the sitemap) as thin content.
 */
const isJurisdictionAnswer = computed(() => coldId.value.includes("_"));

const questionTitle = computed(() =>
  soleJurisdiction.value?.name && data.value?.question
    ? `${data.value.question} — ${soleJurisdiction.value.name}`
    : (soleJurisdiction.value?.name ?? null),
);

const descriptionCandidates = computed(() => [
  data.value?.answer,
  soleJurisdiction.value?.name
    ? `Answer for ${soleJurisdiction.value.name} in the Choice of Law Dataverse.`
    : null,
  data.value?.moreInformation,
]);

const breadcrumbs = computed(() => {
  const trail = [{ name: "Home", path: "/" }];
  if (soleJurisdiction.value?.name && soleJurisdiction.value.coldId) {
    trail.push({
      name: soleJurisdiction.value.name,
      path: `/jurisdiction/${soleJurisdiction.value.coldId}`,
    });
  }
  trail.push({
    name: data.value?.question ?? "Question",
    path: `/question/${coldId.value}`,
  });
  return trail;
});

const questionSuffix = computed(() => questionSuffixOf(coldId.value));
</script>
