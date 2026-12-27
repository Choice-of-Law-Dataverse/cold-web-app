import { describe, expect, it } from "vitest";
import { getAnalyzerFieldText } from "./analyzerPayloadParser";

function step(result: Record<string, unknown>) {
  return {
    ...result,
    confidence: "high",
    reasoning: "Because.",
    _evidence: { policy_version: 9, navigation_tools: ["search"] },
  };
}

describe("getAnalyzerFieldText", () => {
  it("returns only the text of a step result", () => {
    const payload = {
      pil_provisions: step({ pil_provisions: ["Art. 3", "Art. 4"] }),
      theme_classification: step({ themes: ["Party autonomy"] }),
      col_extraction: step({ col_sections: ["First.", "Second."] }),
    };

    expect(getAnalyzerFieldText("casePILProvisions", payload)).toBe(
      "Art. 3, Art. 4",
    );
    expect(getAnalyzerFieldText("themes", payload)).toBe("Party autonomy");
    expect(getAnalyzerFieldText("choiceOfLawSections", payload)).toBe(
      "First.\nSecond.",
    );
  });

  it.each([[[]], [""], [null]])(
    "returns no text for a step that found nothing (%j)",
    (nothing) => {
      const payload = { pil_provisions: step({ pil_provisions: nothing }) };

      expect(getAnalyzerFieldText("casePILProvisions", payload)).toBe("");
    },
  );
});
