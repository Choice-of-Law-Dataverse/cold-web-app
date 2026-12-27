<template>
  <section class="update-panel" aria-labelledby="update-panel-title">
    <h2 id="update-panel-title" class="text-cold-night text-lg font-semibold">
      Is This Decision Already in CoLD?
    </h2>
    <p class="text-cold-slate mt-1 text-sm">
      Search for it first. If it is there, add this analysis to the existing
      record instead of approving a duplicate.
    </p>

    <form class="mt-4 flex gap-2" @submit.prevent="search">
      <UInput
        v-model="searchText"
        :disabled="updating"
        class="flex-1"
        icon="i-heroicons-magnifying-glass"
        placeholder="Case name or citation"
        aria-label="Search existing court decisions"
      />
      <UButton
        type="submit"
        :disabled="updating || !searchText.trim()"
        variant="outline"
        color="neutral"
        >Search</UButton
      >
    </form>

    <p
      v-if="searching && !isFetchingNextPage"
      class="text-cold-slate mt-4 text-sm"
    >
      Searching…
    </p>
    <InlineError
      v-else-if="searchError && matches.length === 0"
      class="mt-4"
      :error="searchError"
    />
    <p
      v-else-if="submittedText && matches.length === 0"
      class="text-cold-slate mt-4 text-sm"
    >
      No existing decision contains all of these words. Try fewer, such as the
      name of one party.
    </p>
    <template v-else-if="matches.length > 0">
      <p class="text-cold-slate mt-4 text-sm">
        Showing {{ matches.length }} of
        {{ searchPages?.pages[0]?.totalMatches }} decisions
      </p>
      <ul class="mt-2 flex flex-col gap-2">
        <li v-for="match in matches" :key="match.coldId">
          <button
            type="button"
            class="match"
            :class="{ 'match--selected': match.coldId === selectedId }"
            :aria-pressed="match.coldId === selectedId"
            :disabled="updating"
            @click="select(match.coldId)"
          >
            <span class="text-cold-night text-sm font-medium">
              {{ match.title }}
            </span>
            <span class="text-cold-slate text-xs">{{ match.details }}</span>
          </button>
        </li>
      </ul>
      <InlineError v-if="searchError" class="mt-3" :error="searchError" />
      <UButton
        v-if="hasNextPage"
        class="mt-3"
        color="neutral"
        variant="outline"
        :loading="isFetchingNextPage"
        :disabled="updating"
        @click="fetchNextPage()"
        >Load More</UButton
      >
    </template>

    <UAlert
      v-if="updateError"
      class="mt-4"
      color="error"
      variant="subtle"
      :title="updateError"
    />

    <div v-if="selectedId" class="mt-6">
      <p v-if="comparing" class="text-cold-slate text-sm">Comparing…</p>
      <InlineError v-else-if="comparisonError" :error="comparisonError" />
      <p
        v-else-if="comparison && comparison.changes.length === 0"
        class="text-cold-slate text-sm"
      >
        No changes are available for {{ selectedId }}.
        <template v-if="!updateError"
          >If the decision is complete, you can reject this
          submission.</template
        >
      </p>
      <template v-else-if="comparison">
        <h3 class="text-cold-night text-sm font-semibold">
          Choose What to Write to {{ selectedId }}
        </h3>
        <p class="text-cold-slate mt-1 text-sm">
          Empty fields are selected for you. Selecting a field that has a value
          replaces it, except that obiter dicta and dissenting opinions are
          added to the Court's Position. Unselected fields stay as they are. Not
          listed: fields that already match, and a jurisdiction or PDF the
          record already has.
        </p>

        <div class="mt-3 flex flex-col gap-3">
          <label
            v-for="change in comparison.changes"
            :key="change.field"
            class="change"
          >
            <span class="flex items-center gap-2">
              <input
                v-model="selectedFields"
                type="checkbox"
                :value="change.field"
                :disabled="updating"
              />
              <span class="text-cold-night text-sm font-medium">
                {{ change.field }}
              </span>
              <UBadge
                v-if="change.current !== null"
                color="warning"
                variant="subtle"
                size="sm"
              >
                Has a value
              </UBadge>
            </span>
            <span class="mt-2 grid gap-4 sm:grid-cols-2">
              <span>
                <span class="value-label">In CoLD now</span>
                <span class="value">{{ change.current ?? "Empty" }}</span>
              </span>
              <span>
                <span class="value-label">From this analysis</span>
                <span class="value">{{ change.proposed }}</span>
              </span>
            </span>
          </label>
        </div>

        <UButton
          class="mt-4"
          color="success"
          size="lg"
          data-testid="update-court-decision"
          :loading="updating"
          :disabled="disabled || selectedFields.length === 0"
          @click="update"
        >
          Update {{ selectedId }}
        </UButton>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useInfiniteQuery, useQuery } from "@tanstack/vue-query";
import InlineError from "@/components/ui/InlineError.vue";
import { useLogoWait } from "@/composables/useLogoWait";
import { useModerationApi } from "@/composables/useModerationApi";
import { courtDecisionTitle } from "@/utils/courtDecisionTitle";

const props = defineProps<{
  suggestionId: number;
  citation: string;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  updated: [message: string];
  failed: [message: string];
}>();

const updating = defineModel<boolean>("updating", { default: false });

const { compareWithCourtDecision, updateCourtDecision, findCourtDecisions } =
  useModerationApi();

const searchText = ref(props.citation);
const submittedText = ref(props.citation.trim());
const selectedId = ref<string | null>(null);
const selectedFields = ref<string[]>([]);
const updateError = ref<string | null>(null);

const {
  data: searchPages,
  isFetching: searching,
  isFetchingNextPage,
  fetchNextPage,
  hasNextPage,
  refetch: searchAgain,
  error: searchError,
} = useInfiniteQuery({
  queryKey: computed(() => ["moderation-court-decisions", submittedText.value]),
  enabled: computed(() => Boolean(submittedText.value)),
  initialPageParam: 1,
  queryFn: ({ pageParam, queryKey }) =>
    findCourtDecisions(queryKey[1] ?? "", pageParam),
  getNextPageParam: (last, pages) => {
    const shown = pages.reduce((total, page) => total + page.results.length, 0);
    return last.results.length && shown < last.totalMatches
      ? pages.length + 1
      : undefined;
  },
  staleTime: 0,
  gcTime: 0,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
  throwOnError: false,
});

const matches = computed(() =>
  (searchPages.value?.pages ?? [])
    .flatMap((page) => page.results)
    .map((decision) => {
      const title = courtDecisionTitle(
        decision.caseTitle,
        decision.caseCitation,
      );
      const citation =
        decision.caseCitation === title ? null : decision.caseCitation;
      return {
        coldId: decision.coldId,
        title: title || decision.coldId,
        details: [decision.coldId, citation, decision.date]
          .filter(Boolean)
          .join(" · "),
      };
    }),
);

const {
  data: comparison,
  isFetching: comparing,
  error: comparisonError,
  refetch: compareAgain,
} = useQuery({
  queryKey: computed(() => [
    "court-decision-comparison",
    props.suggestionId,
    selectedId.value,
  ]),
  queryFn: () =>
    compareWithCourtDecision(props.suggestionId, selectedId.value ?? ""),
  enabled: computed(() => selectedId.value !== null),
  staleTime: 0,
  gcTime: 0,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
  throwOnError: false,
});

watch(comparison, (current) => {
  selectedFields.value = (current?.changes ?? [])
    .filter((change) => change.current === null)
    .map((change) => change.field);
});

useLogoWait(() => searching.value || comparing.value || updating.value);

function select(coldId: string) {
  updateError.value = null;
  selectedId.value = coldId;
}

function search() {
  if (updating.value || !searchText.value.trim()) return;
  updateError.value = null;
  selectedId.value = null;
  if (submittedText.value === searchText.value.trim()) {
    void searchAgain();
    return;
  }
  submittedText.value = searchText.value.trim();
}

async function update() {
  if (!selectedId.value || !comparison.value) return;
  updating.value = true;
  updateError.value = null;
  try {
    const result = await updateCourtDecision(
      props.suggestionId,
      selectedId.value,
      {
        fields: selectedFields.value,
        version: comparison.value.version,
      },
    );
    emit("updated", result.message);
  } catch (err: unknown) {
    updateError.value =
      err instanceof Error ? err.message : "Failed to update court decision";
  } finally {
    updating.value = false;
  }
  if (updateError.value) {
    emit("failed", updateError.value);
    void compareAgain();
  }
}
</script>

<style scoped>
.update-panel {
  margin-bottom: 2rem;
  padding: 1.25rem 1.5rem;
  border: 1px solid var(--color-cold-gray);
  border-radius: 12px;
}

.match {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: 0.125rem;
  padding: 0.625rem 0.875rem;
  border: 1px solid var(--color-cold-gray);
  border-radius: 8px;
  text-align: left;
  cursor: pointer;
}

.match:hover,
.match--selected {
  border-color: var(--color-cold-purple);
}

.match--selected {
  background: var(--gradient-subtle);
}

.change {
  display: block;
  padding: 0.75rem 0.875rem;
  border: 1px solid var(--color-cold-gray);
  border-radius: 8px;
  cursor: pointer;
}

.value-label,
.value {
  display: block;
  font-size: 0.75rem;
  color: var(--color-cold-slate);
}

.value {
  margin-top: 0.25rem;
  max-height: 12rem;
  overflow-y: auto;
  font-size: 0.875rem;
  color: var(--color-cold-night);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
