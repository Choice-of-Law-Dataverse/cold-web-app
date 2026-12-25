import { defineMcpTool } from "@nuxtjs/mcp-toolkit/server";
import { getColdRecordTool } from "@/utils/coldReadTools";
import {
  createPublicColdApi,
  unwrapColdApiResponse,
} from "../../utils/coldApi";

export default defineMcpTool({
  name: getColdRecordTool.name,
  title: "Get a CoLD record",
  description: getColdRecordTool.description,
  inputSchema: getColdRecordTool.schema.shape,
  annotations: { readOnlyHint: true, openWorldHint: false },
  handler: async (input) => {
    const client = createPublicColdApi(useRuntimeConfig().apiBaseUrl);
    return unwrapColdApiResponse(
      await getColdRecordTool.request(client, input),
    );
  },
});
