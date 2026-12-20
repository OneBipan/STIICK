// usage: node scripts/remotion-info.mjs --comp BridgeShort [--entry src/index.ts] [--out info.json]
// Prints {id, frames, fps, width, height} of a composition; used by the plan job to split the frame range.
import fs from "node:fs";
import { flags } from "./_args.mjs";
import { open } from "./remotion-bundle.mjs";
const a = flags();
const { composition: c } = await open(a.entry || "src/index.ts", a.comp || "BridgeShort");
const info = { id: c.id, frames: c.durationInFrames, fps: c.fps, width: c.width, height: c.height };
console.log(JSON.stringify(info));
if (a.out) fs.writeFileSync(a.out, JSON.stringify(info));
