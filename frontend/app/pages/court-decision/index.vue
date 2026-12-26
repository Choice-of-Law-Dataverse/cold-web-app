<template>
  <BaseDetailLayout
    table="Court Decisions"
    page-heading="Court Decisions"
    :loading="isLoading"
    :export-data="data"
  >
    <template #full-width>
      <div class="w-full px-6 py-6">
        <EntityListFilters
          v-model:jurisdiction="jurisdiction"
          v-model:theme="theme"
          :filters="['jurisdiction', 'theme']"
          :count="data?.total"
          :loading="isFetching"
        />

        <EntityListTable
          v-model:page="page"
          v-model:order-by="orderBy"
          v-model:order-dir="orderDir"
          :columns="columns"
          :rows="rows"
          link-base="/court-decision"
          :total="data?.total"
          :loading="isFetching"
        >
          <template #cell-caseTitle="{ row }">
            <span
              data-record-title
              class="text-cold-night block truncate text-sm font-medium"
            >
              <template v-if="row.caseTitle">{{ row.caseTitle }}</template>
              <template v-else>
                <span class="sm:hidden">{{ row.mobileTitle || "—" }}</span>
                <span class="max-sm:hidden">—</span>
              </template>
            </span>
          </template>
        </EntityListTable>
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
import { courtDecisionTitle } from "@/utils/courtDecisionTitle";
import { formatDate, sanitizeCell } from "@/utils/format";

useSeoMeta({
  title: "Court Decisions — CoLD",
  description:
    "Court decisions on choice of law in international commercial contracts from over 200 jurisdictions, each with the facts, the choice of law issue and the court's position.",
  ogTitle: "Court Decisions — CoLD",
  ogDescription:
    "Court decisions on choice of law in international commercial contracts from over 200 jurisdictions, each with the facts, the choice of law issue and the court's position.",
});

const { page, jurisdiction, theme, caseRank, orderBy, orderDir } =
  useEntityListState();

const { data, isLoading, isFetching } = useEntityList("court-decisions", {
  page,
  jurisdiction,
  theme,
  caseRank,
  orderBy,
  orderDir,
});

const rows = computed(() =>
  (data.value?.items ?? []).map((item) => ({
    caseTitle: courtDecisionTitle(item.caseTitle),
    mobileTitle: courtDecisionTitle(item.caseTitle, item.caseCitation),
    caseCitation: sanitizeCell(item.caseCitation),
    date:
      formatDate(sanitizeCell(item.publicationDateIso), {
        monthStyle: "short",
      }) || "",
    coldId: sanitizeCell(item.coldId),
  })),
);

const columns: EntityListColumn[] = [
  { key: "caseTitle", header: "Case Title", width: "50%", sortable: true },
  {
    key: "caseCitation",
    header: "Citation",
    sortable: true,
    isHiddenOnPhones: true,
  },
  {
    key: "date",
    header: "Date",
    width: "140px",
    sortable: "publicationDateIso",
  },
];
</script>
