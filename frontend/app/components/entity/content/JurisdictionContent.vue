<template>
  <div class="country">
    <header>
      <div class="country__heading">
        <JurisdictionFlag :iso3="data.coldId" alt="" class="country__flag" />
        <component :is="inDrawer ? 'h2' : 'h1'" class="country__title"
          >Choice of law in {{ data.name }}</component
        >
      </div>
      <p v-if="byline" class="country__byline">{{ byline }}</p>
      <nav v-if="!inDrawer" class="country__jumps" aria-label="On this page">
        <a
          v-for="section in sections"
          :key="section.id"
          :href="`#${section.id}`"
          >{{ section.title }}
          <span class="country__count">{{ section.rows.length }}</span></a
        >
        <a href="#questions-and-answers">All questions and comparison</a>
      </nav>
    </header>

    <KeyAnswers v-if="data.coldId" :jurisdiction-code="data.coldId" />

    <RecordSection v-if="summary" title="Summary">
      <p class="country__text">{{ summary }}</p>
    </RecordSection>

    <RecordSection
      v-if="differentiator"
      title="Jurisdictional differentiator"
      :tooltip="tooltips.jurisdictionalDifferentiator"
    >
      <p class="country__text">{{ differentiator }}</p>
    </RecordSection>

    <RecordSection
      v-for="section in sections"
      :id="inDrawer ? undefined : section.id"
      :key="section.id"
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

    <EntityRelations base-path="/jurisdiction" :data="data" />
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordRows from "@/components/entity/RecordRows.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordSubLinks from "@/components/entity/RecordSubLinks.vue";
import KeyAnswers from "@/components/jurisdiction/KeyAnswers.vue";
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { tooltips } from "@/config/tooltips";
import type { Jurisdiction } from "@/types/entities/jurisdiction";
import {
  cleanValue,
  toCourtDecisionRows,
  toLegalBasis,
  toRecordRows,
} from "@/utils/recordRows";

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

const legalBasis = computed(() => toLegalBasis(props.data.relations));

const sections = computed(() => {
  const { relations } = props.data;
  return [
    {
      id: "domestic-instruments",
      title: "Domestic instruments",
      label: "domestic instruments",
      basePath: "/domestic-instrument",
      rows: legalBasis.value.instruments,
    },
    {
      id: "domestic-legal-provisions",
      title: "Domestic legal provisions",
      label: "domestic legal provisions",
      tooltip: tooltips.domesticLegalProvisions,
      basePath: "/domestic-legal-provision",
      rows: legalBasis.value.looseProvisions,
    },
    {
      id: "court-decisions",
      title: "Court decisions",
      label: "court decisions",
      basePath: "/court-decision",
      rows: toCourtDecisionRows(relations.courtDecisions),
    },
    {
      id: "arbitral-awards",
      title: "Arbitral awards",
      label: "arbitral awards",
      basePath: "/arbitral-award",
      rows: toRecordRows(relations.arbitralAwards, (award) => ({
        title: cleanValue(award.caseNumber) || "Award without a case number",
        detail: cleanValue(award.seatTown),
        note: cleanValue(award.year),
      })),
    },
    {
      id: "arbitral-institutions",
      title: "Arbitral institutions",
      label: "arbitral institutions",
      basePath: "/arbitral-institution",
      rows: toRecordRows(relations.arbitralInstitutions, (institution) => ({
        note: cleanValue(institution.abbreviation),
      })),
    },
    {
      id: "literature",
      title: "Literature",
      label: "publications",
      tooltip: tooltips.literature,
      basePath: "/literature",
      rows: toRecordRows(relations.literature, (publication) => ({
        detail: cleanValue(publication.author),
        note: cleanValue(publication.publicationYear),
      })),
    },
    {
      id: "specialists",
      title: "Specialists",
      label: "specialists",
      tooltip: tooltips.specialists,
      basePath: "/specialist",
      rows: toRecordRows(relations.specialists, (specialist) => ({
        detail: cleanValue(specialist.affiliation),
      })),
    },
  ].filter((section) => section.rows.length > 0);
});
</script>

<style scoped>
.country {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 2rem;
  width: 100%;
}

.country__heading {
  display: flex;
  gap: 0.75rem;
  font-size: 1.5rem;
  line-height: 1.2;
}

.country__flag {
  height: 1.2em;
}

.country__title {
  font-weight: 600;
  letter-spacing: -0.015em;
}

.country__byline {
  margin-top: 0.25rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.country__jumps {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem 1.25rem;
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--color-cold-gray);
  font-size: 0.875rem;
  font-weight: 500;
}

.country__count {
  font-weight: 400;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.country__text {
  max-width: 38em;
  font-size: 0.9375rem;
  line-height: 1.7;
  white-space: pre-line;
}

@container (min-width: 36rem) {
  .country__heading {
    font-size: 2.25rem;
  }

  .country__byline,
  .country__text {
    font-size: 1.0625rem;
  }
}
</style>
