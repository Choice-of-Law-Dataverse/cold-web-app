import { useRouter } from "vue-router";
import { getEntityConfig } from "@/config/entityRegistry";
import { useDestinationLoader } from "@/composables/useDestinationLoader";
import { transitionSurface } from "@/utils/surfaceTransition";
import {
  QUESTIONS_HASH,
  SURFACE_DESTINATIONS,
} from "@/config/surfaceSelectors";

function pathSegments(pathname: string): string[] {
  return pathname.split("/").filter(Boolean);
}

function destinationFor(url: URL): string {
  if (url.pathname === "/search") return SURFACE_DESTINATIONS.search;
  if (url.hash === QUESTIONS_HASH) return SURFACE_DESTINATIONS.questions;
  return pathSegments(url.pathname).length === 1
    ? SURFACE_DESTINATIONS.list
    : SURFACE_DESTINATIONS.detail;
}

let latestClick = 0;

export function useSurfaceNavigation() {
  const router = useRouter();
  const loadDestination = useDestinationLoader();

  /**
   * Opens a page out of the element that leads to it. The current page stays
   * usable until the next one has loaded, and gives way to whatever the reader
   * does in the meantime.
   */
  async function navigateFromElement(
    source: EventTarget | null,
    href: string,
    beforeNavigate?: () => void,
  ) {
    const click = ++latestClick;
    const origin = router.currentRoute.value.fullPath;
    const url = new URL(href, window.location.href);

    const isLoaded = await loadDestination(url);
    if (click !== latestClick) return;
    if (router.currentRoute.value.fullPath !== origin) return;

    const destination = destinationFor(url);
    const isOtherPage = url.pathname !== window.location.pathname;
    const leaving = isOtherPage
      ? (document.querySelector(destination) ?? undefined)
      : undefined;
    await transitionSurface(
      isLoaded ? source : null,
      () => {
        beforeNavigate?.();
        return router.push(href);
      },
      destination,
      { scrollToDestination: !!url.hash, leaving },
    );
  }

  function handleLinkClick(event: MouseEvent) {
    if (event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
      return;
    const link =
      event.target instanceof Element
        ? event.target.closest<HTMLAnchorElement>("a[href]")
        : null;
    if (
      !link ||
      link.hasAttribute("download") ||
      (link.target && link.target !== "_self")
    )
      return;
    const url = new URL(link.href);
    if (url.origin !== window.location.origin) return;
    const [firstSegment] = pathSegments(url.pathname);
    if (
      url.pathname !== "/search" &&
      !(firstSegment && getEntityConfig(`/${firstSegment}`))
    )
      return;
    event.preventDefault();
    return navigateFromElement(link, `${url.pathname}${url.search}${url.hash}`);
  }

  return { navigateFromElement, handleLinkClick };
}
