import { toValue, type MaybeRefOrGetter } from "vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";
import { getEntityConfig } from "@/config/entityRegistry";

/**
 * Opens records of one entity type in the side panel, so its arrows step
 * through the list they were opened from.
 */
export function useDrawerList(
  basePath: string,
  label: string,
  coldIds: MaybeRefOrGetter<string[]>,
) {
  const { isOpen, entity, openDrawer } = useEntityDrawer();

  function isCurrent(coldId: string): boolean {
    return (
      isOpen.value &&
      entity.value?.basePath === basePath &&
      entity.value.coldId === coldId
    );
  }

  function open(event: MouseEvent, coldId: string) {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    const config = getEntityConfig(basePath);
    if (!config) return;
    event.preventDefault();
    return openDrawer(coldId, config.table, basePath, {
      forceDrawer: config.hasDetailPage === false,
      source: event.currentTarget,
      list: { label, coldIds: toValue(coldIds) },
    });
  }

  return { isCurrent, open };
}
