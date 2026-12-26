import { beforeEach, describe, expect, it, vi } from "vitest";
import { useOpenRecord } from "./useOpenRecord";

const { drawer } = vi.hoisted(() => ({
  drawer: {
    isOpen: { value: false },
    entity: {
      value: null as { basePath: string; coldId: string } | null,
    },
  },
}));

vi.mock("@/composables/useEntityDrawer", () => ({
  useEntityDrawer: () => drawer,
}));

describe("useOpenRecord", () => {
  beforeEach(() => {
    drawer.isOpen.value = true;
    drawer.entity.value = { basePath: "/question", coldId: "CHE_1" };
  });

  it("recognises the record in the side panel", () => {
    expect(useOpenRecord().isOpenRecord("/question", "CHE_1")).toBe(true);
  });

  it.each([
    ["another record", "/question", "FRA_1"],
    ["the same identifier of another type", "/hcch-answer", "CHE_1"],
  ])("tells it from %s", (_name, basePath, coldId) => {
    expect(useOpenRecord().isOpenRecord(basePath, coldId)).toBe(false);
  });

  it("marks nothing once the panel closes", () => {
    drawer.isOpen.value = false;
    expect(useOpenRecord().isOpenRecord("/question", "CHE_1")).toBe(false);
  });
});
