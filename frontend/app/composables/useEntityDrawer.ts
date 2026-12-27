import { ref, computed, inject, type InjectionKey, type Ref } from "vue";
import type { TableName } from "@/types/api";
import { transitionSurface } from "@/utils/surfaceTransition";
import { useSurfaceNavigation } from "@/composables/useSurfaceNavigation";
import { SURFACE_DESTINATIONS } from "@/config/surfaceSelectors";

export const IN_ENTITY_DRAWER_KEY: InjectionKey<boolean> =
  Symbol("in-entity-drawer");

/** Themes of the record shown, provided by its page or by the side panel. */
export const RECORD_THEMES_KEY: InjectionKey<Readonly<Ref<string[]>>> =
  Symbol("record-themes");

/**
 * Narrower windows open a record's own page, because a page has too little room
 * left beside the panel. `styles.css` makes that room from the same width.
 */
const MIN_WIDTH_BESIDE_PANEL = 1024;
const MAX_HISTORY = 3;

/** Records of one entity type that the panel's arrows step through. */
export interface DrawerList {
  label: string;
  coldIds: string[];
}

interface OpenDrawerOptions {
  forceDrawer?: boolean;
  source?: EventTarget | null;
  list?: DrawerList;
}

interface DrawerEntity {
  coldId: string;
  table: TableName;
  basePath: string;
  list?: DrawerList;
}

const isOpen = ref(false);
const entity = ref<DrawerEntity | null>(null);
const history = ref<DrawerEntity[]>([]);

/** Sets the navigation up on the click, as most record links are never used. */
function openPageFrom(source: EventTarget, path: string): Promise<void> {
  return useNuxtApp().runWithContext(() =>
    useSurfaceNavigation().navigateFromElement(source, path),
  );
}

export function useEntityDrawer() {
  const inDrawer = inject(IN_ENTITY_DRAWER_KEY, false);
  const canGoBack = computed(() => history.value.length > 0);

  const listPosition = computed(() => {
    const current = entity.value;
    if (!current?.list) return null;
    const { label, coldIds } = current.list;
    const index = coldIds.indexOf(current.coldId);
    if (index === -1 || coldIds.length < 2) return null;
    return { index, total: coldIds.length, label };
  });

  async function openDrawer(
    coldId: string,
    table: TableName,
    basePath: string,
    { forceDrawer = false, source, list }: OpenDrawerOptions = {},
  ): Promise<void> {
    if (!forceDrawer && window.innerWidth < MIN_WIDTH_BESIDE_PANEL) {
      const path = coldId.startsWith("/") ? coldId : `${basePath}/${coldId}`;
      if (source) await openPageFrom(source, path);
      else await navigateTo(path);
      return;
    }
    if (!isOpen.value && source) {
      await transitionSurface(
        source,
        () => setEntity(coldId, table, basePath, list),
        SURFACE_DESTINATIONS.drawer,
        { fixedHeight: true },
      );
      return;
    }
    setEntity(coldId, table, basePath, list);
  }

  function setEntity(
    coldId: string,
    table: TableName,
    basePath: string,
    list?: DrawerList,
  ) {
    if (entity.value) {
      if (entity.value.coldId === coldId && entity.value.table === table) {
        return;
      }
      if (inDrawer) {
        history.value = [...history.value, entity.value].slice(-MAX_HISTORY);
      } else {
        history.value = [];
      }
    } else {
      history.value = [];
    }
    entity.value = { coldId, table, basePath, list };
    if (!isOpen.value) {
      isOpen.value = true;
    }
  }

  function stepThroughList(offset: 1 | -1) {
    const current = entity.value;
    if (!current?.list || !listPosition.value) return;
    const coldId = current.list.coldIds[listPosition.value.index + offset];
    if (coldId) entity.value = { ...current, coldId };
  }

  function goBack() {
    const previous = history.value.at(-1);
    if (!previous) return;
    history.value = history.value.slice(0, -1);
    entity.value = previous;
  }

  function closeDrawer() {
    isOpen.value = false;
    entity.value = null;
    history.value = [];
  }

  return {
    isOpen,
    entity,
    canGoBack,
    listPosition,
    openDrawer,
    closeDrawer,
    goBack,
    stepThroughList,
  };
}
