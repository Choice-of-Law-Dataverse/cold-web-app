<template>
  <section
    v-if="isVisible"
    class="meta-band"
    :class="headerMode === 'new' ? 'meta-band--new' : typeColorClass"
  >
    <div class="meta-chips">
      <template v-if="headerMode === 'new'">
        <div class="meta-line">
          <span class="meta-label">Type</span>
          <USelect
            v-model="selectedNewType"
            variant="none"
            placeholder="Select type"
            :items="typeOptions"
            value-key="value"
            label-key="label"
            class="leading-none"
            :ui="{
              base: 'h-[24px] min-h-[24px] py-0 text-xs font-bold uppercase text-[var(--color-cold-purple)] leading-none bg-[color-mix(in_srgb,var(--color-cold-purple)_12%,white)] rounded',
              trailingIcon: 'text-[var(--color-cold-purple)]',
            }"
          />
        </div>
      </template>
      <template v-else>
        <div v-if="hasKind" class="meta-line">
          <button
            v-if="type && isJurisdictionType"
            ref="pickerButton"
            type="button"
            class="meta-picker-button"
            :aria-expanded="pickerOpen"
            aria-haspopup="listbox"
            @click="togglePicker"
          >
            {{ type.label }}
            <UIcon name="i-lucide-chevron-down" aria-hidden="true" />
          </button>
          <RecordKind
            :type="isJurisdictionType ? null : type"
            :jurisdictions="jurisdictions"
          />
        </div>
      </template>
    </div>

    <div v-if="hasActions" class="meta-actions">
      <template v-if="headerMode === 'new'">
        <UButton color="primary" size="xs" @click="emit('open-save-modal')">
          Submit your data
        </UButton>
      </template>
      <template v-else>
        <template v-for="action in gatedActions" :key="action.href">
          <UButton
            v-if="isLoggedIn"
            :to="action.href"
            variant="ghost"
            color="neutral"
            size="xs"
            :leading-icon="action.icon"
            class="meta-btn"
          >
            {{ action.label }}
          </UButton>
          <UPopover
            v-else
            :content="{ side: 'bottom', align: 'end', sideOffset: 8 }"
          >
            <UButton
              variant="ghost"
              color="neutral"
              size="xs"
              leading-icon="i-material-symbols:lock-outline"
              class="meta-btn"
              :aria-label="action.signInLabel"
            >
              {{ action.signedOutLabel }}
            </UButton>
            <template #content>
              <div class="login-popover">
                <p class="login-popover__text">
                  A free CoLD account is required to keep the dataverse
                  trustworthy &mdash; we use it to prevent automated spam and
                  preserve the integrity of every record. Sign-up takes under a
                  minute.
                </p>
                <UButton
                  :to="`/auth/login?returnTo=${encodeURIComponent(action.href)}`"
                  external
                  block
                  color="primary"
                  size="sm"
                  leading-icon="i-material-symbols:login"
                >
                  Sign in to continue
                </UButton>
              </div>
            </template>
          </UPopover>
        </template>
        <UButton
          v-if="nocoDbUrl"
          :to="nocoDbUrl"
          target="_blank"
          rel="noopener noreferrer"
          variant="ghost"
          color="neutral"
          size="xs"
          leading-icon="i-material-symbols:database-outline"
          class="meta-btn"
          aria-label="NocoDB, edit this record (opens in new tab)"
        >
          NocoDB
        </UButton>
        <UButton
          v-if="showCite"
          variant="ghost"
          color="neutral"
          size="xs"
          leading-icon="i-material-symbols:verified-outline"
          class="meta-btn"
          @click.prevent="isCiteOpen = true"
        >
          Cite
        </UButton>
        <UButton
          v-if="showJson"
          variant="ghost"
          color="neutral"
          size="xs"
          leading-icon="i-material-symbols:data-object"
          class="meta-btn"
          @click.prevent="exportJSON"
        >
          JSON
        </UButton>
        <UButton
          v-if="showPrint"
          variant="ghost"
          color="neutral"
          size="xs"
          leading-icon="i-material-symbols:print-outline"
          class="meta-btn"
          @click.prevent="printPage"
        >
          Print
        </UButton>
        <EntityFeedback
          v-if="entityType && entityId"
          :entity-type="entityType as EntityType"
          :entity-id="entityId"
          :entity-title="entityTitle"
        />
      </template>
    </div>
    <LazyCiteModal v-if="!isNewMode" v-model="isCiteOpen" />

    <Teleport to="body">
      <div
        v-if="pickerOpen"
        class="picker-overlay"
        @click.self="pickerOpen = false"
      >
        <div class="picker-panel" :style="pickerStyle">
          <UInput
            v-model="pickerSearch"
            placeholder="Search a jurisdiction..."
            icon="i-material-symbols:search"
            autofocus
            variant="none"
            class="picker-search"
          />
          <div class="picker-list">
            <button
              v-for="item in pickerFiltered"
              :key="item.coldId || item.name"
              class="picker-item"
              type="button"
              @click="selectPickerJurisdiction(item)"
            >
              <JurisdictionFlag
                v-if="item.coldId"
                :iso3="item.coldId"
                :faded="!hasCoverage(item.answerCoverage)"
                class="picker-flag"
              />
              <span
                :class="{
                  'picker-item-text--faded': !hasCoverage(item.answerCoverage),
                }"
              >
                {{ item.label }}
              </span>
            </button>
            <div v-if="pickerFiltered.length === 0" class="picker-empty">
              No jurisdictions found
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup lang="ts">
import {
  computed,
  nextTick,
  onMounted,
  ref,
  watch,
  defineAsyncComponent,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import EntityFeedback from "@/components/ui/EntityFeedback.vue";
import RecordKind from "@/components/entity/RecordKind.vue";
import type { EntityType } from "@/types/api";
import { useJurisdictions } from "@/composables/useJurisdictions";
import { useRecordTags } from "@/composables/useRecordTags";
import {
  getBasePathForCard,
  getEditPathForCard,
  getIndexPathForCard,
  getNewEntityTypes,
  getNewPathForCard,
  getTypeColorClass,
} from "@/config/entityRegistry";
import { isModerator } from "@/config/auth";
import { getNocoDbRecordUrl } from "@/config/nocodb";

const LazyCiteModal = defineAsyncComponent(
  () => import("@/components/ui/CiteModal.vue"),
);

const props = withDefaults(
  defineProps<{
    resultData?: Record<string, unknown>;
    exportData?: unknown;
    cardType?: string;
    formattedJurisdiction?: string[];
    headerMode?: string;
    showCite?: boolean;
    showJson?: boolean;
    showPrint?: boolean;
    showNew?: boolean;
    entityType?: string;
    entityId?: string;
    entityTitle?: string;
  }>(),
  {
    resultData: () => ({}),
    exportData: undefined,
    cardType: "",
    formattedJurisdiction: () => [],
    headerMode: "default",
    showCite: true,
    showJson: true,
    showPrint: true,
    showNew: true,
    entityType: "",
    entityId: "",
    entityTitle: "",
  },
);

const emit = defineEmits<{
  "open-save-modal": [];
}>();

const route = useRoute();
const router = useRouter();
const user = useUser();

const isCiteOpen = ref(false);
const isNewMode = computed(() => props.headerMode === "new");

/**
 * Held false until mount so the server and the first client render agree.
 *
 * `useUser()` is populated during SSR by the global auth0 middleware, so
 * rendering the signed-in action directly would make the HTML vary by session
 * and be unsafe for any shared cache to store. Deferring to the client keeps
 * the server output identical for everyone, and matches how the footer
 * already handles its login link.
 */
const isMounted = ref(false);
onMounted(() => {
  isMounted.value = true;
});

const isLoggedIn = computed(() => isMounted.value && !!user.value);

/** Set only for moderators, who edit records in NocoDB. */
const nocoDbUrl = computed(() =>
  isMounted.value && isModerator(user.value)
    ? getNocoDbRecordUrl(props.resultData)
    : undefined,
);

const resolvedCardType = computed(
  () => props.cardType || String(props.resultData?.sourceTable ?? ""),
);

const newEntityHref = computed(() => {
  if (isNewMode.value || !resolvedCardType.value) return undefined;
  const indexPath = getIndexPathForCard(resolvedCardType.value);
  const newPath = getNewPathForCard(resolvedCardType.value);
  if (!indexPath || !newPath) return undefined;
  if (route.path.replace(/\/$/, "") !== indexPath) return undefined;
  return newPath;
});

const editEntityHref = computed(() => {
  if (isNewMode.value || !props.entityId || !resolvedCardType.value)
    return undefined;
  return getEditPathForCard(resolvedCardType.value, props.entityId);
});

interface GatedAction {
  href: string;
  label: string;
  icon: string;
  signedOutLabel: string;
  signInLabel: string;
}

/** Links that need a signed-in reader; signed-out readers get a sign-in prompt. */
const gatedActions = computed<GatedAction[]>(() => {
  const actions: GatedAction[] = [];
  if (props.showNew && newEntityHref.value) {
    actions.push({
      href: newEntityHref.value,
      label: "New",
      icon: "i-material-symbols:add",
      signedOutLabel: "Submit data",
      signInLabel: "Sign in to add new entry",
    });
  }
  if (editEntityHref.value) {
    actions.push({
      href: editEntityHref.value,
      label: "Edit",
      icon: "i-material-symbols:edit-outline",
      signedOutLabel: "Edit",
      signInLabel: "Sign in to suggest an edit",
    });
  }
  return actions;
});

const { type, jurisdictions } = useRecordTags(() => ({
  data: props.resultData,
  cardType: resolvedCardType.value,
  jurisdictionNames: props.formattedJurisdiction,
}));

const typeColorClass = computed(() =>
  getTypeColorClass(getBasePathForCard(resolvedCardType.value) ?? ""),
);

const isJurisdictionType = computed(
  () => type.value?.colorClass === "label-jurisdiction",
);

const { data: allJurisdictions } = useJurisdictions(isJurisdictionType);

const pickerButton = ref<HTMLButtonElement | null>(null);
const pickerOpen = ref(false);
const pickerSearch = ref("");
const pickerStyle = ref<Record<string, string>>({});

const hasCoverage = (coverage?: number) => (coverage ?? 0) > 0;

const pickerFiltered = computed(() => {
  const list = allJurisdictions.value ?? [];
  const q = pickerSearch.value.toLowerCase().trim();
  if (!q) return list;
  return list.filter((j) => j.label.toLowerCase().includes(q));
});

watch(pickerOpen, async (open) => {
  if (open) {
    await nextTick();
    positionPicker();
  } else {
    pickerSearch.value = "";
  }
});

watch(
  () => route.fullPath,
  () => {
    pickerOpen.value = false;
    if (props.headerMode === "new") selectedNewType.value = "";
  },
);

function togglePicker() {
  pickerOpen.value = !pickerOpen.value;
}

function positionPicker() {
  const el = pickerButton.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  const offset = 4;
  const collisionPadding = 8;
  const availableHeight =
    window.innerHeight - rect.bottom - offset - collisionPadding;
  pickerStyle.value = {
    top: `${rect.bottom + offset}px`,
    left: `${rect.left}px`,
    minWidth: `${Math.max(rect.width, 260)}px`,
    maxHeight: `${availableHeight}px`,
  };
}

function selectPickerJurisdiction(item: { coldId?: string }) {
  pickerOpen.value = false;
  if (!item.coldId) return;
  void router.push(`/jurisdiction/${item.coldId.toUpperCase()}`);
}

const hasKind = computed(() => !!type.value || jurisdictions.value.length > 0);

const isVisible = computed(() => {
  if (props.headerMode === "new") return true;
  return hasActions.value || hasKind.value;
});

const hasActions = computed(() => {
  if (props.headerMode === "new") return true;
  return (
    gatedActions.value.length > 0 ||
    !!nocoDbUrl.value ||
    props.showCite ||
    props.showJson ||
    props.showPrint ||
    !!(props.entityType && props.entityId)
  );
});

const typeOptions = getNewEntityTypes().map((label) => ({
  label,
  value: label,
}));
const selectedNewType = ref("");

watch(selectedNewType, (val, old) => {
  if (props.headerMode === "new" && val && val !== old) {
    const newPath = getNewPathForCard(val);
    if (newPath) void router.push(newPath);
  }
});

function sanitizeFilename(filename: string): string {
  return filename
    .replace(/[<>:"/\\|?*]/g, "")
    .replace(/\s+/g, "_")
    .substring(0, 200);
}

function downloadFile(
  content: string,
  filename: string,
  mimeType: string,
): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function exportJSON() {
  const json = JSON.stringify(props.exportData ?? props.resultData, null, 2);
  const title = String(
    props.resultData.title ||
      props.resultData.caseTitle ||
      props.resultData.name ||
      props.resultData.caseCitation ||
      resolvedCardType.value ||
      "export",
  );
  const filename = `${sanitizeFilename(title)}.json`;
  downloadFile(json, filename, "application/json");
}

function printPage() {
  window.print();
}
</script>

<style scoped>
/* As in the side panel, the header has the colour of the record's type */
.meta-band {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  align-items: center;
  padding: 0.625rem 1rem 0.625rem 1.5rem;
  background: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 12%,
    white
  );
}

.meta-band--new {
  background: var(--gradient-subtle);
  border-bottom: 1px solid
    color-mix(in srgb, var(--color-cold-gray) 70%, transparent);
}

@media (max-width: 640px) {
  .meta-band {
    padding: 0.625rem 1rem;
  }
}

.meta-chips {
  flex: 1 1 18rem;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.meta-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  min-height: 22px;
  font-size: 0.8125rem;
}

.meta-picker-button {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-weight: 600;
  color: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 80%,
    black
  );
  cursor: pointer;
}

.meta-picker-button:hover {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.meta-label {
  font-family: "IBM Plex Mono", monospace;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--color-cold-night-alpha);
  flex-shrink: 0;
}

.meta-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
  margin-left: auto;
}

@media (max-width: 640px) {
  .meta-actions {
    flex-wrap: wrap;
    flex-shrink: 1;
    margin-left: -0.5rem;
  }
}

:deep(.meta-btn) {
  background: transparent;
}

:deep(.meta-btn:hover) {
  background: color-mix(in srgb, var(--color-cold-night) 6%, transparent);
}

.login-popover {
  width: 20rem;
  max-width: calc(100vw - 1rem);
  padding: 0.875rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.login-popover__text {
  font-family: "DM Sans", sans-serif;
  font-size: 0.8125rem;
  line-height: 1.5;
  color: var(--color-cold-night-alpha);
}
</style>

<style>
.picker-overlay {
  position: fixed;
  inset: 0;
  z-index: 100;
}

.picker-panel {
  position: fixed;
  width: 300px;
  max-width: calc(100vw - 1rem);
  display: flex;
  flex-direction: column;
  background: white;
  border-radius: 0.5rem;
  border: 1px solid var(--color-cold-gray);
  box-shadow:
    0 4px 12px rgb(0 0 0 / 0.08),
    0 1px 3px rgb(0 0 0 / 0.04);
  z-index: 101;
}

.picker-search {
  border-bottom: 1px solid var(--color-cold-gray);
}

.picker-search :deep(input) {
  text-align: left;
}

.picker-list {
  overflow-y: auto;
  padding: 0.25rem;
}

.picker-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  width: 100%;
  padding: 0.5rem 0.625rem;
  border-radius: 0.375rem;
  font-size: 0.875rem;
  font-family: "DM Sans", sans-serif;
  color: var(--color-cold-night);
  text-align: left;
  cursor: pointer;
  transition: background 0.1s ease;
  border: none;
  background: none;
}

.picker-item:hover {
  background: var(--gradient-subtle-hover);
}

.picker-flag {
  flex-shrink: 0;
}

.picker-item-text--faded {
  color: var(--color-cold-night-alpha);
}

.picker-empty {
  padding: 1rem;
  text-align: center;
  font-size: 0.875rem;
  color: var(--color-cold-slate);
}
</style>
