import { describe, it, expect } from "vitest";
import { renderMarkdown, toMarkdownPath, toPagePath } from "./markdownPages";

describe("toPagePath", () => {
  it.each([
    ["/index.md", "/"],
    ["/.md", "/"],
    ["/jurisdiction/CHE.md", "/jurisdiction/CHE"],
    ["/question/30.2-AoC.md", "/question/30.2-AoC"],
    ["/search.md?q=party%20autonomy", "/search?q=party%20autonomy"],
  ])("maps %s to %s", (path, page) => {
    expect(toPagePath(path)).toBe(page);
  });

  it.each([
    "/jurisdiction/CHE",
    "/search?q=notes.md",
    "/api/proxy/search.md",
    "/auth/login.md",
    "/mcp/server-card.md",
    "/.well-known/agent-skills/choice-of-law-research/SKILL.md",
    "/__nuxt_error.md",
    "//example.com/page.md",
    "/page.md.md",
  ])("ignores %s", (path) => {
    expect(toPagePath(path)).toBeUndefined();
  });
});

describe("toMarkdownPath", () => {
  it.each([
    ["/", "/index.md"],
    ["/about/", "/about.md"],
    ["/question/30.2-AoC", "/question/30.2-AoC.md"],
    ["/search?q=x", "/search.md?q=x"],
  ])("maps %s to %s", (path, markdown) => {
    expect(toMarkdownPath(path)).toBe(markdown);
  });

  it.each(["https://example.com/", "//example.com", "/__nuxt_error"])(
    "ignores %s",
    (path) => {
      expect(toMarkdownPath(path)).toBeUndefined();
    },
  );
});

describe("renderMarkdown", () => {
  const markdown = renderMarkdown(
    `<html><head><title>Switzerland</title></head><body>
      <nav><a href="/search">Menu</a></nav>
      <main><h1>Switzerland</h1><p>See <a href="/court-decision/CD-CHE-1">the case</a>.</p></main>
      <footer>Imprint</footer><script>window.__NUXT__={}</script>
    </body></html>`,
    "https://cold.global",
  );

  it("keeps the page content with links that work elsewhere", () => {
    expect(markdown).toContain("# Switzerland");
    expect(markdown).toContain(
      "[the case](https://cold.global/court-decision/CD-CHE-1)",
    );
  });

  it("links embedded media instead of losing it", () => {
    expect(
      renderMarkdown(
        '<main><h2>Q</h2><iframe width="560" src="https://www.youtube.com/embed/x" title="Player"></iframe></main>',
        "https://cold.global",
      ),
    ).toContain("[Embedded media](https://www.youtube.com/embed/x)");
  });

  it("drops navigation, footer and scripts", () => {
    expect(markdown).not.toContain("Menu");
    expect(markdown).not.toContain("Imprint");
    expect(markdown).not.toContain("__NUXT__");
  });
});
