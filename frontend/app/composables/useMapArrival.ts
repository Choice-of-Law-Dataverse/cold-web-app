import { onBeforeUnmount, onMounted, ref } from "vue";
import type { Ref } from "vue";

type ArrivalState = "waiting" | "arriving" | "done";

let hasArrived = false;

/**
 * State of the map filling in: it waits until enough of `container` is in view
 * and plays once per visit, so a later region or page change shows a finished
 * map. Only the browser renders the map, so the memory is never shared.
 */
export function useMapArrival(container: Readonly<Ref<HTMLElement | null>>) {
  const state = ref<ArrivalState>(hasArrived ? "done" : "waiting");
  let sight: IntersectionObserver | undefined;

  onMounted(() => {
    if (state.value === "done") return;
    if (!container.value || typeof IntersectionObserver === "undefined") {
      state.value = "done";
      return;
    }
    sight = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        sight?.disconnect();
        hasArrived = true;
        state.value = "arriving";
      },
      { threshold: 0.35 },
    );
    sight.observe(container.value);
  });

  onBeforeUnmount(() => sight?.disconnect());

  return state;
}
