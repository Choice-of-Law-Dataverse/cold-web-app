import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import EntityContent from "./EntityContent.vue";
import SourceExternalLink from "@/components/sources/SourceExternalLink.vue";
import PdfLink from "@/components/ui/PdfLink.vue";
import { IN_ENTITY_DRAWER_KEY } from "@/composables/useEntityDrawer";
import type { ProcessedEntity } from "@/config/entityRegistry";
import { NO_RELATIONS } from "@/utils/relationFixtures";

function mountRecord(basePath: string, data: object, inDrawer = false) {
  return mount(EntityContent, {
    props: {
      basePath,
      data: { relations: NO_RELATIONS, ...data } as unknown as ProcessedEntity,
    },
    global: {
      provide: { [IN_ENTITY_DRAWER_KEY as symbol]: inDrawer },
      stubs: { InfoPopover: true, PdfLink: true, SourceExternalLink: true },
    },
  });
}

describe("EntityContent", () => {
  it("places the fields the registry names and leaves out empty ones", () => {
    const wrapper = mountRecord("/arbitral-award", {
      coldId: "AA-1",
      caseNumber: "NA",
      year: "2018",
      seatTown: "Geneva",
      source: "N/A",
      awardSummary: "The tribunal applied Swiss law.",
    });

    expect(wrapper.get("h1").text()).toBe("Award without a case number");
    expect(wrapper.get(".record__byline").text()).toBe("2018");
    expect(wrapper.findAll("dt").map((label) => label.text())).toEqual([
      "Seat",
    ]);
    expect(wrapper.get("dd").text()).toBe("Geneva");
    expect(wrapper.text()).toContain("The tribunal applied Swiss law.");
    expect(wrapper.find("blockquote").exists()).toBe(false);
  });

  it("shows text quoted from a source as a quotation", () => {
    const wrapper = mountRecord("/domestic-legal-provision", {
      coldId: "DI-CHE-10 Art. 116",
      article: "Art. 116",
      fullTextOfTheProvisionEnglishTranslation:
        "The contract is governed by the law chosen by the parties.",
    });

    expect(wrapper.findAll("blockquote").map((quote) => quote.text())).toEqual([
      "The contract is governed by the law chosen by the parties.",
    ]);
  });

  it("links a fact that is a web address", () => {
    const wrapper = mountRecord("/specialist", {
      coldId: "SP-1",
      specialist: "A. Scholar",
      website: "https://example.org/scholar",
    });

    expect(wrapper.get("dd a").attributes("href")).toBe(
      "https://example.org/scholar",
    );
  });

  it("links the official source, with a PDF only where the type has one", () => {
    const address = "https://example.org/text";
    const rule = mountRecord("/arbitral-rule", {
      coldId: "AR-1",
      setOfRules: "Arbitration Rules",
      officialSourceUrl: address,
    });
    const instrument = mountRecord("/regional-instrument", {
      coldId: "RI-1",
      title: "Principles",
      url: address,
    });

    for (const record of [rule, instrument]) {
      expect(record.getComponent(SourceExternalLink).props("sourceUrl")).toBe(
        address,
      );
    }
    expect(rule.findComponent(PdfLink).exists()).toBe(false);
    expect(instrument.findComponent(PdfLink).exists()).toBe(true);
  });

  it("titles the record below the page's own heading in the side panel", () => {
    const panel = mountRecord(
      "/arbitral-institution",
      { coldId: "AI-1", institution: "Court of Arbitration" },
      true,
    );

    expect(panel.find("h1").exists()).toBe(false);
    expect(panel.get("h2").text()).toBe("Court of Arbitration");
  });
});
