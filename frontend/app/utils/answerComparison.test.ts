import { describe, expect, it } from "vitest";
import {
  groupByTheme,
  isShownAsDash,
  isUnanswered,
  matchStatsOf,
  matchStatusOf,
  themeOfQuestion,
} from "./answerComparison";

const statsOf = (answers: string[][]) =>
  matchStatsOf(answers.map((sides) => ({ matchStatus: matchStatusOf(sides) })));

const times = (count: number, sides: string[]) =>
  Array.from({ length: count }, () => sides);

describe("matchStatusOf", () => {
  it.each([
    ["Yes", "Yes", "match"],
    ["Yes", "No", "mismatch"],
    ["Not applicable", "Not applicable", "match"],
    ["Not applicable", "No provision", "match"],
    ["Not applicable", "No information", "match"],
    ["Yes", "Not applicable", "mismatch"],
  ])("compares %s with %s as a %s", (first, second, status) => {
    expect(matchStatusOf([first, second])).toBe(status);
    expect(matchStatusOf([second, first])).toBe(status);
  });

  it.each(["No data", "Nothing found", "No information", ""])(
    "counts a missing answer (%j) next to a real one as a mismatch",
    (missing) => {
      expect(matchStatusOf([missing, "Yes"])).toBe("mismatch");
      expect(matchStatusOf(["Yes", "Yes", missing])).toBe("mismatch");
    },
  );

  it("does not let a jurisdiction without data agree with a dash", () => {
    expect(matchStatusOf(["No data", "Not applicable"])).toBe("mismatch");
  });

  it("does not compare a question that no side has answered", () => {
    expect(matchStatusOf(["No data", "No data"])).toBe("na");
    expect(matchStatusOf(["No data", "No information"])).toBe("na");
    expect(matchStatusOf(["Nothing found", "", "No data"])).toBe("na");
  });

  it("needs two sides", () => {
    expect(matchStatusOf(["Yes"])).toBe("na");
    expect(matchStatusOf([])).toBe("na");
  });
});

describe("matchStatsOf", () => {
  it("scores the published answers of Qatar and Malaysia", () => {
    expect(
      statsOf([
        ...times(18, ["No information", "No information"]),
        ...times(8, ["Yes", "Yes"]),
        ...times(5, ["Yes", "No information"]),
        ...times(4, ["No", "No information"]),
        ...times(4, ["Yes", "No"]),
        ...times(3, ["Not applicable", "Not applicable"]),
        ...times(3, ["No", "Not applicable"]),
        ...times(3, ["No information", "Not applicable"]),
        ...times(3, ["Unclear", "Yes"]),
        ["Other", "No information"],
        ["No", "Yes"],
        ["No", "No"],
        ["Habitual residence of the parties; Other", "No information"],
        ["Other", "Other"],
      ]),
    ).toEqual({ matching: 16, total: 38, percentage: 42 });
  });

  it("has no score when there is nothing to compare", () => {
    expect(statsOf(times(3, ["No data", "No data"]))).toBeNull();
    expect(statsOf([])).toBeNull();
  });

  it("scores zero when answers were compared and none match", () => {
    expect(statsOf([["Yes", "No data"]])).toEqual({
      matching: 0,
      total: 1,
      percentage: 0,
    });
  });
});

describe("missing answers", () => {
  it("tells a missing answer from one shown as a dash", () => {
    expect(isUnanswered("No data")).toBe(true);
    expect(isShownAsDash("No data")).toBe(false);
    expect(isUnanswered("Not applicable")).toBe(false);
    expect(isShownAsDash("Not applicable")).toBe(true);
  });

  it.each([undefined, null, ""])("treats %j as both", (answer) => {
    expect(isUnanswered(answer)).toBe(true);
    expect(isShownAsDash(answer)).toBe(true);
  });
});

describe("themes", () => {
  it("reads the theme from the end of a question id", () => {
    expect(themeOfQuestion("11.1-FoC")).toBe("Freedom of Choice");
    expect(themeOfQuestion("34-FV")).toBeUndefined();
    expect(themeOfQuestion("34")).toBeUndefined();
  });

  it("groups rows in the order of the questionnaire, without empty themes", () => {
    const rows = [
      { id: 1, theme: "Arbitration" },
      { id: 2, theme: "Codification" },
      { id: 3, theme: "Arbitration" },
    ];
    expect(groupByTheme(rows)).toEqual([
      { theme: "Codification", rows: [rows[1]] },
      { theme: "Arbitration", rows: [rows[0], rows[2]] },
    ]);
  });
});
