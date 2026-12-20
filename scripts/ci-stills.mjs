// usage: node scripts/ci-stills.mjs --comp BridgeShort --frames 100,400 [--scale 0.5] [--prefix out/x_] [--entry src/index.ts]
// Legacy positional form still works: node scripts/ci-stills.mjs <outPrefix> <frame,frame,...> [scale]
import { renderStill } from "@remotion/renderer";
import { flags } from "./_args.mjs";
import { open, chromiumOptions } from "./remotion-bundle.mjs";
const a = flags();
const prefix = a.prefix || a._[0] || "out/x_", frames = String(a.frames || a._[1] || "0"), scale = Number(a.scale || a._[2] || 0.5);
const { serveUrl, composition } = await open(a.entry || "src/index.ts", a.comp || process.env.COMP || "BridgeShort");
const onBrowserLog = (l) => { if (l.type === "error" || l.type === "warning") console.log(`[${l.type}]`, l.text.slice(0, 300)); };
for (const f of frames.split(",").map((s) => Math.min(composition.durationInFrames - 1, Number(s.trim())))) {
  const t = Date.now();
  await renderStill({ composition, serveUrl, frame: f, output: `${prefix}${String(f).padStart(5, "0")}.jpg`, imageFormat: "jpeg", jpegQuality: 88, scale,
    chromiumOptions, timeoutInMilliseconds: 600000, onBrowserLog });
  console.log("still", f, ((Date.now() - t) / 1000).toFixed(1) + "s");
}
