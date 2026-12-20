// usage: node scripts/ci-render.mjs --comp BridgeShort --out out/part_00.mp4 [--scale 1] [--from A --to B] [--crf 18] [--entry src/index.ts]
// Legacy positional form still works: node scripts/ci-render.mjs <out.mp4> [scale] [from] [to]
import { renderMedia } from "@remotion/renderer";
import os from "node:os";
import { flags } from "./_args.mjs";
import { open, chromiumOptions } from "./remotion-bundle.mjs";
const a = flags();
const out = a.out || a._[0], scale = Number(a.scale || a._[1] || 1);
const from = a.from ?? a._[2], to = a.to ?? a._[3];
if (!out) { console.error("--out required"); process.exit(2); }
const { serveUrl, composition } = await open(a.entry || "src/index.ts", a.comp || process.env.COMP || "BridgeShort");
const t0 = Date.now(); let last = -1;
await renderMedia({ composition, serveUrl, codec: "h264", crf: Number(a.crf || 18), outputLocation: out, scale, chromiumOptions,
  concurrency: Number(process.env.CONC || os.cpus().length), timeoutInMilliseconds: 1800000,
  frameRange: from !== undefined ? [Number(from), Number(to)] : undefined,
  onProgress: ({ renderedFrames }) => { const s = Math.floor((Date.now() - t0) / 30000); if (s !== last) { last = s; console.log("frames", renderedFrames, ((Date.now() - t0) / 1000).toFixed(0) + "s"); } } });
console.log("render done", ((Date.now() - t0) / 1000).toFixed(0) + "s");
