import { onBeforeUnmount, onMounted, type Ref } from "vue";
import { prefersReducedMotion } from "@/utils/reducedMotion";
import {
  UNDERLINE_SLIDE_MS,
  underlineSlide,
  type TabSpot,
} from "@/utils/tabUnderline";

interface LastTab {
  key: string;
  spot: TabSpot;
  scrollLeft: number;
}

let lastTab: LastTab | null = null;

function spotOf(tab: HTMLElement): TabSpot {
  return { left: tab.offsetLeft, width: tab.offsetWidth };
}

/**
 * Slides one underline between tabs whose pages each mount their own tab bar.
 * The bar that leaves notes where its underline was, and the bar that takes its
 * place in the same navigation starts from there.
 */
export function useTabUnderline(options: {
  bar: Ref<HTMLElement | null>;
  tabKeys: () => string[];
  activeKey: () => string;
}) {
  const findActiveTab = () =>
    options.bar.value?.querySelector<HTMLElement>("[data-active-tab]") ?? null;

  onMounted(() => {
    const bar = options.bar.value;
    const tab = findActiveTab();
    if (!bar || !tab) return;

    const previous =
      lastTab && options.tabKeys().includes(lastTab.key) ? lastTab : null;
    const isMoving =
      previous !== null &&
      previous.key !== options.activeKey() &&
      !prefersReducedMotion();
    const spot = spotOf(tab);

    if (previous) bar.scrollLeft = previous.scrollLeft;
    bar.scrollTo({
      left: spot.left - (bar.clientWidth - spot.width) / 2,
      behavior: isMoving ? "smooth" : "instant",
    });

    if (!isMoving) return;
    tab
      .querySelector("[data-tab-underline]")
      ?.animate(underlineSlide(previous.spot, spot), UNDERLINE_SLIDE_MS);
  });

  onBeforeUnmount(() => {
    const tab = findActiveTab();
    if (!options.bar.value || !tab) return;
    const leaving: LastTab = {
      key: options.activeKey(),
      spot: spotOf(tab),
      scrollLeft: options.bar.value.scrollLeft,
    };
    lastTab = leaving;
    window.setTimeout(() => {
      if (lastTab === leaving) lastTab = null;
    }, 100);
  });
}
