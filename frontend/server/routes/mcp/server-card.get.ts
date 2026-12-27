import {
  buildMcpServerCard,
  MCP_SERVER_CARD_TYPE,
} from "../../utils/mcpServerCard";

export default defineEventHandler((event) => {
  const config = useRuntimeConfig(event);

  setResponseHeaders(event, {
    "content-type": MCP_SERVER_CARD_TYPE,
    "access-control-allow-origin": "*",
    "cache-control": "public, max-age=3600",
  });

  return buildMcpServerCard(String(config.public.siteUrl ?? ""));
});
