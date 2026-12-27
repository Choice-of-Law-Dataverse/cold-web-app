<template>
  <UCard>
    <template #header>
      <h3 class="text-cold-night text-lg font-semibold">
        Choose What to Publish
      </h3>
      <p class="text-cold-slate mt-1 text-sm">
        The selected fields are published as a new court decision, even if the
        decision is already in CoLD. Clear the ones you do not want to accept.
      </p>
    </template>

    <p v-if="isFetching" class="text-cold-slate text-sm">Loading…</p>
    <InlineError v-else-if="error" :error="error" />
    <p
      v-else-if="preview && preview.fields.length === 0"
      class="text-cold-slate text-sm"
    >
      This analysis has nothing to publish.
    </p>
    <div
      v-else-if="preview"
      class="flex max-h-[55vh] flex-col gap-2 overflow-y-auto"
    >
      <label
        v-for="entry in preview.fields"
        :key="entry.field"
        class="border-cold-gray flex cursor-pointer items-start gap-3 rounded-lg border px-3.5 py-3"
      >
        <input
          v-model="selectedFields"
          type="checkbox"
          class="mt-0.5 shrink-0"
          :value="entry.field"
        />
        <span class="min-w-0">
          <span class="text-cold-night block text-sm font-medium">
            {{ entry.field }}
          </span>
          <span
            class="text-cold-slate mt-0.5 line-clamp-3 text-sm wrap-anywhere whitespace-pre-line"
            >{{ entry.value }}</span
          >
        </span>
      </label>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-2">
        <span v-if="preview" class="text-cold-slate mr-auto text-sm">
          {{ selectedFields.length }} of {{ preview.fields.length }} selected
        </span>
        <UButton variant="ghost" color="neutral" @click="emit('cancel')">
          Cancel
        </UButton>
        <UButton
          color="success"
          :disabled="isFetching || !preview || selectedFields.length === 0"
          @click="approve"
        >
          Approve
        </UButton>
      </div>
    </template>
  </UCard>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useQuery } from "@tanstack/vue-query";
import InlineError from "@/components/ui/InlineError.vue";
import { useLogoWait } from "@/composables/useLogoWait";
import { useModerationApi } from "@/composables/useModerationApi";

const props = defineProps<{ suggestionId: number }>();

const emit = defineEmits<{
  approve: [selection: { fields: string[]; version: string }];
  cancel: [];
}>();

const { previewCourtDecision } = useModerationApi();

const selectedFields = ref<string[]>([]);

const {
  data: preview,
  isFetching,
  error,
} = useQuery({
  queryKey: computed(() => ["new-court-decision", props.suggestionId]),
  queryFn: () => previewCourtDecision(props.suggestionId),
  staleTime: 0,
  gcTime: 0,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
  throwOnError: false,
});

watch(preview, (current) => {
  selectedFields.value = (current?.fields ?? []).map((entry) => entry.field);
});

useLogoWait(isFetching);

function approve() {
  if (!preview.value) return;
  emit("approve", {
    fields: selectedFields.value,
    version: preview.value.version,
  });
}
</script>
