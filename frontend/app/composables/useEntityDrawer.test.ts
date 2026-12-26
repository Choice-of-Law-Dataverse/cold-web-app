import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { defineComponent } from "vue";
import { mount } from "@vue/test-utils";
import { useEntityDrawer, IN_ENTITY_DRAWER_KEY } from "./useEntityDrawer";

// Mock navigateTo which is a Nuxt auto-import
const mockNavigateTo = vi.fn();
vi.stubGlobal("navigateTo", mockNavigateTo);

vi.stubGlobal("useNuxtApp", () => ({
  runWithContext: <T>(run: () => T) => run(),
}));

const { navigateFromElement } = vi.hoisted(() => ({
  navigateFromElement: vi.fn(),
}));
vi.mock("@/composables/useSurfaceNavigation", () => ({
  useSurfaceNavigation: () => ({ navigateFromElement }),
}));

describe("useEntityDrawer", () => {
  let originalInnerWidth: number;

  beforeEach(() => {
    vi.clearAllMocks();
    originalInnerWidth = window.innerWidth;

    // Clear state properly inside a setup to avoid warnings
    const TestComponent = defineComponent({
      setup() {
        const { closeDrawer } = useEntityDrawer();
        closeDrawer();
        return {};
      },
      template: "<div></div>",
    });
    mount(TestComponent);
  });

  afterEach(() => {
    window.innerWidth = originalInnerWidth;
  });

  function setupDrawer(inDrawer = false) {
    let result: ReturnType<typeof useEntityDrawer> | undefined;
    const TestComponent = defineComponent({
      setup() {
        result = useEntityDrawer();
        return {};
      },
      template: "<div></div>",
    });

    mount(TestComponent, {
      global: {
        provide: {
          [IN_ENTITY_DRAWER_KEY as symbol]: inDrawer,
        },
      },
    });

    return result!;
  }

  it("opens drawer and sets entity", async () => {
    window.innerWidth = 1024;
    const { isOpen, entity, openDrawer } = setupDrawer(false);
    expect(isOpen.value).toBe(false);

    await openDrawer("123", "Court Decisions", "/court-decision");

    expect(isOpen.value).toBe(true);
    expect(entity.value).toEqual({
      coldId: "123",
      table: "Court Decisions",
      basePath: "/court-decision",
    });
  });

  it("navigates instead of opening drawer without room beside the panel if forceDrawer is false", async () => {
    window.innerWidth = 1023;
    const { isOpen, openDrawer } = setupDrawer(false);

    await openDrawer("123", "Court Decisions", "/court-decision");

    expect(isOpen.value).toBe(false);
    expect(mockNavigateTo).toHaveBeenCalledWith("/court-decision/123");
  });

  it("opens the page out of the row in a narrow window", async () => {
    window.innerWidth = 500;
    const { openDrawer } = setupDrawer(false);
    const source = document.createElement("tr");

    await openDrawer("123", "Court Decisions", "/court-decision", { source });

    expect(navigateFromElement).toHaveBeenCalledWith(
      source,
      "/court-decision/123",
    );
  });

  it("opens drawer in a narrow window if forceDrawer is true", async () => {
    window.innerWidth = 500;
    const { isOpen, openDrawer } = setupDrawer(false);

    await openDrawer("123", "Court Decisions", "/court-decision", {
      forceDrawer: true,
    });

    expect(isOpen.value).toBe(true);
    expect(mockNavigateTo).not.toHaveBeenCalled();
  });

  it("resets history when opening from outside the drawer context", async () => {
    window.innerWidth = 1024;
    const { openDrawer, canGoBack } = setupDrawer(false);

    await openDrawer("123", "Court Decisions", "/court-decision");
    await openDrawer("456", "Court Decisions", "/court-decision");

    expect(canGoBack.value).toBe(false);
  });

  it("does not reset history and allows goBack when opened from inside the drawer", async () => {
    window.innerWidth = 1024;

    const drawer = setupDrawer(true);

    await drawer.openDrawer("123", "Court Decisions", "/court-decision");
    // Open a second entity while context is inside drawer
    await drawer.openDrawer("456", "Court Decisions", "/court-decision");

    expect(drawer.canGoBack.value).toBe(true);
    expect(drawer.entity.value?.coldId).toBe("456");

    drawer.goBack();
    expect(drawer.entity.value?.coldId).toBe("123");
    expect(drawer.canGoBack.value).toBe(false);
  });

  it("short-circuits if trying to open the exact same entity", async () => {
    window.innerWidth = 1024;

    const drawer = setupDrawer(true);

    await drawer.openDrawer("123", "Court Decisions", "/court-decision");
    expect(drawer.canGoBack.value).toBe(false);

    // Try to open the exact same entity again
    await drawer.openDrawer("123", "Court Decisions", "/court-decision");

    // History should not have been updated
    expect(drawer.canGoBack.value).toBe(false);
  });

  it("steps through a list without leaving it or adding history", async () => {
    window.innerWidth = 1024;
    const drawer = setupDrawer(false);

    await drawer.openDrawer("A", "Answers", "/question", {
      list: { label: "related questions", coldIds: ["A", "B"] },
    });
    drawer.stepThroughList(1);

    expect(drawer.entity.value?.coldId).toBe("B");
    expect(drawer.listPosition.value).toEqual({
      index: 1,
      total: 2,
      label: "related questions",
    });
    expect(drawer.canGoBack.value).toBe(false);

    drawer.stepThroughList(1);
    expect(drawer.entity.value?.coldId).toBe("B");
  });

  it("returns to the list position after following a link in the drawer", async () => {
    window.innerWidth = 1024;
    const drawer = setupDrawer(true);

    await drawer.openDrawer("A", "Answers", "/question", {
      list: { label: "related questions", coldIds: ["A", "B"] },
    });
    await drawer.openDrawer("CD-1", "Court Decisions", "/court-decision");
    expect(drawer.listPosition.value).toBeNull();

    drawer.goBack();
    expect(drawer.listPosition.value?.index).toBe(0);
  });

  it("closes the drawer and resets state", async () => {
    window.innerWidth = 1024;
    const { isOpen, entity, openDrawer, closeDrawer, canGoBack } =
      setupDrawer(false);

    await openDrawer("123", "Court Decisions", "/court-decision");
    expect(isOpen.value).toBe(true);

    closeDrawer();
    expect(isOpen.value).toBe(false);
    expect(entity.value).toBeNull();
    expect(canGoBack.value).toBe(false);
  });
});
