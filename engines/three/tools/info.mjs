// node engines/three/tools/info.mjs --out build/comp.json : frames, fps and size of the staged composition "Short"
import fs from "node:fs";
import { flags } from "./_args.mjs";
import { open } from "./remotion.mjs";
const a = flags();
const { composition: c } = await open(a.entry || "src/index.ts", a.comp || "Short");
const info = { id: c.id, frames: c.durationInFrames, fps: c.fps, width: c.width, height: c.height };
console.log(JSON.stringify(info));
if (a.out) fs.writeFileSync(a.out, JSON.stringify(info));
