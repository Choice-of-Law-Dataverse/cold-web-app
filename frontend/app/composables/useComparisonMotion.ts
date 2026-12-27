import { nextTick, ref, watch, type Ref } from "vue";
import { readingOrderDelay } from "@/utils/readingOrder";
import { prefersReducedMotion } from "@/utils/reducedMotion";

const MOTION_EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
const MAKE_ROOM_MS = 420;
const ARRIVE_MS = 320;

/**
 * Motion for a table that compares jurisdictions side by side. Columns glide to
 * their new places when one is added or removed, and the answers of an added
 * jurisdiction arrive from top to bottom once they have loaded.
 *
 * Header and answer cells name their jurisdiction in `data-column`.
 */
export function useComparisonMotion(options: {
  table: Ref<HTMLElement | null>;
  codes: Ref<string[]>;
  isLoaded: (code: string) => boolean;
}) {
  const isMakingRoom = ref(false);
  const awaited = ref(new Set<string>());
  let latestMove = 0;

  function cellsOf(code: string): HTMLElement[] {
    return Array.from(
      options.table.value?.querySelectorAll<HTMLElement>(
        `[data-column="${CSS.escape(code)}"]`,
      ) ?? [],
    );
  }

  function contentsOf(code: string): HTMLElement[] {
    return cellsOf(code).flatMap((cell) =>
      cell.firstElementChild instanceof HTMLElement
        ? [cell.firstElementChild]
        : [],
    );
  }

  function columnCentre(code: string): number | null {
    const header = options.table.value?.querySelector(
      `[data-column-header][data-column="${CSS.escape(code)}"]`,
    );
    const box = header?.getBoundingClientRect();
    return box && box.width > 0 ? box.left + box.width / 2 : null;
  }

  async function makeRoom(before: Map<string, number>) {
    const move = ++latestMove;
    isMakingRoom.value = true;
    await nextTick();
    const animations = [...before].flatMap(([code, oldCentre]) => {
      const centre = columnCentre(code);
      if (centre === null || Math.abs(oldCentre - centre) < 1) return [];
      return contentsOf(code)
        .filter((content) => readingOrderDelay(content) !== null)
        .map((content) =>
          content.animate(
            [
              { transform: `translateX(${oldCentre - centre}px)` },
              { transform: "none" },
            ],
            { duration: MAKE_ROOM_MS, easing: MOTION_EASE },
          ),
        );
    });
    await Promise.allSettled(animations.map(({ finished }) => finished));
    if (move === latestMove) isMakingRoom.value = false;
  }

  watch(options.codes, (codes, oldCodes) => {
    if (prefersReducedMotion()) return;
    const before = new Map<string, number>();
    for (const code of oldCodes) {
      const centre = codes.includes(code) ? columnCentre(code) : null;
      if (centre !== null) before.set(code, centre);
    }
    if (before.size > 0) void makeRoom(before);
  });

  watch(
    () =>
      options.codes.value.filter(
        (code) => awaited.value.has(code) && options.isLoaded(code),
      ),
    (arrived) => {
      for (const code of arrived) {
        awaited.value.delete(code);
        if (prefersReducedMotion()) continue;
        for (const content of contentsOf(code)) {
          const delay = readingOrderDelay(content);
          if (delay === null) continue;
          content.animate(
            [
              { opacity: 0, transform: "translateY(-8px)" },
              { opacity: 1, transform: "none" },
            ],
            {
              duration: ARRIVE_MS,
              delay: 120 + delay,
              easing: MOTION_EASE,
              fill: "backwards",
            },
          );
        }
      }
    },
    { flush: "post" },
  );

  /** Lets the answers of a jurisdiction the reader just added make an entrance. */
  function awaitArrival(code: string) {
    awaited.value.add(code);
  }

  return { isMakingRoom, awaitArrival };
}
