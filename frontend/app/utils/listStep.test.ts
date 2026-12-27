import { describe, expect, it } from "vitest";
import { listStep } from "./listStep";

const list = { coldIds: ["a", "b", "c"] };
const record = (coldId: string, basePath = "/literature") => ({
  coldId,
  basePath,
  list,
});

describe("listStep", () => {
  it("goes down to a later record and up to an earlier one", () => {
    expect(listStep(record("a"), record("c"))).toBe(1);
    expect(listStep(record("b"), record("a"))).toBe(-1);
  });

  it.each([
    ["nothing was open before", null, record("a")],
    ["the first record is not in the list", record("z"), record("a")],
    ["the records differ in type", record("a", "/question"), record("b")],
    ["there is no list", record("a"), { coldId: "b", basePath: "/literature" }],
  ])("has no direction when %s", (_name, from, to) => {
    expect(listStep(from, to)).toBe(0);
  });
});
