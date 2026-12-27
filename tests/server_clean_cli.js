#!/usr/bin/env node
// Test shim: run the page's own cleanViaServer against a fake service and
// report the request it sent and the result it returned. js/app.js is one
// closure over the DOM, so the function is lifted out of the source by its
// markers rather than exported for the test's sake.
//
//   {"name","keepMeta","rewrite","reply":{"status","error"?},"size"?}
//     -> {options, result} | {options, error}
const fs = require("fs");
const path = require("path");

const root = path.join(__dirname, "..");
const WmApi = require(path.join(root, "js", "api.js"));
const src = fs.readFileSync(path.join(root, "js", "app.js"), "utf8");
const from = src.indexOf("  async function cleanViaServer(");
const to = src.indexOf("  // ----------------------------------------------------------------", from);
if (from < 0 || to < 0) throw new Error("cleanViaServer not found in js/app.js");

const req = JSON.parse(fs.readFileSync(0, "utf8"));
const checked = { "opt-keep-meta": !!req.keepMeta, "opt-server-rewrite": !!req.rewrite };
let options = null;
WmApi.config.baseUrl = "http://service.test";
globalThis.fetch = async (url, init) => {
  const body = JSON.parse(init.body);
  const json = (status, o) => ({ ok: status < 400, status, json: async () => o });
  if (url.endsWith("/inspect")) return json(200, { ok: true, suspicious: false, report: {} });
  options = body.options;
  if (req.reply.status !== 200) return json(req.reply.status, { ok: false, error: req.reply.error });
  return json(200, { ok: true, cleaned: body.file, report: {} });
};
const env = {
  WmApi,
  $: (id) => { if (!(id in checked)) throw new Error("unexpected element " + id); return { checked: checked[id] }; },
  t: (k) => k,
  textOptions: () => ({ nfkc: false, aggressiveHomoglyphs: false }),
  fmtBytes: String,
  PLAIN_TEXT_EXT: new Set(["txt"]),
  BROWSER_MAX_BYTES: 64 << 20,
  cleanInBrowser: async () => ({ blob: "local", findings: ["cleanText"], suspicious: false }),
};
const cleanViaServer = new Function(...Object.keys(env), src.slice(from, to) + "\nreturn cleanViaServer;")(...Object.values(env));

const file = { name: req.name, size: req.size || 2, type: "", arrayBuffer: async () => new TextEncoder().encode("hi").buffer };
cleanViaServer(file, req.name.split(".").pop()).then(
  (r) => ({ options, result: { onDevice: !!r.onDevice, findings: r.findings } }),
  (e) => ({ options, error: e.message }),
).then((o) => process.stdout.write(JSON.stringify(o)));
