// Remotion driver used by the workflows (the only renderer in STIICK).
//   node tools/remotion.mjs info   --timeline build/timeline.json
//   node tools/remotion.mjs render --timeline build/timeline.json --out out/part_00.mp4 [--from A --to B] [--scale 1] [--crf 18] [--preset medium]
//   node tools/remotion.mjs stills --timeline build/timeline.json --frames 10,200 --prefix out/still_ [--scale 0.5]
// Chrome runs with ANGLE/SwiftShader ("swangle"), which works on CPU-only GitHub runners.
import { bundle } from "@remotion/bundler";
import { selectComposition, renderMedia, renderStill } from "@remotion/renderer";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const argv = process.argv.slice(2);
const cmd = argv[0];
const a = {};
for (let i = 1; i < argv.length; i++) if (argv[i].startsWith("--")) { const v = argv[i + 1]; if (v === undefined || v.startsWith("--")) a[argv[i].slice(2)] = true; else { a[argv[i].slice(2)] = v; i++; } }
const timeline = JSON.parse(fs.readFileSync(a.timeline || "build/timeline.json", "utf8"));
const chromiumOptions = { gl: process.env.GL || "swangle" };
const onBrowserLog = (l) => { if (l.type === "error") console.log("[browser]", String(l.text).slice(0, 400)); };

const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
console.log("bundle", ((Date.now() - t0) / 1000).toFixed(1) + "s");
const composition = await selectComposition({ serveUrl, id: "Video", inputProps: timeline, chromiumOptions, timeoutInMilliseconds: 600000 });
const info = { frames: composition.durationInFrames, fps: composition.fps, width: composition.width, height: composition.height };

if (cmd === "info") {
  console.log(JSON.stringify(info));
  if (a.out) fs.writeFileSync(a.out, JSON.stringify(info));
} else if (cmd === "render") {
  const from = a.from !== undefined ? Number(a.from) : 0, to = a.to !== undefined ? Number(a.to) : info.frames - 1;
  fs.mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
  let last = -1; const t1 = Date.now();
  await renderMedia({
    composition, serveUrl, inputProps: timeline, codec: "h264", crf: Number(a.crf || 18), x264Preset: a.preset || "medium",
    outputLocation: a.out, scale: Number(a.scale || 1), chromiumOptions, muted: true, enforceAudioTrack: false,
    concurrency: Number(process.env.CONC || os.cpus().length), timeoutInMilliseconds: 1800000, frameRange: [from, to], onBrowserLog,
    onProgress: ({ renderedFrames }) => { const s = Math.floor((Date.now() - t1) / 20000); if (s !== last) { last = s; console.log(`frames ${renderedFrames}/${to - from + 1}`, ((Date.now() - t1) / 1000).toFixed(0) + "s"); } },
  });
  console.log(`rendered ${from}-${to} in ${((Date.now() - t1) / 1000).toFixed(0)}s`);
} else if (cmd === "stills") {
  const frames = String(a.frames || "0").split(",").filter(Boolean).map((s) => Math.max(0, Math.min(info.frames - 1, Number(s))));
  const prefix = a.prefix || "out/still_";
  fs.mkdirSync(path.dirname(path.resolve(prefix + "x")), { recursive: true });
  let n = 0;
  for (const fr of frames) {
    const out = `${prefix}${String(n++).padStart(3, "0")}.png`;
    await renderStill({ composition, serveUrl, inputProps: timeline, frame: fr, output: out, imageFormat: "png", scale: Number(a.scale || 0.5), chromiumOptions, timeoutInMilliseconds: 600000, onBrowserLog });
    console.log("still", fr, "->", out);
  }
} else {
  console.error("usage: node tools/remotion.mjs info|render|stills --timeline build/timeline.json ...");
  process.exit(2);
}
