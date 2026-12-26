<template>
  <RecordLayout :title="`Choice of law in ${data.name}`" :byline="byline">
    <template #before-title>
      <JurisdictionFlag :iso3="data.coldId" alt="" class="country__flag" />
    </template>
    <template v-if="!inDrawer" #after-heading>
      <nav class="country__jumps" aria-label="On this page">
        <a
          v-for="section in sections"
          :key="section.id"
          :href="`#${section.id}`"
          >{{ section.title }}
          <span class="country__count">{{ section.rows.length }}</span></a
        >
        <a href="#questions-and-answers">All questions and comparison</a>
      </nav>
    </template>

    <template v-if="data.coldId" #quick-look>
      <KeyAnswers :jurisdiction-code="data.coldId" />
    </template>

    <RecordSection v-if="summary" title="Summary">
      <RecordText>{{ summary }}</RecordText>
    </RecordSection>

    <RecordSection
      v-if="differentiator"
      title="Jurisdictional differentiator"
      :tooltip="tooltips.jurisdictionalDifferentiator"
    >
      <RecordText>{{ differentiator }}</RecordText>
    </RecordSection>

    <EntityRelations base-path="/jurisdiction" :data="data" />

    <RecordSection
      v-if="inDrawer && data.coldId"
      title="All questions"
      base-path="/question"
    >
      <JurisdictionDrawerQA :jurisdiction-code="data.coldId" />
    </RecordSection>
  </RecordLayout>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordLayout from "@/components/entity/RecordLayout.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordText from "@/components/entity/RecordText.vue";
import JurisdictionDrawerQA from "@/components/jurisdiction/JurisdictionDrawerQA.vue";
import KeyAnswers from "@/components/jurisdiction/KeyAnswers.vue";
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { tooltips } from "@/config/tooltips";
import type { Jurisdiction } from "@/types/entities/jurisdiction";
import { cleanValue } from "@/utils/recordRows";
import { toRelationSections } from "@/utils/relationSections";

const props = defineProps<{
  data: Jurisdiction;
}>();

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const summary = computed(() => cleanValue(props.data.jurisdictionSummary));
const differentiator = computed(() =>
  cleanValue(props.data.jurisdictionalDifferentiator),
);

const byline = computed(() =>
  [
    cleanValue(props.data.region),
    ...cleanValue(props.data.legalFamily)
      .split(",")
      .map((family) => family.trim()),
  ]
    .filter(Boolean)
    .join(", "),
);

const sections = computed(() =>
  toRelationSections("/jurisdiction", props.data.relations),
);
</script>

<style scoped>
.country__flag {
  height: 1.2em;
}

.country__jumps {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem 1.25rem;
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--color-cold-gray);
  font-size: var(--small-size);
  font-weight: 500;
}

.country__count {
  font-weight: 400;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}
</style>
