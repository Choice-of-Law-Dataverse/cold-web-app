<template>
  <BaseDetailLayout
    table="Domestic Instruments"
    page-heading="Domestic Instruments"
    :loading="isLoading"
    :export-data="data"
  >
    <template #full-width>
      <div class="w-full px-6 py-6">
        <EntityListFilters
          v-model:jurisdiction="jurisdiction"
          :filters="['jurisdiction']"
          :count="data?.total"
          :loading="isFetching"
        />

        <EntityListTable
          v-model:page="page"
          v-model:order-by="orderBy"
          v-model:order-dir="orderDir"
          :columns="columns"
          :rows="rows"
          link-base="/domestic-instrument"
          :total="data?.total"
          :loading="isFetching"
        />
      </div>
    </template>
  </BaseDetailLayout>
</template>

<script setup lang="ts">
import { computed } from "vue";
import BaseDetailLayout from "@/components/layout/BaseDetailLayout.vue";
import EntityListFilters from "@/components/entity-list/EntityListFilters.vue";
import EntityListTable, {
  type EntityListColumn,
} from "@/components/entity-list/EntityListTable.vue";
import { useEntityList } from "@/composables/useEntityList";
import { useEntityListState } from "@/composables/useEntityListState";
import { formatDate, sanitizeCell } from "@/utils/format";

useSeoMeta({
  title: "Domestic Instruments — CoLD",
  description:
    "National statutes and codifications governing choice of law in international commercial contracts, with their provisions and HCCH Principles compatibility.",
  ogTitle: "Domestic Instruments — CoLD",
  ogDescription:
    "National statutes and codifications governing choice of law in international commercial contracts, with their provisions and HCCH Principles compatibility.",
});

const { page, jurisdiction, orderBy, orderDir } = useEntityListState();

const { data, isLoading, isFetching } = useEntityList("domestic-instruments", {
  page,
  jurisdiction,
  orderBy,
  orderDir,
});

const rows = computed(() =>
  (data.value?.items ?? []).map((item) => ({
    title: sanitizeCell(item.titleInEnglish || item.officialTitle),
    abbreviation: sanitizeCell(item.abbreviation),
    date: formatDate(sanitizeCell(item.date), { monthStyle: "short" }) || "",
    coldId: sanitizeCell(item.coldId),
  })),
);

const columns: EntityListColumn[] = [
  { key: "title", header: "Name", width: "60%", sortable: "titleInEnglish" },
  {
    key: "abbreviation",
    header: "Abbreviation",
    sortable: true,
    isHiddenOnPhones: true,
  },
  {
    key: "date",
    header: "Date",
    width: "140px",
    sortable: true,
  },
];
</script>
