// Make a cartoon Short with no Blender: a scene file drawn by three.js in a hidden browser.
//   node make.mjs my-short/scene.js my-short/out/test.png --at 1.2,3.5     test frames at these seconds
//   node make.mjs my-short/scene.js my-short/out/short.mp4                  the whole Short as a video
// With Blender's light, in three steps (run.py cartoon ... --blender does all three); add --at for test frames only:
//   node make.mjs scene.js out/x.png --handoff out/light      blender -b --factory-startup -P light.py -- out/light      node make.mjs scene.js out/short.mp4 --lit out/light
// Handing over again keeps Blender's light for every picture that did not change.
// Normally run through run.py (python3 run.py cartoon my-short/scene.js ...), which finds the tools setup fetched.
import {spawn, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {readFile, readdir, writeFile, mkdir, rm, mkdtemp} from 'node:fs/promises';
import {existsSync, readFileSync} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const three = path.resolve(here, '../web/node_modules/three');
const [sceneArg, outArg, ...rest] = process.argv.slice(2);
if (!sceneArg || !outArg) { console.error('usage: node make.mjs <scene.js> <out.png|out.mp4> [--at 1.2,3.5]'); process.exit(2); }
const sceneFile = path.resolve(sceneArg), outFile = path.resolve(outArg);
const after = flag => rest.includes(flag) ? path.resolve(rest[rest.indexOf(flag) + 1]) : null;
const handoff = after('--handoff'), lit = after('--lit');   // folders: the set handed to Blender / Blender's light (see light.py)
const rangeArg = rest.includes('--frames') ? rest[rest.indexOf('--frames') + 1] : null;   // CI: render only frames A-B (inclusive)
const atArg = rest.includes('--at') ? rest[rest.indexOf('--at') + 1] : '0';
if (!existsSync(sceneFile)) { console.error(`=== no scene file at ${sceneFile} ===`); process.exit(2); }
if (!existsSync(path.join(three, 'package.json'))) { console.error('=== three.js is missing: run the skill\'s setup once (it fetches everything) ==='); process.exit(3); }

function findBrowser() {
  if (process.env.CHROME && existsSync(process.env.CHROME)) return process.env.CHROME;
  const places = {
    darwin: ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
             '/Applications/Chromium.app/Contents/MacOS/Chromium', '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'],
    win32: ['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
            'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe', 'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe'],
    linux: ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium', '/usr/bin/microsoft-edge'],
  }[process.platform] || [];
  return places.find(existsSync) || null;
}
const chrome = findBrowser();
if (!chrome) { console.error('=== no browser found: run the skill\'s setup once (it fetches a small headless Chrome if needed) ==='); process.exit(3); }

// a tiny local web server: the look (/cartoon), three.js (/three) and the folder the scene file is in (/scene)
const types = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg'};
const roots = {'/cartoon/': here, '/three/': three, '/scene/': path.dirname(sceneFile)};
if (lit) roots['/lit/'] = lit;
const handed = new Set(), changed = new Set();
// what is in a handed-over file, whatever order its textures were saved in (that order changes from run to run)
function contents(body) {
  if (!body || body.toString('latin1', 0, 4) !== 'glTF') return String(body);
  const size = body.readUInt32LE(12), {buffers, bufferViews = [], ...rest} = JSON.parse(body.toString('utf8', 20, 20 + size));
  const prints = bufferViews.map(v => { const from = 28 + size + (v.byteOffset || 0); return createHash('md5').update(body.subarray(from, from + v.byteLength)).digest('hex'); });
  return JSON.stringify(rest, (key, value) => key === 'bufferView' ? prints[value] : value);
}
const server = createServer(async (req, res) => {
  try {
    if (req.method === 'PUT' && handoff && /^\/save\/\d{4}-\d\.(glb|json)$/.test(req.url)) {
      const parts = []; for await (const p of req) parts.push(p);
      const name = req.url.slice(6), stem = name.split('.')[0], file = path.join(handoff, name), body = Buffer.concat(parts);
      await mkdir(handoff, {recursive: true}); handed.add(stem);
      if (contents(await readFile(file).catch(() => null)) !== contents(body)) {
        changed.add(stem); await rm(path.join(handoff, stem + '.exr'), {force: true}); await writeFile(file, body);   // its old light no longer fits
      }
      res.writeHead(200); res.end(); return;
    }
    const asked = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const prefix = Object.keys(roots).find(p => asked.startsWith(p));
    const file = path.join(roots[prefix], asked.slice(prefix.length));
    if (!file.startsWith(roots[prefix])) throw 0;
    const body = await readFile(file);
    res.writeHead(200, {'content-type': types[path.extname(file)] || 'application/octet-stream'}); res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));

const profile = await mkdtemp(path.join(os.tmpdir(), 'cartoon-browser-'));
const flags = ['--headless=new', `--user-data-dir=${profile}`, '--remote-debugging-port=0', '--enable-gpu', '--ignore-gpu-blocklist',
  '--hide-scrollbars', '--mute-audio', '--no-first-run', '--no-default-browser-check', '--window-size=1080,1920', ...(process.env.CHROME_EXTRA ? process.env.CHROME_EXTRA.split(' ') : []), 'about:blank'];
if (process.platform === 'darwin') flags.splice(1, 0, '--use-angle=metal');
const browser = spawn(chrome, flags, {stdio: 'ignore'});
const stop = async code => { browser.kill(); server.close(); await new Promise(r => setTimeout(r, 300)); await rm(profile, {recursive: true, force: true}).catch(() => {}); process.exit(code); };
let target;
for (let i = 0; i < 100 && !target; i++) {
  await new Promise(r => setTimeout(r, 200));
  try {
    const port = readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
    target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page');
  } catch {}
}
if (!target) { console.error('=== the hidden browser did not start: ' + chrome + ' ==='); await stop(1); }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r));
let id = 1; const waiting = new Map(); let pageError = null;
ws.addEventListener('message', e => {
  const m = JSON.parse(e.data);
  if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
  else if (m.method === 'Runtime.exceptionThrown') { pageError = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text; console.error('SCENE ERROR', pageError); }
  else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') console.error('SCENE', m.params.args.map(a => a.value ?? a.description).join(' '));
});
const send = (method, params = {}) => new Promise(r => { const i = id++; waiting.set(i, r); ws.send(JSON.stringify({id: i, method, params})); });
const evaluate = async expr => { const r = await send('Runtime.evaluate', {expression: expr, awaitPromise: true, returnByValue: true});
  if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text); return r.result.result.value; };
await send('Runtime.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', {width: 1080, height: 1920, deviceScaleFactor: 1, mobile: false});
const port = server.address().port;
await send('Page.navigate', {url: `http://127.0.0.1:${port}/cartoon/page.html?scene=/scene/${encodeURIComponent(path.basename(sceneFile))}`});
const began = Date.now();
while (!(await evaluate('window.READY === true').catch(() => false))) {
  await new Promise(r => setTimeout(r, 250));
  if (pageError || Date.now() - began > 60000) { console.error(pageError ? '=== the scene file has an error (above) ===' : '=== the scene did not get ready in 60 s ==='); await stop(1); }
}
const fps = await evaluate('window.FPS || 30'), frames = await evaluate('window.FRAMES || 1');
if (process.env.FRAMES_FILE) await writeFile(process.env.FRAMES_FILE, `${frames} ${fps}`);
const grab = async f => Buffer.from((await evaluate(`renderFrame(${f}).then(() => window.FRAME.toDataURL('image/png'))`)).split(',')[1], 'base64');
await mkdir(path.dirname(outFile), {recursive: true});
if (handoff) {
  const pick = rest.includes('--at') ? atArg.split(',').map(t => Math.min(frames - 1, Math.round(Number(t) * fps))) : [...Array(frames).keys()];
  await evaluate("import('/cartoon/handoff.js').then(m => m.start('handoff'))");
  for (const f of pick) await grab(f);
  for (const f of await readdir(handoff)) if (/^\d{4}-\d\./.test(f) && !handed.has(f.split('.')[0])) await rm(path.join(handoff, f));   // left over from a longer version
  console.log(`=== HANDED OVER ${handed.size} pictures, ${changed.size} new or changed ===`); await stop(0);
}
if (lit) await evaluate("import('/cartoon/handoff.js').then(m => m.start('lit'))");
const t0 = Date.now();
if (outFile.endsWith('.mp4')) {
  const dir = outFile.replace(/\.mp4$/, '') + '-frames';
  await rm(dir, {recursive: true, force: true}); await mkdir(dir, {recursive: true});
  let lo = 0, hi = frames - 1;
  if (rangeArg) { [lo, hi] = rangeArg.split('-').map(Number); hi = Math.min(hi, frames - 1); }
  for (let f = lo; f <= hi; f++) await writeFile(path.join(dir, String(f - lo).padStart(4, '0') + '.png'), await grab(f));
  const took = (Date.now() - t0) / 1000;
  const done = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps), '-i', path.join(dir, '%04d.png'), '-c:v', 'libx264', '-crf', '16',
    '-preset', process.env.X264_PRESET || 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', outFile], {encoding: 'utf8'});
  if (done.error || done.status !== 0) { console.error(String(done.error || done.stderr || '').slice(-2000)); console.error('=== ffmpeg could not join the frames: run the skill\'s setup once ==='); await stop(1); }
  await rm(dir, {recursive: true, force: true});
  console.log(`=== VIDEO ${outFile} | ${hi - lo + 1} of ${frames} frames (${(frames / fps).toFixed(1)} s) drawn in ${took.toFixed(1)} s ===`);
} else {
  const times = atArg.split(',').map(Number).filter(n => !Number.isNaN(n));
  // clear this scene's stills from earlier rounds, so old and new never mix
  const {readdirSync, unlinkSync} = await import('node:fs');
  const stem = path.basename(outFile).replace(/\.png$/, '');
  for (const f of readdirSync(path.dirname(outFile))) if (f.startsWith(stem) && /^(-[\d.]+s)?\.png$/.test(f.slice(stem.length))) unlinkSync(path.join(path.dirname(outFile), f));
  for (const t of times) {
    const name = times.length > 1 ? outFile.replace(/\.png$/, '') + `-${t.toFixed(2)}s.png` : outFile;
    await writeFile(name, await grab(Math.min(frames - 1, Math.round(t * fps))));
    console.log(`  still ${t.toFixed(2)} s  ${name}`);
  }
  console.log(`=== STILLS done: ${times.length} in ${((Date.now() - t0) / 1000).toFixed(1)} s ===`);
}
await stop(0);
