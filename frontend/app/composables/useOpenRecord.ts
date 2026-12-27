import { useEntityDrawer } from "@/composables/useEntityDrawer";

/** Tells the lists and tables on a page which record the side panel shows. */
export function useOpenRecord() {
  const { isOpen, entity } = useEntityDrawer();

  function isOpenRecord(basePath: string, coldId: string): boolean {
    return (
      isOpen.value &&
      entity.value?.basePath === basePath &&
      entity.value.coldId === coldId
    );
  }

  return { isOpenRecord };
}
