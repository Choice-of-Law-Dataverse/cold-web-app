import { defineMcpTool } from "@nuxtjs/mcp-toolkit/server";
import { readColdGuideTool } from "@/utils/coldReadTools";

export default defineMcpTool({
  name: readColdGuideTool.name,
  title: "Read a CoLD Guide",
  description: readColdGuideTool.description,
  inputSchema: readColdGuideTool.schema.shape,
  annotations: { readOnlyHint: true, openWorldHint: false },
  handler: (input) =>
    readColdGuideTool.request((path) => useNitroApp().localFetch(path), input),
});
