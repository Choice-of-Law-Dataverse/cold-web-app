import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import { ref } from "vue";
import RecordThemes from "./RecordThemes.vue";
import { DRAWER_THEMES_KEY } from "@/composables/useEntityDrawer";

function mountThemes(themes?: string[]) {
  return mount(RecordThemes, {
    props: { title: "Preamble" },
    global: {
      provide: themes ? { [DRAWER_THEMES_KEY as symbol]: ref(themes) } : {},
      stubs: {
        SchipTheme: {
          props: ["to"],
          template: "<i :data-to='to'><slot /></i>",
        },
      },
    },
  });
}

describe("RecordThemes", () => {
  it("links the themes of the panel's record to a search, except its title", () => {
    const pills = mountThemes(["Preamble", "Party autonomy"]).findAll("i");

    expect(
      pills.map((pill) => [pill.text(), pill.attributes("data-to")]),
    ).toEqual([["Party autonomy", "/search?theme=Party+autonomy"]]);
  });

  it("shows nothing on a record's own page", () => {
    expect(mountThemes().find("div").exists()).toBe(false);
  });
});
