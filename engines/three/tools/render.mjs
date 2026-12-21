// node engines/three/tools/render.mjs --out parts/part_00.mp4 --from A --to B [--scale 1] [--crf 14] [--conc N]
// Renders one frame range of the staged composition "Short" to an H.264 part (upstream final: --codec h264 --crf 16;
// parts use crf 14 because the join re-encodes once at crf 16).
import os from "node:os";
import { renderMedia } from "@remotion/renderer";
import { flags } from "./_args.mjs";
import { open, chromiumOptions, onBrowserLog } from "./remotion.mjs";
const a = flags();
const { serveUrl, composition } = await open(a.entry || "src/index.ts", a.comp || "Short");
const t0 = Date.now(); let last = -1;
await renderMedia({ composition, serveUrl, codec: "h264", crf: Number(a.crf || 14), outputLocation: a.out, scale: Number(a.scale || 1), chromiumOptions,
  concurrency: Number(a.conc || process.env.CONC || Math.max(1, Math.floor(os.cpus().length / 2))), timeoutInMilliseconds: 1800000, muted: true, onBrowserLog,
  frameRange: a.from !== undefined ? [Number(a.from), Number(a.to)] : undefined,
  onProgress: ({ renderedFrames }) => { const s = Math.floor((Date.now() - t0) / 30000); if (s !== last) { last = s; console.log("frames", renderedFrames, ((Date.now() - t0) / 1000).toFixed(0) + "s"); } } });
console.log("render done", ((Date.now() - t0) / 1000).toFixed(0) + "s");
