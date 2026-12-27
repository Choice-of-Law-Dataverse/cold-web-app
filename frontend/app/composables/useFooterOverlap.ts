import { onBeforeUnmount, watch } from "vue";
import type { Ref } from "vue";

const OVERLAP_PROPERTY = "--footer-overlap";

/**
 * Publishes how much of the window the footer covers as `--footer-overlap`
 * while `active`, so that the side panel, which is fixed to the window, can
 * end where the footer begins. The last value stays while the panel leaves.
 */
export function useFooterOverlap(
  footer: Readonly<Ref<HTMLElement | null>>,
  active: Readonly<Ref<boolean>>,
) {
  let resizes: ResizeObserver | undefined;

  function publish() {
    if (!footer.value) return;
    const { top } = footer.value.getBoundingClientRect();
    const overlap = Math.max(0, Math.round(window.innerHeight - top));
    document.documentElement.style.setProperty(
      OVERLAP_PROPERTY,
      `${overlap}px`,
    );
  }

  function stop() {
    window.removeEventListener("scroll", publish);
    window.removeEventListener("resize", publish);
    resizes?.disconnect();
  }

  watch(active, (isActive) => {
    stop();
    if (!isActive) return;
    publish();
    window.addEventListener("scroll", publish, { passive: true });
    window.addEventListener("resize", publish);
    resizes = new ResizeObserver(publish);
    resizes.observe(document.body);
  });

  onBeforeUnmount(() => {
    stop();
    document.documentElement.style.removeProperty(OVERLAP_PROPERTY);
  });
}
