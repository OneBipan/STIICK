// Bundle the staged Remotion entry once and pick the composition (shared by info / stills / render).
// Linux CI runners have no GPU: Chrome draws WebGL with SwiftShader through ANGLE ("swangle").
// Every bundle copies public/ into the temp folder (upstream gotcha): REMOTION_TMP points TMPDIR/TEMP/TMP at the
// runner's big scratch disk before the bundler loads.
import fs from "node:fs";
import path from "node:path";
if (process.env.REMOTION_TMP) {
  fs.mkdirSync(process.env.REMOTION_TMP, { recursive: true });
  process.env.TMPDIR = process.env.TEMP = process.env.TMP = process.env.REMOTION_TMP;
}
const { bundle } = await import("@remotion/bundler");
const { selectComposition } = await import("@remotion/renderer");
export const chromiumOptions = { gl: process.env.GL || "swangle" };
export const onBrowserLog = (l) => {
  if ((l.type === "error" || l.type === "warning") && !/404|Failed to load resource/.test(l.text)) console.log(`[browser ${l.type}]`, l.text.slice(0, 400));
};
export async function open(entry = "src/index.ts", id = "Short") {
  const t0 = Date.now();
  const pub = path.resolve("public");
  const serveUrl = await bundle({ entryPoint: path.resolve(entry), ...(fs.existsSync(pub) ? { publicDir: pub } : {}) });
  console.log("bundle", ((Date.now() - t0) / 1000).toFixed(1) + "s");
  const composition = await selectComposition({ serveUrl, id, chromiumOptions, timeoutInMilliseconds: 900000, onBrowserLog });
  return { serveUrl, composition };
}
