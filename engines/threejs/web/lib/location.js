// Data-driven location builder (continuity system). Every position, size, colour and rotation comes from a location
// record in world/locations/<id>.json; this file only knows HOW to build each item type, never WHERE things are.
// A location is built in its own frame (metres, +Y up; for max_house: origin = front-centre of the house foundation at
// lawn level, +X east, +Z south toward the street). Rooms carry their own local frame (origin + rotation inside the
// location), so their item coordinates stay short and readable. An area (what a shot stands in: "porch", "kitchen")
// names what to build and which lighting preset to use; the area frame becomes the scene origin for the shot.
// Deterministic: same record -> byte-identical geometry (seeded rng only, no clock, no Math.random).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { box, worldUV } from './look.js';
import { place } from './models.js';
import * as K from './stylize.js';
import * as P3 from './props3.js';

const RB = { RoundedBoxGeometry };
const rbox = (mat, w, h, d, x, y, z, r = 0.01, o = {}) => box(mat, w, h, d, x, y, z, { ...o, round: r, ...RB });
const bb = (mat, x0, x1, y0, y1, z0, z1, o = {}) => box(mat, x1 - x0, y1 - y0, z1 - z0, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, o);
const D2R = Math.PI / 180;
const shadowAll = (o, cast = true, recv = true) => { o.traverse(m => { if (m.isMesh) { m.castShadow = cast; m.receiveShadow = recv; } }); return o; };

// ---------------------------------------------------------------- palette: named materials from data
// entry: "#hex" | { base, tex: [name, ...args], scale, rough, metal, rot_deg, emissive, ei, glass: true, checker: [a, b, nx, ny] }
export function palette(P) {
  const M = {};
  for (const [k, e] of Object.entries(P || {})) {
    if (typeof e === 'string') { M[k] = K.mat(e); continue; }
    if (e.glass) { M[k] = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(e.base ?? '#9cc9e6'), roughness: 0.08, metalness: 0.0, envMapIntensity: 1.4, clearcoat: 1, clearcoatRoughness: 0.03, emissive: new THREE.Color(e.emissive ?? '#2a4a66'), emissiveIntensity: e.ei ?? 0.25 }); continue; }
    let map = null;
    if (e.checker) map = P3.checkerTex(...e.checker);
    else if (e.tex) { const [name, ...args] = e.tex; map = K.tex[name](...args); }
    M[k] = K.mat(e.base ?? '#ffffff', { map, scale: e.scale, rough: e.rough, metal: e.metal, rot: e.rot_deg != null ? e.rot_deg * D2R : undefined, emissive: e.emissive, ei: e.ei, side: e.double ? THREE.DoubleSide : undefined });
  }
  return M;
}
const matOf = (M, v) => (typeof v === 'string' && M[v]) ? M[v] : K.mat(v || '#ff00ff');

// ---------------------------------------------------------------- frames
export function roomMatrix(room) {
  const o = room.frame?.origin || [0, 0, 0]; const r = (room.frame?.rotation_deg || 0) * D2R;
  return new THREE.Matrix4().compose(new THREE.Vector3(...o), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), r), new THREE.Vector3(1, 1, 1));
}
export function areaMatrix(loc, areaId) {
  const a = loc.areas[areaId]; if (!a) throw new Error(`location ${loc.id} has no area ${areaId}`);
  return a.room ? roomMatrix(loc.rooms[a.room]) : new THREE.Matrix4();
}

// ---------------------------------------------------------------- facade window (on a solid exterior wall, facing +Z locally)
function facadeWindow(g, M, x, y0, w, h, zf, o = {}) {
  const t = 0.1;
  g.add(bb(M.glass, x - w / 2, x + w / 2, y0, y0 + h, zf - 0.03, zf - 0.01, { cast: false }));
  if (o.curtains) {
    for (const s of [-1, 1]) { const c = K.curtain(w * 0.32, h * 0.95, { color: o.curtains }); c.userData.prop = null; c.position.set(x + s * w * 0.34, y0 + h * 0.98, zf - 0.06); g.add(c); }
    g.add(bb(M.inside, x - w / 2, x + w / 2, y0, y0 + h, zf - 0.6, zf - 0.55, { cast: false }));
  }
  g.add(bb(M.trim, x - w / 2 - t, x - w / 2, y0 - 0.02, y0 + h + t, zf, zf + 0.07));
  g.add(bb(M.trim, x + w / 2, x + w / 2 + t, y0 - 0.02, y0 + h + t, zf, zf + 0.07));
  g.add(bb(M.trim, x - w / 2 - t - 0.05, x + w / 2 + t + 0.05, y0 + h, y0 + h + t + 0.03, zf, zf + 0.1));
  g.add(bb(M.trim, x - w / 2 - t - 0.06, x + w / 2 + t + 0.06, y0 - 0.07, y0, zf, zf + 0.14));
  const m = 0.025;
  g.add(bb(M.trim, x - w / 2, x + w / 2, y0 + h / 2 - 0.03, y0 + h / 2 + 0.03, zf - 0.01, zf + 0.04));
  for (const fx of [-1 / 6, 1 / 6]) g.add(bb(M.trim, x + fx * w - m / 2, x + fx * w + m / 2, y0, y0 + h, zf - 0.01, zf + 0.03, { cast: false }));
  for (const fy of [0.25, 0.75]) g.add(bb(M.trim, x - w / 2, x + w / 2, y0 + fy * h - m / 2, y0 + fy * h + m / 2, zf - 0.01, zf + 0.03, { cast: false }));
  if (o.shutters) for (const s of [-1, 1]) {
    const cx = x + s * (w / 2 + t + 0.04 + w * 0.22);
    g.add(rbox(M.shutter, w * 0.42, h + 0.08, 0.04, cx, y0 + h / 2, zf + 0.025, 0.01));
    for (let i = 0; i < 7; i++) g.add(bb(M.shutterDark, cx - w * 0.17, cx + w * 0.17, y0 + 0.08 + i * (h - 0.1) / 7, y0 + 0.1 + i * (h - 0.1) / 7, zf + 0.045, zf + 0.055, { cast: false }));
  }
  if (o.box) {
    g.add(K.tag(bb(M.box, x - w / 2 - 0.08, x + w / 2 + 0.08, y0 - 0.32, y0 - 0.08, zf + 0.02, zf + 0.26), 'flower box'));
    const fb = K.flowerBed(o.seed ?? 3, w + 0.1, 0.2, { n: 34, h: 0.2, size: 0.03 }); fb.userData.prop = null; fb.position.set(x, y0 - 0.1, zf + 0.14); g.add(fb);
    const tr = K.bush(o.seed ?? 3, { r: 0.12, n: 5, color: '#3f9a35' }); tr.userData.prop = null; tr.scale.set(w * 3.5, 0.8, 1); tr.position.set(x, y0 - 0.14, zf + 0.15); g.add(tr);
  }
}
// facing -> Y rotation that turns local +Z into that compass side of the location (south = +Z, north = -Z, east = +X, west = -X)
const FACING_ROT = { south: 0, east: Math.PI / 2, north: Math.PI, west: -Math.PI / 2 };

// every window/door on the house exterior: the facade list plus every exterior-wall opening of every room, so a window
// that exists inside a room is ALWAYS also drawn on the outside (and vice versa)
export function exteriorOpenings(loc) {
  const out = [];
  for (const [side, list] of Object.entries(loc.house.facades || {})) for (const o of list) out.push({ ...o, facing: side, source: 'facade' });
  for (const [rid, room] of Object.entries(loc.rooms || {})) {
    if (!room.walls) continue;
    const Mr = roomMatrix(room);
    for (const w of room.walls) {
      if (!w.exterior) continue;
      for (const op of w.openings || []) {
        if (op.type !== 'window') continue;
        // centre of the opening on the wall's outer face, in the location frame
        const [x0, x1, z0, z1] = room.bounds; const T = (room.wall_t ?? 0.15);
        const c = (op.from + op.to) / 2;
        const p = w.side === 'z0' ? new THREE.Vector3(c, 0, z0 - T) : w.side === 'z1' ? new THREE.Vector3(c, 0, z1 + T) : w.side === 'x0' ? new THREE.Vector3(x0 - T, 0, c) : new THREE.Vector3(x1 + T, 0, c);
        p.applyMatrix4(Mr);
        const along = (w.side[0] === 'z') ? p.x : p.z;
        const floorY = Mr.elements[13];
        out.push({ id: op.id, type: 'window', facing: w.exterior, along, at: [p.x, p.z], width: op.to - op.from, sill: floorY + op.sill, height: op.top - op.sill, room: rid, curtains: op.curtains?.color ?? null, source: `room ${rid}` });
      }
    }
  }
  return out;
}

// ---------------------------------------------------------------- house shell (exterior) + porch
function buildShell(g, loc, M) {
  const H = loc.house; const [hx0, hx1, hz0, hz1] = H.footprint; const W = (hx1 - hx0) / 2, D = hz1 - hz0; const H0 = H.foundation_h, H1 = H.eave_h;
  const cx = (hx0 + hx1) / 2;
  const s = new THREE.Group(); s.position.set(cx, 0, hz1); g.add(s);            // shell local: front-centre, house spans z -D..0
  s.add(bb(M.found, -W, W, 0, H0, -D, 0));
  s.add(bb(M.siding, -W, W, H0, H1, -D, 0));
  for (const sx of [-1, 1]) s.add(bb(M.trim, sx * W - 0.09, sx * W + 0.09, H0, H1, -0.09, 0.07));
  s.add(bb(M.trim, -W - 0.05, W + 0.05, H1 - 0.2, H1, -0.05, 0.08));
  const pitch = H.roof.pitch_deg * D2R, oh = H.roof.overhang, run = D / 2 + oh, len = run / Math.cos(pitch);
  const ridgeY = H1 + (D / 2) * Math.tan(pitch) + 0.12;
  for (const sg of [1, -1]) {
    const slab = box(M.roof, 2 * W + 0.9, 0.14, len, 0, 0, 0); slab.rotation.x = sg * pitch;
    slab.position.set(0, ridgeY - (run / 2) * Math.tan(pitch), -D / 2 + sg * run / 2); s.add(slab);
    const fascia = bb(M.trim, -W - 0.45, W + 0.45, 0, 0.22, 0, 0.06); fascia.position.set(0, ridgeY - run * Math.tan(pitch) - 0.14, -D / 2 + sg * (run + 0.03)); s.add(fascia);
  }
  s.add(bb(M.trim, -W - 0.45, W + 0.45, ridgeY - 0.02, ridgeY + 0.12, -D / 2 - 0.12, -D / 2 + 0.12));
  for (const sx of [-1, 1]) {
    const sh = new THREE.Shape(); sh.moveTo(-D / 2, 0); sh.lineTo(D / 2, 0); sh.lineTo(0, ridgeY - H1 - 0.1); sh.closePath();
    const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.1, bevelEnabled: false }); geo.rotateY(Math.PI / 2); geo.translate(sx * W - 0.05, H1, -D / 2);
    worldUV(geo, 1.1); const m = new THREE.Mesh(geo, M.siding); m.castShadow = m.receiveShadow = true; s.add(m);
  }
  if (H.dormer) {
    const { x: dx, w: dw, z0: dz0, z1: dz1, sill_above_eave, h: dh } = H.dormer; const dy0 = H1 + sill_above_eave, dy1 = dy0 + dh;
    s.add(bb(M.siding, dx - dw / 2, dx + dw / 2, H1 - 0.2, dy1, dz0 - 1.5, dz1));
    facadeWindow(s, M, dx, dy0 - 0.1, H.dormer.window[0], H.dormer.window[1], dz1, { curtains: H.dormer.curtains });
    for (const sg of [1, -1]) { const sl = box(M.roof, 1.62, 0.1, 2.3, 0, 0, 0); sl.rotation.z = -sg * 0.62; sl.position.set(dx + sg * 0.63, dy1 + 0.44, dz0 + 0.65); s.add(sl); }
    { const sh = new THREE.Shape(); sh.moveTo(-dw / 2, 0); sh.lineTo(dw / 2, 0); sh.lineTo(0, 0.8); sh.closePath(); const tg = new THREE.ExtrudeGeometry(sh, { depth: 0.08, bevelEnabled: false }); tg.translate(dx, dy1, dz1 - 0.1); worldUV(tg, 1.1); const tm = new THREE.Mesh(tg, M.siding); tm.castShadow = tm.receiveShadow = true; s.add(tm); }
    s.add(bb(M.trim, dx - 1.25, dx + 1.25, dy1 - 0.05, dy1 + 0.08, dz1, dz1 + 0.06));
  }
  if (H.chimney) { const [x0, x1, z0, z1] = H.chimney.b; s.add(bb(M.found, x0 - cx, x1 - cx, 3.0, ridgeY + 1.0, z0 - hz1, z1 - hz1)); s.add(bb(M.trim, x0 - cx - 0.08, x1 - cx + 0.08, ridgeY + 1.0, ridgeY + 1.12, z0 - hz1 - 0.08, z1 - hz1 + 0.08)); }
  // windows on every facade (facade list + room exterior openings)
  for (const op of exteriorOpenings(loc)) {
    if (op.type !== 'window') continue;
    const f = new THREE.Group(); f.rotation.y = FACING_ROT[op.facing];
    // local frame of that facade: x along the wall (left to right seen from outside), z = 0 on the wall face
    let lx, zf;
    const fac = op.source === 'facade'; const u = fac ? op.x : op.along;   // facade entries: x = location x (south/north) or location z (east/west)
    if (op.facing === 'south') { lx = u; f.position.set(0, 0, fac ? hz1 : op.at[1]); }
    else if (op.facing === 'north') { lx = -u; f.position.set(0, 0, fac ? hz0 : op.at[1]); }
    else if (op.facing === 'east') { lx = -u; f.position.set(fac ? hx1 : op.at[0], 0, 0); }
    else { lx = u; f.position.set(fac ? hx0 : op.at[0], 0, 0); }
    const y0 = op.source === 'facade' ? op.sill : op.sill, w = op.width, h = op.height;
    facadeWindow(f, M, lx, y0, w, h, 0, { shutters: op.shutters, curtains: op.curtains, box: op.flower_box, seed: op.seed });
    f.userData.opening = op.id; g.add(f);
  }
  // front door (south facade)
  const door = H.door; if (door) {
    const dW = door.w, dH = door.h, x = door.x; const d = new THREE.Group(); d.position.set(x, 0, hz1); g.add(d);
    d.add(bb(M.door, -dW / 2, dW / 2, H0, H0 + dH, -0.02, 0.05));
    for (const [px, py, ph] of [[-0.2, 0.3, 0.6], [0.2, 0.3, 0.6]]) d.add(rbox(M.door, 0.32, ph, 0.03, px, H0 + py + ph / 2, 0.065, 0.01));
    d.add(bb(M.glass, -0.38, 0.38, H0 + 1.25, H0 + 1.95, 0.05, 0.06, { cast: false }));
    for (const fx of [-0.13, 0.13]) d.add(bb(M.trim, fx - 0.012, fx + 0.012, H0 + 1.25, H0 + 1.95, 0.055, 0.075));
    d.add(bb(M.trim, -dW / 2 - 0.14, -dW / 2, H0, H0 + dH + 0.14, 0, 0.08));
    d.add(bb(M.trim, dW / 2, dW / 2 + 0.14, H0, H0 + dH + 0.14, 0, 0.08));
    d.add(bb(M.trim, -dW / 2 - 0.22, dW / 2 + 0.22, H0 + dH + 0.1, H0 + dH + 0.26, 0, 0.11));
    const knob = new THREE.Mesh(new THREE.SphereGeometry(0.035, 16, 12), M.brass); knob.position.set(0.37, H0 + 1.0, 0.1); d.add(knob);
    if (door.wreath) { const wreath = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.055, 10, 24), K.mat('#ffffff', { map: K.tex.leaves('#3f8f2f', 61, '#f2c84b'), rough: 0.8 })); wreath.position.set(0, H0 + 1.62, 0.12); wreath.castShadow = true; d.add(K.tag(wreath, 'wreath')); }
    for (const sx of (door.lanterns ? [-1, 1] : [])) {
      const lan = new THREE.Group(); lan.position.set(sx * 0.85, H0 + 1.7, 0.12);
      lan.add(rbox(M.black, 0.17, 0.32, 0.17, 0, 0, 0.04, 0.012));
      lan.add(bb(K.mat('#fff1c8', { emissive: '#ffe2a0', ei: 1.4 }), -0.065, 0.065, -0.11, 0.11, 0.12, 0.13, { cast: false }));
      d.add(K.tag(lan, 'lantern'));
    }
    if (door.house_number) d.add(K.tag(rbox(M.brass, 0.36, 0.11, 0.02, -0.9, H0 + 2.3, 0.03, 0.01), 'house number'));
  }
  // bump-outs (rooms that stick out of the main box, e.g. the mudroom): siding box + shed roof
  for (const room of Object.values(loc.rooms || {})) {
    if (!room.bump_out) continue;
    const Mr = roomMatrix(room); const [x0, x1, z0, z1] = room.bounds; const T = room.wall_t ?? 0.1;
    const a = new THREE.Vector3(x0 - T, 0, z0 - T).applyMatrix4(Mr), b = new THREE.Vector3(x1 + T, 0, z1).applyMatrix4(Mr);
    const bx0 = Math.min(a.x, b.x), bx1 = Math.max(a.x, b.x), bz0 = Math.min(a.z, b.z), bz1 = Math.max(a.z, b.z);
    const top = Mr.elements[13] + room.height + 0.15;
    g.add(bb(M.found, bx0, bx1, 0, H0, bz0, bz1)); g.add(bb(M.siding, bx0, bx1, H0, top, bz0, bz1));
    const rf = box(M.roof, bx1 - bx0 + 0.4, 0.12, bz1 - bz0 + 0.5, 0, 0, 0); rf.rotation.x = -0.32; rf.position.set((bx0 + bx1) / 2, top + 0.2, (bz0 + bz1) / 2 - 0.1); g.add(rf);
  }
  return { ridgeY };
}

function buildPorch(g, loc, M) {
  const P = loc.house.porch; const hz1 = loc.house.footprint[3];
  const PX = P.half_w, PZ = P.depth, PY = loc.house.foundation_h, roofBack = P.roof_back_h, roofFront = P.roof_front_h;
  const p = new THREE.Group(); p.position.set(P.x ?? 0, 0, hz1); g.add(p);
  p.add(bb(M.deck, -PX, PX, PY - 0.08, PY, 0, PZ));
  p.add(bb(M.found, -PX - 0.03, PX + 0.03, 0.0, PY - 0.06, PZ - 0.1, PZ + 0.02));
  const pr = box(M.roof, 2 * PX + 0.6, 0.12, Math.hypot(PZ + 0.45, roofBack - roofFront), 0, 0, 0);
  pr.rotation.x = Math.atan2(roofBack - roofFront, PZ + 0.45); pr.position.set(0, (roofBack + roofFront) / 2 + 0.14, (PZ + 0.45) / 2 - 0.05); p.add(pr);
  const ceil = bb(M.porchCeil, -PX, PX, 0, 0.03, 0, PZ); ceil.position.y = roofFront - 0.05; p.add(ceil);
  p.add(bb(M.trim, -PX - 0.12, PX + 0.12, roofFront - 0.24, roofFront + 0.03, PZ - 0.16, PZ + 0.12));
  const colX = P.columns_x;
  for (const x of colX) {
    p.add(bb(M.trim, x - 0.11, x + 0.11, PY, roofFront - 0.22, PZ - 0.22, PZ));
    p.add(bb(M.trim, x - 0.15, x + 0.15, PY, PY + 0.24, PZ - 0.26, PZ + 0.04));
    p.add(bb(M.trim, x - 0.15, x + 0.15, roofFront - 0.34, roofFront - 0.22, PZ - 0.26, PZ + 0.04));
  }
  const balGeo = new THREE.BoxGeometry(0.05, 0.74, 0.05);
  const bal = new THREE.InstancedMesh(balGeo, M.trim, 120); let bi = 0; const mtx = new THREE.Matrix4();
  for (const [a, b] of [[colX[0], colX[1]], [colX[2], colX[3]]]) {
    p.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.84, PY + 0.92, PZ - 0.15, PZ - 0.03));
    p.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.06, PY + 0.12, PZ - 0.14, PZ - 0.04));
    for (let x = a + 0.22; x < b - 0.15; x += 0.14) { mtx.makeTranslation(x, PY + 0.47, PZ - 0.09); bal.setMatrixAt(bi++, mtx); }
  }
  for (const sx of [-1, 1]) { p.add(bb(M.trim, sx * PX - 0.045, sx * PX + 0.045, PY + 0.84, PY + 0.92, 0.1, PZ - 0.1)); for (let z = 0.25; z < PZ - 0.2; z += 0.14) { mtx.makeTranslation(sx * (PX - 0.05), PY + 0.47, z); bal.setMatrixAt(bi++, mtx); } }
  bal.count = bi; bal.castShadow = bal.receiveShadow = true; p.add(bal);
  for (let i = 0; i < P.steps; i++) p.add(bb(M.deck, -P.step_half_w, P.step_half_w, 0, PY - i * PY / P.steps, PZ + i * 0.32, PZ + (i + 1) * 0.32 + 0.02));
}

// ---------------------------------------------------------------- item types (exterior + interior share one registry)
// every builder gets (item, M, ctx) and returns an Object3D in the item's own frame (placed at item.pos, item.rot_deg),
// or null when it adds its geometry in absolute coordinates of the parent frame (slab, fence by endpoints, ...).
const T = {};
T.slab = (it, M) => { const m = bb(matOf(M, it.mat), ...it.b, { cast: it.cast !== false }); if (it.repeat) { const t = m.material.map; if (t) t.repeat.set(...it.repeat); } if (it.tag) K.tag(m, it.tag); return m; };
T.rbox = (it, M) => { const m = rbox(matOf(M, it.mat), ...it.size, 0, 0, 0, it.r ?? 0.01); if (it.tag) K.tag(m, it.tag); return m; };
T.stepping_stones = (it) => K.steppingStones(it.seed, it.pts, { n: it.n, across: it.across, size: it.size });
T.tree = (it) => { const o = { ...it.opts, castShadow: it.cast_shadow ?? true }; const t = K.tree(it.seed, o); if (it.untagged) t.userData.prop = null; return t; };
T.tree_line = (it) => K.treeLine(it.seed, it.rows.map(r => r.gaps ? { ...r, skip: (x) => r.gaps.some(([a, b]) => x >= a && x <= b) } : r));   // gaps: x ranges left open (data cannot hold functions)
T.hills = (it) => K.hills(it.seed, { x: it.x, layers: it.layers });
T.cloud = (it) => K.cloud(it.seed, it.size);
T.bush = (it) => K.bush(it.seed, it.opts);
T.flower_bed = (it) => K.flowerBed(it.seed, it.w, it.d, it.opts || {});
T.grass_clumps = (it) => K.grassClumps(it.seed, it.x0, it.x1, it.z0, it.z1, it.n, it.opts || {});
T.lawn_flowers = (it) => K.lawnFlowers(it.seed, it.x0, it.x1, it.z0, it.z1, it.n);
T.potted_plant = (it) => K.pottedPlant(it.seed, it.opts);
T.picket_fence = (it) => {                  // runs from point a to point b (location frame), pickets every 16 cm
  const [ax, az] = it.a, [bx, bz] = it.b; const len = Math.hypot(bx - ax, bz - az);
  const f = K.picketFence(0, len, 0, { h: it.h, gap: it.gap, color: it.color }); const g = new THREE.Group(); g.add(f);
  g.position.set(ax, it.y ?? 0, az); g.rotation.y = -Math.atan2(bz - az, bx - ax); return g;
};
T.model = async (it, M, ctx) => { const g = new THREE.Group(); g.userData.fpModel = it.model + '@' + (ctx.manifest.models?.[it.model]?.id || '?'); await place(g, ctx.manifest, it.model, { pos: [0, 0, 0], rotY: 0, tag: it.tag, sat: it.sat, tint: it.tint }); return g; };
T.cushion = (it) => K.tag(rbox(K.mat('#ffffff', { map: K.tex.gingham(it.color) }), 0.42, 0.07, 0.4, 0, 0, 0, 0.03), 'cushion');
T.door_mat = (it) => K.tag(bb(K.mat('#ffffff', { map: K.tex.stripes(it.colors, 6, true) }), -it.w / 2, it.w / 2, 0, 0.02, -it.d / 2, it.d / 2, { cast: false }), 'door mat');
T.hanging_fern = (it, M) => { const g = new THREE.Group(); const hp = K.pottedPlant(it.seed, it.opts); g.add(hp); g.add(K.tag(bb(M.black, -0.006, 0.006, 0.17, it.hook_len + 0.17, -0.006, 0.006, { cast: false }), 'hook')); return g; };
T.fg_bed = (it) => { const g = new THREE.Group(); const fb = K.flowerBed(it.seed, it.w, it.d, { n: Math.round(it.w * it.d * 140), h: 0.42, size: 0.04 }); g.add(fb); const bu = K.bush(it.seed, { r: 0.35, n: 3, flowers: '#f07fb2' }); bu.position.set(it.w * 0.25, 0, -it.d * 0.2); g.add(bu); return g; };
T.porch_bed = (it, M) => {                  // mulch strip + flower bed + 3 shrubs, x0..x1 along the porch front
  const g = new THREE.Group(); const { x0, x1, z0 } = it;
  g.add(bb(M.mulch, x0, x1, 0, 0.05, z0, z0 + 1.03, { cast: false }));
  const fb = K.flowerBed(it.seed, x1 - x0, 0.45, { n: 90, h: 0.32 }); fb.position.set((x0 + x1) / 2, 0.04, z0 + 0.78); g.add(fb);
  for (let i = 0; i < 3; i++) { const x = x0 + 0.5 + i * (x1 - x0 - 1) / 2; const b = K.bush(Math.round(x * 13 + 50), { r: 0.5, n: 4, color: '#3c8f3a', flowers: i === 1 ? '#7f8ff0' : (i ? '#f07fb2' : null) }); b.position.set(x, 0.03, z0 + 0.36); g.add(b); }
  return g;
};
T.mailbox = (it) => {
  const mb = new THREE.Group();
  mb.add(bb(K.mat('#7a4a28'), -0.05, 0.05, 0, 1.05, -0.05, 0.05));
  mb.add(bb(K.mat('#7a4a28'), -0.07, 0.07, 0.98, 1.04, -0.32, 0.14));
  const body = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.18, 0.52, 3, 0.02), K.mat(it.color, { rough: 0.4 })); body.position.set(0, 1.13, -0.1); body.castShadow = true; mb.add(body);
  const top = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.52, 24, 1, false, -Math.PI / 2, Math.PI), K.mat(it.color, { rough: 0.4 })); top.rotation.x = Math.PI / 2; top.position.set(0, 1.22, -0.1); top.castShadow = true; mb.add(top);
  mb.add(bb(K.mat('#d8342b'), 0.11, 0.125, 1.1, 1.38, -0.2, -0.16)); mb.add(bb(K.mat('#d8342b'), 0.11, 0.125, 1.32, 1.38, -0.2, -0.06));
  const fb = K.flowerBed(93, 0.6, 0.6, { n: 40, h: 0.35, palette: ['#f5c242', '#ff8a3d', '#e8413c'] }); mb.add(fb); fb.userData.prop = null;
  return K.tag(mb, 'mailbox');
};
T.wagon = () => {
  const wg = new THREE.Group();
  wg.add(rbox(K.mat('#d8342b', { rough: 0.35 }), 0.9, 0.18, 0.45, 0, 0.27, 0, 0.02));
  for (const [x, z] of [[-0.32, -0.24], [0.32, -0.24], [-0.32, 0.24], [0.32, 0.24]]) { const wh = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.035, 8, 18), K.mat('#2b2b30')); wh.position.set(x, 0.12, z); wg.add(wh); const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.05, 12), K.mat('#e8e8e8', { metal: 0.6, rough: 0.3 })); hub.rotation.x = Math.PI / 2; hub.position.set(x, 0.12, z); wg.add(hub); }
  const hd = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.7, 8), K.mat('#2b2b30')); hd.position.set(0.7, 0.4, 0); hd.rotation.z = 1.0; wg.add(hd);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.11, 18, 12), K.mat('#ffffff', { map: K.tex.stripes(['#f5c242', '#2f78c8', '#e8413c', '#ffffff'], 4, true) })); ball.position.set(-0.15, 0.47, 0); wg.add(ball);
  return K.tag(wg, 'wagon');
};
T.bird_bath = (it) => {
  const g = new THREE.Group(); const bbth = new THREE.Group();
  bbth.add(new THREE.Mesh(new THREE.LatheGeometry([[0.001, 0], [0.18, 0], [0.12, 0.08], [0.07, 0.3], [0.06, 0.62], [0.12, 0.66], [0.32, 0.7], [0.34, 0.76], [0.3, 0.76], [0.001, 0.72]].map(([x, y]) => new THREE.Vector2(x, y)), 24), K.mat('#d9d1c0', { rough: 0.8 })));
  bbth.add(new THREE.Mesh(new THREE.CircleGeometry(0.28, 20).rotateX(-Math.PI / 2), K.mat('#6fc3e8', { rough: 0.1 })).translateY(0.74));
  shadowAll(bbth); g.add(K.tag(bbth, 'bird bath'));
  const fb = K.flowerBed(94, 1.2, 1.2, { n: 60, h: 0.3, palette: ['#9a6ad6', '#ffffff', '#f07fb2'] }); g.add(fb);
  return g;
};
T.bench = () => {
  const bench = new THREE.Group(); const bw = K.mat('#ffffff', { map: K.tex.planks('#8fc2d8', 9, 3) });
  for (let i = 0; i < 3; i++) bench.add(rbox(bw, 1.4, 0.04, 0.12, 0, 0.45, -0.15 + i * 0.14, 0.01));
  for (let i = 0; i < 2; i++) bench.add(rbox(bw, 1.4, 0.1, 0.03, 0, 0.62 + i * 0.16, -0.24, 0.01));
  for (const x of [-0.6, 0.6]) for (const z of [-0.2, 0.15]) bench.add(rbox(K.mat('#2b2b30'), 0.05, 0.45, 0.05, x, 0.225, z, 0.01));
  return K.tag(shadowAll(bench), 'bench');
};
T.path_lights = (it) => { const g = new THREE.Group(); for (const [x, z] of it.pts) { const pl = K.pathLight(); pl.position.set(x, 0, z); g.add(pl); } return g; };
T.birdhouse = () => K.birdhouse();
T.bicycle = (it) => { const b = K.bicycle(); b.rotation.z = it.tilt ?? 0; const g = new THREE.Group(); g.add(b); return g; };
T.lemonade_table = (it, M) => { const t = new THREE.Group(); t.add(new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.03, 20), M.trim).translateY(0.5)); t.add(new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.05, 0.5, 8), M.trim).translateY(0.25)); const jug = K.jar(0.2, 0.05, '#f6e27a', '#f6e27a', false); jug.userData.prop = null; jug.position.y = 0.515; t.add(jug); for (const a of [0, 2]) { const gl = K.jar(0.1, 0.025, '#f6e27a', '#ffffff', false); gl.userData.prop = null; gl.position.set(Math.cos(a) * 0.14, 0.515, Math.sin(a) * 0.14); t.add(gl); } t.traverse(o => { if (o.isMesh) o.castShadow = true; }); return K.tag(t, 'lemonade table'); };
T.porch_flag = (it, M) => { const fl = new THREE.Group(); const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 1.0, 6), M.brass); pole.rotation.z = -0.9; pole.position.set(0.38, 0.27, 0.05); fl.add(pole); const ft = K.tex.stripes(['#c8342b', '#ffffff'], 13, false); const flag = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.4, 8, 2), K.mat('#ffffff', { map: ft, side: THREE.DoubleSide })); flag.position.set(0.62, 0.18, 0.06); flag.rotation.z = -0.9 + Math.PI / 2 - 0.65; fl.add(flag); const cn = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.2), K.mat('#2a4a8c', { side: THREE.DoubleSide })); cn.position.set(0.52, 0.33, 0.065); cn.rotation.z = flag.rotation.z; fl.add(cn); return K.tag(fl, 'flag'); };
T.veg_garden = (it, M) => {
  const g = new THREE.Group(); const { x0, x1, z0, z1 } = it;
  const fb1 = K.flowerBed(it.seed, x1 - x0 - 0.1, z1 - z0 - 0.1, { n: 200, h: 0.35, palette: ['#e8413c', '#f5c242', '#ffffff', '#ff8a3d'] }); fb1.position.set((x0 + x1) / 2, 0, (z0 + z1) / 2); g.add(fb1);
  g.add(bb(M.mulch, x0, x1, 0, 0.04, z0, z1, { cast: false }));
  for (const [a0, a1, c0, c1] of [[x0 - 0.1, x1 + 0.1, z0 - 0.1, z0], [x0 - 0.1, x1 + 0.1, z1, z1 + 0.1], [x0 - 0.1, x0, z0 - 0.1, z1 + 0.1], [x1, x1 + 0.1, z0 - 0.1, z1 + 0.1]]) g.add(bb(K.mat('#ffffff', { map: K.tex.planks('#b9773f', 12, 2) }), a0, a1, 0, 0.16, c0, c1));
  return g;
};
T.veg_bed = (it) => P3.vegBed(it.seed, it.w, it.d);
T.hanging_basket = (it) => P3.hangingBasket(it.seed, { flowers: it.flowers, drop: it.drop });
T.pumpkin = (it) => P3.pumpkin(it.seed, it.size_k);
T.hose_reel = () => P3.hoseReel();
T.wind_chime = () => P3.windChime();
T.far_hill = (it) => {
  const SC = it.hill_scale;
  const g = new THREE.Group();
  const hill = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 16, 0, Math.PI * 2, 0, Math.PI / 2), K.mat('#7cc24a', { map: K.tex.grass(52), rough: 0.95, emissive: '#7cc24a', ei: 0.25 })); hill.scale.set(...SC); hill.receiveShadow = false; g.add(hill);
  for (const [x, y, z, sd] of it.farmhouses) { const fh = P3.farHouse(sd); fh.position.set(x, y - 1.5, z); g.add(fh); }
  for (let i = 0; i < it.trees; i++) { const t = K.tree(880 + i, { kind: i % 3 ? 'round' : 'pine', h: 6 + (i % 4), clusters: 10, cards: 6, castShadow: false }); const x = -32 + i * 3.6; const yy = SC[1] * Math.sqrt(Math.max(0, 1 - Math.pow((x + 8) / SC[0], 2))) * 0.92 - 2; t.position.set(x + 8, yy, 12 + (i % 3) * 1.5); t.userData.prop = null; g.add(t); }
  return g;
};
T.neighbour_house = (it, M) => {          // simple gabled house, front (door side) faces local +Z; footprint w x d behind the origin
  const hs = new THREE.Group(); const W2 = it.w / 2, D = it.d, pitch = (it.pitch_deg ?? 38) * D2R;
  const mat = K.mat('#ffffff', { map: K.tex.clapboard(it.siding, it.siding_seed), scale: 1.1 });
  const roof = K.mat('#ffffff', { map: K.tex.shingles(it.roof, it.roof_seed), scale: 2.2, rough: 0.8 });
  hs.add(bb(M.found, -W2, W2, 0, 0.5, -D, 0)); hs.add(bb(mat, -W2, W2, 0.5, 4.2, -D, 0));
  for (const s of [1, -1]) { const slab = box(roof, it.w + 0.8, 0.12, (D / 2 + 0.6) / Math.cos(pitch), 0, 0, 0); slab.rotation.x = s * pitch; slab.position.set(0, 4.2 + (D / 2) * Math.tan(pitch) - ((D / 2 + 0.6) / 2) * Math.tan(pitch) + 0.12, -D / 2 + s * (D / 2 + 0.6) / 2); hs.add(slab); }
  for (const sx of [-1, 1]) { const sh = new THREE.Shape(); sh.moveTo(-D / 2, 0); sh.lineTo(D / 2, 0); sh.lineTo(0, (D / 2) * Math.tan(pitch)); sh.closePath(); const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.1, bevelEnabled: false }); geo.rotateY(Math.PI / 2); geo.translate(sx * W2 - 0.05, 4.2, -D / 2); worldUV(geo, 1.1); const m = new THREE.Mesh(geo, mat); m.castShadow = m.receiveShadow = true; hs.add(m); }
  for (const wx of it.windows_x) facadeWindow(hs, M, wx, 1.2, 1.0, 1.4, 0, { shutters: true });
  hs.add(bb(K.mat(it.door), -0.5, 0.5, 0.5, 2.6, -0.02, 0.05));
  for (const sw of it.side_windows || []) {                  // windows on the side walls (z along the wall), facing +X (east side) or -X
    const f = new THREE.Group(); f.rotation.y = sw.side === 'east' ? Math.PI / 2 : -Math.PI / 2; f.position.set(sw.side === 'east' ? W2 : -W2, 0, 0);
    facadeWindow(f, M, sw.side === 'east' ? -sw.z : sw.z, 1.2, 1.0, 1.4, 0, { shutters: true, curtains: sw.curtains }); hs.add(f);
  }
  return K.tag(hs, 'neighbour house');
};
T.shed = (it, M) => {
  const shed = new THREE.Group();
  shed.add(bb(K.mat('#ffffff', { map: K.tex.planks(it.color, 31, 8), rot: Math.PI / 2, scale: 1.5 }), -1.5, 1.5, 0, 2.3, -2, 0));
  for (const s of [1, -1]) { const sl = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.09, 2.5), K.mat(it.roof, { rough: 0.8 })); sl.rotation.z = s * 0.62; sl.position.set(s * 0.74, 2.78, -1); sl.castShadow = true; shed.add(sl); }
  { const sh = new THREE.Shape(); sh.moveTo(-1.5, 0); sh.lineTo(1.5, 0); sh.lineTo(0, 1.05); sh.closePath(); const tg2 = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, { depth: 2, bevelEnabled: false }), K.mat(it.color)); tg2.position.set(0, 2.3, -2); shed.add(tg2); }
  shed.add(bb(M.trim, -0.5, 0.5, 0, 1.9, 0, 0.04)); shed.add(bb(K.mat('#fbf8f0'), -0.48, 0.48, 0.9, 0.98, 0.04, 0.06));
  return K.tag(shadowAll(shed), 'shed');
};

// ----- interior types (room-local frames) -----
T.beams = (it, M) => { const g = new THREE.Group(); for (const z of it.z) g.add(K.tag(bb(M.beam, it.x0, it.x1, it.y - 0.2, it.y, z - 0.09, z + 0.09), 'beam')); return g; };
T.wainscot = (it, M) => { const g = new THREE.Group(); const [a, b, y0, y1, c, d] = it.b; g.add(bb(M.wains, a, b, y0, y1, c, d)); if (it.cap) g.add(bb(M.trim, ...it.cap)); return g; };
T.base_cabinets = (it, M) => {          // a run of sage lower cabinets along a wall (front faces +Z), butcher top
  const g = new THREE.Group(); const { x0: a, x1: b, z0: cz0, depth, h: ch } = it; const cz1 = cz0 + depth;
  g.add(bb(M.lower, a, b, 0.1, ch - 0.04, cz0, cz1 - 0.02)); g.add(bb(M.dark, a, b, 0, 0.1, cz0, cz1 - 0.08));
  const n = Math.max(1, Math.round((b - a) / 0.48)), w = (b - a) / n;
  for (let i = 0; i < n; i++) {
    const x = a + w * (i + 0.5);
    g.add(rbox(M.lower, w - 0.03, 0.17, 0.025, x, ch - 0.15, cz1, 0.008));
    g.add(rbox(M.lower, w - 0.03, ch - 0.38, 0.025, x, 0.1 + (ch - 0.38) / 2 + 0.02, cz1, 0.008));
    g.add(rbox(M.lowerDark, w - 0.15, ch - 0.52, 0.012, x, 0.1 + (ch - 0.38) / 2 + 0.02, cz1 + 0.016, 0.004));
    g.add(K.tag(rbox(M.brass, 0.13, 0.016, 0.022, x, ch - 0.15, cz1 + 0.03, 0.007), 'handle'));
    g.add(K.tag(rbox(M.brass, 0.016, 0.12, 0.022, x + (i % 2 ? -1 : 1) * (w / 2 - 0.07), 0.62, cz1 + 0.03, 0.007), 'handle'));
  }
  if (it.top !== false) g.add(rbox(M.butcher, b - a + 0.03, 0.05, 0.68, (a + b) / 2, ch - 0.0, cz0 + 0.34, 0.01));
  return g;
};
T.farmhouse_sink = (it, M) => {
  const g = new THREE.Group(); const { x: sx, z0: Z0, h: ch, gap } = it;   // gap: [left top x, right top x] butcher fillers
  g.add(rbox(M.white, 0.95, 0.3, 0.62, sx, ch - 0.15, Z0 + 0.33, 0.03));
  g.add(bb(M.dark, sx - 0.4, sx + 0.4, ch - 0.01, ch + 0.005, Z0 + 0.1, Z0 + 0.56, { cast: false }));
  g.add(rbox(M.butcher, 0.18, 0.05, 0.68, gap[0], ch, Z0 + 0.34, 0.01)); g.add(rbox(M.butcher, 0.12, 0.05, 0.68, gap[1], ch, Z0 + 0.34, 0.01));
  { const fc = new THREE.CatmullRomCurve3([new THREE.Vector3(sx, ch + 0.02, Z0 + 0.07), new THREE.Vector3(sx, ch + 0.34, Z0 + 0.08), new THREE.Vector3(sx, ch + 0.4, Z0 + 0.2), new THREE.Vector3(sx, ch + 0.31, Z0 + 0.3)]); const fm = new THREE.Mesh(new THREE.TubeGeometry(fc, 24, 0.016, 10), M.brass); fm.castShadow = true; g.add(K.tag(fm, 'faucet')); }
  { const tw = K.teaTowel(0.24, 0.3, it.towel); tw.position.set(sx + 0.18, ch - 0.2, Z0 + 0.62 + 0.02); g.add(tw); }
  return g;
};
T.range = (it, M) => {
  const g = new THREE.Group(); const { x: rx, z0: Z0, h: ch, ceiling: HH } = it;
  g.add(K.tag(rbox(M.enamel, 0.74, ch - 0.02, 0.64, rx, (ch - 0.02) / 2, Z0 + 0.33, 0.02), 'range'));
  g.add(rbox(M.steel, 0.74, 0.03, 0.64, rx, ch - 0.01, Z0 + 0.33, 0.01));
  g.add(rbox(M.dark, 0.5, 0.32, 0.02, rx, 0.42, Z0 + 0.655, 0.01)); g.add(rbox(M.steel, 0.56, 0.025, 0.04, rx, 0.65, Z0 + 0.69, 0.01));
  for (let i = 0; i < 4; i++) { const kn = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.03, 12), M.dark); kn.rotation.x = Math.PI / 2; kn.position.set(rx - 0.24 + i * 0.16, ch - 0.1, Z0 + 0.665); g.add(K.tag(kn, 'knob')); }
  for (const [dx, dz] of [[-0.17, 0.17], [0.17, 0.17], [-0.17, 0.47], [0.17, 0.47]]) { const bn = new THREE.Mesh(new THREE.TorusGeometry(0.08, 0.012, 6, 20), M.dark); bn.rotation.x = Math.PI / 2; bn.position.set(rx + dx, ch + 0.01, Z0 + dz); g.add(bn); }
  const tp = K.pot('#2f78c8', 0.12, 0.14); tp.position.set(rx - 0.17, ch + 0.015, Z0 + 0.47); g.add(tp);
  const kt = K.pot('#f5c242', 0.09, 0.15); kt.position.set(rx + 0.17, ch + 0.015, Z0 + 0.2); kt.userData.prop = 'kettle'; g.add(kt);
  const hood = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.48, 0.5, 4, 1), M.enamel); hood.rotation.y = Math.PI / 4; hood.scale.set(1.15, 1, 0.72); hood.position.set(rx, 2.02, Z0 + 0.25); hood.castShadow = true; g.add(K.tag(hood, 'hood'));
  g.add(bb(M.enamel, rx - 0.2, rx + 0.2, 2.27, HH, Z0, Z0 + 0.28)); g.add(bb(M.brass, rx - 0.5, rx + 0.5, 1.8, 1.83, Z0 + 0.3, Z0 + 0.52));
  g.add(rbox(M.shelf, 0.98, 0.05, 0.22, rx, 1.76, Z0 + 0.4, 0.01));
  g.add(K.tag(bb(M.brass, rx - 0.42, rx + 0.42, 1.64, 1.655, Z0 + 0.05, Z0 + 0.065), 'rail'));
  ['ladle', 'spatula', 'whisk', 'spoon', 'spatula'].forEach((k, i) => { const u = K.utensil(k, ['#c98a4e', '#d8402f', '#c98a4e', '#2f78c8', '#f5c242'][i]); u.position.set(rx - 0.34 + i * 0.17, 1.64, Z0 + 0.07); g.add(u); });
  return g;
};
T.door_shelf = (it, M) => {
  const g = new THREE.Group(); const { x0: xa, x1: xb, y, z0: Z0 } = it;
  g.add(rbox(M.shelf, xb - xa, 0.045, 0.24, (xa + xb) / 2, y, Z0 + 0.12, 0.008));
  for (const bx of [xa + 0.1, xb - 0.1]) { const br = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.12, 0.18), M.shelf); br.position.set(bx, y - 0.08, Z0 + 0.09); g.add(br); }
  const items = [K.jar(0.16, 0.055, '#f3e2b5', '#2f78c8'), K.bowl(0.08, '#f5c242'), K.jar(0.2, 0.06, '#4fa597', '#4fa597', false), K.mug('#d8402f'), K.jar(0.13, 0.05, '#e8413c', '#f5c242')];
  items[2].userData.prop = 'crock';
  items.forEach((x, i) => { x.position.set(xa + 0.14 + i * (xb - xa - 0.28) / 4, y + 0.023, Z0 + 0.13); g.add(x); });
  const gs = P3.garlicString(5); gs.position.set(xa + 0.08, y - 0.02, Z0 + 0.2); g.add(gs);
  [['#5d9a3a', 3], ['#8a6ad0', 4]].forEach(([c, sd], i) => { const hb = P3.herbBundle(c, sd); hb.position.set(xb - 0.1 - i * 0.12, y - 0.02, Z0 + 0.2); g.add(hb); });
  return g;
};
T.plate_rack = (it, M) => {
  const g = new THREE.Group(); const pr = P3.plateRack(it.w, it.rows, { back: it.back, seed: it.seed }); g.add(pr);
  for (let i = 0; i < 3; i++) { const mg = K.mug(['#2f78c8', '#f5c242', '#d8402f'][i]); mg.position.set(-0.2 + i * 0.2, -0.14, 0.06); mg.rotation.y = -Math.PI / 2; g.add(mg); g.add(bb(M.brass, -0.2 + i * 0.2 - 0.005, -0.2 + i * 0.2 + 0.005, -0.06, 0.0, 0.02, 0.06, { cast: false })); }
  return g;
};
T.spice_shelf = (it) => P3.spiceShelf(it.w, it.n, { seed: it.seed });
T.upper_cabinet = (it, M) => { const g = new THREE.Group(); const { x0: a, x1: b, y0, y1, z0: Z0, depth } = it; g.add(bb(M.upper, a, b, y0, y1, Z0, Z0 + depth)); if (it.door) { g.add(rbox(M.upper, b - a - 0.04, y1 - y0 - 0.05, 0.025, (a + b) / 2, (y0 + y1) / 2 - 0.0, Z0 + depth + 0.01, 0.008)); g.add(K.tag(rbox(M.brass, 0.016, 0.1, 0.02, a + 0.08, y0 + 0.13, Z0 + depth + 0.03, 0.006), 'handle')); } return g; };
T.wall_clock = (it, M) => { const cl = new THREE.Group(); cl.add(new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 32), M.enamel)); const face = new THREE.Mesh(new THREE.CircleGeometry(0.13, 32), M.white); face.rotation.x = Math.PI / 2; face.position.y = 0.021; cl.add(face); const h1 = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.004, 0.08), M.dark); h1.position.set(0.02, 0.026, -0.03); h1.rotation.y = 2.6; cl.add(h1); const h2 = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.004, 0.11), M.dark); h2.position.set(0.055, 0.028, 0); h2.rotation.y = Math.PI / 2; cl.add(h2); cl.rotation.x = Math.PI / 2; const g = new THREE.Group(); g.add(cl); return K.tag(g, 'clock'); };
T.framed_picture = (it) => K.framedPicture(it.kind, it.w, it.h, it.frame);
T.canisters = (it) => { const g = new THREE.Group(); it.colors.forEach(([c, h], i) => { const j = K.jar(h, 0.07 - i * 0.008, '#f7f2e6', c); j.userData.prop = 'canister'; j.position.set(i * 0.15, 0, 0); g.add(j); }); return g; };
T.utensil_crock = () => { const g = new THREE.Group(); const crock = K.jar(0.16, 0.06, '#4fa597', '#4fa597', false); crock.userData.prop = 'crock'; g.add(crock); ['spoon', 'spatula', 'whisk', 'ladle'].forEach((k, i) => { const u = K.utensil(k, ['#c98a4e', '#d8402f', '#c98a4e', '#2f78c8'][i]); u.rotation.z = Math.PI + (i - 1.5) * 0.18; u.position.set((i - 1.5) * 0.015, 0.42, 0); g.add(u); }); return g; };
T.toaster = (it) => K.tag(rbox(K.mat(it.color, { rough: 0.3 }), 0.22, 0.18, 0.14, 0, 0.09, 0, 0.04), 'toaster');
T.cookbook = (it) => { const c = K.cookbook(it.color); c.rotation.x = it.tilt ?? 0; const g = new THREE.Group(); g.add(c); return g; };
T.bread_board = () => { const g = new THREE.Group(); const cb = K.cuttingBoard(0.34, 0.22); g.add(cb); const br = K.bread(); br.position.y = 0.022; br.rotation.y = 0.1; g.add(br); return g; };
T.paper_towel = () => P3.paperTowel();
T.dish_rack = (it, M) => { const g = new THREE.Group(); for (let i = 0; i < 4; i++) { const p = K.plate(0.1, ['#2f78c8', '#d8402f', '#f5c242', '#4fa597'][i]); p.rotation.set(Math.PI / 2, 0, Math.PI / 2); p.position.set(-0.06 + i * 0.05, 0.1, 0); g.add(p); } g.add(K.tag(bb(M.steel, -0.12, 0.12, 0, 0.02, -0.14, 0.14), 'dish rack')); return g; };
T.fruit_bowl = (it) => K.fruitBowl(it.seed, it.r, it.color);
T.bottle = (it) => K.bottle(it.color, it.h);
T.coffee_pot = (it) => P3.coffeePot(it.color);
T.oven_mitt = (it) => P3.ovenMitt(it.color);
T.knife_block = () => K.knifeBlock();
T.radio = () => K.radio();
T.shaker = (it) => K.shaker(it.color);
T.cookie_jar = () => K.cookieJar();
T.cookies_plate = () => K.cookiesPlate();
T.mug = (it) => K.mug(it.color);
T.cake_stand = (it) => P3.cakeStand(it.color);
T.egg_basket = (it) => { const b = P3.eggBasket(it.seed); if (it.tag) b.userData.prop = it.tag; return b; };
T.dog_bowl = () => K.dogBowl();
T.bowl = (it) => K.bowl(it.r, it.color);
T.fridge = (it, M) => {
  const g = new THREE.Group(); const { x0: fx0, x1: fx1, z0: Z0, depth, h: fh } = it; const fz1 = Z0 + depth;
  g.add(K.tag(rbox(M.fridge, fx1 - fx0, fh, fz1 - Z0, (fx0 + fx1) / 2, fh / 2, (Z0 + fz1) / 2, 0.08), 'fridge'));
  g.add(bb(M.trim, fx0 + 0.02, fx1 - 0.02, 1.22, 1.235, fz1 - 0.01, fz1 + 0.005, { cast: false }));
  g.add(rbox(M.steel, 0.04, 0.4, 0.05, fx0 + 0.1, 1.45, fz1 + 0.03, 0.015)); g.add(rbox(M.steel, 0.04, 0.3, 0.05, fx0 + 0.1, 0.95, fz1 + 0.03, 0.015));
  [[0, 1.55, 0, '#fff6dc'], [0.26, 1.42, 2, '#f7e8ff'], [0.12, 0.9, 1, '#fff6dc']].forEach(([dx, y, k], i) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.16), K.mat('#ffffff', { map: K.tex.picture(k + 3) })); p.position.set(fx0 + 0.3 + dx, y, fz1 + 0.008); p.rotation.z = (i - 1) * 0.08; g.add(K.tag(p, 'drawing')); const mg = new THREE.Mesh(new THREE.SphereGeometry(0.015, 10, 8), K.mat(['#d8402f', '#f5c242', '#2f78c8'][i])); mg.position.set(fx0 + 0.3 + dx, y + 0.07, fz1 + 0.012); g.add(mg); });
  return g;
};
T.island = (it, M) => {
  const g = new THREE.Group(); const { x0: ix0, x1: ix1, z0: iz0, z1: iz1, h: ih } = it;
  g.add(bb(M.island, ix0, ix1, 0.1, ih - 0.04, iz0, iz1)); g.add(bb(M.dark, ix0 + 0.04, ix1 - 0.04, 0, 0.1, iz0 + 0.06, iz1 - 0.06));
  for (let i = 0; i < 3; i++) {
    const x = ix0 + (ix1 - ix0) * (i + 0.5) / 3;
    g.add(rbox(M.island, 0.56, ih - 0.27, 0.02, x, 0.1 + (ih - 0.23) / 2, iz1 + 0.01, 0.008));
    g.add(rbox(M.islandDark, 0.42, ih - 0.45, 0.012, x, 0.1 + (ih - 0.23) / 2, iz1 + 0.024, 0.004));
    g.add(K.tag(rbox(M.brass, 0.12, 0.016, 0.022, x, ih - 0.16, iz1 + 0.035, 0.007), 'handle'));
  }
  for (const s of [-1, 1]) g.add(rbox(M.island, 0.02, ih - 0.27, 0.6, (ix0 + ix1) / 2 + s * ((ix1 - ix0) / 2 + 0.01), 0.1 + (ih - 0.23) / 2, (iz0 + iz1) / 2, 0.008));
  g.add(rbox(M.butcher, ix1 - ix0 + 0.14, 0.06, iz1 - iz0 + 0.26, (ix0 + ix1) / 2, ih, (iz0 + iz1) / 2 + 0.06, 0.012));
  return K.tag(g, 'island');
};
T.runner = (it) => K.tag(bb(K.mat('#ffffff', { map: K.tex.gingham(it.color, '#ffffff', 8), scale: 0.35 }), -it.w / 2, it.w / 2, 0, 0.004, -it.d / 2, it.d / 2, { cast: false }), 'runner');
T.vase_flowers = (it) => K.vaseFlowers(it.seed, { vase: it.vase });
T.pie = () => { const pie = new THREE.Group(); pie.add(new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.12, 0.05, 28), K.mat('#e7a650', { rough: 0.6 })).translateY(0.025)); for (let i = 0; i < 5; i++) { const s = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.012, 0.02), K.mat('#f0bd6c')); s.position.y = 0.052; s.rotation.y = i * 0.63; pie.add(s); } const p = K.plate(0.18, '#d8402f'); p.userData.prop = null; pie.add(p); pie.children.forEach(c => c !== p && (c.position.y += 0.02)); return K.tag(pie, 'pie'); };
T.mixing_bowl = () => { const g = new THREE.Group(); const mb = K.bowl(0.12, '#f2f0ea'); g.add(mb); const sp = K.utensil('spoon'); sp.rotation.set(0, 0.4, Math.PI / 2); sp.position.set(-0.12, 0.012, 0.16); g.add(sp); return g; };
T.bar_stool = (it) => P3.barStool({ cushion: it.cushion });
T.rug = (it) => K.rug(it.w, it.d, { cols: it.colors });
T.pot_rack = (it) => K.potRack(it.w, it.d, it.drop);
T.tea_towel = (it) => K.teaTowel(it.w, it.h, it.color);
T.fruit_basket = () => { const bk = new THREE.Group(); bk.add(new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.16, 0.22, 20, 1, true), K.mat('#ffffff', { map: K.tex.planks('#c9965a', 33, 6), side: THREE.DoubleSide })).translateY(0.11)); for (let i = 0; i < 6; i++) { const f = K.fruit(i % 2 ? 'orange' : 'apple', 40 + i); f.userData.prop = null; f.position.set(Math.cos(i) * 0.09, 0.17 + (i % 3) * 0.02, Math.sin(i) * 0.09); bk.add(f); } return K.tag(bk, 'basket'); };
T.pendant = (it, M) => {
  const pd = new THREE.Group();
  pd.add(new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.9, 6), M.dark).translateY(0.45));
  const sh = new THREE.Mesh(new THREE.LatheGeometry([[0.001, 0.12], [0.05, 0.12], [0.08, 0.08], [0.17, 0.0], [0.175, -0.01]].map(([a, b]) => new THREE.Vector2(a, b)), 28), K.mat(it.color, { rough: 0.35, side: THREE.DoubleSide })); pd.add(sh);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.05, 14, 10), K.mat('#fff4d8', { emissive: '#ffe6b0', ei: 3 })); pd.add(bulb);
  return K.tag(pd, 'pendant');
};
T.mud_bench = () => { const bench = new THREE.Group(); bench.add(rbox(K.mat('#ffffff', { map: K.tex.planks('#c27c45', 7, 2) }), 0.9, 0.05, 0.34, 0, 0.44, 0, 0.01)); for (const x of [-0.4, 0.4]) bench.add(rbox(K.mat('#7fb08e'), 0.05, 0.42, 0.3, x, 0.21, 0, 0.01)); bench.add(rbox(K.mat('#ffffff', { map: K.tex.gingham('#d8402f') }), 0.6, 0.06, 0.3, 0.05, 0.495, 0, 0.02)); return K.tag(bench, 'bench'); };
T.boots = (it) => P3.boots(it.color);
T.curtain = (it) => K.curtain(it.w, it.h, { color: it.color, folds: it.folds });

// ---------------------------------------------------------------- walls with openings (room-local, axis aligned)
// wall sides: z0 (north in max_house), z1 (south), x0 (west), x1 (east). z-walls span x0-T..x1+T, x-walls span z0..z1.
function buildWalls(g, room, M) {
  const [X0, X1, Z0, Z1] = room.bounds; const HH = room.height; const TT = room.wall_t ?? 0.15;
  const wm = matOf(M, room.wall_mat || 'wall');
  for (const w of room.walls) {
    if (w.shared) continue;                                     // built by the neighbouring room
    const mat = w.mat ? matOf(M, w.mat) : wm;
    const zWall = w.side[0] === 'z';
    const [a0, a1] = zWall ? [X0 - TT, X1 + TT] : [Z0, Z1];
    const t0 = w.side === 'z0' ? Z0 - TT : w.side === 'z1' ? Z1 : w.side === 'x0' ? X0 - TT : X1;
    const piece = (u0, u1, y0, y1) => { if (u1 - u0 < 1e-4 || y1 - y0 < 1e-4) return; g.add(zWall ? bb(mat, u0, u1, y0, y1, t0, t0 + TT) : bb(mat, t0, t0 + TT, y0, y1, u0, u1)); };
    const ops = [...(w.openings || [])].sort((p, q) => p.from - q.from);
    let u = a0;
    for (const op of ops) { piece(u, op.from, 0, HH); piece(op.from, op.to, 0, op.sill ?? 0); piece(op.from, op.to, op.top, HH); u = op.to; }
    piece(u, a1, 0, HH);
    for (const op of ops) buildOpening(g, room, w, op, M);
  }
}
// casing, sill, muntins, curtains, valance, rod for one opening (inside face). Windows are open air (no glass, so the
// real yard is seen through them) unless glass: true.
function buildOpening(g, room, w, op, M) {
  const [X0, X1, Z0, Z1] = room.bounds; const TT = room.wall_t ?? 0.15;
  const inner = w.side === 'z0' ? Z0 : w.side === 'z1' ? Z1 : w.side === 'x0' ? X0 : X1;
  const inward = (w.side === 'z0' || w.side === 'x0') ? 1 : -1;          // direction into the room
  const zWall = w.side[0] === 'z';
  // helper: box given along-wall u0..u1, height y0..y1, depth d0..d1 measured INTO the room from the inner face
  const B = (mat, u0, u1, y0, y1, d0, d1, o) => { const n0 = inner + inward * d0, n1 = inner + inward * d1; const [p0, p1] = [Math.min(n0, n1), Math.max(n0, n1)]; return zWall ? bb(mat, u0, u1, y0, y1, p0, p1, o) : bb(mat, p0, p1, y0, y1, u0, u1, o); };
  const c = op.casing || {};
  if (op.type === 'window') {
    const cw = c.w ?? 0.09, cd = c.d ?? 0.035;
    g.add(B(M.trim, op.from - cw, op.from, op.sill - cw, op.top + cw, 0, cd)); g.add(B(M.trim, op.to, op.to + cw, op.sill - cw, op.top + cw, 0, cd)); g.add(B(M.trim, op.from, op.to, op.top, op.top + cw, 0, cd));
    const sl = op.sill_board || { over: 0.04, out: 0.1, in: 0.1 };
    g.add(B(M.trim, op.from - sl.over, op.to + sl.over, op.sill - 0.03, op.sill + 0.03, -sl.out, sl.in));
    if (op.muntins !== false) {
      const md = op.muntin_depth ?? [-0.09, -0.06]; const mu = (op.from + op.to) / 2, my = (op.sill + op.top) / 2;
      g.add(B(M.trim, mu - 0.02, mu + 0.02, op.sill, op.top, md[0], md[1])); g.add(B(M.trim, op.from, op.to, my - 0.02, my + 0.02, md[0], md[1]));
    }
    if (op.glass) g.add(B(M.glass, op.from, op.to, op.sill, op.top, -TT - 0.06, -TT - 0.05, { cast: false }));
  } else if (op.type === 'doorway') {
    const cw = c.w ?? 0.1, cd = c.d ?? 0.04;
    g.add(B(M.trim, op.from - cw, op.from, 0, op.top + cw, 0, cd)); g.add(B(M.trim, op.to, op.to + cw, 0, op.top + cw, 0, cd)); g.add(B(M.trim, op.from - cw - 0.02, op.to + cw + 0.02, op.top, op.top + 0.13, 0, cd));
  }
  const cu = op.curtains;
  if (cu) {
    const rotY = zWall ? (inward > 0 ? 0 : Math.PI) : (inward > 0 ? Math.PI / 2 : -Math.PI / 2);
    const at = (u, y, d) => zWall ? new THREE.Vector3(u, y, inner + inward * d) : new THREE.Vector3(inner + inward * d, y, u);
    for (const s of [-1, 1]) { const k = K.curtain(cu.w, cu.h, { color: cu.color }); k.rotation.y = rotY; k.position.copy(at(s < 0 ? op.from - cu.off : op.to + cu.off, op.top + cu.y, cu.d)); g.add(k); }
    if (cu.valance) { const v = K.curtain(op.to - op.from + 0.5, cu.valance.h, { color: cu.color, folds: cu.valance.folds }); v.rotation.y = rotY; v.position.copy(at((op.from + op.to) / 2, op.top + 0.15, 0.12)); g.add(v); }
    if (cu.rod) g.add(K.tag(B(M.brass, op.from - 0.35, op.to + 0.35, op.top + 0.13, op.top + 0.15, 0.07, 0.09), 'curtain rod'));
  }
}

function buildRoom(parent, loc, roomId, M, ctx) {
  const room = loc.rooms[roomId]; const g = new THREE.Group(); g.name = 'room:' + roomId;
  g.applyMatrix4(roomMatrix(room)); parent.add(g);
  const [X0, X1, Z0, Z1] = room.bounds; const HH = room.height; const TT = room.wall_t ?? 0.15;
  g.add(bb(matOf(M, room.floor_mat || 'floor'), X0, X1, -0.1, 0, Z0, Z1, { cast: false }));
  const cx0 = room.ceiling_overhang ?? TT;
  g.add(bb(matOf(M, room.ceiling_mat || 'ceil'), X0 - cx0, X1 + cx0, HH, HH + (room.ceiling_t ?? 0.12), Z0 - cx0, Z1 + (room.ceiling_front_overhang ?? cx0), { cast: room.ceiling_cast ?? true }));
  buildWalls(g, room, M);
  return g;
}

// item placement (shared): pos, rot_deg (Y), optional rot_x_deg / rot_z_deg, scale
async function placeItems(parent, items, M, ctx) {
  const placed = [];
  for (const it of items) {
    const fn = T[it.type]; if (!fn) throw new Error(`unknown item type ${it.type} (${it.id})`);
    let o = await fn(it, M, ctx);
    if (!o) continue;
    if (it.pos) o.position.set(...it.pos);
    if (it.rot_deg) o.rotation.y = it.rot_deg * D2R;
    if (it.rot_x_deg) o.rotation.x = it.rot_x_deg * D2R;
    if (it.rot_z_deg) o.rotation.z = it.rot_z_deg * D2R;
    if (it.scale) o.scale.set(...(Array.isArray(it.scale) ? it.scale : [it.scale, it.scale, it.scale]));
    if (it.prop === null) o.userData.prop = null;
    o.userData.itemId = it.id; parent.add(o); placed.push(o);
  }
  return placed;
}

// zones a set of rooms can see out of (their windows' view lists)
export function viewZones(loc, roomIds) {
  const z = new Set(loc.always_built_zones || []);
  for (const rid of roomIds) for (const w of loc.rooms[rid].walls || []) for (const op of w.openings || []) for (const v of op.view?.zones || []) z.add(v);
  return z;
}

// ---------------------------------------------------------------- build one area of a location
// returns { root, lights (area frame), info }. root holds the location frame; root.matrix = inverse(area frame), so the
// shot's coordinates (camera, cast) are in the area frame.
export async function buildArea(scene, manifest, loc, areaId, opt = {}) {
  const area = loc.areas[areaId]; if (!area) throw new Error(`no area ${areaId} in ${loc.id}`);
  const M = palette(loc.palette); const ctx = { manifest, loc };
  const root = new THREE.Group(); root.name = 'location:' + loc.id;
  const inv = areaMatrix(loc, areaId).clone().invert(); root.applyMatrix4(inv); scene.add(root);
  const lights = []; const built = { rooms: [], zones: [], items: 0 };
  if (area.kind === 'exterior') {
    buildShell(root, loc, M); buildPorch(root, loc, M);
    const ext = loc.exterior.items.filter(it => !area.zones || area.zones.includes(it.zone));
    built.items += (await placeItems(root, ext, M, ctx)).length; built.zones = [...new Set(ext.map(i => i.zone))];
  } else {
    const rooms = [area.room, ...(area.with || [])];
    for (const rid of rooms) {
      const room = loc.rooms[rid]; const g = buildRoom(root, loc, rid, M, ctx);
      const pl = await placeItems(g, room.items || [], M, ctx); built.items += pl.length; built.rooms.push(rid);
      if (room.lit_boost) g.traverse(o => { if (o.isMesh) o.material = K.selfLit(o.material, room.lit_boost); });
      for (const it of room.items || []) if (it.light) { const p = new THREE.Vector3(...it.pos).add(new THREE.Vector3(...(it.light.offset || [0, 0, 0]))).applyMatrix4(roomMatrix(room)).applyMatrix4(inv); lights.push(p.toArray()); }
    }
    // the outdoors seen through the windows: the SAME exterior items as the exterior area, filtered to the zones the
    // windows of these rooms look onto, self-lit so the view reads as bright daylight
    const zones = viewZones(loc, rooms); built.zones = [...zones];
    const ext = loc.exterior.items.filter(it => zones.has(it.zone));
    const og = new THREE.Group(); og.name = 'outdoors'; root.add(og);
    built.items += (await placeItems(og, ext, M, ctx)).length;
    const k = area.outdoor_self_lit ?? 0.55;
    og.traverse(o => { if (o.isMesh) { o.receiveShadow = false; o.material = K.selfLit(o.material, k); } });
  }
  return { root, lights, built, M };
}

// every item of the location in its location-frame footprint (for maps + overlap checks); builds nothing visible
export async function buildAll(scene, manifest, loc) {
  const M = palette(loc.palette); const ctx = { manifest, loc };
  const root = new THREE.Group(); scene.add(root);
  const shell = new THREE.Group(); shell.name = 'house'; root.add(shell); buildShell(shell, loc, M); buildPorch(shell, loc, M);
  const ext = new THREE.Group(); ext.name = 'exterior'; root.add(ext); await placeItems(ext, loc.exterior.items, M, ctx);
  const rooms = {};
  for (const rid of Object.keys(loc.rooms)) { if (loc.rooms[rid].stub) continue; const g = buildRoom(root, loc, rid, M, ctx); await placeItems(g, loc.rooms[rid].items || [], M, ctx); rooms[rid] = g; }
  return { root, shell, ext, rooms };
}
