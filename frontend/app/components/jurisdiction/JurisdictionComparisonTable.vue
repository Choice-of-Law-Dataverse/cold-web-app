<template>
  <UCard
    id="questions-and-answers"
    :ui="{
      body: '!p-0',
      header: 'border-b-0 px-6 py-5',
    }"
  >
    <template #header>
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h3 class="comparison-title">Comparison</h3>
        <span class="flex flex-wrap gap-1.5">
          <UButton
            to="/learn/methodology"
            color="primary"
            variant="ghost"
            size="xs"
            leading-icon="i-material-symbols:school-outline"
          >
            Methodology
          </UButton>
          <UButton
            to="/learn/glossary"
            color="primary"
            variant="ghost"
            size="xs"
            leading-icon="i-material-symbols:dictionary-outline"
          >
            Glossary
          </UButton>
        </span>
      </div>
    </template>

    <template #default>
      <!-- Gradient divider between header and content -->
      <GradientTopBorder />

      <div class="overflow-hidden px-6 py-5">
        <div v-if="!isSingleJurisdiction || allJurisdictionsData" class="mb-6">
          <div
            class="flex flex-col items-stretch gap-4 md:flex-row md:items-center"
          >
            <h4 class="comparison-label">Add comparison with</h4>

            <!-- Loading state -->
            <div v-if="jurisdictionsLoading" class="flex items-center gap-2">
              <LoadingBar />
            </div>

            <InlineError
              v-else-if="jurisdictionsError"
              :error="jurisdictionsError"
            />

            <div
              v-else
              class="flex flex-1 flex-col gap-4 md:flex-row md:items-center"
            >
              <JurisdictionSelectMenu
                v-model="selectedJurisdiction"
                :jurisdictions="allJurisdictionsData || []"
                :excluded-codes="excludedJurisdictionCodes"
                placeholder="Jurisdiction"
                @jurisdiction-selected="handleAddJurisdiction"
              />
            </div>
          </div>

          <div v-if="verdict?.stats" class="comparison-match-stats-wrapper">
            <div
              class="comparison-match-stats"
              :aria-busy="isVerdictPending || undefined"
            >
              <UIcon
                name="i-material-symbols:check-circle-rounded"
                class="comparison-match-stats__icon"
              />
              <RollingPercentage
                class="comparison-match-stats__value"
                :value="verdict.stats.percentage"
              />
              <span class="comparison-match-stats__label">
                matching answers
                <span class="comparison-match-stats__detail">
                  ({{ verdict.stats.matching }} of {{ verdict.stats.total }}
                  {{ verdict.stats.total === 1 ? "question" : "questions" }})
                </span>
              </span>
              <span
                class="comparison-match-stats__divider"
                aria-hidden="true"
              />
              <button
                type="button"
                class="comparison-caveats__trigger"
                :aria-expanded="showCaveats"
                @click="showCaveats = !showCaveats"
              >
                <UIcon
                  name="i-material-symbols:info-outline"
                  class="comparison-caveats__trigger-icon"
                />
                About these numbers
              </button>
            </div>
          </div>
          <div
            v-if="verdict?.stats && showCaveats"
            class="comparison-caveats__body"
          >
            <p>A few caveats should be expressed at the outset:</p>
            <ul>
              <li>
                Simplification may be necessary to concentrate on a limited
                number of key options that legislators, courts, or further
                authorities may have when implementing, interpreting, or
                applying a specific rule regarding an issue addressed in the
                <NuxtLink to="/learn/methodology#questionnaire">
                  Questionnaire </NuxtLink
                >.
              </li>
              <li>
                Similarly, it is difficult to adequately compare the individual
                instruments or jurisdictions in view of the different legal
                methods used in various parts of the world, and the varying
                degree of sophistication. A certain degree of asymmetry of
                information must be taken into consideration; while some
                specialists were able to rely on sophisticated codifications of
                PIL rules, or numerous court decisions and academic writings,
                such privileges were not available to specialists of some of the
                countries where party choice of law is limited, or rarely
                practiced.
              </li>
              <li>
                Finally, CoLD deals with legal cultures that address choice of
                law problems in different ways, as prominently illustrated by
                the dichotomy between common-law and civil-law jurisdictions.
                For example, various jurisdictions based in the common-law
                tradition have not enacted PIL codifications addressing party
                choice of law, whereas many civil law-based jurisdictions have
                enacted, or are in the process of enacting, such codifications.
                These differences have a direct impact on the methods used by
                courts and practitioners to apply, and interpret, rules dealing
                with choice of law, the results of which are sometimes difficult
                to compare.
              </li>
              <li>
                At times, a sophisticated user may find that the Jurisdiction
                Comparison tool is an attempt to compare apples with oranges.
                This phenomenon is not atypical in comparative law. We strongly
                recommend consulting the additional information linked to the
                answers (by clicking on it).
              </li>
            </ul>
            <h4 class="comparison-caveats__heading">
              Availability of information
            </h4>
            <p>
              Many specialists in private international law, with a focus on
              their respective jurisdictions, have contributed to the data
              collection. Their names are indicated in the country report.
              Nevertheless, certain jurisdictions may contain more data points
              than others. This might be related to:
            </p>
            <ul>
              <li>availability of information about choice of law rules;</li>
              <li>
                importance of the jurisdiction from an economic, social, or
                cultural perspective;
              </li>
              <li>availability of specialists.</li>
            </ul>
          </div>
        </div>

        <div
          v-if="isSingleJurisdiction && (loading || answersLoading)"
          class="flex flex-col space-y-3 py-8"
        >
          <LoadingBar />
          <LoadingBar />
          <LoadingBar />
        </div>

        <InlineError
          v-else-if="questionsError || answersError"
          :error="questionsError || answersError"
        />

        <div v-else-if="isSingleJurisdiction" class="question-list">
          <template v-for="item in groupedRows" :key="item.key">
            <div v-if="item.type === 'theme-header'" class="theme-header">
              <span class="theme-header__name">{{ item.theme }}</span>
            </div>
            <div
              v-else
              :id="`question-${item.row.id}`"
              class="question-row flex flex-col gap-2 py-3.5 md:flex-row md:items-center md:gap-4"
              :style="{ paddingLeft: `calc(1.5rem + ${item.row.level * 2}em)` }"
            >
              <div
                class="min-w-0 flex-1 text-sm whitespace-pre-line"
                :class="{ 'font-semibold': isBoldQuestion(item.row.id) }"
              >
                <span class="inline-block max-w-[68ch]">{{
                  item.row.question
                }}</span>
              </div>

              <div
                class="flex shrink-0 items-center md:w-[200px] md:justify-end"
              >
                <UTooltip
                  v-if="item.row.answer"
                  :text="item.row.answer"
                  :disabled="shouldShowDash(item.row.answer)"
                  :delay-duration="300"
                >
                  <a
                    :href="item.row.answerLink"
                    class="answer-button max-w-full truncate"
                    :aria-current="
                      isAnswerOpen(jurisdictionCodes[0]!, item.row.id)
                        ? 'true'
                        : undefined
                    "
                    @click="
                      handleAnswerClick(
                        $event,
                        jurisdictionCodes[0]!,
                        item.row.id,
                      )
                    "
                  >
                    <template v-if="shouldShowDash(item.row.answer)">
                      —
                    </template>
                    <span v-else class="truncate">{{ item.row.answer }}</span>
                  </a>
                </UTooltip>
                <span v-else class="answer-button text-gray-400">—</span>
              </div>
            </div>
          </template>
        </div>

        <div v-else ref="comparison">
          <div class="mb-6 flex flex-wrap gap-2 md:hidden">
            <UBadge
              v-for="(jurisdiction, index) in jurisdictions"
              :key="jurisdiction.coldId || jurisdiction.name"
              color="neutral"
              variant="soft"
              :class="
                index > 0
                  ? 'text-md cursor-pointer hover:bg-gray-200'
                  : 'text-md'
              "
              :aria-label="
                index > 0
                  ? `Remove ${jurisdiction.name} from comparison`
                  : jurisdiction.name
              "
              @click="
                index > 0 ? removeJurisdiction(jurisdiction.coldId) : null
              "
            >
              <div class="inline-flex items-center gap-2">
                <img
                  v-if="jurisdiction.avatar"
                  :src="jurisdiction.avatar"
                  :alt="`${jurisdiction.name} flag`"
                  class="h-3.5 w-5 rounded-sm object-cover"
                />
                <span>{{ jurisdictionLabel(jurisdiction) }}</span>
                <UIcon
                  v-if="index > 0"
                  name="i-heroicons-x-mark-20-solid"
                  class="h-4 w-4"
                />
              </div>
            </UBadge>
          </div>

          <div
            class="hidden md:block"
            :class="{ 'overflow-x-auto': isScrollable }"
          >
            <div
              data-testid="comparison-grid"
              class="comparison-grid"
              :class="{ 'comparison-grid--making-room': isMakingRoom }"
              :style="{ gridTemplateColumns }"
            >
              <div
                class="comparison-header-cell sticky top-0 bg-white py-3"
                :class="isScrollable ? 'sticky-col-1' : ''"
              >
                <span class="comparison-header-label">Question</span>
              </div>
              <div
                v-for="(jurisdiction, index) in jurisdictions"
                :key="'h-' + (jurisdiction.coldId || jurisdiction.name)"
                :data-column="jurisdiction.coldId"
                data-column-header
                class="comparison-header-cell sticky top-0 bg-white py-3 text-center"
                :class="index === 0 && isScrollable ? 'sticky-col-2' : ''"
                :style="
                  index === 0 && isScrollable ? { left: stickyColLeft } : {}
                "
              >
                <button
                  type="button"
                  class="jurisdiction-action-button"
                  :class="{ removable: index > 0 }"
                  :aria-label="
                    index > 0
                      ? `Remove ${jurisdiction.name} from comparison`
                      : jurisdiction.name
                  "
                  :disabled="index === 0"
                  @click="
                    index > 0 ? removeJurisdiction(jurisdiction.coldId) : null
                  "
                >
                  <img
                    v-if="jurisdiction.avatar"
                    :src="jurisdiction.avatar"
                    :alt="`${jurisdiction.name} flag`"
                    class="h-3.5 w-5 flex-shrink-0 rounded-sm object-cover"
                  />
                  <span class="min-w-0 truncate">{{
                    jurisdictionLabel(jurisdiction)
                  }}</span>
                  <UIcon
                    v-if="index > 0"
                    name="i-heroicons-x-mark-20-solid"
                    class="h-4 w-4 flex-shrink-0"
                  />
                </button>
              </div>
              <div
                class="comparison-header-cell comparison-header-cell--match sticky top-0 bg-white py-3"
                :class="isScrollable ? 'sticky-col-match' : ''"
                aria-hidden="true"
              />

              <template v-for="item in groupedRows" :key="item.key">
                <div
                  v-if="item.type === 'theme-header'"
                  class="comparison-theme-header"
                >
                  <span class="theme-header__name">{{ item.theme }}</span>
                  <span
                    v-if="item.stats"
                    class="theme-header__stats pending-verdict"
                    :aria-busy="isVerdictPending || undefined"
                  >
                    {{ item.stats.percentage }}% match
                    <span class="theme-header__stats-detail">
                      ({{ item.stats.matching }} of {{ item.stats.total }})
                    </span>
                  </span>
                </div>
                <div v-else class="comparison-row">
                  <div
                    :id="`question-${item.row.id}`"
                    class="comparison-cell comparison-cell--question text-sm whitespace-pre-line"
                    :class="[
                      { 'font-semibold': isBoldQuestion(item.row.id) },
                      { 'sticky-col-1': isScrollable },
                    ]"
                    :style="{ paddingLeft: `${item.row.level * 2}em` }"
                  >
                    {{ item.row.question }}
                  </div>

                  <div
                    v-for="(jurisdiction, jIndex) in jurisdictions"
                    :key="jurisdiction.coldId || jurisdiction.name"
                    :data-column="jurisdiction.coldId"
                    class="comparison-cell comparison-cell--answer"
                    :class="{ 'sticky-col-2': jIndex === 0 && isScrollable }"
                    :style="
                      jIndex === 0 && isScrollable
                        ? { left: stickyColLeft }
                        : {}
                    "
                  >
                    <div
                      v-if="
                        answersLoading &&
                        !hasAnswersForJurisdiction(jurisdiction.coldId)
                      "
                    >
                      <USkeleton class="h-4 w-16" />
                    </div>
                    <UTooltip
                      v-else-if="
                        jurisdiction.coldId &&
                        item.row.answers?.[jurisdiction.coldId]
                      "
                      :text="item.row.answers[jurisdiction.coldId]"
                      :disabled="
                        shouldShowDash(item.row.answers[jurisdiction.coldId])
                      "
                      :delay-duration="300"
                    >
                      <a
                        :href="getAnswerLink(jurisdiction.coldId, item.row.id)"
                        class="answer-button"
                        :aria-current="
                          isAnswerOpen(jurisdiction.coldId, item.row.id)
                            ? 'true'
                            : undefined
                        "
                        @click="
                          handleAnswerClick(
                            $event,
                            jurisdiction.coldId,
                            item.row.id,
                          )
                        "
                      >
                        <template
                          v-if="
                            shouldShowDash(
                              item.row.answers[jurisdiction.coldId],
                            )
                          "
                        >
                          —
                        </template>
                        <span v-else class="line-clamp-2">{{
                          item.row.answers[jurisdiction.coldId]
                        }}</span>
                      </a>
                    </UTooltip>
                    <span v-else class="text-gray-400">—</span>
                  </div>

                  <div
                    class="comparison-cell comparison-cell--match"
                    :class="isScrollable ? 'sticky-col-match' : ''"
                  >
                    <MatchIndicator
                      v-if="verdict && item.row.matchStatus !== 'na'"
                      class="pending-verdict"
                      :aria-busy="isVerdictPending || undefined"
                      :is-match="verdict.matchingQuestions.has(item.row.id)"
                      :jurisdiction-count="verdict.jurisdictionCount"
                    />
                    <USkeleton
                      v-else-if="!verdict"
                      class="h-4 w-4 rounded-full"
                    />
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="question-list block md:hidden">
            <template v-for="item in groupedRows" :key="item.key">
              <div v-if="item.type === 'theme-header'" class="theme-header">
                <span class="theme-header__name">{{ item.theme }}</span>
                <span
                  v-if="item.stats"
                  class="theme-header__stats pending-verdict"
                  :aria-busy="isVerdictPending || undefined"
                >
                  {{ item.stats.percentage }}% match
                  <span class="theme-header__stats-detail">
                    ({{ item.stats.matching }} of {{ item.stats.total }})
                  </span>
                </span>
              </div>
              <div
                v-else
                :id="`question-${item.row.id}`"
                class="question-row py-3.5"
                :style="{
                  paddingLeft: `calc(1.5rem + ${item.row.level * 2}em)`,
                }"
              >
                <div
                  class="mb-3 flex items-start gap-2 text-sm whitespace-pre-line"
                  :class="{ 'font-semibold': isBoldQuestion(item.row.id) }"
                >
                  <span class="min-w-0 flex-1">{{ item.row.question }}</span>
                  <MatchIndicator
                    v-if="verdict && item.row.matchStatus !== 'na'"
                    class="pending-verdict mt-0.5 shrink-0"
                    :aria-busy="isVerdictPending || undefined"
                    :is-match="verdict.matchingQuestions.has(item.row.id)"
                    :jurisdiction-count="verdict.jurisdictionCount"
                  />
                  <span
                    v-else
                    class="size-[1.125rem] shrink-0"
                    aria-hidden="true"
                  />
                </div>

                <div class="flex flex-wrap gap-4">
                  <div
                    v-for="jurisdiction in jurisdictions"
                    :key="jurisdiction.coldId || jurisdiction.name"
                    :data-column="jurisdiction.coldId"
                    class="flex items-center gap-2"
                  >
                    <div
                      v-if="
                        answersLoading &&
                        !hasAnswersForJurisdiction(jurisdiction.coldId)
                      "
                      class="flex items-center gap-2"
                    >
                      <img
                        v-if="jurisdiction.avatar"
                        :src="jurisdiction.avatar"
                        :alt="`${jurisdiction.name} flag`"
                        class="h-2 w-3 object-cover"
                      />
                      <USkeleton class="h-4 w-16" />
                    </div>
                    <a
                      v-else-if="
                        jurisdiction.coldId &&
                        item.row.answers?.[jurisdiction.coldId]
                      "
                      :href="getAnswerLink(jurisdiction.coldId, item.row.id)"
                      class="answer-button !inline-flex max-w-[10rem] items-center gap-2"
                      :aria-current="
                        isAnswerOpen(jurisdiction.coldId, item.row.id)
                          ? 'true'
                          : undefined
                      "
                      @click="
                        handleAnswerClick(
                          $event,
                          jurisdiction.coldId,
                          item.row.id,
                        )
                      "
                    >
                      <img
                        v-if="jurisdiction.avatar"
                        :src="jurisdiction.avatar"
                        :alt="`${jurisdiction.name} flag`"
                        class="h-2 w-3 flex-shrink-0 object-cover"
                      />
                      <template
                        v-if="
                          shouldShowDash(item.row.answers[jurisdiction.coldId])
                        "
                      >
                        —
                      </template>
                      <span v-else class="min-w-0 truncate">{{
                        item.row.answers[jurisdiction.coldId]
                      }}</span>
                    </a>
                    <span v-else class="text-gray-400">—</span>
                  </div>
                </div>
              </div>
            </template>
          </div>
        </div>
      </div>
    </template>
  </UCard>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useQuestions } from "@/composables/useFullTable";
import {
  useAnswersByJurisdictions,
  processAnswerText,
} from "~/composables/useAnswers";
import { useComparisonMotion } from "@/composables/useComparisonMotion";
import MatchIndicator from "@/components/jurisdiction/MatchIndicator.vue";
import RollingPercentage from "@/components/ui/RollingPercentage.vue";
import GradientTopBorder from "@/components/ui/GradientTopBorder.vue";
import { useComparedJurisdictions } from "@/composables/useComparedJurisdictions";
import { useJurisdictions } from "@/composables/useJurisdictions";
import JurisdictionSelectMenu from "@/components/jurisdiction/JurisdictionSelectMenu.vue";
import LoadingBar from "@/components/layout/LoadingBar.vue";
import InlineError from "@/components/ui/InlineError.vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";
import { useOpenRecord } from "@/composables/useOpenRecord";
import { KEY_QUESTION_IDS } from "@/config/keyQuestions";
import type { JurisdictionOption } from "@/types/analyzer";

const { openDrawer } = useEntityDrawer();
const { isOpenRecord } = useOpenRecord();

function isAnswerOpen(coldId: string, questionId: string): boolean {
  return isOpenRecord("/question", `${coldId}_${questionId}`);
}

function handleAnswerClick(
  event: MouseEvent,
  coldId: string,
  questionId: string,
) {
  if (event.metaKey || event.ctrlKey) return;
  event.preventDefault();
  return openDrawer(`${coldId}_${questionId}`, "Answers", "/question", {
    source: event.currentTarget,
  });
}

// Props - now only needs the primary jurisdiction
const props = defineProps<{
  primaryJurisdiction: JurisdictionOption;
}>();

// Track selected value for the selector (to reset after selection)
const selectedJurisdiction = ref<JurisdictionOption | undefined>(undefined);

const showCaveats = ref(false);

// Get all available jurisdictions
const {
  data: allJurisdictionsData,
  isLoading: jurisdictionsLoading,
  error: jurisdictionsError,
} = useJurisdictions();

const comparisonJurisdictions = useComparedJurisdictions(
  allJurisdictionsData,
  "#questions-and-answers",
  props.primaryJurisdiction.coldId,
);

// Primary + selected comparison jurisdictions
const excludedJurisdictionCodes = computed(() => {
  const codes = [props.primaryJurisdiction.coldId];
  comparisonJurisdictions.value.forEach((j) => {
    if (j.coldId) codes.push(j.coldId);
  });
  return codes.filter(Boolean);
});

const handleAddJurisdiction = (
  jurisdiction: JurisdictionOption | undefined,
) => {
  if (!jurisdiction?.coldId) return;

  const alreadySelected = comparisonJurisdictions.value.some(
    (j) => j.coldId?.toUpperCase() === jurisdiction.coldId?.toUpperCase(),
  );

  if (!alreadySelected) {
    awaitArrival(jurisdiction.coldId);
    comparisonJurisdictions.value.push(jurisdiction);
    selectedJurisdiction.value = undefined;
  }
};

const removeJurisdiction = (coldId?: string) => {
  if (!coldId) return;
  const codeToRemove = coldId.toUpperCase();
  comparisonJurisdictions.value = comparisonJurisdictions.value.filter(
    (j) => j.coldId?.toUpperCase() !== codeToRemove,
  );
};

const jurisdictions = computed(() => {
  return [props.primaryJurisdiction, ...comparisonJurisdictions.value];
});

const BOLD_QUESTIONS = new Set(KEY_QUESTION_IDS);

const isBoldQuestion = (questionId: string) => {
  return BOLD_QUESTIONS.has(questionId);
};

// Answers to display as a dash
const DASH_ANSWERS = new Set([
  "Not applicable",
  "Jurisdiction does not cover this question",
  "No information",
]);

const shouldShowDash = (answer: string | undefined) => {
  return !answer || DASH_ANSWERS.has(answer);
};

const jurisdictionCodes = computed(() =>
  jurisdictions.value
    .map((j) => j.coldId)
    .filter((code): code is string => Boolean(code)),
);

// Fetch questions and answers separately
const {
  data: questionsData,
  isLoading: questionsLoading,
  error: questionsError,
} = useQuestions();
const {
  data: answersMap,
  isLoading: answersLoading,
  error: answersError,
} = useAnswersByJurisdictions(jurisdictionCodes);

const loading = computed(() => questionsLoading.value);

const isSingleJurisdiction = computed(() => jurisdictions.value.length === 1);

const useShortLabels = computed(() => jurisdictions.value.length >= 4);

const isScrollable = computed(() => jurisdictions.value.length >= 5);

const MATCH_COL_WIDTH = 44;

const gridTemplateColumns = computed(() => {
  const count = jurisdictions.value.length;
  let questionCol: string;
  let answerCol: string;
  if (count >= 7) {
    questionCol = "220px";
    answerCol = "140px";
  } else if (count >= 5) {
    questionCol = "280px";
    answerCol = "160px";
  } else {
    questionCol = "minmax(0, 2fr)";
    answerCol = "minmax(0, 1fr)";
  }
  const answerCols = Array(count).fill(answerCol).join(" ");
  return `${questionCol} ${answerCols} ${MATCH_COL_WIDTH}px`;
});

const stickyColLeft = computed(() => {
  const count = jurisdictions.value.length;
  if (count >= 7) return "220px";
  if (count >= 5) return "280px";
  return "0";
});

const jurisdictionLabel = (j: JurisdictionOption) =>
  useShortLabels.value && j.coldId ? j.coldId : j.name;

const getAnswerLink = (coldId: string, questionId: string) => {
  return `/question/${coldId}_${questionId}`;
};

const loadedJurisdictions = computed(() => {
  if (!answersMap.value) return new Set<string>();
  return new Set(answersMap.value.keys());
});

const hasAnswersForJurisdiction = (coldId?: string) => {
  if (!coldId) return false;
  const upperCode = coldId.toUpperCase();
  return loadedJurisdictions.value.has(upperCode);
};

const allJurisdictionsHaveAnswersLoaded = computed(() =>
  jurisdictionCodes.value.every((code) => hasAnswersForJurisdiction(code)),
);

const comparison = ref<HTMLElement | null>(null);

const { isMakingRoom, awaitArrival } = useComparisonMotion({
  table: comparison,
  codes: jurisdictionCodes,
  isLoaded: hasAnswersForJurisdiction,
});

type MatchStatus = "match" | "mismatch" | "na";

const normalizeAnswerForMatch = (value: string) =>
  !value || DASH_ANSWERS.has(value) ? "—" : value;

const getMatchStatus = (answers: Record<string, string>): MatchStatus => {
  const values = Object.values(answers);
  if (values.length < 2) return "na";
  const normalized = values.map(normalizeAnswerForMatch);
  return new Set(normalized).size === 1 ? "match" : "mismatch";
};

type Row = {
  id: string;
  question: string | null | undefined;
  answer?: string;
  answerLink?: string;
  answers?: Record<string, string>;
  matchStatus: MatchStatus;
  level: number;
  theme: string;
};

type MatchStats = { matching: number; total: number; percentage: number };

type GroupedRow =
  | {
      type: "theme-header";
      theme: string;
      stats: MatchStats | null;
      key: string;
    }
  | { type: "question"; row: Row; key: string };

function aggregateMatchStats(items: Row[]): MatchStats | null {
  let total = 0;
  let matching = 0;
  for (const row of items) {
    if (row.matchStatus === "na") continue;
    total++;
    if (row.matchStatus === "match") matching++;
  }
  if (total === 0) return null;
  return {
    total,
    matching,
    percentage: Math.round((matching / total) * 100),
  };
}

const THEME_NAME_BY_CODE: Record<string, string> = {
  P: "Codification",
  PA: "Party Autonomy",
  FoC: "Freedom of Choice",
  TC: "Tacit Choice",
  AoC: "Absence of Choice",
  MR: "Overriding Mandatory Rules",
  PP: "Public Policy",
  Arb: "Arbitration",
};

const THEME_ORDER_BY_NAME = new Map(
  Object.values(THEME_NAME_BY_CODE).map((name, idx) => [name, idx]),
);

function themeCodeFromId(id: string): string | null {
  const match = id.match(/-([A-Za-z]+)$/);
  return match?.[1] ?? null;
}

const rows = computed<Row[]>(() => {
  if (!questionsData.value || !Array.isArray(questionsData.value)) {
    return [];
  }

  const sorted = questionsData.value.slice().sort((a, b) => {
    const aId = String(a.id ?? "");
    const bId = String(b.id ?? "");
    return aId.localeCompare(bId);
  });

  return sorted.flatMap<Row>((item) => {
    const id = String(item.id ?? "");
    const code = themeCodeFromId(id);
    const themeName = code ? THEME_NAME_BY_CODE[code] : undefined;
    if (!code || !themeName) return [];
    const level = id.match(/\./g)?.length || 0;

    if (isSingleJurisdiction.value) {
      const iso3 = jurisdictionCodes.value[0]?.toUpperCase();
      const answerText = iso3 ? answersMap.value?.get(iso3)?.get(id) || "" : "";
      const answerDisplay = processAnswerText(answerText);

      const row: Row = {
        id,
        question: item.question,
        answer: answerDisplay,
        answerLink: `/question/${iso3}_${id}`,
        matchStatus: "na",
        level,
        theme: themeName,
      };
      return [row];
    }

    const answers: Record<string, string> = {};
    for (const jurisdiction of jurisdictions.value) {
      const iso3 = jurisdiction.coldId?.toUpperCase();
      if (iso3) {
        const answerText = answersMap.value?.get(iso3)?.get(id) || "";
        answers[iso3] = processAnswerText(answerText);
      }
    }

    const row: Row = {
      id,
      question: item.question,
      answers,
      matchStatus: getMatchStatus(answers),
      level,
      theme: themeName,
    };
    return [row];
  });
});

interface Verdict {
  jurisdictionCount: number;
  matchingQuestions: Set<string>;
  stats: MatchStats | null;
  statsByTheme: Map<string, MatchStats | null>;
}

const isVerdictPending = computed(
  () => !allJurisdictionsHaveAnswersLoaded.value && !answersError.value,
);

/**
 * How far the compared jurisdictions agree. While the answers of an added one
 * load, the previous verdict stays, so the score changes instead of vanishing.
 */
const verdict = computed<Verdict | null>((previous) => {
  if (isSingleJurisdiction.value || answersError.value) return null;
  if (isVerdictPending.value) return previous ?? null;
  const themes = new Set(rows.value.map((row) => row.theme));
  return {
    jurisdictionCount: jurisdictions.value.length,
    matchingQuestions: new Set(
      rows.value
        .filter((row) => row.matchStatus === "match")
        .map((row) => row.id),
    ),
    stats: aggregateMatchStats(rows.value),
    statsByTheme: new Map(
      [...themes].map((theme) => [
        theme,
        aggregateMatchStats(rows.value.filter((row) => row.theme === theme)),
      ]),
    ),
  };
});

const groupedRows = computed<GroupedRow[]>(() => {
  const groups = new Map<string, Row[]>();
  for (const row of rows.value) {
    const bucket = groups.get(row.theme) ?? [];
    bucket.push(row);
    groups.set(row.theme, bucket);
  }

  const ordered = [...groups.entries()].sort(([a], [b]) => {
    const ai = THEME_ORDER_BY_NAME.get(a) ?? Number.MAX_SAFE_INTEGER;
    const bi = THEME_ORDER_BY_NAME.get(b) ?? Number.MAX_SAFE_INTEGER;
    return ai - bi;
  });

  const out: GroupedRow[] = [];
  for (const [theme, themeRows] of ordered) {
    out.push({
      type: "theme-header",
      theme,
      stats: verdict.value?.statsByTheme.get(theme) ?? null,
      key: `theme:${theme}`,
    });
    for (const row of themeRows) {
      out.push({ type: "question", row, key: `q:${row.id}` });
    }
  }
  return out;
});
</script>

<style scoped>
@reference "@/assets/styles.css";

.comparison-label {
  font-size: 0.8125rem;
  font-weight: 500;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  color: var(--color-cold-night-alpha);
  text-align: left;
  white-space: nowrap;
}

.question-list {
  margin: 0 -1.5rem;
}

.question-row {
  padding-right: 1.5rem;
  border-radius: 0;
  transition: background 0.15s ease;
}

.question-row:hover {
  background: linear-gradient(
    315deg,
    color-mix(in srgb, var(--color-cold-purple) 2%, white),
    color-mix(in srgb, var(--color-cold-green) 1%, white)
  );
}

.theme-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding: 1.25rem 1.5rem 0.5rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--color-cold-night-alpha);
}

.theme-header:first-child {
  padding-top: 0.25rem;
}

.comparison-theme-header {
  grid-column: 1 / -1;
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding: 1.25rem 0.5rem 0.5rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--color-cold-night-alpha);
  border-bottom: 1px solid var(--color-gray-100, #f3f4f6);
}

.comparison-theme-header:first-of-type {
  padding-top: 0.25rem;
}

.theme-header__name {
  min-width: 0;
}

.theme-header__stats {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0;
  text-transform: none;
  color: var(--color-cold-night-alpha);
  white-space: nowrap;
}

.theme-header__stats-detail {
  font-size: 0.6875rem;
}

.comparison-grid {
  display: grid;
  gap: 0;
}

.comparison-header-cell {
  padding-inline: 0.5rem;
  border-bottom: 1.5px solid
    color-mix(in srgb, var(--color-cold-purple) 12%, transparent);
  z-index: 5;
}

.comparison-header-label {
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--color-cold-night-alpha);
}

.comparison-row {
  display: grid;
  grid-column: 1 / -1;
  grid-template-columns: subgrid;
  border-radius: 2px;
  transition: background 0.15s ease;
}

.comparison-row:hover {
  background: linear-gradient(
    315deg,
    color-mix(in srgb, var(--color-cold-purple) 2%, white),
    color-mix(in srgb, var(--color-cold-green) 1%, white)
  );
}

.comparison-cell {
  padding: 0.75rem 0.5rem;
  border-bottom: 1px solid var(--color-gray-100, #f3f4f6);
  min-width: 0;
  overflow: hidden;
}

.comparison-cell--question {
  align-content: center;
}

.comparison-cell--answer {
  text-align: center;
  align-content: center;
}

.sticky-col-1 {
  position: sticky;
  left: 0;
  z-index: 30;
  background: white;
}

.comparison-row:hover .sticky-col-1,
.comparison-row:hover .sticky-col-2 {
  background: inherit;
}

.sticky-col-2 {
  position: sticky;
  z-index: 20;
  background: white;
}

.jurisdiction-action-button {
  @apply inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all;
  color: var(--color-cold-night);
  background: white;
  border: 1.5px solid
    color-mix(in srgb, var(--color-cold-night) 25%, transparent);
}

.jurisdiction-action-button:disabled {
  cursor: default;
}

.jurisdiction-action-button.removable {
  cursor: pointer;
}

.jurisdiction-action-button.removable:hover {
  background: var(--color-cold-night);
  color: white;
  border-color: var(--color-cold-night);
}

.answer-button {
  @apply rounded-md px-2.5 py-1 text-sm font-medium shadow-sm transition-all duration-150;
  display: inline-block;
  min-width: 3.5rem;
  max-width: 100%;
  overflow: hidden;
  background: var(--gradient-subtle);
  color: var(--color-cold-night);
  cursor: pointer;
  text-align: center;
  vertical-align: middle;
}

.answer-button[aria-current] {
  background: color-mix(in srgb, var(--color-label-question) 14%, white);
  color: var(--color-label-question);
  box-shadow: inset 0 0 0 1.5px var(--color-label-question);
}

.answer-button:hover {
  @apply shadow;
  background: var(--gradient-subtle-emphasis);
  color: var(--color-cold-night-alpha);
}

.comparison-header-cell--match {
  padding-inline: 0;
}

.comparison-cell--match {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.75rem 0;
}

.pending-verdict,
.comparison-match-stats {
  transition: opacity 0.2s ease;
}

.pending-verdict[aria-busy],
.comparison-match-stats[aria-busy] {
  opacity: 0.45;
}

.comparison-grid--making-room .comparison-cell {
  overflow: visible;
}

.sticky-col-match {
  position: sticky;
  right: 0;
  z-index: 35;
  background: white;
}

.comparison-row:hover .sticky-col-match {
  background: inherit;
}

.comparison-match-stats-wrapper {
  margin-top: 0.875rem;
  display: flex;
  justify-content: flex-end;
}

.comparison-match-stats {
  display: inline-flex;
  align-items: baseline;
  gap: 0.5rem;
  padding: 0.5rem 0.875rem;
  border-radius: 6px;
  background: var(--gradient-subtle);
}

.comparison-match-stats__icon {
  position: relative;
  top: 2px;
  width: 1rem;
  height: 1rem;
  color: var(--color-emerald-500, #10b981);
}

.comparison-match-stats__value {
  font-size: 1rem;
  font-weight: 600;
  color: var(--color-cold-night);
}

.comparison-match-stats__label {
  font-size: 0.8125rem;
  color: var(--color-cold-night-alpha);
}

.comparison-match-stats__detail {
  font-size: 0.75rem;
}

.comparison-match-stats__divider {
  width: 1px;
  align-self: stretch;
  margin: 0 0.25rem;
  background: color-mix(in srgb, var(--color-cold-night) 12%, transparent);
}

.comparison-caveats__trigger {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--color-cold-night-alpha);
  cursor: pointer;
  background: transparent;
  border: 0;
  padding: 0;
}

.comparison-caveats__trigger:hover {
  color: var(--color-cold-night);
}

.comparison-caveats__trigger-icon {
  width: 0.875rem;
  height: 0.875rem;
}

.comparison-caveats__body {
  margin-top: 0.75rem;
  padding: 1rem 1.25rem;
  border-radius: 6px;
  background: var(--gradient-subtle);
  font-size: 0.8125rem;
  line-height: 1.55;
  color: var(--color-cold-night);
}

.comparison-caveats__body p,
.comparison-caveats__body ul {
  margin: 0 0 0.75rem;
}

.comparison-caveats__body ul {
  padding-left: 1.25rem;
  list-style: disc;
}

.comparison-caveats__body li + li {
  margin-top: 0.5rem;
}

.comparison-caveats__body :deep(a) {
  color: var(--color-cold-purple);
  text-decoration: underline;
}

.comparison-caveats__heading {
  margin: 1rem 0 0.5rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-cold-night);
}
</style>
