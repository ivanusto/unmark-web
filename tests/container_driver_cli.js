#!/usr/bin/env node
// Test shim for EngineOps.ops.{cleanContainerFile,cleanTextFile}: one JSON
// request on stdin, one JSON response on stdout. Bytes travel as base64.
//   {"op":"cleanContainerFile","kind":"html|markdown|svg","file":<b64>} -> {buffer:<b64>, actions, stats, transferred}
//   {"op":"cleanTextFile","file":<b64>}                                 -> {buffer:<b64>, stats, transferred}
const path = require("path");
const { ops, transferables } = require(path.join(__dirname, "..", "js", "engine_ops.js"));

let raw = ""; process.stdin.setEncoding("utf8");
process.stdin.on("data", (d) => (raw += d));
process.stdin.on("end", async () => {
  const req = JSON.parse(raw);
  const file = {
    arrayBuffer: async () => {
      const b = Buffer.from(req.file, "base64");
      return b.buffer.slice(b.byteOffset, b.byteOffset + b.length);
    },
  };
  const r = await ops[req.op]({ file, kind: req.kind });
  const t = transferables(r);
  process.stdout.write(JSON.stringify({
    buffer: Buffer.from(r.buffer).toString("base64"), actions: r.actions, stats: r.stats,
    transferred: t.length === 1 && t[0] === r.buffer,
  }));
});
