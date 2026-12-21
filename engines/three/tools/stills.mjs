// node engines/three/tools/stills.mjs --frames 100,400 [--scale 0.5] [--prefix stills/f_]   (upstream bridge-stills.mjs, for CI)
import { renderStill } from "@remotion/renderer";
import { flags } from "./_args.mjs";
import { open, chromiumOptions, onBrowserLog } from "./remotion.mjs";
const a = flags();
const prefix = a.prefix || "stills/f_", scale = Number(a.scale || 0.5);
const { serveUrl, composition } = await open(a.entry || "src/index.ts", a.comp || "Short");
for (const f of String(a.frames || "0").split(",").map((s) => Math.max(0, Math.min(composition.durationInFrames - 1, Math.round(Number(s.trim())))))) {
  const t = Date.now();
  await renderStill({ composition, serveUrl, frame: f, output: `${prefix}${String(f).padStart(5, "0")}.png`, imageFormat: "png", scale, chromiumOptions, timeoutInMilliseconds: 900000, onBrowserLog });
  console.log("still", f, ((Date.now() - t) / 1000).toFixed(1) + "s");
}
