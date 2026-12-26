import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import EntityContent from "./EntityContent.vue";
import type { ProcessedEntity } from "@/config/entityRegistry";

describe("EntityContent", () => {
  it("shows only text quoted from a source as a quotation", () => {
    const wrapper = mount(EntityContent, {
      props: {
        basePath: "/question",
        data: {
          question: "May parties choose non-State law?",
          answer: "No",
          moreInformation: "See the commentary.",
          oupBookQuote: "Swiss courts do not accept it.",
        } as unknown as ProcessedEntity,
      },
      global: { stubs: { EntityRelations: true, InfoPopover: true } },
    });

    expect(wrapper.findAll("blockquote").map((quote) => quote.text())).toEqual([
      "Swiss courts do not accept it.",
    ]);
    expect(wrapper.text()).toContain("See the commentary.");
  });
});
