<template>
  <div>
    <RecordPage
      base-path="/domestic-instrument"
      :cold-id="coldId"
      :data="data"
      :loading="isLoading"
      :error="error"
    />

    <PageSeoMeta
      :title-candidates="[data?.titleInEnglish, data?.abbreviation]"
      fallback="Domestic Instrument"
      :description-candidates="descriptionCandidates"
      :breadcrumbs="breadcrumbs"
      :json-ld="jsonLd"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import RecordPage from "@/components/entity/RecordPage.vue";
import PageSeoMeta from "@/components/seo/PageSeoMeta.vue";
import { useEntityData } from "@/composables/useEntityData";
import { buildLegislationNode } from "@/utils/structuredData";

const route = useRoute();

const coldId = ref(route.params.coldId as string);

const { data, isLoading, error } = useEntityData(
  "/domestic-instrument",
  coldId,
);

const jurisdictionName = computed(
  () => data.value?.relations.jurisdictions[0]?.name ?? null,
);

const descriptionCandidates = computed(() => [
  data.value?.officialTitle,
  jurisdictionName.value
    ? `Choice of law instrument in ${jurisdictionName.value}`
    : null,
  data.value?.entryIntoForce
    ? `In force from ${data.value.entryIntoForce}`
    : null,
  data.value?.relevantProvisions,
]);

const breadcrumbs = computed(() => [
  { name: "Home", path: "/" },
  { name: "Domestic Instruments", path: "/domestic-instrument" },
  {
    name: data.value?.displayTitle ?? "Domestic Instrument",
    path: `/domestic-instrument/${coldId.value}`,
  },
]);

const jsonLd = (siteUrl: string, path: string) =>
  data.value ? buildLegislationNode(siteUrl, path, data.value) : null;
</script>
