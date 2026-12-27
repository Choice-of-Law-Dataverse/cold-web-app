import { computed, type Ref } from "vue";
import { useFullTableWithFilters } from "@/composables/useFullTable";
import type { AnswerResponse } from "@/types/entities/answer";

export interface Jurisdiction {
  name: string;
  code: string;
  region: string;
}

export interface AnswerGroup {
  answer: string;
  jurisdictions: Jurisdiction[];
}

export interface QuestionJurisdictionsData {
  questionTitle: string;
  answers: string[];
  answerGroups: Map<string, Jurisdiction[]>;
}

/** Recorded when nobody has answered the question for a jurisdiction. */
export const UNANSWERED = new Set([
  "No data",
  "Nothing found",
  "No information",
]);
const PRIORITY_ORDER = ["Yes", "No", "Not applicable"];

function processAnswers(
  records: AnswerResponse[],
  suffix: string,
): QuestionJurisdictionsData {
  // Filter to relevant records
  const relevantRecords = records.filter(
    (item) =>
      typeof item.id === "string" &&
      item.id.endsWith(suffix) &&
      item.jurisdictionsIrrelevant !== true,
  );

  if (relevantRecords.length === 0) {
    return { questionTitle: "", answers: [], answerGroups: new Map() };
  }

  const questionTitle = relevantRecords[0]?.question || "Missing Question";
  const answerGroups = new Map<string, Jurisdiction[]>();
  const uniqueAnswers = new Set<string>();

  for (const record of relevantRecords) {
    const answer = record.answer;
    if (!answer || !answer.trim() || UNANSWERED.has(answer)) {
      continue;
    }

    uniqueAnswers.add(answer);

    const group = answerGroups.get(answer) ?? [];
    answerGroups.set(answer, group);
    group.push({
      name: record.jurisdictions || "",
      code: record.jurisdictionsAlpha3Code || "",
      region: record.jurisdictionsRegion || "",
    });
  }

  // Sort jurisdictions within each answer group
  for (const jurisdictions of answerGroups.values()) {
    jurisdictions.sort((a, b) => a.name.localeCompare(b.name));
  }

  // Sort answers with priority order first
  const sortedAnswers: string[] = [];
  for (const answer of PRIORITY_ORDER) {
    if (uniqueAnswers.has(answer)) {
      sortedAnswers.push(answer);
      uniqueAnswers.delete(answer);
    }
  }
  sortedAnswers.push(
    ...Array.from(uniqueAnswers).sort((a, b) => a.localeCompare(b)),
  );

  return { questionTitle, answers: sortedAnswers, answerGroups };
}

export function useQuestionJurisdictions(suffix: Ref<string>) {
  const filters = computed(() => [
    { column: "coldId" as const, value: suffix.value },
  ]);

  return useFullTableWithFilters<
    "Answers",
    AnswerResponse,
    QuestionJurisdictionsData
  >("Answers", filters, {
    select: (data) => processAnswers(data, suffix.value),
    enabled: computed(() => !!suffix.value),
  });
}

/** The part of an answer's id all jurisdictions share, as in `_03-PA`. */
export function questionSuffixOf(coldId: string): string {
  return `_${coldId.split("_").slice(1).join("_") || coldId}`;
}
