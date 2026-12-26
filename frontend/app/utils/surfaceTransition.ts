import { nextTick } from "vue";
import { SURFACE_TRANSITION_CLASS } from "@/config/surfaceSelectors";

let activeTransition: ViewTransition | undefined;
let latestRequest = 0;

const POLL_MS = 16;
const TITLE = "[data-record-title]";

type Destination = string | (() => HTMLElement | null);

async function waitForSurface(
  destination: Destination,
  leaving: Element | undefined,
  patience: number,
): Promise<HTMLElement | null> {
  const deadline = performance.now() + patience;
  while (true) {
    const element =
      typeof destination === "string"
        ? document.querySelector<HTMLElement>(destination)
        : destination();
    if (element && element !== leaving) return element;
    if (performance.now() >= deadline) return null;
    await new Promise((resolve) => {
      window.setTimeout(resolve, POLL_MS);
    });
  }
}

/** The title of a surface, when it stands whole on one line. */
function movableTitle(surface: HTMLElement): HTMLElement | null {
  const title = surface.querySelector<HTMLElement>(TITLE);
  if (!title || title.scrollWidth > title.clientWidth) return null;
  const lineHeight = Number.parseFloat(getComputedStyle(title).lineHeight);
  return title.clientHeight < lineHeight * 1.5 ? title : null;
}

function nameElement(element: HTMLElement, name: string): () => void {
  const original = element.style.viewTransitionName;
  element.style.viewTransitionName = name;
  return () => {
    element.style.viewTransitionName = original;
  };
}

function scrollBelowNav(target: HTMLElement) {
  const navBottom =
    document.querySelector("nav")?.getBoundingClientRect().bottom ?? 0;
  window.scrollTo({
    top: window.scrollY + target.getBoundingClientRect().top - navBottom - 16,
    behavior: "instant",
  });
}

function computeGeometry(
  sourceRect: DOMRect,
  targetRect: DOMRect,
  targetHeight: number,
): Record<string, string> {
  const width = Math.max(sourceRect.width, targetRect.width);
  const height = Math.max(sourceRect.height, targetHeight);
  return {
    "--surface-width": `${width}px`,
    "--surface-height": `${height}px`,
    "--surface-from-x": `${sourceRect.left}px`,
    "--surface-from-y": `${sourceRect.top}px`,
    "--surface-to-x": `${targetRect.left}px`,
    "--surface-to-y": `${targetRect.top}px`,
    "--surface-from-right": `${width - sourceRect.width}px`,
    "--surface-from-bottom": `${height - sourceRect.height}px`,
    "--surface-to-right": `${width - targetRect.width}px`,
    "--surface-to-bottom": `${height - targetHeight}px`,
  };
}

interface TransitionOptions {
  scrollToDestination?: boolean;
  fixedHeight?: boolean;
  /** A surface that matches the destination but belongs to the page being left. */
  leaving?: Element;
  /** How long to look for the destination, in milliseconds. */
  patience?: number;
}

export async function transitionSurface(
  source: EventTarget | null | undefined,
  update: () => unknown | Promise<unknown>,
  destination: Destination,
  options: TransitionOptions = {},
) {
  const request = ++latestRequest;
  if (activeTransition) {
    activeTransition.skipTransition();
    await activeTransition.finished.catch(() => {});
  }
  if (request !== latestRequest) return;

  if (
    !(source instanceof HTMLElement) ||
    !source.isConnected ||
    !document.startViewTransition ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    await update();
    return;
  }

  const sourceRect = source.getBoundingClientRect();
  const sourceTitle = movableTitle(source);
  const titleText = sourceTitle?.textContent?.trim();
  const restoreTarget: Array<() => void> = [];
  const geometryProperties = new Map<string, string>();
  const setGeometry = (name: string, value: string) => {
    geometryProperties.set(
      name,
      document.documentElement.style.getPropertyValue(name),
    );
    document.documentElement.style.setProperty(name, value);
  };
  document.documentElement.classList.add(SURFACE_TRANSITION_CLASS);
  const restoreSource = [nameElement(source, "selected-surface")];
  if (sourceTitle)
    restoreSource.push(nameElement(sourceTitle, "selected-title"));
  const restore = (names: Array<() => void>) => {
    for (const undo of names.splice(0)) undo();
  };

  try {
    const transition = document.startViewTransition(async () => {
      restore(restoreSource);
      if (request !== latestRequest) return;
      await update();
      await nextTick();
      if (request !== latestRequest) return;
      const target = await waitForSurface(
        destination,
        options.leaving,
        options.patience ?? 1000,
      );
      if (!target || request !== latestRequest) {
        activeTransition?.skipTransition();
        return;
      }
      if (options.scrollToDestination) scrollBelowNav(target);
      const targetRect = target.getBoundingClientRect();
      const targetHeight = options.fixedHeight
        ? targetRect.height
        : Math.min(
            targetRect.height,
            Math.max(200, window.innerHeight - Math.max(0, targetRect.top)),
          );
      const geometry = computeGeometry(sourceRect, targetRect, targetHeight);
      for (const [name, value] of Object.entries(geometry)) {
        setGeometry(name, value);
      }
      target.dataset.surfaceEntered = "true";
      restoreTarget.push(nameElement(target, "selected-surface"));
      const targetTitle = movableTitle(target);
      if (targetTitle && targetTitle.textContent?.trim() === titleText)
        restoreTarget.push(nameElement(targetTitle, "selected-title"));
    });
    activeTransition = transition;
    void transition.ready.catch(() => {});
    await transition.finished;
  } finally {
    restore(restoreSource);
    restore(restoreTarget);
    for (const [name, value] of geometryProperties) {
      if (value) document.documentElement.style.setProperty(name, value);
      else document.documentElement.style.removeProperty(name);
    }
    document.documentElement.classList.remove(SURFACE_TRANSITION_CLASS);
    activeTransition = undefined;
  }
}
