import { defineNuxtPlugin, useRouter } from "#imports";
import { useNavigationDirection } from "@/composables/useNavigationDirection";
import {
  SURFACE_DESTINATIONS,
  SURFACE_TRANSITION_CLASS,
} from "@/config/surfaceSelectors";
import { findRecordEntry } from "@/utils/recordOnPage";
import { transitionSurface } from "@/utils/surfaceTransition";

const LONGEST_RENDER_MS = 1000;
const LONGEST_SEARCH_MS = 300;

/**
 * Folds a record's page into its row when the reader goes back to a page that
 * lists it. A browser that animates the way back itself is left to it. So is a
 * transition already under way, which may be waiting for this very navigation.
 */
export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const { direction } = useNavigationDirection();
  let isAnimatedByBrowser = false;

  window.addEventListener("popstate", (event) => {
    isAnimatedByBrowser = event.hasUAVisualTransition === true;
  });

  /** Resolves once the page shows and its scroll position is back. */
  function rendered(): Promise<void> {
    return new Promise((resolve) => {
      nuxtApp.hooks.hookOnce("page:loading:end", () => {
        window.setTimeout(resolve);
      });
      window.setTimeout(resolve, LONGEST_RENDER_MS);
    });
  }

  router.beforeResolve((to, from) => {
    if (direction.value !== "back" || isAnimatedByBrowser) return;
    if (!from.params.coldId || to.path === from.path) return;
    if (document.documentElement.classList.contains(SURFACE_TRANSITION_CLASS))
      return;
    const page = document.querySelector<HTMLElement>(
      SURFACE_DESTINATIONS.detail,
    );
    if (!page) return;

    return new Promise<void>((resolve) => {
      void transitionSurface(
        page,
        () => {
          const isRendered = rendered();
          resolve();
          return isRendered;
        },
        () => findRecordEntry(from.path),
        { fixedHeight: true, patience: LONGEST_SEARCH_MS },
      ).finally(resolve);
    });
  });
});
