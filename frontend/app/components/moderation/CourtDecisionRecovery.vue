<template>
  <section class="border-cold-gray rounded-xl border p-6">
    <h2 class="text-lg font-semibold">Check the Interrupted Update</h2>
    <p class="mt-2">
      Check {{ pending.coldId }} in NocoDB (record {{ pending.recordId }}).
      Select only the changes that were saved. This records the outcome without
      writing to NocoDB again.
    </p>
    <label
      v-for="change in pending.changes"
      :key="change.field"
      class="mt-4 block"
    >
      <input
        v-model="savedFields"
        type="checkbox"
        :value="change.field"
        :disabled="saving"
      />
      <strong class="ml-2">{{ change.field }}</strong>
      <span class="mt-1 block text-sm break-words whitespace-pre-wrap"
        >Before — {{ change.current ?? "Empty" }}</span
      >
      <span class="block text-sm break-words whitespace-pre-wrap"
        >Proposed — {{ change.proposed }}</span
      >
    </label>
    <p
      v-if="savedFields.length && savedFields.length < pending.changes.length"
      class="mt-4"
    >
      Approval closes this review. Add any remaining changes in NocoDB.
    </p>
    <label class="mt-5 block">
      <input v-model="verified" type="checkbox" :disabled="saving" />
      I checked the record in NocoDB.
    </label>
    <UAlert v-if="error" color="error" :title="error" class="mt-3" />
    <UButton
      class="mt-4"
      :disabled="!verified"
      :loading="saving"
      @click="resolve"
    >
      {{
        savedFields.length
          ? "Approve Verified Changes"
          : "Nothing Saved — Return to Review"
      }}
    </UButton>
  </section>
</template>

<script setup lang="ts">
import { ref } from "vue";
import type { components } from "@/types/api-schema";
import { useModerationApi } from "@/composables/useModerationApi";
import { useLogoWait } from "@/composables/useLogoWait";

const props = defineProps<{
  suggestionId: number;
  pending: components["schemas"]["PendingCourtDecisionUpdate"];
}>();
const emit = defineEmits<{
  resolved: [message: string];
  returned: [message: string];
  failed: [];
}>();
const { reconcileCourtDecision } = useModerationApi();
const savedFields = ref<string[]>([]);
const verified = ref(false);
const saving = ref(false);
const error = ref("");
useLogoWait(saving);

async function resolve() {
  if (!verified.value || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const result = await reconcileCourtDecision(props.suggestionId, {
      operationId: props.pending.operationId,
      savedFields: savedFields.value,
    });
    if (savedFields.value.length) emit("resolved", result.message);
    else emit("returned", result.message);
  } catch (err) {
    error.value =
      err instanceof Error ? err.message : "Could not record the outcome.";
    emit("failed");
  } finally {
    saving.value = false;
  }
}
</script>
