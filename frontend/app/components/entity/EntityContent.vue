<template>
  <div class="flex flex-col gap-2">
    <slot name="before-fields" />

    <template v-for="field in resolvedFields" :key="field.key">
      <template v-if="$slots[field.key]">
        <slot
          :name="field.key"
          :value="getValue(field.key)"
          :label="field.label"
          :tooltip="field.tooltip"
        />
      </template>
      <section v-else-if="shouldDisplayValue(getValue(field.key))">
        <DetailRow :label="field.label" :tooltip="field.tooltip">
          <QuotedText v-if="field.isQuoted">{{
            formatValue(getValue(field.key))
          }}</QuotedText>
          <ResultValue v-else size="sm" as="p" class="whitespace-pre-line">{{
            formatValue(getValue(field.key))
          }}</ResultValue>
        </DetailRow>
      </section>
    </template>

    <slot name="after-fields" />

    <EntityRelations :data="data" :base-path="basePath" />

    <slot name="after-relations" />
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { camelCaseToLabel } from "@/utils/camelCaseToLabel";
import { formatDate } from "@/utils/format";
import { tooltips } from "@/config/tooltips";
import { getEntityConfig, type ProcessedEntity } from "@/config/entityRegistry";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import ResultValue from "@/components/ui/ResultValue.vue";
import DetailRow from "@/components/ui/DetailRow.vue";

interface ResolvedField {
  key: string;
  label: string;
  tooltip?: string;
  isQuoted: boolean;
}

const props = defineProps<{
  data: ProcessedEntity;
  basePath: string;
}>();

function getValue(key: string): unknown {
  return (props.data as Record<string, unknown>)[key];
}

const entityConfig = computed(() => getEntityConfig(props.basePath));

const resolvedFields = computed<ResolvedField[]>(() => {
  const fieldOrder = entityConfig.value?.fieldOrder ?? [];
  const labelOverrides = entityConfig.value?.labelOverrides ?? {};
  return fieldOrder.map((key) => ({
    key,
    label: labelOverrides[key] ?? camelCaseToLabel(key),
    tooltip: tooltips[key],
    isQuoted: entityConfig.value?.quotedFields?.includes(key) ?? false,
  }));
});

function shouldDisplayValue(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (value === "NA" || value === "N/A") return false;
  if (Array.isArray(value) && value.length === 0) return false;
  if (typeof value === "string" && value.trim() === "") return false;
  return true;
}

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2})?/;

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return "\u2014";
  if (Array.isArray(value)) {
    if (value.length === 0) return "\u2014";
    if (typeof value[0] === "string") return value.join(", ");
    return String(value.length) + " items";
  }
  if (typeof value === "string" && ISO_DATE_RE.test(value)) {
    return formatDate(value, { monthStyle: "short" }) ?? "\u2014";
  }
  return String(value);
}
</script>
