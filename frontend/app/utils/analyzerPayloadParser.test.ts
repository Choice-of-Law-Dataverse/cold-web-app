import { describe, expect, it } from "vitest";
import {
  ANALYZER_FIELD_MAP,
  type EditedAnalysisValues,
} from "~/types/analyzer";
import {
  buildCaseAnalyzerPayload,
  getAnalyzerFieldText,
  getCitationSearchText,
} from "./analyzerPayloadParser";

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

describe("a submitted analysis", () => {
  const fields = Object.keys(ANALYZER_FIELD_MAP) as Array<
    keyof EditedAnalysisValues
  >;

  it.each(fields)("shows the moderator the submitted %s", (field) => {
    const values = Object.fromEntries(
      fields.map((name) => [name, `Submitted ${name}`]),
    ) as unknown as EditedAnalysisValues;

    const payload = buildCaseAnalyzerPayload(values, null, {}, 1);

    expect(getAnalyzerFieldText(field, { ...payload })).toBe(
      `Submitted ${field}`,
    );
  });
});

describe("getCitationSearchText", () => {
  const CITATION = "Bundesgericht, BGE 140 III 473, 28.10.2014";

  function submitted(citation: string, identifier?: string | null) {
    return {
      case_citation: citation,
      raw_data: JSON.stringify({
        analysisResults: { case_citation: { identifier } },
      }),
    };
  }

  it("prefers the identifier the analyzer extracted", () => {
    expect(getCitationSearchText(submitted(CITATION, "BGE 140 III 473"))).toBe(
      "BGE 140 III 473",
    );
  });

  it("reads the identifier of an analysis that was not submitted", () => {
    const payload = {
      case_citation: { case_citation: CITATION, identifier: "BGE 140 III 473" },
    };
    expect(getCitationSearchText(payload)).toBe("BGE 140 III 473");
  });

  it("uses the citation when the submitter replaced the identifier", () => {
    expect(
      getCitationSearchText(submitted("BGE 141 III 1", "BGE 140 III 473")),
    ).toBe("BGE 141 III 1");
  });

  it.each([undefined, null, "", "NA"])(
    "uses the citation when the identifier is %s",
    (identifier) => {
      expect(getCitationSearchText(submitted("NATIONAL", identifier))).toBe(
        "NATIONAL",
      );
    },
  );

  it("uses the citation when the snapshot cannot be read", () => {
    expect(
      getCitationSearchText({ case_citation: CITATION, raw_data: "{" }),
    ).toBe(CITATION);
  });
});
