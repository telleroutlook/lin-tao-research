import assert from "node:assert/strict";
import test from "node:test";
import worker, { prefersMarkdown } from "../worker/index.mjs";

const HOST = "https://research.byteslim.com";
const PAPER = "/papers/hexagon-2612.04167v1/";
const MARKDOWN = "# Recovery of Maxwell scattering\n";
const HTML = "<html><head><title>Lin Tao</title></head><body>Paper</body></html>";
function setup({ preview = false } = {}) {
  const calls = [];
  const env = { ASSETS: { async fetch(req) {
    calls.push(req);
    const p = new URL(req.url).pathname;
    const md = p === "/index.md" || p === PAPER + "index.md";
    const html = p === "/" || p === PAPER;
    const binary = p === PAPER + "manuscript.pdf" || p === PAPER + "P-184.tex";
    const untouched = p === "/robots.txt" || p === "/assets/site.css" || p === "/sitemap.xml";
    const data = md ? MARKDOWN : html ? HTML : binary ? "asset body" :
      untouched ? "static file" : "Not found";
    const headers = new Headers({
      "Content-Type": md ? "text/plain" : html ? "text/html" : binary ? "application/octet-stream" : "text/plain",
      "Content-Length": String(Buffer.byteLength(data)),
      ETag: '"statics"',
      Vary: "Accept-Encoding",
      "Cache-Control": "max-age=60",
    });
    if (preview) headers.set("X-Robots-Tag", "noindex, nofollow");
    return new Response(req.method === "HEAD" ? null : data, {
      headers, status: (md || html || binary || untouched) ? 200 : 404,
    });
  }}};
  const fetch = (p, options = {}) => worker.fetch(new Request(HOST + p, options), env);
  return { fetch, calls };
}

test("require explicit Markdown, honor qvalues, and preserve HTML on explicit ties", () => {
  for (const h of [null, "", "*/*", "text/*", "text/html,application/xhtml+xml,*/*;q=0.8",
    "text/markdown;q=0,*/*", "text/markdown;q=0.4,text/html;q=0.8",
    "text/html;q=0.8,text/markdown;q=0.8", "text/markdown;q=wat", "text/markdown;q=2",
    'text/markdown;profile="a,b",text/html;q=0',
    "application/not-text/markdown"]) assert.equal(prefersMarkdown(h), false, h);
  for (const h of ["TEXT/MARKDOWN", "text/markdown;q=0.4",
    "text/markdown;q=0.7,text/html;q=0.6", "text/markdown,*/*",
    "text/markdown;q=0.8,text/html;q=0,*/*",
    'text/markdown;charset="utf-8";q=1,text/html;q=0.9']) {
    assert.equal(prefersMarkdown(h), true, h);
  }
});

test("normal page is byte-identical and keeps existing headers with Vary: Accept", async () => {
  const { fetch, calls } = setup();
  const result = await fetch(PAPER, { headers: { Accept: "text/html,application/xhtml+xml,*/*;q=0.8" }});
  assert.equal(result.status, 200);
  assert.equal(await result.text(), HTML);
  assert.equal(result.headers.get("Content-Type"), "text/html");
  assert.equal(result.headers.get("Vary"), "Accept-Encoding, Accept");
  assert.equal(result.headers.get("Cache-Control"), "max-age=60");
  assert.equal(result.headers.get("Content-Signal"), null);
  assert.equal(new URL(calls[0].url).pathname, PAPER);
});

test("negotiated Markdown is safe to render, preserves query, ignores HTML validators", async () => {
  const { fetch, calls } = setup();
  const result = await fetch(PAPER + "?ref=example", { headers: {
    Accept: "text/markdown", "If-None-Match": '"html-version"', Range: "bytes=0-21",
  }});
  assert.equal(result.status, 200);
  assert.equal(await result.text(), MARKDOWN);
  assert.equal(result.headers.get("Content-Type"), "text/markdown; charset=utf-8");
  assert.equal(result.headers.get("Content-Signal"), "search=yes, ai-input=yes, ai-train=no");
  assert.equal(result.headers.get("X-Robots-Tag"), null);
  assert.equal(result.headers.get("Vary"), "Accept-Encoding, Accept");
  assert.equal(result.headers.get("Cache-Control"), "private, no-store");
  assert.equal(result.headers.get("ETag"), null);
  assert.equal(new URL(calls[0].url).pathname, PAPER + "index.md");
  assert.equal(new URL(calls[0].url).search, "?ref=example");
  assert.equal(calls[0].headers.get("If-None-Match"), null);
  assert.equal(calls[0].headers.get("Range"), null);
});

test("HTML and Markdown HEAD have the right headers with no body", async () => {
  const { fetch, calls } = setup();
  for (const [p, accept, type, length] of [[PAPER, "text/html", "text/html", HTML.length], [
    "/", "text/markdown", "text/markdown; charset=utf-8", MARKDOWN.length,
  ]]) {
    const result = await fetch(p, { method: "HEAD", headers: { Accept: accept }});
    assert.equal(result.status, 200);
    assert.equal(result.headers.get("Content-Type"), type);
    assert.equal(result.headers.get("Content-Length"), String(length));
    assert.equal(result.body, null);
  }
  assert.equal(calls[1].method, "HEAD");
});

test("direct MD URLs are discoverable but noindexed; preview rules are preserved", async () => {
  const { fetch } = setup({ preview: true });
  const direct = await fetch(PAPER + "index.md");
  assert.equal(await direct.text(), MARKDOWN);
  assert.equal(direct.headers.get("Link"), `<${PAPER}>; rel="canonical"`);
  assert.equal(direct.headers.get("X-Robots-Tag"), "noindex, nofollow");
  const negotiated = await fetch(PAPER, { headers: { Accept: "text/markdown" }});
  assert.equal(negotiated.headers.get("X-Robots-Tag"), "noindex, nofollow");
});

test("404 remains 404, not fake Markdown", async () => {
  const { fetch } = setup();
  for (const route of ["/papers/not-found/", "/papers/not-found/index.md", "/not-found"]) {
    const result = await fetch(route, { headers: { Accept: "text/markdown" }});
    assert.equal(result.status, 404);
    assert.equal(await result.text(), "Not found");
    assert.equal(result.headers.get("Content-Signal"), null);
  }
});

test("PDF, TeX, sitemap, assets, robots, and non-GET/HEAD are untouched", async () => {
  const { fetch, calls } = setup();
  for (const p of [PAPER + "manuscript.pdf", PAPER + "P-184.tex", "/sitemap.xml", "/assets/site.css", "/robots.txt"]) {
    const r = await fetch(p, { headers: { Accept: "text/markdown", Range: "bytes=1-5" }});
    assert.equal(r.headers.get("Vary"), "Accept-Encoding");
    assert.equal(r.headers.get("Content-Signal"), null);
    assert.equal(calls.at(-1).headers.get("Range"), "bytes=1-5");
    assert.equal(new URL(calls.at(-1).url).pathname, p);
  }
  await fetch(PAPER, { method: "PUT", headers: { Accept: "text/markdown" }});
  assert.equal(calls.at(-1).method, "PUT");
  assert.equal(new URL(calls.at(-1).url).pathname, PAPER);
});
