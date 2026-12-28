import { describe, expect, it } from "vitest";
import { entityRegistry } from "@/config/entityRegistry";
import { getNocoDbRecordUrl } from "@/config/nocodb";

describe("getNocoDbRecordUrl", () => {
  it("opens the record's row in the table it comes from", () => {
    expect(
      getNocoDbRecordUrl({ sourceTable: "Court Decisions", id: 1312 }),
    ).toBe(
      "https://nocodb.cold.global/nc/p1q5x3pj29vkrdr/mdmls7kc3a3w1vu?rowId=1312",
    );
  });

  it("tells a question from an answer to it", () => {
    const question = getNocoDbRecordUrl({ sourceTable: "Questions", id: 51 });
    const answer = getNocoDbRecordUrl({ sourceTable: "Answers", id: 51 });

    expect(question).toBeDefined();
    expect(answer).toBeDefined();
    expect(question).not.toBe(answer);
  });

  it("knows the table of every record that has a page", () => {
    const missing = Object.values(entityRegistry)
      .filter((config) => config.hasDetailPage !== false)
      .map((config) => config.table)
      .filter((table) => !getNocoDbRecordUrl({ sourceTable: table, id: 1 }));

    expect(missing).toEqual([]);
  });

  it.each([
    {},
    { sourceTable: "Court Decisions" },
    { sourceTable: "Court Decisions", id: "CD-CHE-1319" },
    { sourceTable: "Unknown", id: 1 },
  ])("gives no link for %o", (record) => {
    expect(getNocoDbRecordUrl(record)).toBeUndefined();
  });
});
