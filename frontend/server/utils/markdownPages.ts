import { htmlToMarkdown } from "@mdream/js";
import { withMinimalPreset } from "@mdream/js/preset/minimal";

const EXTENSION = ".md";
const HOME_PATH = "/index.md";

/** Prefixes that never serve a page a reader could open. */
const NON_PAGE_PREFIXES = ["/api/", "/auth/", "/mcp/", "/.well-known/", "/_"];

function isPagePath(pathname: string): boolean {
  return (
    !pathname.startsWith("//") &&
    !NON_PAGE_PREFIXES.some((prefix) => pathname.startsWith(prefix))
  );
}

function splitQuery(path: string): [pathname: string, query: string] {
  const index = path.indexOf("?");
  return index === -1 ? [path, ""] : [path.slice(0, index), path.slice(index)];
}

/**
 * Page a Markdown URL stands for, or `undefined` if the path is not one.
 *
 * `/.md` is accepted next to `/index.md` because the edge rule that maps
 * `Accept: text/markdown` requests to these URLs appends the extension to
 * whatever path was asked for. A doubled extension is refused so that a request
 * cannot make the server call itself repeatedly.
 */
export function toPagePath(path: string): string | undefined {
  const [pathname, query] = splitQuery(path);
  if (!pathname.endsWith(EXTENSION) || !isPagePath(pathname)) return undefined;
  if (pathname === HOME_PATH) return `/${query}`;

  const page = pathname.slice(0, -EXTENSION.length);
  return page.endsWith(EXTENSION) ? undefined : `${page}${query}`;
}

/**
 * Markdown URL of a page, or `undefined` for paths that are not pages.
 */
export function toMarkdownPath(path: string): string | undefined {
  const [pathname, query] = splitQuery(path);
  if (!pathname.startsWith("/") || !isPagePath(pathname)) return undefined;
  if (pathname === "/") return `${HOME_PATH}${query}`;
  return `${pathname.replace(/\/+$/, "")}${EXTENSION}${query}`;
}

const IFRAME = /<iframe\b([^<>]*)>\s*<\/iframe>/g;
const IFRAME_SOURCE = /\ssrc="([^"]+)"/;

function linkEmbeds(html: string): string {
  return html.replace(IFRAME, (_frame, attributes: string) => {
    const source = IFRAME_SOURCE.exec(attributes)?.[1];
    return source ? `<p><a href="${source}">Embedded media</a></p>` : "";
  });
}

/**
 * Main content of a rendered page as Markdown, with absolute links.
 *
 * Embeds become links because the converter drops frames, and some pages, such
 * as the FAQ, answer a question with a video alone.
 */
export function renderMarkdown(html: string, siteUrl: string): string {
  return htmlToMarkdown(
    linkEmbeds(html),
    withMinimalPreset({ origin: siteUrl }),
  );
}
