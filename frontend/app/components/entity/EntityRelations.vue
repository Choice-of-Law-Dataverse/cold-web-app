<template>
  <RecordSection
    v-for="section in sections"
    :id="inDrawer ? undefined : section.id"
    :key="section.key"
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
          v-if="section.articles.has(row.id)"
          :items="section.articles.get(row.id) ?? []"
          base-path="/domestic-legal-provision"
          label="articles"
        />
      </template>
    </RecordRows>
  </RecordSection>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import RecordRows from "@/components/entity/RecordRows.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordSubLinks from "@/components/entity/RecordSubLinks.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import type { ProcessedEntity } from "@/config/entityRegistry";
import { toRelationSections } from "@/utils/relationSections";

const props = defineProps<{
  data: ProcessedEntity;
  basePath: string;
}>();

const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);

const sections = computed(() =>
  toRelationSections(props.basePath, props.data.relations),
);
</script>
