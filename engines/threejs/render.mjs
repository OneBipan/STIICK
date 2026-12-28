#!/usr/bin/env node
// Drive the three.js page in headless Chromium (software WebGL: SwiftShader/ANGLE, no GPU) and capture PNG frames.
// Deterministic: every frame is posed from its frame number (t = f / fps) and rendered synchronously; no wall clock.
//   node render.mjs --shots <file.json> --out <dir> [--only id1,id2] [--bench N] [--frames a-b] [--shard i/n]
// --bench N renders N extra consecutive frames after each still to measure steady seconds per frame.
// --shard i/n renders every frame of the listed shots whose index % n == i (for the parallel video matrix).
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';
import { loadWorld, resolveShot, validateShot } from './web/lib/world.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const shotsFile = arg('--shots'); const out = arg('--out', 'out');
const only = arg('--only', ''); const bench = +arg('--bench', '0'); const shard = arg('--shard', '');
if (!shotsFile) { console.error('need --shots'); process.exit(2); }
const spec = JSON.parse(fs.readFileSync(shotsFile, 'utf8'));
// continuity: shots only reference world ids; resolve them against world/ (repo root) before anything renders
const ROOT = path.resolve(arg('--root', path.join(HERE, '..', '..')));
const WORLD = loadWorld(p => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8')), d => fs.readdirSync(path.join(ROOT, d)));
const bad0 = spec.shots.flatMap(s => validateShot(WORLD, s, path.basename(shotsFile)).err);
if (bad0.length) { console.error('continuity errors:\n  ' + bad0.join('\n  ')); process.exit(2); }
let shots = spec.shots.filter(s => !only || only.split(',').includes(s.id)).map(s => resolveShot(WORLD, s));
fs.mkdirSync(out, { recursive: true });

// ---------- static server ----------
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg', '.png': 'image/png', '.hdr': 'application/octet-stream', '.bin': 'application/octet-stream', '.gltf': 'model/gltf+json' };
function resolve(u) {
  const p = decodeURIComponent(u.split('?')[0]);
  if (p.startsWith('/node_modules/')) return path.join(HERE, p);
  if (p.startsWith('/assets/')) return path.join(HERE, 'assets_cache', p.slice(8));
  if (p === '/assets.json') return path.join(HERE, 'assets.json');
  return path.join(HERE, 'web', p === '/' ? 'index.html' : p);
}
const server = http.createServer((req, res) => {
  const f = resolve(req.url);
  if (!f.startsWith(HERE) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); console.log('404', req.url); return; }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;

// ---------- browser ----------
const args = ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl',
  '--disable-dev-shm-usage', '--hide-scrollbars', '--mute-audio', '--force-color-profile=srgb', '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding', '--js-flags=--max-old-space-size=6144'];
const browser = await puppeteer.launch({ headless: 'shell', args, protocolTimeout: 3600_000 });
const version = await browser.version();
console.log('browser', version);

const report = { browser: version, started: new Date().toISOString(), shots: [] };
const T0 = Date.now();
for (const shot of shots) {
  const [W, H] = shot.size || [1080, 1920];
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  const errors = [];
  page.on('console', m => console.log(`  [${shot.id}] ${m.text()}`));
  page.on('pageerror', e => { errors.push(String(e)); console.log(`  [${shot.id}] PAGE ERROR ${e}`); });
  const s0 = Date.now();
  await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'load', timeout: 600_000 });
  await page.waitForFunction('window.STIICK && window.STIICK.setup', { timeout: 120_000 });
  let info;
  try { info = await page.evaluate(s => window.STIICK.setup(s), shot); }
  catch (e) { console.error(`setup failed for ${shot.id}: ${e}`); report.shots.push({ id: shot.id, error: String(e), errors }); await page.close(); continue; }
  const setupMs = Date.now() - s0;
  console.log(`${shot.id}: setup ${(setupMs / 1000).toFixed(1)} s on ${info.renderer}; ${info.triangles} tris; ${JSON.stringify(info.ms)}`);
  let frames = (shot.frames || [0]).map(f => ({ f, kind: 'still' }));
  if (bench > 0) { const f0 = frames[frames.length - 1].f; for (let i = 1; i <= bench; i++) frames.push({ f: f0 + i, kind: 'bench' }); }
  if (shard) { const [i, n] = shard.split('/').map(Number); frames = frames.filter((_, k) => k % n === i); }
  const rows = [];
  for (const fr of frames) {
    const a = Date.now();
    const r = await page.evaluate(f => window.STIICK.renderFrame(f), fr.f);
    const b = Date.now();
    const dir = fr.kind === 'bench' ? path.join(out, 'bench') : out;
    fs.mkdirSync(dir, { recursive: true });
    const file = path.join(dir, `${shot.id}_f${String(fr.f).padStart(4, '0')}.${fr.kind === 'bench' ? 'jpg' : 'png'}`);
    await page.screenshot({ path: file, type: fr.kind === 'bench' ? 'jpeg' : 'png', quality: fr.kind === 'bench' ? 88 : undefined, clip: { x: 0, y: 0, width: W, height: H }, omitBackground: false });
    const c = Date.now();
    rows.push({ f: fr.f, kind: fr.kind, render_ms: r.ms, eval_ms: b - a, capture_ms: c - b, total_ms: c - a, file: path.basename(file) });
    console.log(`  ${shot.id} f${fr.f} ${fr.kind}: render ${r.ms} ms, capture ${c - b} ms, total ${((c - a) / 1000).toFixed(2)} s`);
  }
  const bn = rows.filter(r => r.kind === 'bench');
  const steady = bn.length ? bn.reduce((s, r) => s + r.total_ms, 0) / bn.length / 1000 : null;
  report.shots.push({ id: shot.id, location: shot.location.id, area: shot.area, sun: shot.sun, setup_s: +(setupMs / 1000).toFixed(2), info, frames: rows, steady_s_per_frame: steady && +steady.toFixed(3), errors });
  await page.close();
}
report.wall_s = +((Date.now() - T0) / 1000).toFixed(1);
report.finished = new Date().toISOString();
fs.writeFileSync(path.join(out, 'timing.json'), JSON.stringify(report, null, 1));
await browser.close(); server.close();
const bad = report.shots.filter(s => s.error || (s.errors && s.errors.length));
console.log(`done: ${report.shots.length} shots, wall ${report.wall_s} s` + (bad.length ? `, ${bad.length} with errors` : ''));
process.exit(bad.length ? 1 : 0);
