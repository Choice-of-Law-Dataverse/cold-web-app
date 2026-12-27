/**
 * How CoLD content may be used by automated systems, published in robots.txt
 * and on every page. Cloudflare's Markdown conversion adds a header permitting
 * AI training to pages that send none.
 */
export const CONTENT_SIGNAL = {
  search: "yes",
  "ai-input": "yes",
  "ai-train": "no",
} as const;

export const CONTENT_SIGNAL_HEADER = Object.entries(CONTENT_SIGNAL)
  .map(([signal, value]) => `${signal}=${value}`)
  .join(", ");
