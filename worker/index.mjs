// Serve one catalogue in HTML and Markdown without touching binary assets.
const MARKDOWN = "text/markdown";
const CONTENT_SIGNAL = "search=yes, ai-input=yes, ai-train=no";

// Split a header list or parameter list, respecting quoted parameter values.
function splitHeader(value, delimiter) {
  const parts = [];
  let quoted = false, escaped = false, start = 0;
  for (let i = 0; i < value.length; i++) {
    const c = value[i];
    if (escaped) escaped = false;
    else if (quoted && c === "\\") escaped = true;
    else if (c === '"') quoted = !quoted;
    else if (!quoted && c === delimiter) {
      parts.push(value.slice(start, i));
      start = i + 1;
    }
  }
  parts.push(value.slice(start));
  return parts;
}

export function prefersMarkdown(accept) {
  if (!accept) return false;
  let markdown = -1;
  let htmlSpecificity = -1, html = 0;
  let explicitHtml = false;
  for (const part of splitHeader(accept, ",")) {
    const [raw, ...params] = splitHeader(part, ";");
    const type = raw.trim().toLowerCase();
    if (![MARKDOWN, "text/html", "text/*", "*/*"].includes(type)) continue;
    let quality = 1, sawQuality = false, representable = true;
    for (const param of params) {
      const m = /^\s*([^=\s]+)\s*=\s*(.*?)\s*$/.exec(param);
      if (!m) { representable = false; break; }
      const attr = m[1].toLowerCase();
      if (attr === "q") {
        // A malformed qvalue doesn't opt a client in.
        if (sawQuality || !/^(?:0(?:\.\d{0,3})?|1(?:\.0{0,3})?)$/.test(m[2])) {
          representable = false;
          break;
        }
        quality = Number(m[2]);
        sawQuality = true;
      } else if (!sawQuality && (attr !== "charset" || !/^(?:utf-8|"utf-8")$/i.test(m[2]))) {
        // Don't claim to produce constrained variants we don't support.
        representable = false;
        break;
      }
    }
    if (!representable) continue;
    if (type === MARKDOWN) {
      markdown = Math.max(markdown, quality);
      continue;
    }
    const specificity = type === "text/html" ? 2 : type === "text/*" ? 1 : 0;
    if (specificity > htmlSpecificity) {
      htmlSpecificity = specificity;
      html = quality;
    } else if (specificity === htmlSpecificity) {
      html = Math.max(html, quality);
    }
    explicitHtml ||= type === "text/html";
  }
  // Honor qvalues; the explicit Markdown range wins a tie against a wildcard
  // but never changes the default when the client explicitly wants HTML too.
  return markdown > 0 && (markdown > html || (markdown === html && !explicitHtml));
}

function addVary(headers) {
  const previous = headers.get("Vary");
  const values = previous ? previous.split(",").map(s => s.trim().toLowerCase()) : [];
  if (!values.includes("*") && !values.includes("accept")) {
    headers.set("Vary", previous ? previous + ", Accept" : "Accept");
  }
}

export default {
  async fetch(request, env) {
    const u = new URL(request.url);
    const p = u.pathname;
    const canonical = p === "/" || /^\/papers\/[a-z0-9][a-z0-9.-]*\/$/.test(p);
    const isDirect = p === "/index.md" || /^\/papers\/[a-z0-9][a-z0-9.-]*\/index\.md$/.test(p);
    const head = request.method === "HEAD";
    if ((!canonical && !isDirect) || (!head && request.method !== "GET")) {
      return env.ASSETS.fetch(request);
    }

    const useMarkdown = isDirect || prefersMarkdown(request.headers.get("Accept"));
    let assetRequest = request;
    if (useMarkdown) {
      if (!isDirect) u.pathname = p + "index.md";
      // No conditional or range headers for a different representation.
      assetRequest = new Request(u, { method: request.method });
    }
    const result = await env.ASSETS.fetch(assetRequest);
    if (isDirect && result.status !== 200) return result;
    const headers = new Headers(result.headers);
    if (canonical) addVary(headers);
    if (useMarkdown && result.status === 200) {
      // Cloudflare does not use an arbitrary Vary token as a cache-key variant.
      // Don't cache a different representation under the canonical HTML URL.
      headers.set("Cache-Control", "private, no-store");
      headers.set("Content-Type", "text/markdown; charset=utf-8");
      headers.set("Content-Signal", CONTENT_SIGNAL);
      headers.delete("ETag");
      if (isDirect) {
        const canonicalPath = p.slice(0, -"index.md".length);
        headers.append("Link", `<${canonicalPath}>; rel="canonical"`);
        const priorRobots = headers.get("X-Robots-Tag");
        if (!priorRobots?.toLowerCase().split(",").some(s => s.trim() === "noindex")) {
          headers.set("X-Robots-Tag", priorRobots ? priorRobots + ", noindex" : "noindex");
        }
      }
    } else if (useMarkdown) {
      headers.set("Cache-Control", "private, no-store");
    }
    return new Response(head ? null : result.body, {
      status: result.status, statusText: result.statusText, headers,
    });
  },
};
