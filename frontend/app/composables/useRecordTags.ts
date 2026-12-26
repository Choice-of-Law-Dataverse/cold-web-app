import { computed, toValue } from "vue";
import type { MaybeRefOrGetter } from "vue";
import { useJurisdictionLookup } from "@/composables/useJurisdictions";
import {
  getIndexPathForCard,
  getLabelColorClass,
  getSingularLabel,
} from "@/config/entityRegistry";
import {
  parseJurisdictionString,
  primaryJurisdictionAlpha3,
} from "@/utils/jurisdictionParser";

interface RecordTagsSource {
  data: Record<string, unknown>;
  cardType: string;
  /** Used instead of the jurisdictions found in the data, if there are any */
  jurisdictionNames?: string[];
  /** Used instead of the themes found in the data, if there are any */
  themeNames?: string[];
}

interface ResolvedJurisdiction {
  name: string;
  coldId: string;
}

export function themeSearchPath(theme: string): string {
  return `/search?theme=${encodeURIComponent(theme).replace(/%20/g, "+")}`;
}

/** What a record is filed under: its type, its jurisdiction and its themes. */
export function useRecordTags(input: MaybeRefOrGetter<RecordTagsSource>) {
  const source = computed(() => toValue(input));
  const { findJurisdictionByCode, findJurisdictionByName } =
    useJurisdictionLookup();

  const jurisdictions = computed<ResolvedJurisdiction[]>(() => {
    const fromProps = source.value.jurisdictionNames ?? [];
    if (fromProps.length > 0) {
      return fromProps
        .map((name) => {
          const match = findJurisdictionByName(name);
          return {
            name,
            coldId: match?.coldId ?? "",
          };
        })
        .filter((j) => j.coldId);
    }
    const jurisdictionString = String(
      source.value.data.jurisdictionName ||
        source.value.data.jurisdictionNames ||
        source.value.data.nameFromJurisdiction ||
        source.value.data.jurisdiction ||
        source.value.data.jurisdictions ||
        source.value.data.instrument ||
        "",
    );
    const parsed = jurisdictionString
      ? parseJurisdictionString(jurisdictionString)
      : [];

    if (parsed.length === 1) {
      const single = parsed[0];
      if (single == null) return [];
      const match = findJurisdictionByName(single);
      return match?.coldId ? [{ name: single, coldId: match.coldId }] : [];
    }

    const primary = findJurisdictionByCode(
      primaryJurisdictionAlpha3(source.value.data),
    );
    if (primary?.name && primary.coldId) {
      if (parsed.length === 0) {
        return [{ name: primary.name, coldId: primary.coldId }];
      }
      const match = parsed.find(
        (name) => name.toLowerCase() === primary.name.toLowerCase(),
      );
      if (match) return [{ name: match, coldId: primary.coldId }];
    }
    return [];
  });

  const themes = computed<string[]>(() => {
    const fromProps = source.value.themeNames ?? [];
    if (fromProps.length > 0) return fromProps;

    const relations = (source.value.data as { relations?: unknown }).relations;
    const relationThemes =
      relations &&
      typeof relations === "object" &&
      Array.isArray((relations as { themes?: unknown }).themes)
        ? (relations as { themes: Array<{ theme?: string | null }> }).themes
            .map((t) => t?.theme?.trim())
            .filter((t): t is string => !!t && t !== "null" && t !== "None")
        : [];
    if (relationThemes.length > 0) return [...new Set(relationThemes)];

    if (source.value.cardType === "Literature" && source.value.data.themes) {
      return String(source.value.data.themes)
        .split(/[,|]/)
        .map((theme) => theme.trim())
        .filter((t) => t && t !== "null" && t !== "None");
    }
    const names =
      source.value.data.titleOfTheProvision ?? source.value.data.themes;
    if (!names || names === "None" || names === "null") return [];
    return [
      ...new Set(
        String(names)
          .split(/[,|]/)
          .map((theme) => theme.trim())
          .filter((t) => t && t !== "null" && t !== "None"),
      ),
    ];
  });

  const type = computed(() => {
    if (!source.value.cardType) return null;
    const colorClass = getLabelColorClass(source.value.cardType);
    if (colorClass === "hidden") return null;
    const label = getSingularLabel(source.value.cardType);
    if (!label) return null;
    return {
      label,
      colorClass,
      to: getIndexPathForCard(source.value.cardType) ?? "",
    };
  });

  return { type, jurisdictions, themes };
}
