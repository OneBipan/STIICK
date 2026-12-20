#!/usr/bin/env node
// STIICK driver for the upstream stickman Code Engine (doorlessai/stickman-video-director, skills/directing-stickman-videos).
// It does not draw anything itself: every pixel comes from upstream's painter() in scripts/autopilot-render.mjs, and the
// finished film (voice, captions, SFX, SRT/VTT, contact sheet, reference evidence, report) from upstream's render().
// The only thing added here is splitting the frames of a film over up to 20 machines.
//
//   node tools/engine.mjs plan     PROJECT.json --jobs 20 --out split.json   validate (upstream loadProject) + split frames
//   node tools/engine.mjs render   PROJECT.json --split split.json --index I --out parts/   paint + encode this machine's pieces
//   node tools/engine.mjs assemble PROJECT.json --split split.json --parts parts/          join pieces into upstream's shot
//                                  cache, then run upstream render() (100 % cache hits) for the finished film
//   node tools/engine.mjs stills   PROJECT.json --at 0.5,3,8 --out stills/                 single frames from the painter
//
// Upstream renders a film shot by shot into content-addressed clips output/cache/<key>.mp4 and reuses a clip whose key
// exists with the right frame count. assemble computes the same keys (same recipe as render()) on the joining machine,
// so the pieces painted elsewhere become those clips. If the recipe ever drifts, render() simply paints the missing
// shots itself (correct, only slower) and the cache hit count in the summary shows it.
import fs from 'node:fs';
import path from 'node:path';
import {spawn, spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath, pathToFileURL} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = process.env.STICKMAN_ROOT || path.resolve(HERE, '../upstream/skills/directing-stickman-videos');
const S = f => pathToFileURL(path.join(ROOT_DIR, 'scripts', f)).href;
const core = await import(S('autopilot-core.mjs'));
const {ROOT, FFMPEG, sha, hashFile, probe, mediaPath, fontPaths, outputDir, loadProject} = core;
const renderer = await import(S('autopilot-render.mjs'));
const {walkLayers} = await import(S('b3-graphics.mjs'));
const {bStyleCaptionLayout} = await import(S('b-style-portrait.mjs'));
const {checkBStylePortraitPaint} = await import(S('b-style-portrait-paint.mjs'));

const [cmd, file, ...rest] = process.argv.slice(2);
const opt = (k, d) => rest.includes(k) ? rest[rest.indexOf(k) + 1] : d;
if (!['plan', 'render', 'assemble', 'stills'].includes(cmd) || !file) {
  console.error('usage: engine.mjs plan|render|assemble|stills PROJECT.json [options]'); process.exit(2);
}
const log = o => console.log(JSON.stringify(o));
const summary = s => { if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, s + '\n'); };
const nbFrames = f => Number(spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
  'stream=nb_read_packets', '-of', 'default=nw=1:nk=1', f], {encoding: 'utf8'}).stdout.trim());

// ---- the shot table, exactly as upstream render() builds it (frame ranges + cache keys)
async function shotTable(p, frame) {
  const count = Math.ceil(p.duration * p.fps - 1e-6);
  const portraitEvidence = frame ? await checkBStylePortraitPaint(p, frame) : null;
  const rendererHash = sha(['autopilot-render.mjs', 'b3-graphics.mjs', 'b-style-portrait.mjs'].map(f => hashFile(path.join(ROOT, 'scripts', f))).join(':'));
  const shots = [];
  for (const [i, shot] of p.shots.entries()) {
    const first = Math.round(shot.start * p.fps), last = Math.min(count, i === p.shots.length - 1 ? count : Math.round(shot.end * p.fps));
    if (last <= first) continue;
    const files = new Set(Object.values(fontPaths(p)));
    for (const layer of walkLayers(shot.layers)) {
      if (layer.type === 'image') files.add(mediaPath(p.base, layer.path));
      if (layer.type === 'pose') files.add(mediaPath(p.base, '@b1/character-pose-sheet-v6.png'));
    }
    const key = sha(JSON.stringify({shot, first, last, style: p.style, television: p.television, width: p.width, height: p.height, fps: p.fps,
      captions: p.captions.filter(c => c.end > first / p.fps && c.start < last / p.fps), captionSize: p.captionSize, captionProfile: p.captionProfile,
      ...(portraitEvidence ? {portrait_caption_layout: bStyleCaptionLayout(p)} : {}), grid: p.grid, inputs: p.inputs.filter(f => files.has(f.path)), rendererHash}));
    shots.push({index: i, first, last, frames: last - first, key});
  }
  return {count, shots};
}

// ---- same encoder settings as upstream encode() (libx264 fast crf 20 yuv420p), so the joined clips match its own
async function encode(p, frame, start, frames, target) {
  const child = spawn(FFMPEG, ['-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', `${p.width}x${p.height}`, '-framerate', String(p.fps),
    '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p', target], {stdio: ['pipe', 'ignore', 'pipe']});
  let error = ''; child.stderr.on('data', b => { error = (error + b).slice(-2400); });
  child.stdin.on('error', () => {});
  const done = new Promise((res, rej) => { child.on('error', rej); child.on('close', c => c === 0 ? res() : rej(new Error(`Encode failed: ${error}`))); });
  done.catch(() => {});
  for (let i = 0; i < frames; i++) {
    const time = (start + i) / p.fps;
    await frame.prepare?.([time]);
    const data = frame(time).data();
    if (!child.stdin.write(data)) await Promise.race([once(child.stdin, 'drain'), done.then(() => { throw new Error('Encoder closed early'); })]);
  }
  child.stdin.end(); await done;
}

const p = loadProject(path.resolve(file));

if (cmd === 'plan') {
  const jobs = Math.max(1, Math.min(20, Number(opt('--jobs', 20)) || 20));
  const {count, shots} = await shotTable(p, null);
  const n = Math.max(1, Math.min(jobs, Math.floor(count / 10)));          // at least ~10 frames per machine
  // equal global frame ranges, cut at shot boundaries into pieces (a piece never spans two shots)
  const pieces = [];
  for (let m = 0; m < n; m++) {
    const a = Math.floor(m * count / n), b = Math.floor((m + 1) * count / n);
    for (const s of shots) {
      const lo = Math.max(a, s.first), hi = Math.min(b, s.last);
      if (hi > lo) pieces.push({machine: m, shot: s.index, first: lo, last: hi, frames: hi - lo});
    }
  }
  const plan = {style: p.style, width: p.width, height: p.height, fps: p.fps, duration: p.duration, frames: count, shots: shots.length,
    jobs: n, idx: [...Array(n).keys()], pieces};
  fs.writeFileSync(opt('--out', 'split.json'), JSON.stringify(plan, null, 1));
  log({style: p.style, size: `${p.width}x${p.height}`, fps: p.fps, duration: p.duration, frames: count, shots: shots.length, jobs: n, pieces: pieces.length,
    fingerprint: p.fingerprint});
  summary(`### upstream engine: ${p.style} ${p.width}x${p.height} @ ${p.fps} fps, ${p.duration.toFixed(2)} s, ${count} frames, ${shots.length} shots -> ${n} machines, ${pieces.length} pieces`);
  process.exit(0);
}

if (cmd === 'stills') {
  const at = String(opt('--at', '0.5')).split(',').map(Number).filter(Number.isFinite);
  const out = path.resolve(opt('--out', 'stills')); fs.mkdirSync(out, {recursive: true});
  const draw = await renderer.painter(p, {boundedAssets: true});
  for (const t of at) {
    const time = Math.max(0, Math.min(t, p.duration - 1 / p.fps));
    await draw.prepare?.([time]);
    const name = path.join(out, `still_${time.toFixed(2)}s.png`);
    fs.writeFileSync(name, await draw(time).encode('png'));
    log({still: time, file: name});
  }
  process.exit(0);
}

const split = JSON.parse(fs.readFileSync(opt('--split', 'split.json'), 'utf8'));
if (split.frames !== Math.ceil(p.duration * p.fps - 1e-6)) throw Error('split.json does not belong to this project (frame count differs)');

if (cmd === 'render') {
  const me = Number(opt('--index', 0)), out = path.resolve(opt('--out', 'parts')); fs.mkdirSync(out, {recursive: true});
  const frame = await renderer.painter(p, {boundedAssets: true});
  const mine = split.pieces.filter(x => x.machine === me);
  for (const x of mine) {
    const target = path.join(out, `s${String(x.shot).padStart(3, '0')}_f${String(x.first).padStart(6, '0')}.mp4`), t0 = Date.now();
    await encode(p, frame, x.first, x.frames, target);
    const got = nbFrames(target);
    if (got !== x.frames) throw Error(`piece shot ${x.shot} ${x.first}-${x.last}: ${got} frames, want ${x.frames}`);
    log({shot: x.shot, first: x.first, last: x.last, frames: got, seconds: (Date.now() - t0) / 1000});
  }
  log({machine: me, pieces: mine.length, frames: mine.reduce((a, x) => a + x.frames, 0)});
  process.exit(0);
}

if (cmd === 'assemble') {
  const parts = path.resolve(opt('--parts', 'parts'));
  const frame = await renderer.painter(p, {boundedAssets: true});
  const {shots} = await shotTable(p, frame);
  const cache = path.join(outputDir(p), 'cache'); fs.mkdirSync(cache, {recursive: true});
  for (const s of shots) {
    const pieces = split.pieces.filter(x => x.shot === s.index).sort((a, b) => a.first - b.first);
    let at = s.first;
    for (const x of pieces) { if (x.first !== at) throw Error(`shot ${s.index}: gap at frame ${at}`); at = x.last; }
    if (at !== s.last) throw Error(`shot ${s.index}: pieces end at ${at}, shot ends at ${s.last}`);
    const files = pieces.map(x => path.join(parts, `s${String(x.shot).padStart(3, '0')}_f${String(x.first).padStart(6, '0')}.mp4`));
    for (const f of files) if (!fs.existsSync(f)) throw Error(`missing piece ${path.basename(f)}`);
    const clip = path.join(cache, `${s.key}.mp4`);
    if (files.length === 1) fs.copyFileSync(files[0], clip);
    else {
      const list = path.join(cache, `join_${s.index}.txt`);
      fs.writeFileSync(list, files.map(f => `file '${f}'`).join('\n') + '\n');
      const r = spawnSync(FFMPEG, ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', clip], {encoding: 'utf8'});
      if (r.status) throw Error(`join shot ${s.index}: ${r.stderr}`);
      fs.unlinkSync(list);
    }
    const got = Number(probe(clip).streams[0].nb_frames);
    if (got !== s.frames) throw Error(`shot ${s.index}: joined clip has ${got} frames, want ${s.frames}`);
    log({shot: s.index, pieces: files.length, frames: got, key: s.key.slice(0, 12)});
  }
  const report = await renderer.render(p, {full: true, replace: true});
  log({film: report.output, frames: report.frames, duration: report.duration, cache_hits: report.cache_hits, shots: report.shot_count, captions: report.caption_count});
  const all = report.cache_hits === report.shot_count;
  summary(`### upstream render(): ${report.frames} frames, ${report.duration.toFixed(2)} s, cache hits ${report.cache_hits}/${report.shot_count}${all ? '' : ' (some shots were painted on the joining machine)'}`);
  if (!all) console.log(`::warning::only ${report.cache_hits}/${report.shot_count} shots came from the parallel pieces`);
  process.exit(0);
}
