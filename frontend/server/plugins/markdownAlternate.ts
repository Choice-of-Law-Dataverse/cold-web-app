import { CONTENT_SIGNAL_HEADER } from "../../config/contentSignal";
import { toMarkdownPath } from "../utils/markdownPages";

/**
 * Tells agents where the Markdown version of an HTML page is.
 */
export default defineNitroPlugin((nitroApp) => {
  nitroApp.hooks.hook("render:response", (response, { event }) => {
    const { pathname, search } = new URL(event.path, "http://localhost");
    const markdownPath = toMarkdownPath(pathname + search);
    if (!markdownPath) return;

    const headers = response.headers ?? {};
    const alternate = `<${markdownPath}>; rel="alternate"; type="text/markdown"`;

    response.headers = {
      ...headers,
      "content-signal": CONTENT_SIGNAL_HEADER,
      link: headers.link ? `${headers.link}, ${alternate}` : alternate,
      vary: headers.vary ? `${headers.vary}, Accept` : "Accept",
    };
  });
});
