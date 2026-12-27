import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";

const host = process.env.NUXT_E2E_HOST ?? "http://localhost:3000";
const skills = new URL("/.well-known/agent-skills/", host);

describe("Markdown pages", () => {
  it.each(["CHE_03-PA", "03-PA"])(
    "preserves the robots policy for %s",
    async (id) => {
      const path = `/question/${id}`;
      const html = await fetch(new URL(path, host));
      const markdown = await fetch(new URL(`${path}.md`, host));
      expect(html.status).toBe(200);
      expect(markdown.status).toBe(200);
      const rule = html.headers.get("x-robots-tag");
      if (id.includes("_")) expect(rule).toContain("noindex");
      expect(markdown.headers.get("x-robots-tag")).toBe(rule);
    },
  );

  it("renders the filtered search count before converting the page", async () => {
    const api = await fetch(
      new URL(
        "/api/proxy/search/?search_string=party%20autonomy&jurisdictions=Switzerland&page_size=10",
        host,
      ),
    );
    expect(api.status).toBe(200);
    const { totalMatches } = await api.json();
    expect(totalMatches).toBeGreaterThan(1);
    const response = await fetch(
      new URL("/search.md?q=party%20autonomy&jurisdiction=Switzerland", host),
    );
    expect(response.status).toBe(200);
    const body = await response.text();
    expect(body).toContain(`${totalMatches} results`);
    expect(body).not.toContain("Sorry, there are no results");
  });

  it("serves an empty search without waiting for a disabled query", async () => {
    const response = await fetch(new URL("/search.md", host));
    expect(response.status).toBe(200);
    expect(await response.text()).toContain("Search Results");
  });

  it("advertises the filtered list of leading cases", async () => {
    const response = await fetch(new URL("/court-decision?caseRank=10", host));
    expect(response.status).toBe(200);
    expect(response.headers.get("link")).toContain(
      '</court-decision.md?caseRank=10>; rel="alternate"; type="text/markdown"',
    );
  });
});

describe("MCP server", () => {
  it.each([
    ["glossary", "## Party autonomy"],
    ["methodology", "## Questionnaire"],
  ])("returns the %s as Markdown", async (guide, heading) => {
    const response = await fetch(new URL("/mcp", host), {
      method: "POST",
      headers: {
        accept: "application/json, text/event-stream",
        "content-type": "application/json",
      },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "tools/call",
        params: { name: "read_cold_guide", arguments: { guide } },
      }),
    });
    expect(response.status).toBe(200);
    const body = await response.text();
    expect(body).toContain(heading);
    expect(body).not.toContain('"isError":true');
  });
});

describe("Agent Skills discovery", () => {
  it("serves the exact bytes the index advertises", async () => {
    const index = await (await fetch(new URL("index.json", skills))).json();
    expect(index.skills.length).toBeGreaterThan(0);
    for (const skill of index.skills) {
      const file = await fetch(new URL(skill.url, skills));
      expect(file.status).toBe(200);
      const hash = createHash("sha256")
        .update(new Uint8Array(await file.arrayBuffer()))
        .digest("hex");
      expect(skill.digest).toBe(`sha256:${hash}`);
    }
  });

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
