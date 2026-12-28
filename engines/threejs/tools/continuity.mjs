#!/usr/bin/env node
// Continuity checker (runs in CI before any render, and locally; no GPU, no browser).
//   node tools/continuity.mjs [--root <repo>] [--shots a.json,b.json] [--out <dir>] [--update-lock]
// 1. validates world/ (characters, locations, world_map) and every listed shot list (shots may only reference ids)
// 2. builds every character and every location item in node (three.js scene graph, stub canvas) and fingerprints
//    them; compares with world/fingerprints.lock.json and flags every NEW / CHANGED / REMOVED id
// 3. checks layout consistency: openings fit their walls, each window's declared view faces outward and its zones lie
//    on the outer side, no exterior item stands inside a building, lots match locations, the sun matches the clock
// 4. writes <out>/continuity_report.json (+ map data for tools/maps.py: footprints, openings, cameras, cast, lots)
// Exit code 1 on any error or unexpected fingerprint change (use --update-lock after an intended change).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BASE = path.resolve(HERE, '..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const ROOT = path.resolve(arg('--root', path.join(BASE, '..', '..')));
const OUT = path.resolve(arg('--out', path.join(BASE, 'out', 'continuity')));
const UPDATE = process.argv.includes('--update-lock');
fs.mkdirSync(OUT, { recursive: true });

// ---- headless stubs: a 2D canvas that draws nothing (textures are not part of the geometry fingerprint)
const ctx = new Proxy({}, { get: (t, k) => (k === 'createLinearGradient' || k === 'createRadialGradient' || k === 'createPattern') ? () => ({ addColorStop() {} }) : (k === 'measureText' ? () => ({ width: 10 }) : (k === 'getImageData' ? (x, y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) : (typeof k === 'string' ? (t[k] ?? (() => {})) : undefined))), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.document = { createElement: () => ({ width: 1, height: 1, getContext: () => ctx, style: {} }) };
globalThis.window = globalThis; globalThis.self = globalThis;
globalThis.Request = class { constructor(u) { this.url = u; } }; globalThis.fetch = () => Promise.reject(new Error('no network'));
const warn0 = console.warn; console.warn = () => {};

const THREE = await import(path.join(BASE, 'node_modules/three/build/three.module.js'));
const W_ = await import(path.join(BASE, 'web/lib/world.js'));
const LOC = await import(path.join(BASE, 'web/lib/location.js'));
const CH = await import(path.join(BASE, 'web/lib/characters.js'));
const FP = await import(path.join(BASE, 'web/lib/fingerprint.js'));

const rd = p => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8'));
const W = W_.loadWorld(rd, d => fs.readdirSync(path.join(ROOT, d)));
const manifest = JSON.parse(fs.readFileSync(path.join(BASE, 'assets.json'), 'utf8'));
const errors = [], warnings = [], notes = [];
const E = m => errors.push(m), Wn = m => warnings.push(m);

// ---------------------------------------------------------------- 1. world records
const CHAR_REQ = ['id', 'name', 'gender', 'voice', 'body', 'clothes', 'hair', 'face', 'default_expression', 'shading', 'outline'];
const BODY_REQ = ['build', 'R', 'headY', 'neckY', 'shY', 'shX', 'hipY', 'hipX', 'arm', 'leg', 'sleeve', 'legR', 'hand'];
for (const [id, c] of Object.entries(W.characters)) {
  for (const k of CHAR_REQ) if (c[k] === undefined) E(`character ${id}: missing "${k}"`);
  for (const k of BODY_REQ) if (c.body?.[k] === undefined) E(`character ${id}: body missing "${k}"`);
  if (!['male', 'female', 'nonbinary'].includes(c.gender)) E(`character ${id}: gender must be male / female / nonbinary`);
  if (!c.voice?.voice_id) E(`character ${id}: voice.voice_id missing`);
  if (!['boy', 'man', 'woman', 'grandma'].includes(c.body?.build)) E(`character ${id}: body.build must be boy/man/woman/grandma`);
}
const ZERO = 1e-6;
for (const [lid, loc] of Object.entries(W.locations)) {
  const zones = loc.zones || {};
  for (const [aid, a] of Object.entries(loc.areas || {})) {
    if (!loc.lighting?.[a.lighting]) E(`${lid}: area ${aid} uses unknown lighting preset "${a.lighting}"`);
    if (a.kind === 'interior') { if (!loc.rooms?.[a.room]) E(`${lid}: area ${aid} room "${a.room}" missing`); for (const r of a.with || []) if (!loc.rooms?.[r]) E(`${lid}: area ${aid} with-room "${r}" missing`); }
  }
  for (const [pid, p] of Object.entries(loc.lighting || {})) { if (p.sun?.dir) E(`${lid}: lighting ${pid} must not set sun.dir (the sun comes from world_map time_of_day)`); if (p.sun && p.sun.color && p.sun.color.toLowerCase() !== '#ffffff') E(`${lid}: lighting ${pid}: sun must be neutral white (#ffffff)`); }
  // walls + openings
  const OUTN = { north: [0, -1], south: [0, 1], east: [1, 0], west: [-1, 0] };
  const sideNormal = { z0: [0, -1], z1: [0, 1], x0: [-1, 0], x1: [1, 0] };
  for (const [rid, room] of Object.entries(loc.rooms || {})) {
    if (room.stub) continue;
    const [X0, X1, Z0, Z1] = room.bounds; const rot = room.frame?.rotation_deg || 0;
    const ids = new Set();
    for (const it of room.items || []) { if (ids.has(it.id)) E(`${lid}/${rid}: duplicate item id ${it.id}`); ids.add(it.id); }
    for (const w of room.walls || []) {
      if (w.shared) continue;
      const len = w.side[0] === 'z' ? [X0, X1] : [Z0, Z1];
      const ops = [...(w.openings || [])].sort((a, b) => a.from - b.from);
      ops.forEach((op, i) => {
        const tag = `${lid}/${rid} wall ${w.side} opening ${op.id}`;
        if (op.from < len[0] - ZERO || op.to > len[1] + ZERO) E(`${tag}: runs past the wall (${op.from}..${op.to} not inside ${len[0]}..${len[1]})`);
        if (op.to - op.from < 0.3) E(`${tag}: narrower than 0.3 m`);
        if (op.top > room.height) E(`${tag}: top ${op.top} above the ceiling ${room.height}`);
        if (op.type === 'window' && !(op.sill > 0 && op.sill < op.top)) E(`${tag}: sill must be between floor and top`);
        if (i && op.from < ops[i - 1].to + 0.1) E(`${tag}: overlaps / touches ${ops[i - 1].id}`);
        if (op.type === 'window') {
          if (!w.exterior) E(`${tag}: window on an interior wall`);
          if (!op.view?.zones?.length) E(`${tag}: window has no view zones`);
          // outward normal in the location frame -> compass
          const n0 = sideNormal[w.side]; const r = rot * Math.PI / 180; const n = [Math.cos(r) * n0[0] + Math.sin(r) * n0[1], -Math.sin(r) * n0[0] + Math.cos(r) * n0[1]];
          const comp = Object.entries(OUTN).sort((a, b) => (b[1][0] * n[0] + b[1][1] * n[1]) - (a[1][0] * n[0] + a[1][1] * n[1]))[0][0];
          if (w.exterior !== comp) E(`${tag}: wall marked exterior "${w.exterior}" but it faces ${comp}`);
          if (op.view?.faces && op.view.faces !== comp) E(`${tag}: view.faces "${op.view.faces}" but the window faces ${comp}`);
          // zone centroids must lie outside the wall plane
          const Mr = LOC.roomMatrix(room); const c = (op.from + op.to) / 2;
          const p = w.side === 'z0' ? [c, Z0] : w.side === 'z1' ? [c, Z1] : w.side === 'x0' ? [X0, c] : [X1, c];
          const pv = new THREE.Vector3(p[0], 0, p[1]).applyMatrix4(Mr);
          for (const z of op.view?.zones || []) {
            const zb = zones[z]; if (!zb) { E(`${tag}: view zone "${z}" is not defined`); continue; }
            if (!zb.bounds) continue;
            const zc = [(zb.bounds[0] + zb.bounds[1]) / 2, (zb.bounds[2] + zb.bounds[3]) / 2];
            const side = (zc[0] - pv.x) * n[0] + (zc[1] - pv.z) * n[1];
            if (side <= 0) E(`${tag}: view zone "${z}" lies behind the window (window faces ${comp})`);
          }
        }
        if (op.leads_to && !loc.rooms[op.leads_to]) E(`${tag}: leads_to unknown room ${op.leads_to}`);
      });
    }
  }
  const eids = new Set();
  for (const it of loc.exterior?.items || []) {
    if (eids.has(it.id)) E(`${lid}: duplicate exterior item id ${it.id}`); eids.add(it.id);
    if (!zones[it.zone]) E(`${lid}: item ${it.id} in unknown zone "${it.zone}"`);
    if (it.type === 'slab' && it.pos) E(`${lid}: slab ${it.id} must use b (bounds), not pos`);
  }
}
// world map vs locations
for (const lot of W.world.lots || []) {
  if (lot.location && !lot.stub) {
    const loc = W.locations[lot.location]; if (!loc) { E(`world_map lot ${lot.id}: location ${lot.location} has no file`); continue; }
    const o = loc.world?.origin || [0, 0, 0];
    if (o.some((v, i) => Math.abs(v - lot.origin[i]) > 1e-6) || (loc.world?.rotation_deg || 0) !== (lot.rotation_deg || 0)) E(`world_map lot ${lot.id} origin/rotation differs from ${lot.location}.world`);
  }
  if (lot.stub) notes.push(`lot ${lot.id} (${lot.location || 'no location'}) is a stub: position fixed, no location file yet`);
}
for (const tod of Object.keys(W.world.time_of_day)) {
  const s = W_.sunFor(W.world, tod);
  if (s.elevation_deg <= 0) Wn(`time_of_day ${tod}: sun below the horizon (${s.elevation_deg} deg)`);
}

// ---------------------------------------------------------------- 2. shots
const shotFiles = (arg('--shots', '') || '').split(',').filter(Boolean);
const shots = [];
for (const f of shotFiles) {
  const sf = JSON.parse(fs.readFileSync(path.resolve(ROOT, f), 'utf8'));
  for (const s of sf.shots) {
    const { err, warn } = W_.validateShot(W, s, path.basename(f)); err.forEach(E); warn.forEach(Wn);
    if (!err.length) shots.push({ file: f, shot: s, resolved: W_.resolveShot(W, s) });
  }
}

// ---------------------------------------------------------------- 3. build + fingerprint
const fps = { characters: {}, locations: {} };
for (const [id, rec] of Object.entries(W.characters)) {
  const spec = W_.characterSpec(rec);
  const a = new CH.Character(id, spec, {}); a.pose({});
  const b = new CH.Character(id, spec, {}); b.pose({ lean: 0.2, headYaw: 0.5 });       // a pose must not change the model hash
  const ha = FP.fingerprintCharacter(a), hb = FP.fingerprintCharacter(b);
  if (ha !== hb) E(`character ${id}: fingerprint depends on the pose (${ha} vs ${hb}); the model is not stable`);
  let tris = 0; a.root.traverse(o => { if (o.isMesh) tris += o.geometry.index ? o.geometry.index.count / 3 : o.geometry.attributes.position.count / 3; });
  const box = new THREE.Box3().setFromObject(a.root); const sz = box.getSize(new THREE.Vector3());
  fps.characters[id] = { data: FP.hashString(FP.canonical(rec)), build: ha, triangles: Math.round(tris), height_m: +sz.y.toFixed(3), gender: rec.gender, voice: rec.voice.voice_id };
}
const mapData = { world: W.world, sun: {}, locations: {} };
for (const tod of Object.keys(W.world.time_of_day)) mapData.sun[tod] = W_.sunFor(W.world, tod);
for (const [lid, loc] of Object.entries(W.locations)) {
  const scene = new THREE.Scene();
  const all = await LOC.buildAll(scene, manifest, loc);
  scene.updateMatrixWorld(true);
  const items = FP.fingerprintItems(all.root);
  const parts = { house_shell_and_porch: FP.fingerprintObject(all.shell, true) };
  for (const [rid, g] of Object.entries(all.rooms)) { const kids = g.children.filter(o => !o.userData.itemId); const tmp = new THREE.Group(); const h = []; for (const k of kids) h.push(FP.fingerprintObject(k, true)); parts['room_' + rid + '_structure'] = FP.hashString(h.join(',')); }
  // determinism: a second build must hash the same
  const scene2 = new THREE.Scene(); const all2 = await LOC.buildAll(scene2, manifest, loc); const items2 = FP.fingerprintItems(all2.root);
  for (const k of Object.keys(items)) if (items[k] !== items2[k]) E(`${lid}: item ${k} builds differently twice in a row (non-deterministic)`);
  const whole = FP.hashString(FP.canonical({ items, parts }));
  fps.locations[lid] = { data: FP.hashString(FP.canonical(loc)), build: whole, parts, items };
  // footprints (location frame) for maps + overlap checks
  const fpr = [];
  const box = new THREE.Box3();
  const pushBox = (o, kind, id, extra = {}) => { box.setFromObject(o); if (box.isEmpty()) return; fpr.push({ id, kind, b: [box.min.x, box.max.x, box.min.z, box.max.z].map(v => +v.toFixed(3)), y: [+box.min.y.toFixed(2), +box.max.y.toFixed(2)], ...extra }); };
  for (const o of all.ext.children) { const it = loc.exterior.items.find(i => i.id === o.userData.itemId); pushBox(o, it?.type || '?', o.userData.itemId, { zone: it?.zone, pos: it?.pos }); }
  for (const [rid, g] of Object.entries(all.rooms)) for (const o of g.children) if (o.userData.itemId) { const it = loc.rooms[rid].items.find(i => i.id === o.userData.itemId); pushBox(o, it?.type || '?', o.userData.itemId, { room: rid }); }
  // overlap check: no tree trunk / standing exterior item inside a building footprint (house, bump-outs, neighbour houses, shed)
  const H = loc.house; const buildings = [{ id: 'house', b: H.footprint }];
  for (const room of Object.values(loc.rooms)) if (room.bump_out) { const Mr = LOC.roomMatrix(room); const [x0, x1, z0, z1] = room.bounds; const a = new THREE.Vector3(x0, 0, z0).applyMatrix4(Mr), c = new THREE.Vector3(x1, 0, z1).applyMatrix4(Mr); buildings.push({ id: 'bump-out', b: [Math.min(a.x, c.x), Math.max(a.x, c.x), Math.min(a.z, c.z), Math.max(a.z, c.z)] }); }
  for (const it of loc.exterior.items) if (['neighbour_house', 'shed'].includes(it.type)) { const f = fpr.find(x => x.id === it.id); if (f) buildings.push({ id: it.id, b: f.b }); }
  for (const it of loc.exterior.items) {
    if (!it.pos || ['slab', 'neighbour_house', 'shed', 'cloud', 'far_hill', 'hanging_basket', 'wind_chime', 'hanging_fern', 'porch_flag'].includes(it.type)) continue;
    if (it.zone === 'porch') continue;
    for (const bd of buildings) {
      const [x0, x1, z0, z1] = bd.b; const [x, , z] = it.pos;
      if (x > x0 + 0.05 && x < x1 - 0.05 && z > z0 + 0.05 && z < z1 - 0.05) E(`${lid}: exterior item ${it.id} (${it.type}) stands inside ${bd.id} at (${x}, ${z})`);
    }
  }
  // windows <-> outside: the exterior must draw every room window (derived) and the facade list must not duplicate them
  const ext = LOC.exteriorOpenings(loc);
  mapData.locations[lid] = { id: lid, name: loc.name, frame: loc.frame, world: loc.world, footprints: fpr, buildings, openings: ext, zones: loc.zones, house: { footprint: H.footprint, porch: H.porch, door: H.door },
    rooms: Object.fromEntries(Object.entries(loc.rooms).map(([rid, r]) => { const Mr = LOC.roomMatrix(r); const [x0, x1, z0, z1] = r.bounds; const cs = [[x0, z0], [x1, z0], [x1, z1], [x0, z1]].map(([x, z]) => { const v = new THREE.Vector3(x, 0, z).applyMatrix4(Mr); return [+v.x.toFixed(3), +v.z.toFixed(3)]; });
      const walls = (r.walls || []).map(w => ({ side: w.side, exterior: w.exterior || null, openings: (w.openings || []).map(op => { const ends = w.side[0] === 'z' ? [[op.from, w.side === 'z0' ? z0 : z1], [op.to, w.side === 'z0' ? z0 : z1]] : [[w.side === 'x0' ? x0 : x1, op.from], [w.side === 'x0' ? x0 : x1, op.to]]; return { id: op.id, type: op.type, view: op.view || null, ends: ends.map(([x, z]) => { const v = new THREE.Vector3(x, 0, z).applyMatrix4(Mr); return [+v.x.toFixed(3), +v.z.toFixed(3)]; }) }; }) }));
      return [rid, { name: r.name, stub: !!r.stub, corners: cs, walls, floor_y: +Mr.elements[13].toFixed(3) }]; })),
    cameras: [], cast: [] };
}
// cameras + cast from the shots, in location frame
for (const { file, shot, resolved } of shots) {
  const loc = W.locations[shot.location]; const md = mapData.locations[shot.location];
  const toL = p => W_.areaToLocation(p, loc, shot.area);
  md.cameras.push({ shot: shot.id, area: shot.area, file, pos: toL(shot.camera.pos), target: toL(shot.camera.target), fov: shot.camera.fov, aspect: (shot.size?.[0] ?? 1080) / (shot.size?.[1] ?? 1920), sun: resolved.sun });
  for (const c of resolved.cast) md.cast.push({ shot: shot.id, id: c.id, pos: toL(c.pos), rot_deg: c.rotY });
}

// ---------------------------------------------------------------- 4. compare with the lock
const lockPath = path.join(ROOT, 'world', 'fingerprints.lock.json');
const lock = fs.existsSync(lockPath) ? JSON.parse(fs.readFileSync(lockPath, 'utf8')) : null;
const changes = [];
if (lock) {
  for (const [id, f] of Object.entries(fps.characters)) {
    const l = lock.characters?.[id]; if (!l) { changes.push({ kind: 'character', id, change: 'NEW' }); continue; }
    if (l.build !== f.build) changes.push({ kind: 'character', id, change: 'MODEL CHANGED', was: l.build, now: f.build });
    else if (l.data !== f.data) changes.push({ kind: 'character', id, change: 'record changed, model identical (e.g. voice / notes / face texture params)', was: l.data, now: f.data });
  }
  for (const id of Object.keys(lock.characters || {})) if (!fps.characters[id]) changes.push({ kind: 'character', id, change: 'REMOVED' });
  for (const [lid, f] of Object.entries(fps.locations)) {
    const l = lock.locations?.[lid]; if (!l) { changes.push({ kind: 'location', id: lid, change: 'NEW' }); continue; }
    for (const [k, h] of Object.entries(f.parts)) if (l.parts?.[k] !== h) changes.push({ kind: 'location part', id: `${lid}/${k}`, change: l.parts?.[k] ? 'CHANGED' : 'NEW' });
    for (const [k, h] of Object.entries(f.items)) if (l.items?.[k] !== h) changes.push({ kind: 'location item', id: `${lid}/${k}`, change: l.items?.[k] ? 'CHANGED' : 'NEW' });
    for (const k of Object.keys(l.items || {})) if (!f.items[k]) changes.push({ kind: 'location item', id: `${lid}/${k}`, change: 'REMOVED' });
    if (l.data !== f.data && !changes.some(c => c.id.startsWith(lid))) changes.push({ kind: 'location', id: lid, change: 'record changed, every build identical (notes / lighting / zones)' });
  }
} else notes.push('no fingerprints.lock.json yet: this run creates the baseline');
const modelChanges = changes.filter(c => /CHANGED|NEW|REMOVED/.test(c.change) && !/identical/.test(c.change));
if (UPDATE || !lock) {
  fs.writeFileSync(lockPath, JSON.stringify({ note: 'continuity baseline written by engines/threejs/tools/continuity.mjs --update-lock. A change here must be intentional (review the diff).', characters: Object.fromEntries(Object.entries(fps.characters).map(([k, v]) => [k, { data: v.data, build: v.build }])), locations: Object.fromEntries(Object.entries(fps.locations).map(([k, v]) => [k, { data: v.data, build: v.build, parts: v.parts, items: v.items }])) }, null, 1) + '\n');
  notes.push(`lock written: ${lockPath}`);
}

const report = { generated: new Date().toISOString(), root: ROOT, shots: shots.map(s => ({ file: s.file, id: s.shot.id, location: s.shot.location, area: s.shot.area, time_of_day: s.resolved.sun.time_of_day, sun: s.resolved.sun, cast: s.resolved.cast.map(c => c.id) })),
  errors, warnings, notes, changes, fingerprints: { characters: fps.characters, locations: Object.fromEntries(Object.entries(fps.locations).map(([k, v]) => [k, { data: v.data, build: v.build, parts: v.parts, n_items: Object.keys(v.items).length }])) } };
fs.writeFileSync(path.join(OUT, 'continuity_report.json'), JSON.stringify(report, null, 1));
fs.writeFileSync(path.join(OUT, 'map_data.json'), JSON.stringify(mapData));
fs.writeFileSync(path.join(OUT, 'fingerprints_full.json'), JSON.stringify(fps, null, 1));
console.warn = warn0;
const line = s => console.log(s);
line(`continuity: ${Object.keys(W.characters).length} characters, ${Object.keys(W.locations).length} locations, ${shots.length} shots`);
for (const [id, f] of Object.entries(fps.characters)) line(`  character ${id.padEnd(13)} model ${f.build}  record ${f.data}  ${f.triangles} tris, ${f.height_m} m`);
for (const [id, f] of Object.entries(fps.locations)) line(`  location  ${id.padEnd(13)} build ${f.build}  record ${f.data}  ${Object.keys(f.items).length} items`);
for (const n of notes) line('  note: ' + n);
for (const w of warnings) line('  WARNING: ' + w);
for (const c of changes) line(`  ${/identical/.test(c.change) ? 'info' : 'CHANGE'}: ${c.kind} ${c.id}: ${c.change}`);
for (const e of errors) line('  ERROR: ' + e);
const fail = errors.length || (lock && !UPDATE && modelChanges.length);
line(fail ? `continuity FAILED: ${errors.length} errors, ${modelChanges.length} unexpected model changes` : 'continuity OK');
if (process.env.GITHUB_ACTIONS) { for (const e of errors) console.log(`::error title=continuity::${e}`); for (const c of modelChanges) console.log(`::warning title=continuity change::${c.kind} ${c.id}: ${c.change}`); }
process.exit(fail ? 1 : 0);
