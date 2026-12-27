<template>
  <div class="reading-column">
    <BaseDetailLayout
      v-bind="$attrs"
      :table="table"
      :loading="loading"
      :error="error"
      :data="data"
      :entity-id="coldId"
      :entity-title="data ? recordTitle(basePath, data) : undefined"
    >
      <RecordContent v-if="data" :base-path="basePath" :data="data" />
    </BaseDetailLayout>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { computed, provide } from "vue";
import RecordContent from "@/components/entity/RecordContent.vue";
import BaseDetailLayout from "@/components/layout/BaseDetailLayout.vue";
import { RECORD_THEMES_KEY } from "@/composables/useEntityDrawer";
import { useRecordTags } from "@/composables/useRecordTags";
import {
  getEntityConfig,
  type EntityBasePath,
  type ProcessedEntity,
} from "@/config/entityRegistry";
import { recordTitle } from "@/utils/recordFields";

defineOptions({ inheritAttrs: false });

/**
 * The page of a single record, in the centred column that leaves room for the
 * side panel. Its slot holds what follows the record.
 */
const props = defineProps<{
  basePath: EntityBasePath;
  coldId: string;
  data: ProcessedEntity | null;
  loading: boolean;
  error: Error | null;
}>();

const table = computed(() => getEntityConfig(props.basePath)?.table ?? "");

const { themes } = useRecordTags(() => ({
  data: props.data ?? {},
  cardType: table.value,
}));

provide(RECORD_THEMES_KEY, themes);
</script>
