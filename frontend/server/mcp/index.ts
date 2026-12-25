import { createError, readBody } from "h3";
import { defineMcpHandler } from "@nuxtjs/mcp-toolkit/server";

/**
 * Refuses JSON-RPC batches, which would let one anonymous request start many
 * database searches. The protocol dropped them in its 2025-06-18 revision.
 */
export default defineMcpHandler({
  middleware: async (event) => {
    if (event.method === "POST" && Array.isArray(await readBody(event))) {
      throw createError({
        statusCode: 400,
        message: "Batch requests are not supported.",
      });
    }
  },
});
