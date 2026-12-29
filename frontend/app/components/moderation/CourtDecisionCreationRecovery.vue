<template>
  <section class="border-cold-gray mb-6 rounded-xl border p-6">
    <h2 class="text-lg font-semibold">Check the Interrupted Creation</h2>
    <p class="mt-2">
      The request to create a court decision started on
      {{ new Date(pending.startedAt).toLocaleString() }}.
      <template v-if="pending.recordId !== null">
        Check record {{ pending.recordId }} in NocoDB. If it is wrong, delete it
        there before returning to review.
      </template>
      <template v-else>
        NocoDB did not confirm a record ID. Check recent entries in Court
        Decisions in NocoDB against the selected values below. If you are unsure
        whether the record was created, leave this review open.
      </template>
      Add any missing fields, jurisdiction, or PDF directly in NocoDB.
      Confirming here only records the outcome.
    </p>
    <dl class="my-4 space-y-3">
      <div v-for="(value, field) in pending.fields" :key="field">
        <dt class="font-semibold">{{ field }}</dt>
        <dd class="text-sm break-words whitespace-pre-wrap">{{ value }}</dd>
      </div>
    </dl>
    <fieldset :disabled="saving" class="space-y-3">
      <legend class="mb-2 font-semibold">What did you find in NocoDB?</legend>
      <label class="block">
        <input v-model="outcome" type="radio" value="created" />
        {{
          pending.recordId === null
            ? "I found the new record."
            : `Record ${pending.recordId} is the new record.`
        }}
      </label>
      <label
        v-if="outcome === 'created' && pending.recordId === null"
        class="block"
      >
        NocoDB record ID
        <input
          v-model="enteredId"
          class="border-cold-gray ml-2 w-36 rounded border p-2"
          inputmode="numeric"
          placeholder="Numeric ID"
        />
      </label>
      <label class="block">
        <input v-model="outcome" type="radio" value="absent" />
        {{
          pending.recordId === null
            ? "I verified that no record was created."
            : `Record ${pending.recordId} is no longer in NocoDB.`
        }}
      </label>
    </fieldset>
    <label class="mt-4 block">
      <input v-model="verified" type="checkbox" :disabled="saving || !ready" />
      {{
        outcome === "absent"
          ? "I understand that returning to review allows another creation attempt."
          : "I checked that this record matches the selected values."
      }}
    </label>
    <UAlert v-if="error" color="error" :title="error" class="mt-3" />
    <UButton
      class="mt-4"
      :disabled="!ready || !verified || saving"
      :loading="saving"
      @click="resolve"
    >
      {{
        outcome !== "absent"
          ? "Approve Verified Record"
          : pending.recordId === null
            ? "No Record Created — Return to Review"
            : "Record Deleted — Return to Review"
      }}
    </UButton>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { components } from "@/types/api-schema";
import { useModerationApi } from "@/composables/useModerationApi";
import { useLogoWait } from "@/composables/useLogoWait";

const props = defineProps<{
  suggestionId: number;
  pending: components["schemas"]["PendingCourtDecisionCreation"];
}>();
const emit = defineEmits<{
  resolved: [message: string];
  returned: [message: string];
  failed: [];
}>();
const { reconcileCreation } = useModerationApi();
const outcome = ref<"created" | "absent" | null>(
  props.pending.recordId === null ? null : "created",
);
const enteredId = ref("");
const verified = ref(false);
const saving = ref(false);
const error = ref("");
useLogoWait(saving);

const recordId = computed(() => {
  if (outcome.value !== "created") return null;
  if (props.pending.recordId !== null) return props.pending.recordId;
  if (!/^[1-9]\d*$/.test(enteredId.value)) return null;
  const id = Number(enteredId.value);
  return Number.isSafeInteger(id) ? id : null;
});
const ready = computed(
  () => outcome.value === "absent" || recordId.value !== null,
);

watch([outcome, enteredId], () => {
  verified.value = false;
  error.value = "";
});

async function resolve() {
  if (!ready.value || !verified.value || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const result = await reconcileCreation(props.suggestionId, {
      operationId: props.pending.operationId,
      recordId: recordId.value,
    });
    if (result.status === "pending") emit("returned", result.message);
    else emit("resolved", result.message);
  } catch (err) {
    error.value =
      err instanceof Error ? err.message : "Could not record the outcome.";
    emit("failed");
  } finally {
    saving.value = false;
  }
}
</script>
