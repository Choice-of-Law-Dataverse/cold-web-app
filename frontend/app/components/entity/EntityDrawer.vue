<template>
  <USlideover
    v-model:open="isOpen"
    side="right"
    :overlay="false"
    :modal="false"
    :dismissible="false"
    :ui="{
      content:
        'entity-drawer-panel sm:max-w-sm max-w-full shadow-2xl ring-0 !h-auto',
    }"
    @after:leave="clearClosedEntity"
  >
    <template #content>
      <div
        data-testid="entity-drawer"
        :data-drawer-ready="!isPending || undefined"
        :aria-busy="isPending || undefined"
        class="flex min-h-0 flex-col overflow-hidden rounded-[inherit]"
      >
        <header class="drawer-header" :class="typeColorClass">
          <div class="drawer-header__top">
            <div class="drawer-header__actions">
              <UButton
                v-if="canGoBack"
                icon="i-lucide-arrow-left"
                variant="ghost"
                color="neutral"
                size="md"
                aria-label="Back"
                class="drawer-header__icon-btn"
                @click="goBack"
              />
              <template v-if="listPosition">
                <UButton
                  icon="i-lucide-chevron-up"
                  variant="ghost"
                  color="neutral"
                  size="md"
                  aria-label="Previous"
                  class="drawer-header__icon-btn"
                  :disabled="listPosition.index === 0"
                  @click="stepThroughList(-1)"
                />
                <UButton
                  icon="i-lucide-chevron-down"
                  variant="ghost"
                  color="neutral"
                  size="md"
                  aria-label="Next"
                  class="drawer-header__icon-btn"
                  :disabled="listPosition.index === listPosition.total - 1"
                  @click="stepThroughList(1)"
                />
                <span class="drawer-header__position" aria-live="polite">
                  {{ listPosition.index + 1 }} of {{ listPosition.total }}
                  {{ listPosition.label }}
                </span>
              </template>
            </div>
            <div class="drawer-header__actions">
              <UButton
                icon="i-lucide-x"
                variant="ghost"
                color="neutral"
                size="md"
                aria-label="Close"
                class="drawer-header__icon-btn"
                @click="closeIntoPage"
              />
            </div>
          </div>

          <div class="drawer-header__record">
            <RecordKind :type="type" :jurisdictions="jurisdictions" />
            <UButton
              v-if="hasDetailPage"
              :to="fullPagePath"
              leading-icon="i-lucide-maximize"
              color="neutral"
              variant="ghost"
              size="xs"
              class="drawer-header__fullpage"
              @click="openFullPage"
            >
              Full page
            </UButton>
          </div>
        </header>

        <div class="flex min-h-0 flex-col overflow-hidden">
          <Transition
            mode="out-in"
            :css="false"
            @enter="enterRecord"
            @leave="leaveRecord"
          >
            <div
              :key="`${entity?.table}:${entity?.coldId}`"
              class="overflow-x-hidden overflow-y-auto"
            >
              <div v-if="isLoading" class="p-6">
                <LoadingBar />
              </div>
              <InlineError v-else-if="error" :error="error" class="p-6" />
              <div v-else-if="entityData && basePath" class="px-5 py-5">
                <RecordContent :base-path="basePath" :data="entityData" />
              </div>
            </div>
          </Transition>
        </div>
      </div>
    </template>
  </USlideover>
</template>

<script setup lang="ts">
import { computed, watch, provide, shallowRef } from "vue";
import {
  useEntityDrawer,
  RECORD_THEMES_KEY,
  IN_ENTITY_DRAWER_KEY,
} from "@/composables/useEntityDrawer";
import { useEntityData } from "@/composables/useEntityData";
import RecordKind from "@/components/entity/RecordKind.vue";
import RecordContent from "@/components/entity/RecordContent.vue";
import LoadingBar from "@/components/layout/LoadingBar.vue";
import InlineError from "@/components/ui/InlineError.vue";
import { useRecordTags } from "@/composables/useRecordTags";
import { useRecordStepMotion } from "@/composables/useRecordStepMotion";
import { useSurfaceNavigation } from "@/composables/useSurfaceNavigation";
import { DRAWER_PANEL_CLASS } from "@/config/surfaceSelectors";
import { findRecordEntry, findRecordLink } from "@/utils/recordOnPage";
import { transitionSurface } from "@/utils/surfaceTransition";
import { listStep } from "@/utils/listStep";
import { getEntityConfig, getTypeColorClass } from "@/config/entityRegistry";
import { primaryJurisdictionAlpha3 } from "@/utils/jurisdictionParser";

const route = useRoute();
const { navigateFromElement } = useSurfaceNavigation();
const {
  isOpen,
  entity: selectedEntity,
  canGoBack,
  listPosition,
  closeDrawer,
  goBack,
  stepThroughList,
} = useEntityDrawer();
const requestedEntity = shallowRef(selectedEntity.value);

watch(selectedEntity, (selected) => {
  if (selected) requestedEntity.value = selected;
});

provide(IN_ENTITY_DRAWER_KEY, true);

/** Sorting or filtering a list changes its address, but not the page. */
watch(
  () => (getEntityConfig(route.path) ? route.path : route.fullPath),
  () => closeDrawer(),
);

const {
  data: requestedData,
  isLoading: isPending,
  error: requestedError,
  config: requestedConfig,
} = useEntityData(
  computed(() => requestedEntity.value?.basePath),
  computed(() => requestedEntity.value?.coldId ?? ""),
);

const displayed = shallowRef<{
  entity: NonNullable<typeof selectedEntity.value>;
  data: typeof requestedData.value;
  error: typeof requestedError.value;
  config: typeof requestedConfig.value;
} | null>(null);

let step: ReturnType<typeof listStep> = 0;
const { enter: enterRecord, leave: leaveRecord } = useRecordStepMotion(
  () => step,
);

function clearClosedEntity() {
  if (!isOpen.value) {
    requestedEntity.value = null;
    displayed.value = null;
  }
}

watch(
  [requestedEntity, requestedData, requestedError, requestedConfig, isPending],
  () => {
    if (!requestedEntity.value || isPending.value) return;
    if (!requestedData.value && !requestedError.value) return;
    step = listStep(displayed.value?.entity, requestedEntity.value);
    displayed.value = {
      entity: requestedEntity.value,
      data: requestedData.value,
      error: requestedError.value,
      config: requestedConfig.value,
    };
  },
  { immediate: true, flush: "post" },
);

const entity = computed(() => displayed.value?.entity ?? requestedEntity.value);
const entityData = computed(() => displayed.value?.data ?? null);
const config = computed(() => displayed.value?.config ?? requestedConfig.value);
const error = computed(() =>
  displayed.value ? displayed.value.error : requestedError.value,
);
const basePath = computed(() => entity.value?.basePath);
const isLoading = computed(() => !displayed.value && isPending.value);

const fullPagePath = computed(() => {
  if (!entity.value) return "/";
  const id = entity.value.coldId;
  const bp = entity.value.basePath;
  return id.startsWith("/") ? id : `${bp}/${id}`;
});

function panelAround(event: MouseEvent): HTMLElement | null {
  return event.target instanceof Element
    ? event.target.closest<HTMLElement>(`.${DRAWER_PANEL_CLASS}`)
    : null;
}

/** Folds the panel into the row its record is listed in, if that is in sight. */
async function closeIntoPage(event: MouseEvent) {
  const path = fullPagePath.value;
  if (!findRecordEntry(path)) {
    closeDrawer();
    return;
  }
  await transitionSurface(
    panelAround(event),
    closeDrawer,
    () => findRecordEntry(path),
    { fixedHeight: true, patience: 100 },
  );
  if (!isOpen.value) findRecordLink(path)?.focus({ preventScroll: true });
}

function openFullPage(event: MouseEvent) {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  const path = fullPagePath.value;
  const record = selectedEntity.value;
  return navigateFromElement(panelAround(event), path, {
    beforeNavigate: closeDrawer,
    isStillWanted: () => isOpen.value && selectedEntity.value === record,
  });
}

const hasDetailPage = computed(() => config.value?.hasDetailPage !== false);

const pageJurisdictionCode = computed(() => {
  if (route.path.startsWith("/jurisdiction/")) {
    return route.params.coldId as string;
  }
  return undefined;
});

const headerJurisdictions = computed<string[]>(() => {
  const data = entityData.value;
  if (!data || isJurisdiction.value) return [];
  if (!("relations" in data)) return [];
  const jurisdictions = data.relations.jurisdictions;
  if (!jurisdictions?.length) return [];
  const filtered = jurisdictions.filter(
    (j) => j.coldId !== pageJurisdictionCode.value,
  );
  if (filtered.length === 1) {
    const name = filtered[0]?.name;
    return name ? [name] : [];
  }
  const primary = primaryJurisdictionAlpha3(data).toUpperCase();
  if (!primary) return [];
  const match = filtered.find((j) => j.coldId?.toUpperCase() === primary);
  return match?.name ? [match.name] : [];
});

const headerSourceTable = computed(() => config.value?.singularLabel ?? "");

const isJurisdiction = computed(
  () => entity.value?.basePath === "/jurisdiction",
);

const typeColorClass = computed(() =>
  basePath.value ? getTypeColorClass(basePath.value) : "",
);

const { type, jurisdictions, themes } = useRecordTags(() => ({
  data: entityData.value ?? {},
  cardType: headerSourceTable.value,
  jurisdictionNames: headerJurisdictions.value,
}));

provide(RECORD_THEMES_KEY, themes);
</script>

<style scoped>
/*
 * The header has the colour of the record's type and the same two lines for
 * every record, so stepping through a list leaves the text in place.
 */
.drawer-header {
  background: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 12%,
    white
  );
}

.drawer-header__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.375rem 0.625rem 0.375rem 0.625rem;
  min-height: 2.25rem;
}

.drawer-header__position {
  padding-inline: 0.5rem;
  font-size: 0.8125rem;
  color: color-mix(in srgb, var(--color-cold-night) 70%, white);
}

.drawer-header__actions {
  display: flex;
  align-items: center;
  gap: 0.125rem;
}

:deep(.drawer-header__icon-btn) {
  color: color-mix(in srgb, var(--color-cold-night) 55%, transparent);
  transition:
    color 0.15s ease,
    background 0.15s ease;
}

:deep(.drawer-header__icon-btn:hover) {
  color: var(--color-cold-night);
  background: color-mix(in srgb, var(--color-cold-night) 6%, transparent);
}

.drawer-header__record {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-height: 2.25rem;
  padding: 0 0.625rem 0.375rem 1.25rem;
  font-size: 0.8125rem;
}

:deep(.drawer-header__fullpage) {
  flex-shrink: 0;
  margin-left: auto;
  font-weight: 500;
  color: var(--color-cold-night);
}

:deep(.drawer-header__fullpage:hover) {
  background: color-mix(in srgb, var(--color-cold-night) 6%, transparent);
}
</style>
