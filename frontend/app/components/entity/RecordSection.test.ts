import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import RecordSection from "./RecordSection.vue";

describe("RecordSection", () => {
  it.each([
    ["/court-decision", "type-court-decision"],
    ["/domestic-legal-provision", "type-instrument"],
    ["/arbitral-award", "type-arbitration"],
  ])("marks a list of %s records with their colour", (basePath, color) => {
    const wrapper = mount(RecordSection, {
      props: { title: "Records", basePath },
    });

    expect(wrapper.classes()).toEqual(
      expect.arrayContaining([color, "record-section--typed"]),
    );
  });

  it("leaves a passage of text unmarked", () => {
    const wrapper = mount(RecordSection, { props: { title: "Summary" } });

    expect(wrapper.classes()).toEqual(["record-section"]);
  });
});
