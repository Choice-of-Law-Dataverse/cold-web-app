<template>
  <EntityContent base-path="/literature" :data="record">
    <template #actions>
      <PdfLink
        :record-id="data.coldId ?? ''"
        folder-name="literatures"
        label="Read the text (PDF)"
      />
      <SourceExternalLink
        :source-url="data.openAccessUrl || data.url"
        :open-access="!!data.openAccessUrl"
        :label="data.openAccessUrl ? 'Open access' : 'Publication page'"
      />
    </template>

    <RecordSection title="BibTeX citation">
      <div class="flex flex-col gap-3">
        <pre
          class="overflow-x-auto rounded-md bg-gray-50 p-4 font-mono text-xs"
          >{{ bibtexContent }}</pre>
        <div class="flex gap-3">
          <UButton
            variant="outline"
            color="neutral"
            size="xs"
            leading-icon="i-material-symbols:content-copy-outline"
            trailing-icon="i-material-symbols:content-copy-outline"
            @click="copyBibTeX"
          >
            Copy
          </UButton>
          <UButton
            variant="outline"
            color="neutral"
            size="xs"
            leading-icon="i-material-symbols:download-2-outline"
            trailing-icon="i-material-symbols:download-2-outline"
            @click="exportBibTeX"
          >
            Download
          </UButton>
        </div>
      </div>
    </RecordSection>
  </EntityContent>
</template>

<script setup lang="ts">
import { computed } from "vue";
import EntityContent from "@/components/entity/EntityContent.vue";
import RecordSection from "@/components/entity/RecordSection.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import SourceExternalLink from "@/components/sources/SourceExternalLink.vue";
import type { Literature } from "@/types/entities/literature";
import { generateBibTeX, sanitizeFilename, downloadFile } from "@/utils/bibtex";
import { sentenceCase } from "@/utils/recordFields";

const props = defineProps<{
  data: Literature;
}>();

/** An edited book names its editors once, and types read as words. */
const record = computed<Literature>(() => ({
  ...props.data,
  author: props.data.author === props.data.editor ? null : props.data.author,
  itemType: sentenceCase(props.data.itemType ?? ""),
}));

const bibtexContent = computed(() => generateBibTeX(props.data));

const toast = useToast();

async function copyBibTeX() {
  try {
    await navigator.clipboard.writeText(bibtexContent.value);
    toast.add({
      title: "Copied!",
      description: "BibTeX citation copied to clipboard",
      icon: "i-material-symbols:check-circle",
      color: "success",
      duration: 3000,
    });
  } catch (err) {
    toast.add({
      title: "Copy failed",
      description: `Could not copy to clipboard: ${err instanceof Error ? err.message : String(err)}`,
      icon: "i-material-symbols:error-outline",
      color: "error",
      duration: 3000,
    });
  }
}

function exportBibTeX() {
  const rawTitle = props.data.title || "literature";
  const filename = `${sanitizeFilename(rawTitle)}.bib`;
  downloadFile(bibtexContent.value, filename, "application/x-bibtex");
}
</script>
