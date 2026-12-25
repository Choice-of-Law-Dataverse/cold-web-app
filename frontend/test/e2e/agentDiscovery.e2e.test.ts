import { describe, expect, it } from "vitest";

const host = process.env.NUXT_E2E_HOST ?? "http://localhost:3000";
const skills = new URL("/.well-known/agent-skills/", host);

describe("Markdown pages", () => {
  it("advertises the filtered list of leading cases", async () => {
    const response = await fetch(new URL("/court-decision?caseRank=10", host));
    expect(response.status).toBe(200);
    expect(response.headers.get("link")).toContain(
      '</court-decision.md?caseRank=10>; rel="alternate"; type="text/markdown"',
    );
  });
});

describe("Agent Skills discovery", () => {
  it.each([
    ["index.json", "application/json"],
    ["choice-of-law-research/SKILL.md", "text/markdown"],
  ])("serves matching GET and HEAD metadata for %s", async (path, type) => {
    const url = new URL(path, skills);
    const get = await fetch(url);
    const head = await fetch(url, { method: "HEAD" });

    expect(get.status).toBe(200);
    expect(get.headers.get("content-type")).toContain(type);
    expect(await get.text()).not.toBe("");
    expect(head.status).toBe(200);
    expect(await head.text()).toBe("");
    for (const key of [
      "content-type",
      "cache-control",
      "access-control-allow-origin",
    ]) {
      expect(head.headers.get(key)).toBe(get.headers.get(key));
    }
  });

  it.each(["GET", "HEAD"])(
    "returns 404 for an unknown skill via %s",
    async (method) => {
      const response = await fetch(new URL("unknown/SKILL.md", skills), {
        method,
      });
      expect(response.status).toBe(404);
    },
  );
});
