// Bundle a Remotion entry once and pick a composition (shared by info / stills / render).
import { bundle } from "@remotion/bundler";
import { selectComposition } from "@remotion/renderer";
import fs from "node:fs";
import path from "node:path";
export const chromiumOptions = { gl: process.env.GL || "swangle" };   // Linux CPU runners: SwiftShader via ANGLE
export async function open(entry = "src/index.ts", id) {
  const t0 = Date.now();
  const pub = path.resolve("public");
  const serveUrl = await bundle({ entryPoint: path.resolve(entry), ...(fs.existsSync(pub) ? { publicDir: pub } : {}) });
  console.log("bundle", ((Date.now() - t0) / 1000).toFixed(1) + "s");
  const composition = await selectComposition({ serveUrl, id, chromiumOptions, timeoutInMilliseconds: 600000 });
  return { serveUrl, composition };
}
