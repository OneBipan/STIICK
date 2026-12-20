#!/usr/bin/env node
// Still frames of a Code Engine B (B1-B4 manifest) project at given seconds, painted by the real B renderer.
//   node tools/stickman/stills.mjs PROJECT.json --at 0.5,3,8 [--out stills/] [--seconds 60]
// Uses a preview-scoped load (like `autopilot.mjs preview --seconds`), so only media up to --seconds must exist.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../skills/directing-stickman-videos/scripts');
const {loadProject} = await import(path.join(SKILL, 'autopilot-core.mjs'));
const {painter} = await import(path.join(SKILL, 'autopilot-render.mjs'));
const [file, ...rest] = process.argv.slice(2);
const opt = (k, d) => rest.includes(k) ? rest[rest.indexOf(k) + 1] : d;
const at = String(opt('--at', '0.5')).split(',').map(Number).filter(Number.isFinite);
const out = path.resolve(opt('--out', 'stills'));
let seconds = Number(opt('--seconds', 0)) || Math.min(60, Math.max(...at) + 1);
let p;
try { p = loadProject(path.resolve(file), {seconds}); }
catch (e) { if (/preview range|exceeds/i.test(e.message)) p = loadProject(path.resolve(file)); else throw e; }
fs.mkdirSync(out, {recursive: true});
const draw = await painter(p, {boundedAssets: true});
for (const t of at) {
  const time = Math.min(t, p.rangeEnd - 1 / p.fps);
  await draw.prepare?.([time]);
  const canvas = draw(time);
  const name = path.join(out, `still_${time.toFixed(2)}s.png`);
  fs.writeFileSync(name, await canvas.encode('png'));
  console.log('still', time.toFixed(2), name);
}
