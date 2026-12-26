import { afterEach, describe, expect, it, vi } from "vitest";
import { findRecordEntry, findRecordLink } from "./recordOnPage";

function place(element: Element, top: number, height = 40) {
  vi.spyOn(element, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, top, 200, height),
  );
}

function show(html: string, top = 200) {
  document.body.innerHTML = html;
  const link = document.querySelector("a")!;
  place(link, top);
  return link;
}

describe("records on the page", () => {
  afterEach(() => {
    document.body.replaceChildren();
  });

  it("finds the row a record is listed in", () => {
    show('<table><tr><td><a href="/literature/L-1">One</a></td></tr></table>');
    expect(findRecordEntry("/literature/L-1")?.tagName).toBe("TR");
  });

  it("finds a plain link to a record", () => {
    const link = show('<a href="/literature/L-1">One</a>');
    expect(findRecordEntry("/literature/L-1")).toBe(link);
  });

  it("ignores a link inside the side panel", () => {
    show(
      '<div class="entity-drawer-panel"><a href="/literature/L-1">One</a></div>',
    );
    expect(findRecordLink("/literature/L-1")).toBeNull();
  });

  it.each([
    ["above", -100],
    ["below", 5000],
  ])("ignores a link scrolled out of sight %s", (_side, top) => {
    show('<a href="/literature/L-1">One</a>', top);
    expect(findRecordLink("/literature/L-1")).toBeNull();
  });
});
