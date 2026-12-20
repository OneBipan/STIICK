#!/usr/bin/env node
// Split a Code Engine B (B1-B4 manifest) render across parallel machines.
//
// The B renderer (skills/directing-stickman-videos/scripts/autopilot-render.mjs) renders a film shot by shot into
// content-addressed clips output/cache/<sha>.mp4 and then assembles voice, captions, SFX and music. A clip whose key
// already exists with the right frame count is reused. This helper computes exactly the same keys and renders only
// this machine's share of shots, so a join machine that restores every shard's cache/ runs the normal
// `autopilot.mjs preview|render` with 100 % cache hits and only does the assembly + its own checks.
//
//   node tools/stickman/shard.mjs plan  PROJECT.json --kind preview|film [--seconds N] --jobs 20   -> JSON plan
//   node tools/stickman/shard.mjs render PROJECT.json --kind preview|film [--seconds N] --jobs 20 --index I
//
// If a key ever disagrees with the runtime (e.g. the upstream skill changed its key recipe), nothing breaks: the
// join simply renders the missing shots itself, and the workflow reports the cache hit count.
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';

const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../skills/directing-stickman-videos/scripts');
const core = await import(path.join(SKILL, 'autopilot-core.mjs'));
const {ROOT, FFMPEG, sha, hashFile, probe, mediaPath, fontPaths, outputDir, loadProject} = core;
const {painter} = await import(path.join(SKILL, 'autopilot-render.mjs'));
const {walkLayers} = await import(path.join(SKILL, 'b3-graphics.mjs'));
const {bStyleCaptionLayout} = await import(path.join(SKILL, 'b-style-portrait.mjs'));
const {checkBStylePortraitPaint} = await import(path.join(SKILL, 'b-style-portrait-paint.mjs'));

const [cmd, file, ...rest] = process.argv.slice(2);
const opt = (k, d) => rest.includes(k) ? rest[rest.indexOf(k) + 1] : d;
const kind = opt('--kind', 'preview'), seconds = Number(opt('--seconds', 20)), jobs = Math.max(1, Number(opt('--jobs', 20)));
if (!['plan', 'render'].includes(cmd) || !file) { console.error('usage: shard.mjs plan|render PROJECT --kind preview|film [--seconds N] --jobs J [--index I]'); process.exit(2); }
const full = kind === 'film';
if (!full && (!(seconds > 0) || seconds > 60)) throw Error('preview length must be > 0 and <= 60 s (runtime rule)');
const p = loadProject(path.resolve(file), full ? {} : {seconds});
const duration = Math.min(p.duration, full ? p.duration : seconds), count = Math.ceil(duration * p.fps - 1e-6);
const rendererHash = sha(['autopilot-render.mjs', 'b3-graphics.mjs', 'b-style-portrait.mjs'].map(f => hashFile(path.join(ROOT, 'scripts', f))).join(':'));

const frame = await painter(p, {boundedAssets: true});
const portraitEvidence = await checkBStylePortraitPaint(p, frame);
const shots = [];
for (const [i, shot] of p.shots.entries()) {
  const first = Math.round(shot.start * p.fps), last = Math.min(count, i === p.shots.length - 1 ? count : Math.round(shot.end * p.fps));
  if (last <= first) continue;
  const files = new Set(Object.values(fontPaths(p)));
  for (const layer of walkLayers(shot.layers)) {
    if (layer.type === 'image') files.add(mediaPath(p.base, layer.path));
    if (layer.type === 'pose') files.add(mediaPath(p.base, '@b1/character-pose-sheet-v6.png'));
  }
  const key = sha(JSON.stringify({shot, first, last, style: p.style, television: p.television, width: p.width, height: p.height, fps: p.fps, captions: p.captions.filter(c => c.end > first / p.fps && c.start < last / p.fps), captionSize: p.captionSize, captionProfile: p.captionProfile, ...(portraitEvidence ? {portrait_caption_layout: bStyleCaptionLayout(p)} : {}), grid: p.grid, inputs: p.inputs.filter(f => files.has(f.path)), rendererHash}));
  shots.push({index: i, first, last, frames: last - first, key});
}
// longest-processing-time-first assignment: balance frames across machines, deterministic
const n = Math.min(jobs, shots.length), load = Array(n).fill(0), owner = {};
for (const s of [...shots].sort((a, b) => b.frames - a.frames || a.index - b.index)) {
  let m = 0; for (let j = 1; j < n; j++) if (load[j] < load[m]) m = j;
  owner[s.index] = m; load[m] += s.frames;
}
shots.forEach(s => { s.machine = owner[s.index]; });
if (cmd === 'plan') {
  console.log(JSON.stringify({style: p.style, kind, seconds: full ? null : duration, frames: count, fps: p.fps, width: p.width, height: p.height,
    shots: shots.length, jobs: n, idx: [...Array(n).keys()], load, plan: shots}));
  process.exit(0);
}
async function encode(start, frames, target) {
  const child = spawn(FFMPEG, ['-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', `${p.width}x${p.height}`, '-framerate', String(p.fps), '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p', target], {stdio: ['pipe', 'ignore', 'pipe']});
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
const me = Number(opt('--index', 0));
const cache = path.join(outputDir(p), 'cache'); fs.mkdirSync(cache, {recursive: true});
const mine = shots.filter(s => s.machine === me);
for (const s of mine) {
  const clip = path.join(cache, `${s.key}.mp4`), tmp = path.join(cache, `${s.key}.partial.mp4`), t0 = Date.now();
  await encode(s.first, s.frames, tmp); fs.renameSync(tmp, clip);
  const got = Number(probe(clip).streams[0].nb_frames);
  if (got !== s.frames) throw Error(`shot ${s.index + 1}: ${got} frames, want ${s.frames}`);
  console.log(JSON.stringify({shot: s.index + 1, frames: s.frames, first: s.first, key: s.key, seconds: (Date.now() - t0) / 1000}));
}
console.log(JSON.stringify({machine: me, shots: mine.length, frames: mine.reduce((a, s) => a + s.frames, 0)}));
