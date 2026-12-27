import { effectScope, nextTick, ref } from "vue";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useLogoWait } from "./useLogoWait";

const state = vi.hoisted(() => ({ waits: { value: 0 } }));

vi.mock("#imports", () => ({ useState: () => state.waits }));

describe("useLogoWait", () => {
  beforeEach(() => {
    state.waits.value = 0;
  });

  it("keeps the logo rolling until every wait is over", async () => {
    const first = ref(true);
    const second = ref(true);
    const scope = effectScope();
    scope.run(() => {
      useLogoWait(first);
      useLogoWait(second);
    });
    expect(state.waits.value).toBe(2);

    first.value = false;
    await nextTick();
    expect(state.waits.value).toBe(1);

    second.value = false;
    await nextTick();
    expect(state.waits.value).toBe(0);
    scope.stop();
  });

  it("stops the logo when the waiting part of the page closes", () => {
    const scope = effectScope();
    scope.run(() => useLogoWait(true));
    expect(state.waits.value).toBe(1);

    scope.stop();
    expect(state.waits.value).toBe(0);
  });
});
