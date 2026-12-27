import { beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, nextTick, ref } from "vue";
import type { Ref } from "vue";
import { mount } from "@vue/test-utils";
import { useComparedJurisdictions } from "./useComparedJurisdictions";
import type { JurisdictionOption } from "@/types/analyzer";

const { route } = vi.hoisted(() => ({
  route: { query: {} },
}));

vi.mock("vue-router", () => ({ useRoute: () => route }));

const COUNTRIES: JurisdictionOption[] = ["BRA", "CHE", "DEU"].map((coldId) => ({
  coldId,
  name: coldId,
  label: coldId,
}));

function compare(
  available: Ref<JurisdictionOption[] | undefined>,
  primaryCode?: string,
) {
  let compared!: Ref<JurisdictionOption[]>;
  mount(
    defineComponent({
      setup() {
        compared = useComparedJurisdictions(
          available,
          "#comparison",
          primaryCode,
        );
        return () => null;
      },
    }),
  );
  return compared;
}

const codesOf = (compared: Ref<JurisdictionOption[]>) =>
  compared.value.map(({ coldId }) => coldId);

describe("useComparedJurisdictions", () => {
  beforeEach(() => {
    route.query = {};
    window.history.replaceState({}, "", "/jurisdiction/BRA");
  });

  it("restores a shared comparison when the jurisdictions are loaded", () => {
    route.query = { compare: ["DEU", "che", "XXX"] };

    expect(codesOf(compare(ref(COUNTRIES)))).toEqual(["DEU", "CHE"]);
  });

  it("keeps each country once and excludes the primary country", () => {
    route.query = { compare: ["bra", "CHE", "che", "DEU"] };
    expect(codesOf(compare(ref(COUNTRIES), "BRA"))).toEqual(["CHE", "DEU"]);
  });

  it("restores a shared comparison when the jurisdictions load later", async () => {
    route.query = { compare: "CHE" };
    const available = ref<JurisdictionOption[]>();
    const compared = compare(available);
    expect(codesOf(compared)).toEqual([]);

    available.value = COUNTRIES;
    await nextTick();

    expect(codesOf(compared)).toEqual(["CHE"]);
  });

  it("keeps later changes when the jurisdictions are loaded again", async () => {
    route.query = { compare: "CHE" };
    const available = ref<JurisdictionOption[] | undefined>(COUNTRIES);
    const compared = compare(available);
    compared.value = [];

    available.value = [...COUNTRIES];
    await nextTick();

    expect(codesOf(compared)).toEqual([]);
  });

  it("writes the comparison to the address", async () => {
    const compared = compare(ref(COUNTRIES));

    compared.value.push(...COUNTRIES.slice(1));
    await nextTick();
    expect(window.location.search).toBe("?compare=CHE&compare=DEU");
    expect(window.location.hash).toBe("#comparison");

    compared.value = [];
    await nextTick();
    expect(window.location.search).toBe("");
  });

  it("keeps the router's place in the history", async () => {
    window.history.replaceState(
      { position: 3, current: "/jurisdiction/BRA" },
      "",
    );
    const compared = compare(ref(COUNTRIES));

    compared.value = COUNTRIES.slice(2);
    await nextTick();

    expect(window.history.state).toEqual({
      position: 3,
      current: "/jurisdiction/BRA?compare=DEU#comparison",
    });
  });
});
