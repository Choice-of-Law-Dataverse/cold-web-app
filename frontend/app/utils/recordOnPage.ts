import { DRAWER_PANEL_CLASS } from "@/config/surfaceSelectors";

const RECORD_ENTRY = "tr, [data-record-entry]";

function isInSight(element: Element): boolean {
  const box = element.getBoundingClientRect();
  const navBottom =
    document.querySelector("nav")?.getBoundingClientRect().bottom ?? 0;
  return (
    box.width > 0 &&
    box.height > 0 &&
    box.bottom > navBottom &&
    box.top < window.innerHeight
  );
}

/** The link on the page itself that leads to a record, if a reader can see it. */
export function findRecordLink(path: string): HTMLElement | null {
  const links = document.querySelectorAll<HTMLElement>("a[href]");
  return (
    Array.from(links).find(
      (link) =>
        link.getAttribute("href") === path &&
        !link.closest(`.${DRAWER_PANEL_CLASS}`) &&
        isInSight(link),
    ) ?? null
  );
}

/** The row, card or link a record is listed as, if a reader can see it. */
export function findRecordEntry(path: string): HTMLElement | null {
  const link = findRecordLink(path);
  return link?.closest<HTMLElement>(RECORD_ENTRY) ?? link;
}
