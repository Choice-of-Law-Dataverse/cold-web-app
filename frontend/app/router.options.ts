import { nextTick } from "vue";
import type { RouterScrollBehavior } from "vue-router";
import { useNuxtApp } from "#app/nuxt";
import { useRouter } from "#app/composables/router";
import { getEntityConfig } from "@/config/entityRegistry";
import { SURFACE_TRANSITION_CLASS } from "@/config/surfaceSelectors";

type ScrollPosition = Exclude<Parameters<RouterScrollBehavior>[2], null>;

/** Waits for the page a reader returns to, which is too short until it renders. */
function onceRendered(
  path: string,
  position: ScrollPosition,
): Promise<ScrollPosition | false> {
  const { hooks } = useNuxtApp();
  const { currentRoute } = useRouter();
  return new Promise((resolve) => {
    hooks.hookOnce("page:loading:end", async () => {
      await nextTick();
      resolve(currentRoute.value.fullPath === path ? position : false);
    });
  });
}

const scrollBehavior: RouterScrollBehavior = (to, from, savedPosition) => {
  if (savedPosition) {
    const isOnScreen = from.matched.length === 0 || to.path === from.path;
    return isOnScreen
      ? savedPosition
      : onceRendered(to.fullPath, savedPosition);
  }
  const isSameList = to.path === from.path && getEntityConfig(to.path);
  if (isSameList && to.query.page === from.query.page) return false;
  if (to.hash) {
    return {
      el: to.hash,
      behavior:
        typeof document !== "undefined" &&
        document.documentElement.classList.contains(SURFACE_TRANSITION_CLASS)
          ? "instant"
          : "smooth",
      // Offset to account for sticky header height
      top: getNavOffset(),
    };
  }
  return { top: 0 };
};

export default { scrollBehavior };

/**
 * Get the appropriate nav offset based on current scroll position.
 * Uses scrolled nav height since hash navigation typically happens after page load.
 */
function getNavOffset(): number {
  // Use CSS variable values: mobile 3.5rem (56px), desktop 4rem (64px)
  // Add 16px extra padding for visual breathing room
  const isMobile = typeof window !== "undefined" && window.innerWidth < 640;
  return isMobile ? 56 + 16 : 64 + 16;
}
