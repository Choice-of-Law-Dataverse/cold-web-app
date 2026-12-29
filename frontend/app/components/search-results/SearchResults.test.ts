import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import SearchResults from "./SearchResults.vue";
import type { AnySearchResult } from "@/types/search";

const result = { sourceTable: "Literature", id: "L-1" } as AnySearchResult;

function mountResults(correctedQuery?: string, tables = [result]) {
  return mount(SearchResults, {
    props: {
      data: { tables },
      filters: { jurisdiction: [], theme: [], type: [], sortBy: "relevance" },
      correctedQuery,
    },
    global: { stubs: { SearchResultsHeader: true, SearchResultsGrid: true } },
  });
}

describe("SearchResults", () => {
  it("names the corrected query the results belong to", () => {
    expect(mountResults("mandatory rules").get('[role="status"]').text()).toBe(
      "Showing results for mandatory rules",
    );
  });

  it("shows no note when the query was not corrected or found nothing", () => {
    expect(mountResults().find('[role="status"]').exists()).toBe(false);
    expect(
      mountResults("mandatory rules", []).find('[role="status"]').exists(),
    ).toBe(false);
  });
});
