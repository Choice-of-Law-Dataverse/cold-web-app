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

    <div
      class="country__columns"
      :class="{
        'country__columns--split': hasTwoColumns,
        'country__columns--few-records': hasFewRecords,
      }"
    >
      <div class="country__column country__column--reading">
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
      </div>

      <div
        v-for="group in groups"
        :key="group.column"
        class="country__column"
        :class="`country__column--${group.column}`"
      >
        <RecordSection
          v-for="section in group.sections"
          :id="inDrawer ? undefined : section.id"
          :key="section.id"
          :title="section.title"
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
                v-if="provisionsByInstrument.has(row.id)"
                :items="provisionsByInstrument.get(row.id) ?? []"
                base-path="/domestic-legal-provision"
                label="articles"
              />
            </template>
          </RecordRows>
        </RecordSection>
      </div>
    </div>

    <EntityRelations base-path="/jurisdiction" :data="data" />
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordRows, { type RecordRow } from "@/components/entity/RecordRows.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordSubLinks from "@/components/entity/RecordSubLinks.vue";
import KeyAnswers from "@/components/jurisdiction/KeyAnswers.vue";
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import { mapRelationToItem } from "@/config/entityRegistry";
import { tooltips } from "@/config/tooltips";
import type { Jurisdiction } from "@/types/entities/jurisdiction";
import { formatPartialDate, toSortableDate } from "@/utils/partialDate";

const props = defineProps<{
  data: Jurisdiction;
}>();

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const EMPTY_VALUES = new Set(["NA", "N/A"]);

function clean(value: string | number | null | undefined): string {
  const text = String(value ?? "").trim();
  return EMPTY_VALUES.has(text) ? "" : text;
}

const summary = computed(() => clean(props.data.jurisdictionSummary));
const differentiator = computed(() =>
  clean(props.data.jurisdictionalDifferentiator),
);

const byline = computed(() =>
  [
    clean(props.data.region),
    ...clean(props.data.legalFamily)
      .split(",")
      .map((family) => family.trim()),
  ]
    .filter(Boolean)
    .join(", "),
);

/** A provision's id is its instrument's id followed by the article. */
function instrumentIdOf(provisionId: string): string {
  return provisionId.split(" ")[0] ?? "";
}

const provisionsByInstrument = computed(() => {
  const provisions = [...props.data.relations.domesticLegalProvisions].sort(
    (a, b) =>
      (Number(a.rankingDisplayOrder) || 0) -
      (Number(b.rankingDisplayOrder) || 0),
  );
  const groups = new Map<string, { id: string; title: string }[]>();
  for (const provision of provisions) {
    const id = provision.coldId;
    if (!id) continue;
    const instrumentId = instrumentIdOf(id);
    const group = groups.get(instrumentId) ?? [];
    group.push({ id, title: provision.article ?? id });
    groups.set(instrumentId, group);
  }
  return groups;
});

/** Rows for the records that can be opened, titled as everywhere else. */
function toRows<T extends { coldId?: string | null }>(
  records: T[],
  describe: (record: T) => Partial<RecordRow>,
): RecordRow[] {
  return records.flatMap((record) => {
    if (!record.coldId) return [];
    const { title, badge } = mapRelationToItem({ ...record });
    return {
      id: record.coldId,
      title: title.trim(),
      badge: badge?.label,
      ...describe(record),
    };
  });
}

const sections = computed(() => {
  const { relations } = props.data;
  const newestFirst = [...relations.courtDecisions].sort((a, b) =>
    toSortableDate(b.date).localeCompare(toSortableDate(a.date)),
  );
  const instrumentIds = new Set(
    relations.domesticInstruments.map(({ coldId }) => coldId),
  );
  const looseProvisions = relations.domesticLegalProvisions.filter(
    ({ coldId }) => coldId && !instrumentIds.has(instrumentIdOf(coldId)),
  );
  return [
    {
      id: "domestic-instruments",
      column: "records",
      title: "Domestic instruments",
      label: "domestic instruments",
      basePath: "/domestic-instrument",
      rows: toRows(relations.domesticInstruments, (instrument) => ({
        note: clean(instrument.abbreviation),
      })),
    },
    {
      id: "domestic-legal-provisions",
      column: "records",
      title: "Domestic legal provisions",
      label: "domestic legal provisions",
      tooltip: tooltips.domesticLegalProvisions,
      basePath: "/domestic-legal-provision",
      rows: toRows(looseProvisions, () => ({})),
    },
    {
      id: "court-decisions",
      column: "records",
      title: "Court decisions",
      label: "court decisions",
      basePath: "/court-decision",
      rows: toRows(newestFirst, (decision) => ({
        note: formatPartialDate(decision.date),
      })),
    },
    {
      id: "arbitral-awards",
      column: "records",
      title: "Arbitral awards",
      label: "arbitral awards",
      basePath: "/arbitral-award",
      rows: toRows(relations.arbitralAwards, (award) => ({
        title: clean(award.caseNumber) || "Award without a case number",
        detail: clean(award.seatTown),
        note: clean(award.year),
      })),
    },
    {
      id: "arbitral-institutions",
      column: "records",
      title: "Arbitral institutions",
      label: "arbitral institutions",
      basePath: "/arbitral-institution",
      rows: toRows(relations.arbitralInstitutions, (institution) => ({
        note: clean(institution.abbreviation),
      })),
    },
    {
      id: "literature",
      column: "sources",
      title: "Literature",
      label: "publications",
      tooltip: tooltips.literature,
      basePath: "/literature",
      rows: toRows(relations.literature, (publication) => ({
        detail: clean(publication.author),
        note: clean(publication.publicationYear),
      })),
    },
    {
      id: "specialists",
      column: "sources",
      title: "Specialists",
      label: "specialists",
      tooltip: tooltips.specialists,
      basePath: "/specialist",
      rows: toRows(relations.specialists, (specialist) => ({
        detail: clean(specialist.affiliation),
      })),
    },
  ].filter((section) => section.rows.length > 0);
});

const groups = computed(() =>
  ["records", "sources"]
    .map((column) => ({
      column,
      sections: sections.value.filter((section) => section.column === column),
    }))
    .filter((group) => group.sections.length > 0),
);

const hasTwoColumns = computed(
  () =>
    !!summary.value && groups.value.some((group) => group.column === "records"),
);

/** Too few to fill a column, so literature and specialists join them there. */
const hasFewRecords = computed(
  () =>
    sections.value
      .filter((section) => section.column === "records")
      .reduce((total, section) => total + section.rows.length, 0) <= 5,
);
</script>

<style scoped>
.country {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 2rem;
  width: 100%;
}

.country__columns {
  display: flex;
  flex-direction: column;
  gap: 2rem;
  max-width: 48.75rem;
}

.country__column {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

.country__column:empty {
  display: none;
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
  max-width: 72ch;
  font-size: 0.9375rem;
  line-height: 1.7;
  white-space: pre-line;
}

@container (min-width: 36rem) {
  .country__heading {
    font-size: 2.25rem;
  }

  .country__byline {
    font-size: 1.0625rem;
  }
}

/*
 * The viewport width guarantees room for both columns with the side panel open,
 * so opening it never changes the layout under the reader's pointer.
 */
@media (min-width: 78rem) {
  @container (min-width: 47rem) {
    .country__columns--split {
      display: grid;
      grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
      grid-template-rows: auto 1fr;
      gap: 2rem 3rem;
      max-width: none;
    }

    .country__column--records {
      grid-column: 2;
      grid-row: 1 / span 2;
    }

    .country__column--sources {
      grid-column: 1;
    }

    .country__columns--few-records .country__column--reading {
      grid-row: 1 / span 2;
    }

    .country__columns--few-records .country__column--records {
      grid-row: 1;
    }

    .country__columns--few-records .country__column--sources {
      grid-column: 2;
    }
  }
}
</style>
