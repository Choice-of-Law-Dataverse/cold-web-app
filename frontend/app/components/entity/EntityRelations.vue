<template>
  <template v-for="section in resolvedRelations" :key="section.key">
    <section v-if="section.items.length > 0">
      <DetailRow :label="section.label" :variant="section.variant">
        <template v-if="section.items.length > 1" #label-subtitle>
          {{ section.items.length }} items
        </template>
        <RelatedItemsList :items="section.items" :base-path="section.basePath">
          <template v-if="section.variant === 'jurisdiction'" #item="{ item }">
            <JurisdictionLink
              :iso3="item.id"
              :label="item.title"
              class="-ml-2"
            />
          </template>
        </RelatedItemsList>
      </DetailRow>
    </section>
  </template>
</template>

<script setup lang="ts">
import { computed } from "vue";
import {
  getEntityConfig,
  RELATION_RENDERERS,
  mapRelationToItem,
  type ProcessedEntity,
} from "@/config/entityRegistry";
import type { RelatedItem } from "@/types/ui";
import DetailRow from "@/components/ui/DetailRow.vue";
import RelatedItemsList from "@/components/ui/RelatedItemsList.vue";
import JurisdictionLink from "@/components/ui/JurisdictionLink.vue";

interface ResolvedRelation {
  key: string;
  label: string;
  basePath: string;
  variant?: string;
  items: RelatedItem[];
}

const props = defineProps<{
  data: ProcessedEntity;
  basePath: string;
}>();

const entityConfig = computed(() => getEntityConfig(props.basePath));

const resolvedRelations = computed<ResolvedRelation[]>(() => {
  const relData = (props.data as Record<string, unknown>).relations as
    Record<string, Record<string, unknown>[]> | undefined;
  if (!relData) return [];
  const exclude = new Set(entityConfig.value?.excludeRelations ?? []);
  return Object.entries(RELATION_RENDERERS)
    .map(([key, config]) => {
      const rawItems = relData[key] ?? [];
      const sorted = [...rawItems].sort(
        (a, b) =>
          (Number(a.rankingDisplayOrder) || 0) -
          (Number(b.rankingDisplayOrder) || 0),
      );
      return {
        key,
        ...config,
        items: sorted.map(mapRelationToItem).filter((item) => item.id),
      };
    })
    .filter((s) => {
      if (s.items.length === 0) return false;
      if (!exclude.has(s.key)) return true;
      return s.key === "jurisdictions" && s.items.length > 1;
    });
});
</script>
