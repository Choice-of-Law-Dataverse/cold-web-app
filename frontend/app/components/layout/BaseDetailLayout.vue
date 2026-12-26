<template>
  <div
    data-detail-surface
    :data-surface-ready="!props.loading || undefined"
    :class="{ 'reading-column': props.reading }"
  >
    <h1 v-if="props.pageHeading" class="sr-only">{{ props.pageHeading }}</h1>
    <DetailDisplay
      :loading="props.loading"
      :error="props.error ?? undefined"
      :result-data="resultDataForDisplay"
      :export-data="props.exportData"
      :base-path="basePath"
      :formatted-source-table="props.table"
      :formatted-jurisdiction="props.formattedJurisdiction"
      :formatted-theme="props.formattedTheme"
      :show-header="true"
      :show-cite="props.showCite"
      :show-json="props.showJson"
      :show-print="props.showPrint"
      :header-mode="props.headerMode"
      :show-notification-banner="props.showNotificationBanner"
      :notification-banner-message="props.notificationBannerMessage"
      :icon="props.icon"
      :entity-type="entityType"
      :entity-id="props.entityId"
      :entity-title="props.entityTitle"
      @save="emit('save')"
      @open-save-modal="emit('open-save-modal')"
      @open-cancel-modal="emit('open-cancel-modal')"
    >
      <slot />
      <template v-for="(_, name) in $slots" :key="name" #[name]="slotData">
        <slot :name="name" v-bind="slotData" />
      </template>
    </DetailDisplay>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import DetailDisplay from "@/components/ui/DetailDisplay.vue";
import { useRoute } from "vue-router";
import {
  getBasePathForTable,
  getFeedbackTypeForPath,
  type ProcessedEntity,
} from "@/config/entityRegistry";

const props = withDefaults(
  defineProps<{
    table: string;
    loading: boolean;
    error?: Error | null;
    data?: ProcessedEntity | null;
    exportData?: unknown;
    formattedJurisdiction?: string[];
    formattedTheme?: string[];
    headerMode?: string;
    showNotificationBanner?: boolean;
    notificationBannerMessage?: string;
    icon?: string;
    showCite?: boolean;
    showJson?: boolean;
    showPrint?: boolean;
    entityId?: string;
    entityTitle?: string;
    pageHeading?: string;
    /** Narrows the card to a comfortable line length and centres it */
    reading?: boolean;
  }>(),
  {
    error: undefined,
    data: null,
    exportData: undefined,
    formattedJurisdiction: () => [],
    formattedTheme: () => [],
    headerMode: "default",
    showNotificationBanner: false,
    notificationBannerMessage: "",
    icon: "",
    showCite: true,
    showJson: true,
    showPrint: true,
    entityId: "",
    entityTitle: "",
    pageHeading: "",
    reading: false,
  },
);

const emit = defineEmits(["save", "open-save-modal", "open-cancel-modal"]);

const resultDataForDisplay = computed(
  () => (props.data ?? {}) as Record<string, unknown>,
);

const basePath = computed(() => getBasePathForTable(props.table) ?? "");

const route = useRoute();
const entityType = computed(() => getFeedbackTypeForPath(route.path));
</script>

<style scoped>
.reading-column {
  width: 100%;
  max-width: 43rem;
  margin-inline: auto;
}
</style>
