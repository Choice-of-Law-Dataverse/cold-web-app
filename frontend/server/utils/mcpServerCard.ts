import { joinURL } from "ufo";
import { version } from "../../package.json";

export const MCP_PATH = "/mcp";
export const MCP_SERVER_CARD_PATH = `${MCP_PATH}/server-card`;
export const MCP_SERVER_CARD_TYPE = "application/mcp-server-card+json";

/**
 * Identity shared by the running MCP server and its Server Card, which must not
 * contradict each other.
 */
export const MCP_SERVER_INFO = {
  name: "global.cold/choice-of-law",
  version,
  description:
    "Search and read choice of law rules, court decisions, and instruments from CoLD.",
};

/**
 * MCP Server Card, the document clients read before connecting.
 *
 * @see https://modelcontextprotocol.io/seps/2127-mcp-server-cards
 */
export function buildMcpServerCard(siteUrl: string) {
  return {
    $schema:
      "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
    ...MCP_SERVER_INFO,
    title: "Choice of Law Dataverse",
    websiteUrl: joinURL(siteUrl, "/"),
    remotes: [{ type: "streamable-http", url: joinURL(siteUrl, MCP_PATH) }],
  };
}
