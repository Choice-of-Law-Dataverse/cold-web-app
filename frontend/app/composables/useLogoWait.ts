import { onScopeDispose, toValue, watch } from "vue";
import type { MaybeRefOrGetter } from "vue";
import { useState } from "#imports";

/** How many parts of the page are keeping the logo in the top bar rolling. */
export function useLogoWaits() {
  return useState("logo-waits", () => 0);
}

/**
 * Rolls the logo in the top bar while `isWaiting` is true. Meant for a wait the
 * reader asked for within a page; opening a page already rolls it.
 */
export function useLogoWait(isWaiting: MaybeRefOrGetter<boolean>) {
  if (import.meta.server) return;
  const waits = useLogoWaits();
  let isCounted = false;

  function count(shouldCount: boolean) {
    if (shouldCount === isCounted) return;
    isCounted = shouldCount;
    waits.value += shouldCount ? 1 : -1;
  }

  watch(() => toValue(isWaiting), count, { immediate: true });
  onScopeDispose(() => count(false));
}
