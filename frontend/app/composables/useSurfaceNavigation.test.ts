import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useSurfaceNavigation } from "./useSurfaceNavigation";

const { push, callHook, currentRoute, loadDestination, transitionSurface } =
  vi.hoisted(() => ({
    push: vi.fn(),
    callHook: vi.fn(),
    currentRoute: { value: { fullPath: "/" } },
    loadDestination: vi.fn(async (_url: URL) => true),
    transitionSurface: vi.fn(
      (_source: unknown, update: () => unknown, _destination: string) =>
        update(),
    ),
  }));

vi.mock("#imports", () => ({ useNuxtApp: () => ({ callHook }) }));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push, currentRoute }),
}));
vi.mock("@/composables/useDestinationLoader", () => ({
  useDestinationLoader: () => loadDestination,
}));
vi.mock("@/utils/surfaceTransition", () => ({
  transitionSurface,
}));

beforeEach(() => {
  vi.clearAllMocks();
  currentRoute.value = { fullPath: "/" };
});
afterEach(() => document.body.replaceChildren());

function clickLink(
  href: string,
  options: MouseEventInit = {},
  attributes: Record<string, string> = {},
) {
  const root = document.createElement("div");
  const link = document.createElement("a");
  link.href = href;
  for (const [name, value] of Object.entries(attributes))
    link.setAttribute(name, value);
  const title = document.createElement("span");
  title.textContent = "Open research";
  link.append(title);
  root.append(link);
  document.body.append(root);
  const { handleLinkClick } = useSurfaceNavigation();
  root.addEventListener("click", (event) => void handleLinkClick(event), {
    capture: true,
  });
  const event = new MouseEvent("click", {
    bubbles: true,
    cancelable: true,
    ...options,
  });
  title.dispatchEvent(event);
  return { event, link };
}

describe("homepage surface navigation", () => {
  it.each([
    ["/court-decision", '.entity-list-table:not([aria-busy="true"])'],
    [
      "/court-decision?caseRank=10",
      '.entity-list-table:not([aria-busy="true"])',
    ],
    [
      "/search?type=Domestic+Instruments&sortBy=date",
      "[data-search-surface][data-surface-ready]",
    ],
    ["/court-decision/CD-DEU-362", "[data-detail-surface][data-surface-ready]"],
    [
      "/international-instrument/II-Pri-1",
      "[data-detail-surface][data-surface-ready]",
    ],
    [
      "/jurisdiction/CHE?compare=CAN#questions-and-answers",
      "#questions-and-answers",
    ],
  ])("connects %s to its destination", async (href, destination) => {
    const { event, link } = clickLink(href);
    expect(event.defaultPrevented).toBe(true);
    await flushPromises();
    expect(transitionSurface).toHaveBeenCalledWith(
      link,
      expect.any(Function),
      destination,
      { scrollToDestination: href.includes("#") },
    );
    expect(push).toHaveBeenCalledWith(href);
  });

  it.each(["metaKey", "ctrlKey", "shiftKey", "altKey"])(
    "preserves %s clicks",
    (key) => {
      const { event } = clickLink("/court-decision", { [key]: true });
      expect(event.defaultPrevented).toBe(false);
      expect(transitionSurface).not.toHaveBeenCalled();
    },
  );

  it.each([
    ["https://example.com", {}],
    ["/about", {}],
    ["/court-decision/new", {}],
    ["/court-decision", { target: "_blank" }],
    ["/court-decision", { download: "data" }],
  ])("leaves ordinary navigation intact for %s %o", (href, attributes) => {
    const { event } = clickLink(href, {}, attributes);
    expect(event.defaultPrevented).toBe(false);
    expect(push).not.toHaveBeenCalled();
  });

  it("runs button preparation inside the transition before navigating", async () => {
    const { navigateFromElement } = useSurfaceNavigation();
    const prepare = vi.fn(() => expect(push).not.toHaveBeenCalled());
    await navigateFromElement(
      document.createElement("button"),
      "/search?q=party",
      { beforeNavigate: prepare },
    );
    expect(prepare).toHaveBeenCalledOnce();
    expect(push).toHaveBeenCalledWith("/search?q=party");
  });

  it("leaves the page alone until the next one has loaded", async () => {
    let finishLoading = (_isLoaded: boolean) => {};
    loadDestination.mockReturnValueOnce(
      new Promise((resolve) => {
        finishLoading = resolve;
      }),
    );
    clickLink("/court-decision");
    await flushPromises();
    expect(transitionSurface).not.toHaveBeenCalled();

    finishLoading(true);
    await flushPromises();
    expect(push).toHaveBeenCalledWith("/court-decision");
  });

  it("opens a page that takes too long without the unfolding", async () => {
    loadDestination.mockResolvedValueOnce(false);
    clickLink("/court-decision");
    await flushPromises();
    expect(transitionSurface.mock.calls[0]?.[0]).toBeNull();
    expect(push).toHaveBeenCalledWith("/court-decision");
  });

  it("follows the latest click only", async () => {
    clickLink("/court-decision");
    clickLink("/literature");
    await flushPromises();
    expect(push).toHaveBeenCalledOnce();
    expect(push).toHaveBeenCalledWith("/literature");
  });

  it("gives up on a page that is no longer wanted once it has loaded", async () => {
    const { navigateFromElement } = useSurfaceNavigation();
    await navigateFromElement(null, "/court-decision/CD-1", {
      isStillWanted: () => false,
    });
    expect(push).not.toHaveBeenCalled();
    expect(callHook).toHaveBeenCalledWith("page:loading:end");
  });

  it("does not pull back a reader who went elsewhere meanwhile", async () => {
    clickLink("/court-decision");
    currentRoute.value = { fullPath: "/about/team" };
    await flushPromises();
    expect(push).not.toHaveBeenCalled();
  });
});
