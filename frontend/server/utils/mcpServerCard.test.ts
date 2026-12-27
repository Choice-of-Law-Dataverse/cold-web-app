import { describe, it, expect } from "vitest";
import { buildMcpServerCard, MCP_SERVER_INFO } from "./mcpServerCard";

describe("buildMcpServerCard", () => {
  const card = buildMcpServerCard("https://cold.global/");

  it("points clients at the streamable HTTP endpoint", () => {
    expect(card.remotes).toEqual([
      { type: "streamable-http", url: "https://cold.global/mcp" },
    ]);
  });

  it("matches the identity the running server reports", () => {
    expect(card).toMatchObject(MCP_SERVER_INFO);
  });

  it("stays within the Server Card format limits", () => {
    expect(card.name).toMatch(/^[a-zA-Z0-9.-]+\/[a-zA-Z0-9._-]+$/);
    expect(card.version).toMatch(/^\d+\.\d+\.\d+/);
    expect(card.description.length).toBeLessThanOrEqual(100);
  });
});
