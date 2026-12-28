#!/usr/bin/env node
// Scene-graph smoke test (NO rendering): resolves a continuity shot list against world/ and builds each shot's area
// + cast in node with a stub 2D canvas, to catch JS errors before spending a GitHub Actions run.
//   node tools/smoke.mjs <shots.json> [--root <repo>]
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const BASE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROOT = path.resolve(arg('--root', path.join(BASE, '..', '..')));
const ctx = new Proxy({}, { get: (t, k) => (k === 'createLinearGradient' || k === 'createRadialGradient' || k === 'createPattern') ? () => ({ addColorStop() {} }) : (k === 'measureText' ? () => ({ width: 10 }) : (k === 'getImageData' ? (x, y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) : (typeof k === 'string' ? (t[k] ?? (() => {})) : undefined))), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.document = { createElement: () => ({ width: 1, height: 1, getContext: () => ctx, style: {} }) };
globalThis.window = globalThis; globalThis.self = globalThis;
globalThis.Request = class { constructor(u) { this.url = u; } }; globalThis.fetch = () => Promise.reject(new Error('no network in smoke test'));
console.warn = () => {};
const THREE = await import(BASE + '/node_modules/three/build/three.module.js');
const { buildArea } = await import(BASE + '/web/lib/location.js');
const { Character } = await import(BASE + '/web/lib/characters.js');
const Wm = await import(BASE + '/web/lib/world.js');
const FP = await import(BASE + '/web/lib/fingerprint.js');
const W = Wm.loadWorld(p => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8')), d => fs.readdirSync(path.join(ROOT, d)));
const manifest = JSON.parse(fs.readFileSync(BASE + '/assets.json', 'utf8'));
const shots = JSON.parse(fs.readFileSync(path.resolve(ROOT, process.argv[2]), 'utf8')).shots;
for (const s of shots) {
  const shot = Wm.resolveShot(W, s);
  const scene = new THREE.Scene(); const t = Date.now();
  const set = await buildArea(scene, manifest, shot.location, shot.area);
  let tris = 0, inst = 0, props = 0, meshes = 0;
  scene.traverse(o => { if (o.userData?.prop) props++; if (o.isMesh) { meshes++; const n = o.geometry.index ? o.geometry.index.count / 3 : o.geometry.attributes.position.count / 3; tris += n * (o.isInstancedMesh ? o.count : 1); if (o.isInstancedMesh) inst += o.count; } });
  const fps = [];
  for (const c of shot.cast) { const ch = new Character(c.id, c.spec, {}); ch.pose(c.pose || {}); fps.push(c.id + ':' + FP.fingerprintCharacter(ch)); }
  console.log(shot.id, 'ok', Date.now() - t, 'ms; meshes', meshes, 'tris', Math.round(tris), 'instances', inst, 'tagged props', props, '| zones', set.built.zones.join(','), '| lights', set.lights.length, '| sun', shot.sun.time_of_day, shot.sun.elevation_deg + '/' + shot.sun.azimuth_deg, '| cast', fps.join(' '));
}
