<template>
  <div>
    <RecordPage
      base-path="/international-instrument"
      :cold-id="coldId"
      :data="data"
      :loading="isLoading"
      :error="error"
    >
      <div v-if="hcchAnswers.length" class="mt-8">
        <InternationalInstrumentComparisonTable
          :instrument-name="data?.name ?? ''"
          :instrument-cold-id="data?.coldId ?? coldId"
          :hcch-answers="hcchAnswers"
        />
      </div>
    </RecordPage>

    <PageSeoMeta
      :title-candidates="[data?.name]"
      fallback="International Instrument"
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
import InternationalInstrumentComparisonTable from "@/components/international-instrument/InternationalInstrumentComparisonTable.vue";
import PageSeoMeta from "@/components/seo/PageSeoMeta.vue";
import { useEntityData } from "@/composables/useEntityData";
import { buildLegislationNode } from "@/utils/structuredData";

const route = useRoute();
const coldId = ref(route.params.coldId as string);

const { data, isLoading, error } = useEntityData(
  "/international-instrument",
  coldId,
);

const hcchAnswers = computed(() => data.value?.relations.hcchAnswers ?? []);

const descriptionCandidates = computed(() => [
  data.value?.name,
  data.value?.date ? `Concluded ${data.value.date}` : null,
  "International instrument on choice of law in international commercial contracts.",
]);

const breadcrumbs = computed(() => [
  { name: "Home", path: "/" },
  { name: "International Instruments", path: "/international-instrument" },
  {
    name: data.value?.name ?? "International Instrument",
    path: `/international-instrument/${coldId.value}`,
  },
]);

const jsonLd = (siteUrl: string, path: string) =>
  data.value ? buildLegislationNode(siteUrl, path, data.value) : null;
</script>
