<template>
  <section class="review-panel" aria-labelledby="review-panel-title">
    <h2 id="review-panel-title" class="text-cold-night text-lg font-semibold">
      Is This Decision Already in CoLD?
    </h2>
    <p class="text-cold-slate mt-1 text-sm">
      Search for it first. Pick the matching decision to update it, or create a
      new one if it is not there.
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
      No existing decision has this case number or all of these words. Try only
      the number, or the name of one party.
    </p>
    <template v-else-if="matches.length > 0">
      <p class="text-cold-slate mt-4 text-sm">
        Showing {{ matches.length }} of
        {{ searchPages?.pages[0]?.totalMatches }} decisions
      </p>
      <ul class="mt-2 flex flex-col gap-2">
        <li v-for="match in matches" :key="match.coldId">
          <DecisionChoice
            :title="match.title"
            :details="match.details"
            :selected="match.coldId === target"
            :disabled="updating"
            @click="select(match.coldId)"
          />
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

    <div class="mt-4" data-testid="same-date">
      <InlineError v-if="sameDateError" :error="sameDateError" />
      <template v-else-if="sameDate">
        <p v-if="sameDateNote" class="text-cold-slate text-sm">
          {{ sameDateNote }}
        </p>
        <ul v-if="otherSameDate.length > 0" class="mt-2 flex flex-col gap-2">
          <li v-for="match in otherSameDate" :key="match.coldId">
            <DecisionChoice
              :title="match.title"
              :details="match.details"
              :selected="match.coldId === target"
              :disabled="updating"
              @click="select(match.coldId)"
            />
          </li>
        </ul>
      </template>
    </div>

    <DecisionChoice
      :title="
        matches.length > 0 || otherSameDate.length > 0
          ? 'None of these: create a new decision'
          : 'Create a new decision'
      "
      details="Adds this analysis to CoLD as its own record"
      :selected="isNew"
      is-new
      :disabled="updating"
      data-testid="choose-new"
      @click="select(NEW_DECISION)"
    />

    <div
      v-if="target"
      class="review"
      :class="isNew ? 'review--new' : 'review--update'"
      data-testid="review"
    >
      <div class="review-header">
        <UBadge
          :color="isNew ? 'success' : 'primary'"
          :class="{ 'text-cold-night': isNew }"
          variant="solid"
          size="lg"
        >
          {{ isNew ? "New Decision" : "Update" }}
        </UBadge>
        <div class="min-w-0">
          <h3 class="text-cold-night text-base font-semibold">
            {{
              isNew
                ? "You Are Creating a New Decision"
                : `You Are Updating ${target}`
            }}
          </h3>
          <p class="text-cold-slate text-sm">
            <template v-if="isNew">
              A new record is added to CoLD. No existing decision changes.
            </template>
            <template v-else>
              {{ selectedTitle }} is changed in CoLD. No new record is added.
            </template>
          </p>
        </div>
      </div>

      <div class="p-4">
        <p v-if="comparing" class="text-cold-slate text-sm">
          {{ isNew ? "Loading…" : "Comparing…" }}
        </p>
        <InlineError v-else-if="comparisonError" :error="comparisonError" />
        <p
          v-else-if="comparison && comparison.changes.length === 0"
          class="text-cold-slate text-sm"
        >
          <template v-if="isNew"
            >This analysis has nothing to publish.</template
          >
          <template v-else>
            No changes are available for {{ target }}.
            <template v-if="!updateError"
              >If the decision is complete, you can reject this
              submission.</template
            >
          </template>
        </p>
        <template v-else-if="comparison">
          <p class="text-cold-slate text-sm">
            <template v-if="isNew">
              Every field is selected. Clear the ones you do not want to accept.
            </template>
            <template v-else>
              Empty fields are selected for you. Selecting a field that has a
              value replaces it. Unselected fields stay as they are, and so do
              obiter dicta and dissenting opinions when you replace only the
              Court's Position. Not listed: fields that already match, and a
              jurisdiction or PDF the record already has.
            </template>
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
              <span
                class="mt-2 grid gap-4"
                :class="{ 'sm:grid-cols-2': !isNew }"
              >
                <span v-if="!isNew">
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

          <div class="mt-4 flex flex-wrap items-center gap-3">
            <UButton
              :color="isNew ? 'success' : 'primary'"
              :class="{ 'text-cold-night': isNew }"
              size="lg"
              data-testid="submit-decision"
              :loading="updating"
              :disabled="disabled || selectedFields.length === 0"
              @click="submit"
            >
              {{ isNew ? "Create New Decision" : `Update ${target}` }}
            </UButton>
            <span class="text-cold-slate text-sm">
              {{ selectedFields.length }} of
              {{ comparison.changes.length }} fields selected
            </span>
          </div>
        </template>
      </div>
    </div>

    <UAlert
      v-if="updateError"
      class="mt-4"
      color="error"
      variant="subtle"
      :title="updateError"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useInfiniteQuery, useQuery } from "@tanstack/vue-query";
import DecisionChoice from "@/components/moderation/DecisionChoice.vue";
import InlineError from "@/components/ui/InlineError.vue";
import { useLogoWait } from "@/composables/useLogoWait";
import {
  useModerationApi,
  type CourtDecisionMatch,
  type ModerationResponse,
} from "@/composables/useModerationApi";
import { courtDecisionTitle } from "@/utils/courtDecisionTitle";

const props = defineProps<{
  suggestionId: number;
  citation: string;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  updated: [result: ModerationResponse];
  failed: [message: string];
}>();

const updating = defineModel<boolean>("updating", { default: false });

const {
  compareWithCourtDecision,
  createCourtDecision,
  findCourtDecisions,
  findSameDateDecisions,
  previewCourtDecision,
  updateCourtDecision,
} = useModerationApi();

const NEW_DECISION = "new";

const searchText = ref(props.citation);
const submittedText = ref(props.citation.trim());
/** What the moderator writes to: the CoLD ID of an existing decision, or a new one. */
const target = ref<string | null>(null);
const isNew = computed(() => target.value === NEW_DECISION);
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
  (searchPages.value?.pages ?? []).flatMap((page) => page.results).map(choice),
);

const {
  data: sameDate,
  isFetching: findingSameDate,
  error: sameDateError,
} = useQuery({
  queryKey: computed(() => ["same-date-decisions", props.suggestionId]),
  queryFn: () => findSameDateDecisions(props.suggestionId),
  staleTime: 0,
  gcTime: 0,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
  throwOnError: false,
});

/** Decisions with the jurisdiction and date of the analysis that the search does not already list. */
const otherSameDate = computed(() => {
  const listed = new Set(matches.value.map((match) => match.coldId));
  return (sameDate.value?.results ?? [])
    .filter((decision) => !listed.has(decision.coldId))
    .map(choice);
});

const sameDateNote = computed(() => {
  if (!sameDate.value) return null;
  const { jurisdiction, date, results } = sameDate.value;
  if (!jurisdiction || !date) {
    const missing = [
      jurisdiction ? null : "a jurisdiction that CoLD knows",
      date ? null : "a full judgment date",
    ].filter(Boolean);
    return `This analysis does not have ${missing.join(" or ")}, so decisions with the same jurisdiction and date could not be looked up.`;
  }
  const year = date.slice(-4);
  if (results.length === 0)
    return `CoLD has no decision from ${jurisdiction} dated ${date}, or with only the year ${year}.`;
  if (otherSameDate.value.length === 0) return null;
  return `From ${jurisdiction} and dated ${date}, or with only the year ${year}:`;
});

const selectedTitle = computed(
  () =>
    [...matches.value, ...otherSameDate.value].find(
      (match) => match.coldId === target.value,
    )?.title ?? target.value,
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
    target.value,
  ]),
  queryFn: () => loadChanges(target.value ?? ""),
  enabled: computed(() => target.value !== null),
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

useLogoWait(
  () =>
    searching.value ||
    findingSameDate.value ||
    comparing.value ||
    updating.value,
);

function choice(decision: CourtDecisionMatch) {
  const title = courtDecisionTitle(decision.caseTitle, decision.caseCitation);
  const citation =
    decision.caseCitation === title ? null : decision.caseCitation;
  return {
    coldId: decision.coldId,
    title: title || decision.coldId,
    details: [decision.coldId, citation, decision.date]
      .filter(Boolean)
      .join(" · "),
  };
}

async function loadChanges(chosen: string) {
  if (chosen !== NEW_DECISION)
    return compareWithCourtDecision(props.suggestionId, chosen);
  const { version, fields } = await previewCourtDecision(props.suggestionId);
  return {
    version,
    changes: fields.map(({ field, value }) => ({
      field,
      current: null,
      proposed: value,
    })),
  };
}

function select(chosen: string) {
  updateError.value = null;
  target.value = chosen;
}

function search() {
  if (updating.value || !searchText.value.trim()) return;
  updateError.value = null;
  target.value = null;
  if (submittedText.value === searchText.value.trim()) {
    void searchAgain();
    return;
  }
  submittedText.value = searchText.value.trim();
}

async function submit() {
  if (!target.value || !comparison.value) return;
  const body = {
    fields: selectedFields.value,
    version: comparison.value.version,
  };
  updating.value = true;
  updateError.value = null;
  try {
    const result = isNew.value
      ? await createCourtDecision(props.suggestionId, body)
      : await updateCourtDecision(props.suggestionId, target.value, body);
    emit("updated", result);
  } catch (err: unknown) {
    updateError.value =
      err instanceof Error ? err.message : "Failed to save the court decision";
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
.review-panel {
  margin-bottom: 2rem;
  padding: 1.25rem 1.5rem;
  border: 1px solid var(--color-cold-gray);
  border-radius: 12px;
}

.review {
  margin-top: 1.5rem;
  overflow: hidden;
  border: 2px solid;
  border-radius: 12px;
}

.review--new {
  border-color: var(--color-cold-green);
}

.review--update {
  border-color: var(--color-cold-purple);
}

.review-header {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  padding: 0.875rem 1rem;
}

.review--new .review-header {
  background: var(--color-cold-green-alpha-10);
}

.review--update .review-header {
  background: var(--color-cold-purple-alpha);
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
