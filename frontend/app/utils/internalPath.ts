const PLACEHOLDER_ORIGIN = "https://site.invalid";

/**
 * Tells whether a path from an untrusted source stays on this site. Browsers drop tabs and
 * newlines and read a backslash as a slash, so a path that merely starts with "/" can still
 * lead to another host.
 */
export function isInternalPath(path: string): boolean {
  if (!path.startsWith("/") || /[\s\\\p{Cc}]/u.test(path)) return false;
  try {
    const url = new URL(path, PLACEHOLDER_ORIGIN);
    return url.origin === PLACEHOLDER_ORIGIN && !url.pathname.startsWith("//");
  } catch {
    return false;
  }
}
