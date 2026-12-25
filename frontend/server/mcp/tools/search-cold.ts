import { defineMcpTool } from "@nuxtjs/mcp-toolkit/server";
import { searchColdTool } from "@/utils/coldReadTools";
import {
  createPublicColdApi,
  unwrapColdApiResponse,
} from "../../utils/coldApi";

export default defineMcpTool({
  name: searchColdTool.name,
  title: "Search CoLD",
  description: searchColdTool.description,
  inputSchema: searchColdTool.schema.shape,
  annotations: { readOnlyHint: true, openWorldHint: false },
  handler: async (input) => {
    const client = createPublicColdApi(useRuntimeConfig().apiBaseUrl);
    return unwrapColdApiResponse(await searchColdTool.request(client, input));
  },
});
