import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { inject } from "vue";
import RecordPage from "./RecordPage.vue";
import { RECORD_THEMES_KEY } from "@/composables/useEntityDrawer";
import type { ProcessedEntity } from "@/config/entityRegistry";

vi.mock("@/composables/useJurisdictions", () => ({
  useJurisdictionLookup: () => ({
    findJurisdictionByCode: () => undefined,
    findJurisdictionByName: () => undefined,
  }),
}));

const ThemesProbe = {
  setup: () => ({ themes: inject(RECORD_THEMES_KEY) }),
  template: "<i v-for='theme in themes' :key='theme'>{{ theme }}</i>",
};

describe("RecordPage", () => {
  it("hands the themes of the record to the title", () => {
    const wrapper = mount(RecordPage, {
      props: {
        basePath: "/question",
        coldId: "CHE_03-PA",
        data: {
          themes: "Freedom of Choice, Party autonomy",
        } as unknown as ProcessedEntity,
        loading: false,
        error: null,
      },
      global: {
        stubs: {
          BaseDetailLayout: { template: "<div><slot /></div>" },
          RecordContent: ThemesProbe,
        },
      },
    });

    expect(wrapper.findAll("i").map((theme) => theme.text())).toEqual([
      "Freedom of Choice",
      "Party autonomy",
    ]);
  });
});
