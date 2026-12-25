import { CONTENT_SIGNAL_HEADER } from "../../config/contentSignal";
import {
  renderMarkdown,
  toMarkdownPath,
  toPagePath,
} from "../utils/markdownPages";

/**
 * Serves every page as Markdown at its own URL, such as `/jurisdiction/CHE.md`.
 *
 * The page URL itself always answers with HTML, whatever the `Accept` header.
 * The Cloudflare cache in front of the site ignores `Vary` and origin cache
 * lifetimes, so Markdown sent from the page URL would be cached and shown to
 * browsers. Agents asking for `text/markdown` are mapped to these URLs by a
 * Cloudflare URL rewrite rule, which gives each version its own cache entry.
 *
 * The rule cannot tell pages from files, so a file such as `/llms.txt` that is
 * requested this way is returned unchanged.
 *
 * The page is rendered without the caller's cookies, so the result is the
 * anonymous version and safe to share.
 */
export default defineEventHandler(async (event) => {
  if (event.method !== "GET" && event.method !== "HEAD") return;

  const pagePath = toPagePath(event.path);
  if (!pagePath) return;

  const page = await useNitroApp().localFetch(pagePath, {
    context: { _platform: { renderingMarkdown: true } },
    headers: { accept: "text/html" },
    redirect: "manual",
  });

  const location = page.headers.get("location");
  if (location) {
    return sendRedirect(
      event,
      toMarkdownPath(location) ?? location,
      page.status,
    );
  }

  if (!page.headers.get("content-type")?.startsWith("text/html")) {
    return sendWebResponse(event, page);
  }

  const siteUrl = String(useRuntimeConfig(event).public.siteUrl ?? "");
  const canonical = new URL(pagePath, siteUrl || "http://localhost").href;
  const robots = page.headers.get("x-robots-tag");

  setResponseStatus(event, page.status);
  setResponseHeaders(event, {
    "content-type": "text/markdown; charset=utf-8",
    "cache-control": page.headers.get("cache-control") ?? "no-store",
    "content-signal": CONTENT_SIGNAL_HEADER,
    ...(robots && { "x-robots-tag": robots }),
    link: `<${canonical}>; rel="canonical"`,
    vary: "Accept",
  });

  return renderMarkdown(await page.text(), siteUrl);
});
