<template>
  <RecordLayout
    :title="recordTitle(basePath, data)"
    :byline="byline"
    :facts="facts"
  >
    <template v-if="$slots.actions || source" #actions>
      <slot name="actions">
        <template v-if="source">
          <PdfLink
            v-if="source.pdf"
            :pdf-field="source.pdf.file"
            :record-id="data.coldId ?? ''"
            :folder-name="source.pdf.folder"
            label="Read the text (PDF)"
          />
          <SourceExternalLink
            :source-url="source.url"
            label="Official source"
          />
        </template>
      </slot>
    </template>

    <RecordSection
      v-for="text in texts"
      :key="text.key"
      :title="text.label"
      :tooltip="text.tooltip"
    >
      <QuotedText v-if="text.isQuoted">{{ text.value }}</QuotedText>
      <RecordText v-else>{{ text.value }}</RecordText>
    </RecordSection>

    <slot />

    <EntityRelations :data="data" :base-path="basePath" />
  </RecordLayout>
</template>

<script setup lang="ts">
import { computed } from "vue";
import EntityRelations from "@/components/entity/EntityRelations.vue";
import RecordLayout from "@/components/entity/RecordLayout.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import RecordText from "@/components/entity/RecordText.vue";
import SourceExternalLink from "@/components/sources/SourceExternalLink.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import QuotedText from "@/components/ui/QuotedText.vue";
import { getEntityConfig, type ProcessedEntity } from "@/config/entityRegistry";
import { tooltips } from "@/config/tooltips";
import type { RecordFact } from "@/types/ui";
import { fieldLabel, fieldText, recordTitle } from "@/utils/recordFields";

/** A record whose fields the registry places, without a component of its own. */
const props = defineProps<{
  data: ProcessedEntity;
  basePath: string;
}>();

const fields = computed(() => getEntityConfig(props.basePath)?.record ?? {});

const byline = computed(() => {
  const title = recordTitle(props.basePath, props.data);
  return (fields.value.byline ?? [])
    .map((key) => fieldText(props.data, key))
    .filter((value) => value && value !== title)
    .join(", ");
});

function toFacts(keys: string[] = []): RecordFact[] {
  return keys.flatMap((key) => {
    const value = fieldText(props.data, key);
    if (!value) return [];
    const label = fieldLabel(props.basePath, key);
    return { key, label, value, tooltip: tooltips[key] };
  });
}

const facts = computed(() => toFacts(fields.value.facts));

const texts = computed(() => [
  ...toFacts(fields.value.text).map((text) => ({ ...text, isQuoted: false })),
  ...toFacts(fields.value.quoted).map((text) => ({ ...text, isQuoted: true })),
]);

const source = computed(() => {
  const config = fields.value.source;
  if (!config) return undefined;
  const { urlField, pdf } = config;
  const record = props.data as Record<string, unknown>;
  return {
    url: fieldText(props.data, urlField),
    pdf: pdf && { file: record[pdf.field], folder: pdf.folder },
  };
});
</script>
