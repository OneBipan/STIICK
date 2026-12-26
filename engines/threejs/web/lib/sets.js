// Sets (toi-v2 r2), built in code in a clean stylised palette (procedural canvas textures, no photo textures) and densely
// dressed: an American bungalow front yard (porch, flower beds, trees, fence, path, hills, clouds) and an American
// farmhouse kitchen (open shelves of plates, jars, spice rack, hanging pans and utensils, gingham curtains, rug,
// pictures, garden through the window). Both keep their roof / ceiling. Units: metres, +Y up. Houses face +Z.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { box, worldUV, rng } from './look.js';
import { place } from './models.js';
import * as K from './stylize.js';
import * as P3 from './props3.js';

const RB = { RoundedBoxGeometry };
const rbox = (mat, w, h, d, x, y, z, r = 0.01, o = {}) => box(mat, w, h, d, x, y, z, { ...o, round: r, ...RB });
const bb = (mat, x0, x1, y0, y1, z0, z1, o = {}) => box(mat, x1 - x0, y1 - y0, z1 - z0, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, o);
const at = (o, x, y, z, ry = 0) => { o.position.set(x, y, z); o.rotation.y = ry; return o; };
const T = (m, rx, ry) => { const t = m.map; if (t) { t.repeat.set(rx, ry); } return m; };

function glassMat() { return new THREE.MeshPhysicalMaterial({ color: 0x9cc9e6, roughness: 0.08, metalness: 0.0, envMapIntensity: 1.4, clearcoat: 1, clearcoatRoughness: 0.03, emissive: 0x2a4a66, emissiveIntensity: 0.25 }); }

// double-hung window on a wall facing +Z at z = zf; inner curtains + flower box optional
function windowZ(g, M, x, y0, w, h, zf, o = {}) {
  const t = 0.1;
  g.add(bb(M.glass, x - w / 2, x + w / 2, y0, y0 + h, zf - 0.03, zf - 0.01, { cast: false }));
  if (o.curtains) {                                       // inside curtains, seen through the glass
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
  if (o.box) {                                          // flower box under the window
    g.add(K.tag(bb(M.box, x - w / 2 - 0.08, x + w / 2 + 0.08, y0 - 0.32, y0 - 0.08, zf + 0.02, zf + 0.26), 'flower box'));
    const fb = K.flowerBed(o.seed ?? 3, w + 0.1, 0.2, { n: 34, h: 0.2, size: 0.03 }); fb.userData.prop = null; fb.position.set(x, y0 - 0.1, zf + 0.14); g.add(fb);
    const tr = K.bush(o.seed ?? 3, { r: 0.12, n: 5, color: '#3f9a35' }); tr.userData.prop = null; tr.scale.set(w * 3.5, 0.8, 1); tr.position.set(x, y0 - 0.14, zf + 0.15); g.add(tr);
  }
}

// ============================== EXTERIOR: bungalow, porch, front yard ==============================
export async function buildPorch(scene, manifest, opt = {}) {
  const g = new THREE.Group(); scene.add(g);
  const M = {
    siding: K.mat('#ffffff', { map: K.tex.clapboard('#f3d27a'), scale: 1.1 }),
    siding2: K.mat('#ffffff', { map: K.tex.clapboard('#a9d4c9', 5), scale: 1.1 }),
    siding3: K.mat('#ffffff', { map: K.tex.clapboard('#f0b7a4', 6), scale: 1.1 }),
    roof: K.mat('#ffffff', { map: K.tex.shingles('#a4523a'), scale: 2.2, rough: 0.8 }),
    roof2: K.mat('#ffffff', { map: K.tex.shingles('#5f6f86', 8), scale: 2.2, rough: 0.8 }),
    lawn: K.mat('#ffffff', { map: K.tex.grass(), scale: 3.0, rough: 0.95 }),
    deck: K.mat('#ffffff', { map: K.tex.planks('#c27c45', 3, 8), scale: 2.4, rot: Math.PI / 2 }),
    walk: K.mat('#ffffff', { map: K.tex.gravel(), scale: 1.6, rough: 0.95 }),
    side: K.mat('#e9e2d4', { rough: 0.9, map: K.tex.stone('#e9e2d4', 3), scale: 1.2 }),
    asphalt: K.mat('#5b5f66', { rough: 0.95 }),
    found: K.mat('#ffffff', { map: K.tex.brick('#b8583c'), scale: 1.2 }),
    trim: K.mat('#fbfaf4', { rough: 0.5 }),
    door: K.mat('#c8342b', { rough: 0.4 }),
    shutter: K.mat('#2f8f8a', { rough: 0.5 }), shutterDark: K.mat('#236d69', { rough: 0.5 }),
    porchCeil: K.mat('#9ed8de', { rough: 0.7 }),
    mulch: K.mat('#6b3f22', { rough: 1.0 }),
    black: K.mat('#1d1e24', { rough: 0.4, metal: 0.5 }),
    brass: K.mat('#d9ac4a', { rough: 0.3, metal: 1 }),
    box: K.mat('#fbfaf4', { rough: 0.5 }),
    inside: K.mat('#f6e5c2', { rough: 0.9 }),
    glass: glassMat(),
  };
  // ground: lawn, gravel+flagstone walk, sidewalk, curb, street
  g.add(T(bb(M.lawn, -60, 60, -0.2, 0, -60, 12.6, { cast: false }), 1, 1));
  g.add(bb(M.side, -60, 60, -0.2, 0.03, 12.6, 14.0, { cast: false }));
  g.add(bb(M.trim, -60, 60, -0.2, 0.06, 14.0, 14.15, { cast: false }));
  g.add(bb(M.asphalt, -60, 60, -0.3, -0.05, 14.15, 30, { cast: false }));
  g.add(bb(M.walk, -0.85, 0.85, -0.2, 0.012, 3.5, 12.6, { cast: false }));
  g.add(K.steppingStones(5, [[0, 3.8], [0.05, 7], [-0.05, 10], [0, 12.3]], { n: 13, across: 2, size: 0.3 }));
  g.add(bb(M.side, 6.3, 9.3, -0.2, 0.025, -3, 12.6, { cast: false }));              // driveway

  // house: one-and-a-half storey bungalow, side gable, brick foundation, butter-yellow clapboard
  const W = 5.0, D = 8.0, H0 = 0.55, H1 = 3.55;
  g.add(bb(M.found, -W, W, 0, H0, -D, 0));
  g.add(bb(M.siding, -W, W, H0, H1, -D, 0));
  for (const sx of [-1, 1]) g.add(bb(M.trim, sx * W - 0.09, sx * W + 0.09, H0, H1, -0.09, 0.07));
  g.add(bb(M.trim, -W - 0.05, W + 0.05, H1 - 0.2, H1, -0.05, 0.08));
  const pitch = 38 * Math.PI / 180, oh = 0.55, run = D / 2 + oh, len = run / Math.cos(pitch);
  const ridgeY = H1 + (D / 2) * Math.tan(pitch) + 0.12;
  for (const s of [1, -1]) {
    const slab = box(M.roof, 2 * W + 0.9, 0.14, len, 0, 0, 0); slab.rotation.x = s * pitch;
    slab.position.set(0, ridgeY - (run / 2) * Math.tan(pitch), -D / 2 + s * run / 2); g.add(slab);
    const fascia = bb(M.trim, -W - 0.45, W + 0.45, 0, 0.22, 0, 0.06); fascia.position.set(0, ridgeY - run * Math.tan(pitch) - 0.14, -D / 2 + s * (run + 0.03)); g.add(fascia);
  }
  g.add(bb(M.trim, -W - 0.45, W + 0.45, ridgeY - 0.02, ridgeY + 0.12, -D / 2 - 0.12, -D / 2 + 0.12));
  for (const sx of [-1, 1]) {
    const sh = new THREE.Shape(); sh.moveTo(-D / 2, 0); sh.lineTo(D / 2, 0); sh.lineTo(0, ridgeY - H1 - 0.1); sh.closePath();
    const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.1, bevelEnabled: false }); geo.rotateY(Math.PI / 2); geo.translate(sx * W - 0.05, H1, -D / 2);
    worldUV(geo, 1.1); const m = new THREE.Mesh(geo, M.siding); m.castShadow = m.receiveShadow = true; g.add(m);
  }
  // front dormer with a window
  {
    const dx = 0, dw = 2.2, dz0 = -1.2, dz1 = 0.6, dy0 = H1 + 0.6, dy1 = dy0 + 1.25;
    g.add(bb(M.siding, dx - dw / 2, dx + dw / 2, H1 - 0.2, dy1, dz0 - 1.5, dz1));
    windowZ(g, M, dx, dy0 - 0.1, 0.9, 0.95, dz1, { curtains: '#d8402f' });
    for (const s of [1, -1]) { const sl = box(M.roof, 1.62, 0.1, 2.3, 0, 0, 0); sl.rotation.z = -s * 0.62; sl.position.set(dx + s * 0.63, dy1 + 0.44, dz0 + 0.65); g.add(sl); }
    { const sh = new THREE.Shape(); sh.moveTo(-dw / 2, 0); sh.lineTo(dw / 2, 0); sh.lineTo(0, 0.8); sh.closePath(); const tg = new THREE.ExtrudeGeometry(sh, { depth: 0.08, bevelEnabled: false }); tg.translate(dx, dy1, dz1 - 0.1); worldUV(tg, 1.1); const tm = new THREE.Mesh(tg, M.siding); tm.castShadow = tm.receiveShadow = true; g.add(tm); }
    g.add(bb(M.trim, dx - 1.25, dx + 1.25, dy1 - 0.05, dy1 + 0.08, dz1, dz1 + 0.06));
  }
  g.add(bb(M.found, 2.6, 3.4, 3.0, ridgeY + 1.0, -6.0, -5.2));                        // chimney
  g.add(bb(M.trim, 2.52, 3.48, ridgeY + 1.0, ridgeY + 1.12, -6.08, -5.12));
  // windows + door
  for (const x of [-3.0, 3.0]) windowZ(g, M, x, 1.2, 1.15, 1.45, 0.0, { shutters: true, curtains: x < 0 ? '#d8402f' : '#2f78c8', box: true, seed: x < 0 ? 4 : 6 });
  const dW = 1.0, dH = 2.15;
  g.add(bb(M.door, -dW / 2, dW / 2, H0, H0 + dH, -0.02, 0.05));
  for (const [px, py, ph] of [[-0.2, 0.3, 0.6], [0.2, 0.3, 0.6]]) g.add(rbox(M.door, 0.32, ph, 0.03, px, H0 + py + ph / 2, 0.065, 0.01));
  g.add(bb(M.glass, -0.38, 0.38, H0 + 1.25, H0 + 1.95, 0.05, 0.06, { cast: false }));
  for (const fx of [-0.13, 0.13]) g.add(bb(M.trim, fx - 0.012, fx + 0.012, H0 + 1.25, H0 + 1.95, 0.055, 0.075));
  g.add(bb(M.trim, -dW / 2 - 0.14, -dW / 2, H0, H0 + dH + 0.14, 0, 0.08));
  g.add(bb(M.trim, dW / 2, dW / 2 + 0.14, H0, H0 + dH + 0.14, 0, 0.08));
  g.add(bb(M.trim, -dW / 2 - 0.22, dW / 2 + 0.22, H0 + dH + 0.1, H0 + dH + 0.26, 0, 0.11));
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.035, 16, 12), M.brass); knob.position.set(0.37, H0 + 1.0, 0.1); g.add(knob);
  const wreath = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.055, 10, 24), K.mat('#ffffff', { map: K.tex.leaves('#3f8f2f', 61, '#f2c84b'), rough: 0.8 })); wreath.position.set(0, H0 + 1.62, 0.12); wreath.castShadow = true; g.add(K.tag(wreath, 'wreath'));
  for (const sx of [-1, 1]) {                                                         // porch lanterns
    const lan = new THREE.Group(); lan.position.set(sx * 0.85, H0 + 1.7, 0.12);
    lan.add(rbox(M.black, 0.17, 0.32, 0.17, 0, 0, 0.04, 0.012));
    lan.add(bb(K.mat('#fff1c8', { emissive: '#ffe2a0', ei: 1.4 }), -0.065, 0.065, -0.11, 0.11, 0.12, 0.13, { cast: false }));
    g.add(K.tag(lan, 'lantern'));
  }
  g.add(K.tag(rbox(M.brass, 0.36, 0.11, 0.02, -0.9, H0 + 2.3, 0.03, 0.01), 'house number'));

  // porch: deck, ceiling, columns, railings, steps
  const PX = 3.9, PZ = 2.5, PY = H0;
  g.add(bb(M.deck, -PX, PX, PY - 0.08, PY, 0, PZ));
  g.add(bb(M.found, -PX - 0.03, PX + 0.03, 0.0, PY - 0.06, PZ - 0.1, PZ + 0.02));
  const roofBack = 3.35, roofFront = 2.95;
  const pr = box(M.roof, 2 * PX + 0.6, 0.12, Math.hypot(PZ + 0.45, roofBack - roofFront), 0, 0, 0);
  pr.rotation.x = Math.atan2(roofBack - roofFront, PZ + 0.45); pr.position.set(0, (roofBack + roofFront) / 2 + 0.14, (PZ + 0.45) / 2 - 0.05); g.add(pr);
  const ceil = bb(M.porchCeil, -PX, PX, 0, 0.03, 0, PZ); ceil.position.y = roofFront - 0.05; g.add(ceil);
  g.add(bb(M.trim, -PX - 0.12, PX + 0.12, roofFront - 0.24, roofFront + 0.03, PZ - 0.16, PZ + 0.12));
  const colX = [-PX + 0.13, -1.2, 1.2, PX - 0.13];
  for (const x of colX) {
    g.add(bb(M.trim, x - 0.11, x + 0.11, PY, roofFront - 0.22, PZ - 0.22, PZ));
    g.add(bb(M.trim, x - 0.15, x + 0.15, PY, PY + 0.24, PZ - 0.26, PZ + 0.04));
    g.add(bb(M.trim, x - 0.15, x + 0.15, roofFront - 0.34, roofFront - 0.22, PZ - 0.26, PZ + 0.04));
  }
  const balGeo = new THREE.BoxGeometry(0.05, 0.74, 0.05);
  const bal = new THREE.InstancedMesh(balGeo, M.trim, 120); let bi = 0; const mtx = new THREE.Matrix4();
  for (const [a, b] of [[colX[0], colX[1]], [colX[2], colX[3]]]) {
    g.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.84, PY + 0.92, PZ - 0.15, PZ - 0.03));
    g.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.06, PY + 0.12, PZ - 0.14, PZ - 0.04));
    for (let x = a + 0.22; x < b - 0.15; x += 0.14) { mtx.makeTranslation(x, PY + 0.47, PZ - 0.09); bal.setMatrixAt(bi++, mtx); }
  }
  for (const sx of [-1, 1]) { g.add(bb(M.trim, sx * PX - 0.045, sx * PX + 0.045, PY + 0.84, PY + 0.92, 0.1, PZ - 0.1)); for (let z = 0.25; z < PZ - 0.2; z += 0.14) { mtx.makeTranslation(sx * (PX - 0.05), PY + 0.47, z); bal.setMatrixAt(bi++, mtx); } }
  bal.count = bi; bal.castShadow = bal.receiveShadow = true; g.add(bal);
  for (let i = 0; i < 3; i++) g.add(bb(M.deck, -1.05, 1.05, 0, PY - i * PY / 3, PZ + i * 0.32, PZ + (i + 1) * 0.32 + 0.02));
  // hanging ferns, rocking chairs, porch swing cushions, pots by the steps, mat, flag
  for (const x of [-2.4, 2.4]) { const hp = K.pottedPlant(70 + x * 3, { r: 0.16, h: 0.18, pot: '#d07a3c', color: '#4ca63a', leaves: 9 }); hp.position.set(x, roofFront - 0.85, PZ - 0.35); g.add(hp); g.add(K.tag(bb(M.black, x - 0.006, x + 0.006, roofFront - 0.68, roofFront - 0.05, PZ - 0.356, PZ - 0.344, { cast: false }), 'hook')); }
  await place(g, manifest, 'rocking_chair', { pos: [-2.5, PY, 1.05], rotY: 0.55, tag: 'rocking chair', sat: 1.6, tint: '#ffffff' });
  await place(g, manifest, 'rocking_chair', { pos: [2.55, PY, 1.0], rotY: -0.5, tag: 'rocking chair', sat: 1.6 });
  for (const [x, c] of [[-2.25, '#d8402f'], [2.3, '#2f78c8']]) { const cu = rbox(K.mat('#ffffff', { map: K.tex.gingham(c) }), 0.42, 0.07, 0.4, x, PY + 0.48, 1.1, 0.03); cu.rotation.y = x < 0 ? 0.55 : -0.5; g.add(K.tag(cu, 'cushion')); }
  for (const x of [-1.3, 1.3]) { const p = K.pottedPlant(80 + x * 5, { r: 0.22, h: 0.38, pot: x < 0 ? '#2f78c8' : '#d8402f', flowers: x < 0 ? '#f4d03f' : '#f07fb2', leaves: 10 }); p.position.set(x, PY, PZ - 0.35); g.add(p); }
  g.add(K.tag(bb(K.mat('#ffffff', { map: K.tex.stripes(['#c8342b', '#f3e6c8'], 6, true) }), -0.48, 0.48, PY, PY + 0.02, 0.2, 0.78, { cast: false }), 'door mat'));
  await place(g, manifest, 'watering_can', { pos: [-1.55, 0, PZ + 1.25], rotY: 0.6, tag: 'watering can', sat: 1.4, tint: '#7fd3c8' });

  // beds along the porch front + side, hydrangeas, boxwoods, flowers
  for (const [x0, x1] of [[-PX - 0.6, -1.25], [1.25, PX + 0.6]]) {
    g.add(bb(M.mulch, x0, x1, 0, 0.05, PZ + 0.02, PZ + 1.05, { cast: false }));
    const fb = K.flowerBed(x0 * 7 + 3, x1 - x0, 0.45, { n: 90, h: 0.32 }); fb.position.set((x0 + x1) / 2, 0.04, PZ + 0.8); g.add(fb);
    for (let i = 0; i < 3; i++) { const x = x0 + 0.5 + i * (x1 - x0 - 1) / 2; const b = K.bush(Math.round(x * 13 + 50), { r: 0.5, n: 4, color: '#3c8f3a', flowers: i === 1 ? '#7f8ff0' : (i ? '#f07fb2' : null) }); b.position.set(x, 0.03, PZ + 0.38); g.add(b); }
  }
  for (const sx of [-1, 1]) for (let i = 0; i < 3; i++) { const b = K.bush(200 + i * 7 + sx * 3, { r: 0.45 + 0.1 * (i % 2), n: 4, color: '#3d9a3a', flowers: i === 1 ? '#f4f4f4' : null }); b.position.set(sx * (W + 0.5), 0.03, -0.5 - i * 1.9); g.add(b); }

  // front fence (white pickets) with a gate gap at the walk, side fences, mailbox at the curb
  if (opt.frontFence) g.add(K.picketFence(-9, 9, 12.25, { gap: [-0.95, 0.95], h: 0.95 }));
  for (const [x, z, w, d, sd] of (opt.fgBeds || [])) { const fb = K.flowerBed(sd ?? 97, w, d, { n: Math.round(w * d * 140), h: 0.42, size: 0.04 }); fb.position.set(x, 0.0, z); g.add(fb); const bu = K.bush(sd ?? 97, { r: 0.35, n: 3, flowers: '#f07fb2' }); bu.position.set(x + w * 0.25, 0, z - d * 0.2); g.add(bu); }
  for (const sx of [-1, 1]) { const f = K.picketFence(-12.2, 0, 0, { h: 0.95 }); f.rotation.y = Math.PI / 2; f.position.set(sx * 9, 0, 0.05); g.add(f); }
  const fbF = K.flowerBed(91, 7.6, 0.5, { n: 150, h: 0.3 }); fbF.position.set(-5.0, 0.0, 11.85); g.add(fbF);
  const fbG = K.flowerBed(92, 7.6, 0.5, { n: 150, h: 0.3 }); fbG.position.set(5.0, 0.0, 11.85); g.add(fbG);
  {
    const mb = new THREE.Group(); mb.position.set(...(opt.mailbox || [1.45, 0, 13.0])); mb.rotation.y = opt.mailboxRotY ?? 0;
    mb.add(bb(K.mat('#7a4a28'), -0.05, 0.05, 0, 1.05, -0.05, 0.05));
    mb.add(bb(K.mat('#7a4a28'), -0.07, 0.07, 0.98, 1.04, -0.32, 0.14));
    const body = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.18, 0.52, 3, 0.02), K.mat('#2f5fa8', { rough: 0.4 })); body.position.set(0, 1.13, -0.1); body.castShadow = true; mb.add(body);
    const top = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.52, 24, 1, false, -Math.PI / 2, Math.PI), K.mat('#2f5fa8', { rough: 0.4 })); top.rotation.x = Math.PI / 2; top.position.set(0, 1.22, -0.1); top.castShadow = true; mb.add(top);
    mb.add(bb(K.mat('#d8342b'), 0.11, 0.125, 1.1, 1.38, -0.2, -0.16)); mb.add(bb(K.mat('#d8342b'), 0.11, 0.125, 1.32, 1.38, -0.2, -0.06));
    const fb = K.flowerBed(93, 0.6, 0.6, { n: 40, h: 0.35, palette: ['#f5c242', '#ff8a3d', '#e8413c'] }); mb.add(fb); fb.userData.prop = null;
    g.add(K.tag(mb, 'mailbox'));
  }
  // yard props: red wagon, bird bath, bench, bicycle, garden gnome-free (US yard)
  {
    const wg = new THREE.Group(); wg.position.set(-3.2, 0, 7.6); wg.rotation.y = 0.7;
    wg.add(rbox(K.mat('#d8342b', { rough: 0.35 }), 0.9, 0.18, 0.45, 0, 0.27, 0, 0.02));
    for (const [x, z] of [[-0.32, -0.24], [0.32, -0.24], [-0.32, 0.24], [0.32, 0.24]]) { const wh = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.035, 8, 18), K.mat('#2b2b30')); wh.position.set(x, 0.12, z); wg.add(wh); const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.05, 12), K.mat('#e8e8e8', { metal: 0.6, rough: 0.3 })); hub.rotation.x = Math.PI / 2; hub.position.set(x, 0.12, z); wg.add(hub); }
    const hd = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.7, 8), K.mat('#2b2b30')); hd.position.set(0.7, 0.4, 0); hd.rotation.z = 1.0; wg.add(hd);
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.11, 18, 12), K.mat('#ffffff', { map: K.tex.stripes(['#f5c242', '#2f78c8', '#e8413c', '#ffffff'], 4, true) })); ball.position.set(-0.15, 0.47, 0); wg.add(ball);
    g.add(K.tag(wg, 'wagon'));
    const bbth = new THREE.Group(); bbth.position.set(4.6, 0, 6.2);
    bbth.add(new THREE.Mesh(new THREE.LatheGeometry([[0.001, 0], [0.18, 0], [0.12, 0.08], [0.07, 0.3], [0.06, 0.62], [0.12, 0.66], [0.32, 0.7], [0.34, 0.76], [0.3, 0.76], [0.001, 0.72]].map(([x, y]) => new THREE.Vector2(x, y)), 24), K.mat('#d9d1c0', { rough: 0.8 })));
    bbth.add(new THREE.Mesh(new THREE.CircleGeometry(0.28, 20).rotateX(-Math.PI / 2), K.mat('#6fc3e8', { rough: 0.1 })).translateY(0.74));
    bbth.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); g.add(K.tag(bbth, 'bird bath'));
    const fbB = K.flowerBed(94, 1.2, 1.2, { n: 60, h: 0.3, palette: ['#9a6ad6', '#ffffff', '#f07fb2'] }); fbB.position.set(4.6, 0, 6.2); g.add(fbB);
    const bench = new THREE.Group(); bench.position.set(-5.8, 0, 4.6); bench.rotation.y = 0.5;
    const bw = K.mat('#ffffff', { map: K.tex.planks('#8fc2d8', 9, 3) });
    for (let i = 0; i < 3; i++) bench.add(rbox(bw, 1.4, 0.04, 0.12, 0, 0.45, -0.15 + i * 0.14, 0.01));
    for (let i = 0; i < 2; i++) { const b = rbox(bw, 1.4, 0.1, 0.03, 0, 0.62 + i * 0.16, -0.24, 0.01); bench.add(b); }
    for (const x of [-0.6, 0.6]) for (const z of [-0.2, 0.15]) bench.add(rbox(K.mat('#2b2b30'), 0.05, 0.45, 0.05, x, 0.225, z, 0.01));
    bench.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); g.add(K.tag(bench, 'bench'));
  }
  // path lights along the walk, pots on the steps, birdhouse, bicycle, porch table with lemonade
  for (let z = 4.4; z < 11.6; z += 1.35) for (const x of [-0.98, 0.98]) { const pl = K.pathLight(); pl.position.set(x, 0, z + (x > 0 ? 0.6 : 0)); g.add(pl); }
  [[-0.88, PZ + 0.18, '#c8643a', '#e8413c'], [0.88, PZ + 0.18, '#c8643a', '#f5c242'], [-0.88, PZ + 0.5, '#2f78c8', '#f07fb2'], [0.88, PZ + 0.5, '#d8402f', '#ffffff']].forEach(([x, z, pc, fl], i) => { const p = K.pottedPlant(820 + i, { r: 0.12, h: 0.16, pot: pc, flowers: fl, leaves: 6 }); p.position.set(x, PY - (z > PZ + 0.3 ? PY / 3 : 0) , z); g.add(p); });
  { const b = K.birdhouse(); b.position.set(2.3, 0, 6.5); g.add(b); }
  { const b = K.bicycle(); b.position.set(-2.75, 0, 3.35); b.rotation.y = 0.15; b.rotation.z = 0.12; g.add(b); }
  { const t = new THREE.Group(); t.position.set(-1.9, PY, 1.35); t.add(new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.03, 20), M.trim).translateY(0.5)); t.add(new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.05, 0.5, 8), M.trim).translateY(0.25)); const jug = K.jar(0.2, 0.05, '#f6e27a', '#f6e27a', false); jug.userData.prop = null; jug.position.y = 0.515; t.add(jug); for (const a of [0, 2]) { const gl = K.jar(0.1, 0.025, '#f6e27a', '#ffffff', false); gl.userData.prop = null; gl.position.set(Math.cos(a) * 0.14, 0.515, Math.sin(a) * 0.14); t.add(gl); } t.traverse(o => { if (o.isMesh) o.castShadow = true; }); g.add(K.tag(t, 'lemonade table')); }
  { const fl = new THREE.Group(); fl.position.set(PX - 0.13, PY + 1.6, PZ + 0.02); const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 1.0, 6), M.brass); pole.rotation.z = -0.9; pole.position.set(0.38, 0.27, 0.05); fl.add(pole); const ft = K.tex.stripes(['#c8342b', '#ffffff'], 13, false); const flag = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.4, 8, 2), K.mat('#ffffff', { map: ft, side: THREE.DoubleSide })); flag.position.set(0.62, 0.18, 0.06); flag.rotation.z = -0.9 + Math.PI / 2 - 0.65; fl.add(flag); const cn = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.2), K.mat('#2a4a8c', { side: THREE.DoubleSide })); cn.position.set(0.52, 0.33, 0.065); cn.rotation.z = flag.rotation.z; fl.add(cn); g.add(K.tag(fl, 'flag')); }
  // vegetable / flower garden on the left side yard with a low border
  {
    const fb1 = K.flowerBed(95, 2.8, 1.4, { n: 200, h: 0.35, palette: ['#e8413c', '#f5c242', '#ffffff', '#ff8a3d'] }); fb1.position.set(-6.4, 0, 8.4); g.add(fb1);
    g.add(bb(M.mulch, -7.85, -4.95, 0, 0.04, 7.65, 9.15, { cast: false }));
    for (const [x0, x1, z0, z1] of [[-7.95, -4.85, 7.55, 7.65], [-7.95, -4.85, 9.15, 9.25], [-7.95, -7.85, 7.55, 9.25], [-4.95, -4.85, 7.55, 9.25]]) g.add(bb(K.mat('#ffffff', { map: K.tex.planks('#b9773f', 12, 2) }), x0, x1, 0, 0.16, z0, z1));
  }
  // grass clumps everywhere on the lawn (not on the walk / beds / driveway)
  g.add(K.grassClumps(7, -9, 9, 3.6, 12.6, opt.grass ?? 2200, { avoid: [[-0.9, 0.9, 3.4, 12.7], [-7.9, -4.9, 7.5, 9.3]], size: 0.1 }));
  for (const [x0, x1] of [[-9, -0.9], [0.9, 9]]) g.add(K.lawnFlowers(x0 * 3 + 11, x0, x1, 3.8, 12.5, 420));
  for (const t of (opt.extraTrees || [])) { const tr = K.tree(500 + t.seed, { castShadow: t.z > -5, ...t }); tr.position.set(t.x, 0, t.z); tr.rotation.y = t.seed; g.add(tr); }
  g.add(K.grassClumps(8, -14, 14, -14, 3.6, 900, { avoid: [[-5.2, 5.2, -8.2, 3.7], [6.2, 9.4, -3.2, 13]], size: 0.18 }));

  // r3 yard dressing: garden fences either side of the front lawn, raised vegetable bed, bird bath + birdhouse in view,
  // hanging flower baskets, pumpkins on the steps, hose reel, wind chime, distant farmhouses on the far hill
  if (opt.yardFences !== false) for (const [x, z0, z1] of [[-2.45, 3.65, 9.4], [2.6, 3.65, 9.4]]) { const f = K.picketFence(z0, z1, 0, { h: 0.82 }); f.rotation.y = -Math.PI / 2; f.position.set(x, 0, 0); g.add(f); }
  { const vb = P3.vegBed(71, 1.9, 0.75); vb.rotation.y = Math.PI / 2; vb.position.set(-1.95, 0, 5.3); g.add(vb); }
  { const bb2 = g.children.find(o => o.userData.prop === 'bird bath'); if (bb2) bb2.position.set(1.9, 0, 6.3); const fbB2 = g.children.find(o => o.userData.prop === 'flower bed' && Math.abs(o.position.x - 4.6) < 0.01); if (fbB2) fbB2.position.set(1.9, 0, 6.3); }
  { const bh = g.children.find(o => o.userData.prop === 'birdhouse'); if (bh) bh.position.set(2.25, 0, 4.6); }
  for (const [x, fl] of [[-1.75, '#e8413c'], [1.75, '#f07fb2'], [-3.2, '#9a6ad6'], [3.2, '#f5c242']]) { const hb = P3.hangingBasket(60 + Math.round(x * 10), { flowers: fl, drop: 0.42 }); hb.position.set(x, roofFront - 0.05, PZ - 0.32); g.add(hb); }
  [[-0.66, PZ + 0.5, 1, 0.8, PY - PY / 3], [0.68, PZ + 0.17, 2, 0.75, PY], [-0.6, PZ + 0.82, 3, 0.62, PY - 2 * PY / 3]].forEach(([x, z, sd, sc, y]) => { const pk = P3.pumpkin(sd, sc); pk.position.set(x, y, z); g.add(pk); });
  { const hr = P3.hoseReel(); hr.position.set(1.6, 0, 4.25); hr.rotation.y = -0.4; g.add(hr); }
  { const wc = P3.windChime(); wc.position.set(0.95, roofFront - 0.05, PZ - 0.25); g.add(wc); }
  { const hill = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 16, 0, Math.PI * 2, 0, Math.PI / 2), K.mat('#7cc24a', { map: K.tex.grass(52), rough: 0.95, emissive: '#7cc24a', ei: 0.25 })); hill.scale.set(70, 60, 22); hill.position.set(-8, 0, -100); hill.receiveShadow = false; g.add(hill);
    [[-24, 55.5, -92, 1], [-12, 54.8, -90, 2], [2, 55.5, -91, 3], [13, 55.4, -93, 4]].forEach(([x, y, z, sd]) => { const fh = P3.farHouse(sd); fh.position.set(x, y - 1.5, z); g.add(fh); });
    for (let i = 0; i < 16; i++) { const t = K.tree(880 + i, { kind: i % 3 ? 'round' : 'pine', h: 6 + (i % 4), clusters: 10, cards: 6, castShadow: false }); const x = -32 + i * 3.6; const yy = 60 * Math.sqrt(Math.max(0, 1 - Math.pow((x + 8) / 70, 2))) * 0.92 - 2; t.position.set(x, yy, -88 + (i % 3) * 1.5); t.userData.prop = null; g.add(t); }
  }
  // trees: maple right front, dogwoods (pink blossom) left + right, pines and oaks behind the house, a back tree line
  const trees = [
    { x: 6.8, z: 5.2, kind: 'round', h: 8.5, seed: 1 }, { x: -6.9, z: 3.6, kind: 'blossom', h: 5.2, seed: 2 }, { x: 7.6, z: -2.2, kind: 'blossom', h: 5.0, seed: 3, blossom: '#ffffff' },
    { x: -8.0, z: -4.5, kind: 'round', h: 7.5, seed: 4, color: '#5aa83a' }, { x: -2.4, z: -12.5, kind: 'pine', h: 12, seed: 5 }, { x: 1.4, z: -14, kind: 'pine', h: 13.5, seed: 6 },
    { x: 4.8, z: -12.0, kind: 'round', h: 10, seed: 7, color: '#66b23e' }, { x: -5.6, z: -15, kind: 'pine', h: 11, seed: 8 }, { x: 8.8, z: -10, kind: 'pine', h: 10, seed: 9 },
    { x: -11.5, z: 1, kind: 'round', h: 8, seed: 10, color: '#4c9a38' }, { x: 12, z: 2, kind: 'round', h: 7.5, seed: 11 }, { x: -12.5, z: 9, kind: 'blossom', h: 4.5, seed: 12, blossom: '#f7c6dc' },
    { x: 12.5, z: 10.5, kind: 'round', h: 6.5, seed: 13, color: '#78b83c' }, { x: 0, z: -20, kind: 'round', h: 11, seed: 14 }, { x: -9, z: -20, kind: 'round', h: 9, seed: 15, color: '#5aa83a' },
    { x: 9, z: -20, kind: 'pine', h: 12, seed: 16 }, { x: 15, z: -6, kind: 'pine', h: 11, seed: 17 }, { x: -15, z: -8, kind: 'pine', h: 12, seed: 18 },
  ];
  for (const t of trees) { const tr = K.tree(100 + t.seed, { castShadow: t.z > -5, ...t }); tr.position.set(t.x, 0, t.z); tr.rotation.y = t.seed; g.add(tr); }
  // layered tree line behind the house: three receding rows on rising ground (broadleaf + pines; fog thins the far rows)
  g.add(K.treeLine(31, [
    { z: -20, x0: -30, x1: 30, step: 4.0, h: 13, y: 2.0, pine: 0.3, clusters: 20, cards: 14, skip: () => false },
    { z: -30, x0: -40, x1: 40, step: 4.6, h: 15, y: 5.0, pine: 0.4, clusters: 16, cards: 12, greens: ['#4a9a3a', '#5aa83a', '#3f8f32', '#6db04a'], blossom: 0.12 },
    { z: -42, x0: -55, x1: 55, step: 5.5, h: 17, y: 9.0, pine: 0.5, clusters: 14, cards: 10, greens: ['#4f9a52', '#5aa35c', '#468f4a'] },
  ]));
  // neighbour houses (mint and coral), partly seen past the side fences
  for (const [x, mat, roof, door] of [[-17, M.siding2, M.roof2, '#f5c242'], [17.5, M.siding3, M.roof, '#2f78c8']]) {
    const hs = new THREE.Group(); hs.position.set(x, 0, -2);
    hs.add(bb(M.found, -4.5, 4.5, 0, 0.5, -8, 0)); hs.add(bb(mat, -4.5, 4.5, 0.5, 4.2, -8, 0));
    for (const s of [1, -1]) { const slab = box(roof, 9.8, 0.12, 4.6 / Math.cos(pitch), 0, 0, 0); slab.rotation.x = s * pitch; slab.position.set(0, 4.2 + 4 * Math.tan(pitch) - (4.6 / 2) * Math.tan(pitch) + 0.12, -4 + s * 4.6 / 2); hs.add(slab); }
    for (const sx of [-1, 1]) { const sh = new THREE.Shape(); sh.moveTo(-4, 0); sh.lineTo(4, 0); sh.lineTo(0, 4 * Math.tan(pitch)); sh.closePath(); const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.1, bevelEnabled: false }); geo.rotateY(Math.PI / 2); geo.translate(sx * 4.5 - 0.05, 4.2, -4); worldUV(geo, 1.1); const m = new THREE.Mesh(geo, mat); m.castShadow = m.receiveShadow = true; hs.add(m); }
    for (const wx of [-2.6, 2.6]) windowZ(hs, M, wx, 1.2, 1.0, 1.4, 0, { shutters: true });
    hs.add(bb(K.mat(door), -0.5, 0.5, 0.5, 2.6, -0.02, 0.05));
    g.add(K.tag(hs, 'neighbour house'));
  }
  // distant hills, sky clouds
  g.add(K.hills(5, { layers: [{ z: -60, h: 14, col: '#63b043', trees: 110 }, { z: -110, h: 62, col: '#5aa35c', trees: 110 }, { z: -170, h: 105, col: '#5b95c4', trees: 0, ridges: true }, { z: -240, h: 150, col: '#86b5da', trees: 0, ridges: true }] }));
  const cl = opt.clouds || [[-30, 80, -150, 16], [12, 96, -170, 20], [38, 70, -140, 14], [-10, 62, -120, 11], [28, 110, -190, 22], [-42, 100, -175, 18]];
  cl.forEach(([x, y, z, s], i) => { const c = K.cloud(400 + i, s); c.position.set(x, y, z); g.add(c); });
  return { group: g, ground: 0 };
}

// ============================== INTERIOR: American farmhouse kitchen ==============================
export async function buildKitchen(scene, manifest, opt = {}) {
  const g = new THREE.Group(); scene.add(g);
  const M = {
    floor: K.mat('#ffffff', { map: P3.checkerTex('#f1e4c8', '#c9603e', 4, 7), scale: 1.25, rot: Math.PI / 4, rough: 0.5 }),
    wall: K.mat('#f7e9cc', { rough: 0.9 }),
    wains: K.mat('#ffffff', { map: K.tex.stripes(['#a9d0b8', '#9cc4ac'], 16, true), scale: 1.0, rough: 0.6 }),
    ceil: K.mat('#fbf1dc', { rough: 0.95 }),
    beam: K.mat('#ffffff', { map: K.tex.planks('#9b5f33', 22, 2), scale: 1.5 }),
    tile: K.mat('#ffffff', { map: K.tex.tiles('#4fa597', '#f4efe2', 4, 10, 5), scale: 0.6, rough: 0.35 }),
    tile2: K.mat('#ffffff', { map: K.tex.tiles('#f2f0ea', '#cfc8b8', 4, 4, 6, false), scale: 0.4, rough: 0.35 }),
    butcher: K.mat('#ffffff', { map: K.tex.planks('#e0a462', 23, 8), scale: 1.2, rough: 0.45 }),
    lower: K.mat('#7fb08e', { rough: 0.5 }), lowerDark: K.mat('#6a9c7a', { rough: 0.5 }),
    upper: K.mat('#fbf6ea', { rough: 0.45 }),
    island: K.mat('#ffffff', { map: K.tex.stripes(['#6fa8de', '#5f98d0'], 12, true), scale: 0.5, rough: 0.45 }), islandDark: K.mat('#5a92cc', { rough: 0.45 }),
    trim: K.mat('#fbf8f0', { rough: 0.45 }),
    steel: K.mat('#d4d8de', { rough: 0.3, metal: 0.85 }),
    dark: K.mat('#3a3b42', { rough: 0.4, metal: 0.4 }),
    brass: K.mat('#d9ac4a', { rough: 0.28, metal: 1 }),
    copper: K.mat('#d8814a', { rough: 0.3, metal: 0.9 }),
    shelf: K.mat('#ffffff', { map: K.tex.planks('#b06d3a', 24, 2), scale: 1.2 }),
    fridge: K.mat('#9ad9c8', { rough: 0.3 }),
    enamel: K.mat('#e2552f', { rough: 0.3 }),
    glass: glassMat(), white: K.mat('#fbf8f0', { rough: 0.35 }),
  };
  const X0 = -2.8, X1 = 2.8, Z0 = -3.0, Z1 = 3.0, HH = 2.7, TT = 0.15;
  g.add(bb(M.floor, X0, X1, -0.1, 0, Z0, Z1, { cast: false }));
  g.add(bb(M.ceil, X0 - TT, X1 + TT, HH, HH + 0.12, Z0 - TT, Z1 + TT));
  for (let i = 0; i < 5; i++) { const z = Z0 + 0.6 + i * 1.2; g.add(K.tag(bb(M.beam, X0, X1, HH - 0.2, HH, z - 0.09, z + 0.09), 'beam')); }
  const wb = [-1.15, -0.05, 1.12, 2.12];                  // back window x0, x1, y0, y1
  const dr = [-2.2, -1.4, 2.05];                          // doorway in the back wall to a sunny mudroom: x0, x1, top
  g.add(bb(M.wall, X0 - TT, dr[0], 0, HH, Z0 - TT, Z0));
  g.add(bb(M.wall, dr[1], wb[0], 0, HH, Z0 - TT, Z0));
  g.add(bb(M.wall, dr[0], dr[1], dr[2], HH, Z0 - TT, Z0));
  g.add(bb(M.wall, wb[1], X1 + TT, 0, HH, Z0 - TT, Z0));
  g.add(bb(M.wall, wb[0], wb[1], 0, wb[2], Z0 - TT, Z0));
  g.add(bb(M.wall, wb[0], wb[1], wb[3], HH, Z0 - TT, Z0));
  const rw = [-1.95, -0.55, 1.0, 2.2];                    // right window z0, z1, y0, y1
  g.add(bb(M.wall, X1, X1 + TT, 0, HH, Z0, rw[0])); g.add(bb(M.wall, X1, X1 + TT, 0, HH, rw[1], Z1));
  g.add(bb(M.wall, X1, X1 + TT, 0, rw[2], rw[0], rw[1])); g.add(bb(M.wall, X1, X1 + TT, rw[3], HH, rw[0], rw[1]));
  g.add(bb(M.wall, X0 - TT, X0, 0, HH, Z0, Z1)); g.add(bb(M.wall, X0, X1, 0, HH, Z1, Z1 + TT));
  // doorway casing + the mudroom behind it (daylit: its own window onto the garden, bench, boots, plant, picture, calendar)
  for (const [a, b2, c, d] of [[dr[0] - 0.1, dr[0], 0, dr[2] + 0.1], [dr[1], dr[1] + 0.1, 0, dr[2] + 0.1], [dr[0] - 0.12, dr[1] + 0.12, dr[2], dr[2] + 0.13]]) g.add(bb(M.trim, a, b2, c, d, Z0, Z0 + 0.04));
  const back = new THREE.Group(); g.add(back);
  {
    const RX0 = -3.0, RX1 = -1.2, RZ0 = -4.7, RZ1 = Z0 - TT; const wy = [0.85, 2.0], wx = [-2.6, -1.75];
    const rw2 = K.mat('#f6e3a6', { rough: 0.9 }); const wsid = K.mat('#ffffff', { map: K.tex.clapboard('#f7f2e6', 9), scale: 1.1 });
    back.add(bb(M.floor, RX0, RX1, -0.1, 0, RZ0, RZ1, { cast: false }));
    back.add(bb(M.ceil, RX0 - 0.1, RX1 + 0.1, HH, HH + 0.1, RZ0 - 0.1, RZ1, { cast: false }));
    back.add(bb(rw2, RX0 - 0.1, RX0, 0, HH, RZ0, RZ1)); back.add(bb(wsid, RX1, RX1 + 0.1, 0, HH, RZ0 - 0.1, RZ1));
    back.add(bb(rw2, RX0, wx[0], 0, HH, RZ0 - 0.1, RZ0)); back.add(bb(rw2, wx[1], RX1, 0, HH, RZ0 - 0.1, RZ0));
    back.add(bb(rw2, wx[0], wx[1], 0, wy[0], RZ0 - 0.1, RZ0)); back.add(bb(rw2, wx[0], wx[1], wy[1], HH, RZ0 - 0.1, RZ0));
    back.add(bb(M.wains, RX0, RX1, 0, 0.9, RZ0, RZ0 + 0.02)); back.add(bb(M.trim, RX0, RX1, 0.88, 0.93, RZ0, RZ0 + 0.05));
    for (const [a, b2, c, d] of [[wx[0] - 0.08, wx[0], wy[0] - 0.06, wy[1] + 0.08], [wx[1], wx[1] + 0.08, wy[0] - 0.06, wy[1] + 0.08], [wx[0] - 0.08, wx[1] + 0.08, wy[1], wy[1] + 0.08], [wx[0] - 0.12, wx[1] + 0.12, wy[0] - 0.06, wy[0]]]) back.add(bb(M.trim, a, b2, c, d, RZ0, RZ0 + 0.05));
    back.add(bb(M.trim, (wx[0] + wx[1]) / 2 - 0.02, (wx[0] + wx[1]) / 2 + 0.02, wy[0], wy[1], RZ0 - 0.06, RZ0 - 0.03)); back.add(bb(M.trim, wx[0], wx[1], (wy[0] + wy[1]) / 2 - 0.02, (wy[0] + wy[1]) / 2 + 0.02, RZ0 - 0.06, RZ0 - 0.03));
    for (const sx of [wx[0] - 0.16, wx[1] + 0.16]) { const c = K.curtain(0.3, 1.1, { color: '#2f78c8' }); c.position.set(sx, wy[1] + 0.12, RZ0 + 0.08); back.add(c); }
    const bench = new THREE.Group(); bench.position.set(-2.18, 0, RZ0 + 0.25);
    bench.add(rbox(K.mat('#ffffff', { map: K.tex.planks('#c27c45', 7, 2) }), 0.9, 0.05, 0.34, 0, 0.44, 0, 0.01)); for (const x of [-0.4, 0.4]) bench.add(rbox(K.mat('#7fb08e'), 0.05, 0.42, 0.3, x, 0.21, 0, 0.01));
    bench.add(rbox(K.mat('#ffffff', { map: K.tex.gingham('#d8402f') }), 0.6, 0.06, 0.3, 0.05, 0.495, 0, 0.02)); back.add(K.tag(bench, 'bench'));
    const bt = P3.boots('#e8b23a'); bt.position.set(-2.0, 0, RZ0 + 0.55); back.add(bt);
    const pl = K.pottedPlant(777, { r: 0.12, h: 0.18, pot: '#d07a3c', color: '#4ca63a', leaves: 9 }); pl.position.set(-1.5, 0, RZ0 + 0.3); back.add(pl);
    const bk = P3.eggBasket(31); bk.position.set(-2.5, 0.47, RZ0 + 0.25); bk.userData.prop = 'basket'; back.add(bk);
  }
  // beadboard wainscot on the side walls + a door to a sunny hall on the left wall
  g.add(bb(M.wains, X0, X0 + 0.02, 0, 1.0, Z0 + 0.6, Z1)); g.add(bb(M.trim, X0, X0 + 0.05, 0.98, 1.04, Z0 + 0.6, Z1));
  g.add(bb(M.wains, X1 - 0.02, X1, 0, 0.9, -0.4, Z1)); g.add(bb(M.trim, X1 - 0.05, X1, 0.88, 0.94, -0.4, Z1));
  for (const [a, b, c, d] of [[X0, X0 + 0.06, Z0, Z1], [X1 - 0.06, X1, Z0, Z1]]) g.add(bb(M.trim, a, b, HH - 0.09, HH, c, d));
  g.add(bb(M.trim, X0, X1, HH - 0.09, HH, Z0, Z0 + 0.06));
  // back window: trim, sill with potted herbs, gingham curtains + valance
  for (const [a, b, c, d] of [[wb[0] - 0.09, wb[0], wb[2] - 0.09, wb[3] + 0.09], [wb[1], wb[1] + 0.09, wb[2] - 0.09, wb[3] + 0.09], [wb[0], wb[1], wb[3], wb[3] + 0.09]]) g.add(bb(M.trim, a, b, c, d, Z0, Z0 + 0.035));
  g.add(bb(M.trim, wb[0] - 0.04, wb[1] + 0.04, wb[2] - 0.03, wb[2] + 0.03, Z0 - 0.1, Z0 + 0.1));
  g.add(bb(M.trim, (wb[0] + wb[1]) / 2 - 0.02, (wb[0] + wb[1]) / 2 + 0.02, wb[2], wb[3], Z0 - 0.09, Z0 - 0.06));
  g.add(bb(M.trim, wb[0], wb[1], (wb[2] + wb[3]) / 2 - 0.02, (wb[2] + wb[3]) / 2 + 0.02, Z0 - 0.09, Z0 - 0.06));
  for (const s of [-1, 1]) { const c = K.curtain(0.42, 1.15, { color: '#d8402f' }); c.position.set((s < 0 ? wb[0] - 0.12 : wb[1] + 0.12), wb[3] + 0.12, Z0 + 0.09); g.add(c); }
  { const v = K.curtain(wb[1] - wb[0] + 0.5, 0.22, { color: '#d8402f', folds: 9 }); v.position.set((wb[0] + wb[1]) / 2, wb[3] + 0.15, Z0 + 0.12); g.add(v); }
  g.add(K.tag(bb(M.brass, wb[0] - 0.35, wb[1] + 0.35, wb[3] + 0.13, wb[3] + 0.15, Z0 + 0.07, Z0 + 0.09), 'curtain rod'));
  [[-1.05, '#c8643a', null], [-0.65, '#f2f0ea', '#f4f4f4'], [-0.25, '#2f78c8', '#f07fb2']].forEach(([x, pc, fl], i) => { const p = K.pottedPlant(500 + i, { r: 0.065, h: 0.1, pot: pc, flowers: fl, leaves: 6 }); p.position.set(x, wb[2] + 0.03, Z0 + 0.0); g.add(p); });
  // right window (side wall) with curtains
  for (const [a, b, c, d] of [[rw[0] - 0.09, rw[0], rw[2] - 0.09, rw[3] + 0.09], [rw[1], rw[1] + 0.09, rw[2] - 0.09, rw[3] + 0.09], [rw[0], rw[1], rw[3], rw[3] + 0.09]]) g.add(bb(M.trim, X1 - 0.035, X1, c, d, a, b));
  g.add(bb(M.trim, X1 - 0.18, X1 + 0.05, rw[2] - 0.03, rw[2] + 0.03, rw[0] - 0.05, rw[1] + 0.05));
  g.add(bb(M.glass, X1 + 0.05, X1 + 0.06, rw[2], rw[3], rw[0], rw[1], { cast: false })); g.add(bb(M.trim, X1 + 0.04, X1 + 0.08, rw[2], rw[3], (rw[0] + rw[1]) / 2 - 0.02, (rw[0] + rw[1]) / 2 + 0.02));
  for (const s of [0, 1]) { const c = K.curtain(0.4, 1.3, { color: '#d8402f' }); c.rotation.y = -Math.PI / 2; c.position.set(X1 - 0.1, rw[3] + 0.12, s ? rw[1] + 0.14 : rw[0] - 0.14); g.add(c); }
  // back-window glass is open air: the garden is seen through it
  const ext = new THREE.Group(); g.add(ext);
  // ---------- outside (r3: daylit, never shadowed by the kitchen box, self-lit so the window reads bright): lawn, garden beds, picket fence, trees, a red barn-style shed, hills, sky
  {
    const lawn = K.mat('#ffffff', { map: K.tex.grass(), scale: 3.0 });
    ext.add(bb(lawn, -40, 40, -0.6, -0.5, -60, -3.2, { cast: false })); ext.add(bb(lawn, 3.0, 40, -0.6, -0.5, -60, 30, { cast: false }));
    const f1 = K.picketFence(-12, 12, -9.0, { h: 1.0 }); f1.position.y = -0.5; ext.add(f1);
    const fb = K.flowerBed(600, 8, 0.8, { n: 220, h: 0.38 }); fb.position.set(-1.2, -0.5, -8.3); ext.add(fb);
    const fb2 = K.flowerBed(601, 3, 1.2, { n: 120, h: 0.45 }); fb2.position.set(0.45, -0.5, -4.7); ext.add(fb2);
    for (let i = 0; i < 6; i++) { const b = K.bush(610 + i, { r: 0.55, n: 4, flowers: i % 2 ? '#f07fb2' : null }); b.position.set(-4 + i * 1.6, -0.5, -6.9 - (i % 2) * 0.7); ext.add(b); }
    const kt = [{ x: -4.6, z: -11.5, kind: 'blossom', h: 5, seed: 1 }, { x: 3.6, z: -14, kind: 'round', h: 7.5, seed: 2 }, { x: -7.5, z: -15, kind: 'round', h: 8, seed: 3 }, { x: 6.5, z: -12, kind: 'blossom', h: 4.8, seed: 4, blossom: '#ffffff' }, { x: -0.5, z: -22, kind: 'pine', h: 12, seed: 5 }, { x: 4.5, z: -24, kind: 'pine', h: 11, seed: 6 }, { x: -5.5, z: -25, kind: 'pine', h: 13, seed: 7 }, { x: 9, z: -6, kind: 'round', h: 7, seed: 8 }, { x: 10, z: -1, kind: 'blossom', h: 5, seed: 9 }];
    for (const t of kt) { const tr = K.tree(700 + t.seed, t); tr.position.set(t.x, -0.5, t.z); tr.rotation.y = t.seed; ext.add(tr); }
    const shed = new THREE.Group(); shed.position.set(3.2, -0.5, -16);
    shed.add(bb(K.mat('#ffffff', { map: K.tex.planks('#c0392b', 31, 8), rot: Math.PI / 2, scale: 1.5 }), -1.5, 1.5, 0, 2.3, -2, 0));
    for (const s of [1, -1]) { const sl = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.09, 2.5), K.mat('#5f6f86', { rough: 0.8 })); sl.rotation.z = s * 0.62; sl.position.set(s * 0.74, 2.78, -1); sl.castShadow = true; shed.add(sl); }
    { const sh = new THREE.Shape(); sh.moveTo(-1.5, 0); sh.lineTo(1.5, 0); sh.lineTo(0, 1.05); sh.closePath(); const tg2 = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, { depth: 2, bevelEnabled: false }), K.mat('#c0392b')); tg2.position.set(0, 2.3, -2); shed.add(tg2); }
    shed.add(bb(M.trim, -0.5, 0.5, 0, 1.9, 0, 0.04)); shed.add(bb(K.mat('#fbf8f0'), -0.48, 0.48, 0.9, 0.98, 0.04, 0.06));
    ext.add(K.tag(shed, 'shed'));
    ext.add(K.grassClumps(620, -10, 10, -20, -3.3, 1500, { y: -0.5, size: 0.2, avoid: [[-6, 6, -9.2, -8.7]] }));
    ext.add(K.hills(6, { x: 0, layers: [{ z: -55, h: 4, col: '#7cc24a', trees: 60 }, { z: -95, h: 9, col: '#6db556', trees: 50 }, { z: -160, h: 16, col: '#7fb0d6', trees: 0, ridges: true }] }));
    [[-14, 22, -110, 12], [12, 30, -130, 14], [-2, 40, -150, 16], [26, 18, -100, 9]].forEach(([x, y, z, s], i) => { const c = K.cloud(800 + i, s); c.position.set(x, y, z); ext.add(c); });
  }
  ext.traverse(o => { if (o.isMesh) { o.receiveShadow = false; o.material = K.selfLit(o.material, opt.extLit ?? 0.55); } });
  back.traverse(o => { if (o.isMesh) { o.material = K.selfLit(o.material, opt.backLit ?? 0.3); } });

  // ---------- base cabinets (sage, brass pulls), butcher-block tops, farmhouse sink, range
  const cz0 = Z0, cz1 = Z0 + 0.62, ch = 0.9;
  const RXc = 1.0;
  for (const [a, b] of [[X0, dr[0] - 0.1], [dr[1] + 0.1, wb[0] + 0.02], [0.0, RXc - 0.37], [RXc + 0.37, 1.78]]) {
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
    g.add(rbox(M.butcher, b - a + 0.03, 0.05, 0.68, (a + b) / 2, ch - 0.0, Z0 + 0.34, 0.01));
  }
  // farmhouse sink under the window
  const sx = (wb[0] + wb[1]) / 2;
  g.add(rbox(M.white, 0.95, 0.3, 0.62, sx, ch - 0.15, Z0 + 0.33, 0.03));
  g.add(bb(M.dark, sx - 0.4, sx + 0.4, ch - 0.01, ch + 0.005, Z0 + 0.1, Z0 + 0.56, { cast: false }));
  g.add(rbox(M.butcher, 0.18, 0.05, 0.68, wb[0] - 0.04, ch, Z0 + 0.34, 0.01)); g.add(rbox(M.butcher, 0.12, 0.05, 0.68, wb[1] + 0.02, ch, Z0 + 0.34, 0.01));
  g.add(bb(M.lower, wb[1] - 0.02, 0.0, 0.1, ch - 0.04, cz0, cz1 - 0.02));
  { const fc = new THREE.CatmullRomCurve3([new THREE.Vector3(sx, ch + 0.02, Z0 + 0.07), new THREE.Vector3(sx, ch + 0.34, Z0 + 0.08), new THREE.Vector3(sx, ch + 0.4, Z0 + 0.2), new THREE.Vector3(sx, ch + 0.31, Z0 + 0.3)]); const fm = new THREE.Mesh(new THREE.TubeGeometry(fc, 24, 0.016, 10), M.brass); fm.castShadow = true; g.add(K.tag(fm, 'faucet')); }
  { const tw = K.teaTowel(0.24, 0.3, '#2f78c8'); tw.position.set(sx + 0.18, ch - 0.2, cz1 + 0.02); g.add(tw); }
  // tiles: teal subway up to the shelves
  g.add(bb(M.tile, X0, dr[0] - 0.1, ch + 0.02, 1.62, Z0, Z0 + 0.012, { cast: false })); g.add(bb(M.tile, dr[1] + 0.1, wb[0] - 0.09, ch + 0.02, 1.62, Z0, Z0 + 0.012, { cast: false }));
  g.add(bb(M.tile, wb[1] + 0.09, 1.78, ch + 0.02, 1.62, Z0, Z0 + 0.012, { cast: false }));
  g.add(bb(M.tile, wb[0] - 0.09, wb[1] + 0.09, ch + 0.02, wb[2] - 0.09, Z0, Z0 + 0.012, { cast: false }));
  g.add(bb(M.trim, X0, dr[0] - 0.1, 1.62, 1.66, Z0, Z0 + 0.02)); g.add(bb(M.trim, dr[1] + 0.1, 1.78, 1.62, 1.66, Z0, Z0 + 0.02));
  // range (enamel red) with hood + mantel shelf
  {
    const rx = RXc;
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
    // utensils hanging on a rail under the hood shelf
    g.add(K.tag(bb(M.brass, rx - 0.42, rx + 0.42, 1.64, 1.655, Z0 + 0.05, Z0 + 0.065), 'rail'));
    ['ladle', 'spatula', 'whisk', 'spoon', 'spatula'].forEach((k, i) => { const u = K.utensil(k, ['#c98a4e', '#d8402f', '#c98a4e', '#2f78c8', '#f5c242'][i]); u.position.set(rx - 0.34 + i * 0.17, 1.64, Z0 + 0.07); g.add(u); });
  }
  // shelf over the doorway (crocks, pitcher, basket, bowls) with garlic + herb bundles hanging from it
  {
    const y = dr[2] + 0.3; const xa = dr[0] - 0.25, xb = dr[1] + 0.12;
    g.add(rbox(M.shelf, xb - xa, 0.045, 0.24, (xa + xb) / 2, y, Z0 + 0.12, 0.008));
    for (const bx of [xa + 0.1, xb - 0.1]) { const br = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.12, 0.18), M.shelf); br.position.set(bx, y - 0.08, Z0 + 0.09); g.add(br); }
    const items = [K.jar(0.16, 0.055, '#f3e2b5', '#2f78c8'), K.bowl(0.08, '#f5c242'), K.jar(0.2, 0.06, '#4fa597', '#4fa597', false), K.mug('#d8402f'), K.jar(0.13, 0.05, '#e8413c', '#f5c242')];
    items[2].userData.prop = 'crock';
    items.forEach((it, i) => { it.position.set(xa + 0.14 + i * (xb - xa - 0.28) / 4, y + 0.023, Z0 + 0.13); g.add(it); });
    const gs = P3.garlicString(5); gs.position.set(xa + 0.08, y - 0.02, Z0 + 0.2); g.add(gs);
    [['#5d9a3a', 3], ['#8a6ad0', 4]].forEach(([c, sd], i) => { const hb = P3.herbBundle(c, sd); hb.position.set(xb - 0.1 - i * 0.12, y - 0.02, Z0 + 0.2); g.add(hb); });
  }
  // open plate rack between the window and the range (coloured plates standing in rows), cup hooks under it
  {
    const pr = P3.plateRack(0.56, 3, { back: '#7fb08e', seed: 5 }); pr.position.set(0.3, 1.66, Z0); g.add(pr);
    for (let i = 0; i < 3; i++) { const mg = K.mug(['#2f78c8', '#f5c242', '#d8402f'][i]); mg.position.set(0.1 + i * 0.2, 1.52, Z0 + 0.06); mg.rotation.y = -Math.PI / 2; g.add(mg); g.add(bb(M.brass, 0.1 + i * 0.2 - 0.005, 0.1 + i * 0.2 + 0.005, 1.6, 1.66, Z0 + 0.02, Z0 + 0.06, { cast: false })); }
  }
  // spice shelves: on the wall right of the window and on the range mantel
  { const sp = P3.spiceShelf(0.5, 7, { seed: 0 }); sp.position.set(0.3, 1.28, Z0 + 0.06); g.add(sp); }
  { const sp = P3.spiceShelf(0.7, 9, { seed: 3 }); sp.position.set(RXc - 0.1, 1.79, Z0 + 0.4); g.add(sp); }
  // upper cabinet + clock + pictures
  { const a = 1.42, b = 1.78; g.add(bb(M.upper, a, b, 1.82, 2.45, Z0, Z0 + 0.36)); g.add(rbox(M.upper, b - a - 0.04, 0.58, 0.025, (a + b) / 2, 2.135, Z0 + 0.37, 0.008)); g.add(K.tag(rbox(M.brass, 0.016, 0.1, 0.02, a + 0.08, 1.95, Z0 + 0.39, 0.006), 'handle')); }
  { const cl = new THREE.Group(); cl.add(new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 32), M.enamel)); const face = new THREE.Mesh(new THREE.CircleGeometry(0.13, 32), M.white); face.rotation.x = Math.PI / 2; face.position.y = 0.021; cl.add(face); const h1 = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.004, 0.08), M.dark); h1.position.set(0.02, 0.026, -0.03); h1.rotation.y = 2.6; cl.add(h1); const h2 = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.004, 0.11), M.dark); h2.position.set(0.055, 0.028, 0); h2.rotation.y = Math.PI / 2; cl.add(h2); cl.rotation.x = Math.PI / 2; cl.position.set(sx, 2.43, Z0 + 0.03); g.add(K.tag(cl, 'clock')); }
  [[1.9, 1.95, 1]].forEach(([x, y, k]) => { const p = K.framedPicture(k, 0.3, 0.24, k ? '#d9ac4a' : '#7a4a28'); p.position.set(x, y, Z0 + 0.01); g.add(p); });
  { const p = K.framedPicture(2, 0.38, 0.3); p.rotation.y = Math.PI / 2; p.position.set(X0 + 0.01, 1.6, -1.6); g.add(p); }
  { const p = K.framedPicture(0, 0.3, 0.24, '#2f78c8'); p.rotation.y = -Math.PI / 2; p.position.set(X1 - 0.01, 1.55, 0.4); g.add(p); }
  // counter dressing (r3 layout around the doorway): canisters left, crock + toaster + cookbook + bread board right of the
  // sink, paper towels on the narrow counter by the door, bottles on the sill, coffee pot on the range, oven mitts
  {
    const top = ch + 0.025;
    [['#d8402f', 0.2], ['#2f78c8', 0.16], ['#f5c242', 0.13]].forEach(([c, h], i) => { const j = K.jar(h, 0.07 - i * 0.008, '#f7f2e6', c); j.userData.prop = 'canister'; j.position.set(-2.72 + i * 0.15, top, Z0 + 0.3); g.add(j); });
    const crock = K.jar(0.16, 0.06, '#4fa597', '#4fa597', false); crock.userData.prop = 'crock'; crock.position.set(0.08, top, Z0 + 0.16); g.add(crock);
    ['spoon', 'spatula', 'whisk', 'ladle'].forEach((k, i) => { const u = K.utensil(k, ['#c98a4e', '#d8402f', '#c98a4e', '#2f78c8'][i]); u.rotation.z = Math.PI + (i - 1.5) * 0.18; u.position.set(0.08 + (i - 1.5) * 0.015, top + 0.42, Z0 + 0.16); g.add(u); });
    const toaster = rbox(K.mat('#e2552f', { rough: 0.3 }), 0.22, 0.18, 0.14, 0.31, top + 0.09, Z0 + 0.14, 0.04); g.add(K.tag(toaster, 'toaster'));
    const ckb = K.cookbook('#2f78c8'); ckb.position.set(0.53, top, Z0 + 0.1); ckb.rotation.x = -0.25; g.add(ckb);
    const cb = K.cuttingBoard(0.34, 0.22); cb.position.set(0.32, top, Z0 + 0.47); cb.rotation.y = 0.1; g.add(cb);
    const br = K.bread(); br.position.set(0.32, top + 0.022, Z0 + 0.47); br.rotation.y = 0.2; g.add(br);
    const pt = P3.paperTowel(); pt.position.set(-1.21, top, Z0 + 0.25); g.add(pt);
    for (let i = 0; i < 4; i++) { const p = K.plate(0.1, ['#2f78c8', '#d8402f', '#f5c242', '#4fa597'][i]); p.rotation.x = Math.PI / 2; p.position.set(1.5 + i * 0.05, top + 0.1, Z0 + 0.32); p.rotation.y = 0; p.rotation.z = Math.PI / 2; g.add(p); }
    g.add(K.tag(bb(M.steel, 1.44, 1.68, top, top + 0.02, Z0 + 0.18, Z0 + 0.46), 'dish rack'));
    const fb = K.fruitBowl(900, 0.13, '#f5c242'); fb.position.set(1.62, top, Z0 + 0.32); g.add(fb);
    [[-0.85, '#3f9a35', 0.24], [-0.45, '#c8643a', 0.2]].forEach(([x, c, h]) => { const bt = K.bottle(c, h); bt.position.set(x, wb[2] + 0.03, Z0); g.add(bt); });
    const cp = P3.coffeePot('#2f78c8'); cp.position.set(RXc - 0.17, ch + 0.015, Z0 + 0.17); g.add(cp);
    [[-0.44, '#d8402f'], [0.44, '#2f78c8']].forEach(([dx, c]) => { const om = P3.ovenMitt(c); om.position.set(RXc + dx, 1.8, Z0 + 0.54); g.add(om); });
    const kb = K.knifeBlock(); kb.position.set(-2.45, top, Z0 + 0.45); g.add(kb);
    const rd = K.radio(); rd.position.set(-1.92, 0.525, -4.7 + 0.25); rd.rotation.y = -0.3; back.add(rd);
  }
  { const top = 0.95; const sp = K.shaker('#ffffff'); sp.position.set(0.12, top, -0.7); g.add(sp); const pp = K.shaker('#2b2b30'); pp.position.set(0.18, top, -0.68); g.add(pp); const cj = K.cookieJar(); cj.position.set(-0.8, top, -1.2); g.add(cj); const ck = K.cookiesPlate(); ck.position.set(0.05, top, -1.12); g.add(ck); for (const [x, z, c] of [[-0.05, -0.62, '#f5c242'], [0.6, -0.58, '#4fa597']]) { const mg = K.mug(c); mg.position.set(x, top, z); mg.rotation.y = 0.8; g.add(mg); } }
  { const cs = P3.cakeStand('#f6c6d6'); cs.position.set(-0.62, 0.95, -0.86); g.add(cs); const eb = P3.eggBasket(9); eb.position.set(0.82, 0.95, -0.92); g.add(eb); }
  { const db = K.dogBowl(); db.position.set(-1.6, 0, 0.6); g.add(db); }
  // fridge: retro mint with chrome handles and kid drawings on magnets (right corner)
  {
    const fx0 = 1.86, fx1 = 2.74, fz1 = Z0 + 0.74, fh = 1.85;
    g.add(K.tag(rbox(M.fridge, fx1 - fx0, fh, fz1 - Z0, (fx0 + fx1) / 2, fh / 2, (Z0 + fz1) / 2, 0.08), 'fridge'));
    g.add(bb(M.trim, fx0 + 0.02, fx1 - 0.02, 1.22, 1.235, fz1 - 0.01, fz1 + 0.005, { cast: false }));
    g.add(rbox(M.steel, 0.04, 0.4, 0.05, fx0 + 0.1, 1.45, fz1 + 0.03, 0.015)); g.add(rbox(M.steel, 0.04, 0.3, 0.05, fx0 + 0.1, 0.95, fz1 + 0.03, 0.015));
    [[0, 1.55, 0, '#fff6dc'], [0.26, 1.42, 2, '#f7e8ff'], [0.12, 0.9, 1, '#fff6dc']].forEach(([dx, y, k, c], i) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.16), K.mat('#ffffff', { map: K.tex.picture(k + 3) })); p.position.set(fx0 + 0.3 + dx, y, fz1 + 0.008); p.rotation.z = (i - 1) * 0.08; g.add(K.tag(p, 'drawing')); const mg = new THREE.Mesh(new THREE.SphereGeometry(0.015, 10, 8), K.mat(['#d8402f', '#f5c242', '#2f78c8'][i])); mg.position.set(fx0 + 0.3 + dx, y + 0.07, fz1 + 0.012); g.add(mg); });
    g.add(bb(M.upper, fx0, X1, fh + 0.05, 2.45, Z0, Z0 + 0.62));
    const bk = K.bowl(0.12, '#e86a9a'); bk.position.set(2.3, fh, Z0 + 0.4); g.add(bk);
  }
  // island: cornflower-blue base with panels, butcher top, checked runner, fruit bowl, flowers, pie, mixing bowl
  const ix0 = -0.95, ix1 = 0.95, iz0 = -1.38, iz1 = -0.48, ih = 0.92;
  g.add(bb(M.island, ix0, ix1, 0.1, ih - 0.04, iz0, iz1)); g.add(bb(M.dark, ix0 + 0.04, ix1 - 0.04, 0, 0.1, iz0 + 0.06, iz1 - 0.06));
  for (let i = 0; i < 3; i++) {
    const x = ix0 + (ix1 - ix0) * (i + 0.5) / 3;
    g.add(rbox(M.island, 0.56, ih - 0.27, 0.02, x, 0.1 + (ih - 0.23) / 2, iz1 + 0.01, 0.008));
    g.add(rbox(M.islandDark, 0.42, ih - 0.45, 0.012, x, 0.1 + (ih - 0.23) / 2, iz1 + 0.024, 0.004));
    g.add(K.tag(rbox(M.brass, 0.12, 0.016, 0.022, x, ih - 0.16, iz1 + 0.035, 0.007), 'handle'));
  }
  for (const s of [-1, 1]) g.add(rbox(M.island, 0.02, ih - 0.27, 0.6, s * (ix1 + 0.01), 0.1 + (ih - 0.23) / 2, (iz0 + iz1) / 2, 0.008));
  g.add(rbox(M.butcher, ix1 - ix0 + 0.14, 0.06, iz1 - iz0 + 0.26, 0, ih, (iz0 + iz1) / 2 + 0.06, 0.012));
  const top = ih + 0.03;
  { const run = bb(K.mat('#ffffff', { map: K.tex.gingham('#d8402f', '#ffffff', 8), scale: 0.35 }), -0.75, 0.75, top, top + 0.004, -1.0, -0.72, { cast: false }); g.add(K.tag(run, 'runner')); }
  { const fb = K.fruitBowl(901, 0.17, '#2f78c8'); fb.position.set(0.42, top + 0.004, -0.82); g.add(fb); }
  { const vf = K.vaseFlowers(902, { vase: '#f5c242' }); vf.position.set(0.78, top, -1.15); g.add(vf); }
  { const pie = new THREE.Group(); pie.add(new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.12, 0.05, 28), K.mat('#e7a650', { rough: 0.6 })).translateY(0.025)); for (let i = 0; i < 5; i++) { const s = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.012, 0.02), K.mat('#f0bd6c')); s.position.y = 0.052; s.rotation.y = i * 0.63; pie.add(s); } const p = K.plate(0.18, '#d8402f'); p.userData.prop = null; pie.add(p); pie.children.forEach(c => c !== p && (c.position.y += 0.02)); pie.position.set(-0.62, top, -0.9); g.add(K.tag(pie, 'pie')); }
  { const mb = K.bowl(0.12, '#f2f0ea'); mb.position.set(-0.28, top, -1.18); g.add(mb); const sp = K.utensil('spoon'); sp.rotation.set(0, 0.4, Math.PI / 2); sp.position.set(-0.4, top + 0.012, -1.02); g.add(sp); }
  // stools (CC0 glTF, saturated) and a rug
  for (const [x, z, ry, c] of (opt.stools || [[-0.8, 0.0, 0.3, '#d8402f'], [0.55, 0.02, -0.4, '#2f78c8']])) { const st = P3.barStool({ cushion: c }); st.position.set(x, 0, z); st.rotation.y = ry; g.add(st); }
  { const r = K.rug(2.2, 1.1, { cols: ['#c7402f', '#f3e3c3', '#2f78c8', '#f5c242'] }); r.position.set(-0.3, 0, 0.35); g.add(r); }
  if (opt.potRack !== false) { const pr = K.potRack(1.0, 0.36, 0.22); pr.position.set(0, HH - 0.2, (iz0 + iz1) / 2); g.add(pr); }
  { const tw = K.teaTowel(0.22, 0.3, '#d8402f'); tw.position.set(-0.32, ih - 0.32, iz1 + 0.05); g.add(tw); }
  { const bk = new THREE.Group(); bk.add(new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.16, 0.22, 20, 1, true), K.mat('#ffffff', { map: K.tex.planks('#c9965a', 33, 6), side: THREE.DoubleSide })).translateY(0.11)); for (let i = 0; i < 6; i++) { const f = K.fruit(i % 2 ? 'orange' : 'apple', 40 + i); f.userData.prop = null; f.position.set(Math.cos(i) * 0.09, 0.17 + (i % 3) * 0.02, Math.sin(i) * 0.09); bk.add(f); } bk.position.set(-1.2, 0, -1.0); g.add(K.tag(bk, 'basket')); }
  // pendants: enamel domes over the island
  for (const x of opt.pendants || [-0.75, 0.75]) {
    const pd = new THREE.Group();
    pd.add(new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.9, 6), M.dark).translateY(0.45));
    const sh = new THREE.Mesh(new THREE.LatheGeometry([[0.001, 0.12], [0.05, 0.12], [0.08, 0.08], [0.17, 0.0], [0.175, -0.01]].map(([a, b]) => new THREE.Vector2(a, b)), 28), K.mat('#d8452a', { rough: 0.35, side: THREE.DoubleSide })); pd.add(sh);
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.05, 14, 10), K.mat('#fff4d8', { emissive: '#ffe6b0', ei: 3 })); bulb.position.y = 0.0; pd.add(bulb);
    pd.position.set(x, HH - 1.05, (iz0 + iz1) / 2); g.add(K.tag(pd, 'pendant'));
  }
  // a hanging herb basket near the camera (soft foreground) + a side table with a jar and lemons at the right edge
  if (opt.fgTable) {
    const [tx, tz] = opt.fgTable;
    const tbl = new THREE.Group(); tbl.position.set(tx, 0, tz);
    tbl.add(rbox(M.butcher, 0.8, 0.05, 0.6, 0, 0.84, 0, 0.01));
    for (const [x, z] of [[-0.35, -0.25], [0.35, -0.25], [-0.35, 0.25], [0.35, 0.25]]) tbl.add(rbox(K.mat('#7a4a28'), 0.05, 0.82, 0.05, x, 0.41, z, 0.01));
    tbl.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); g.add(K.tag(tbl, 'table'));
    const j = K.jar(0.22, 0.07, '#f3e2b5', '#d8402f'); j.position.set(tx - 0.17, 0.865, tz - 0.1); g.add(j);
    for (let i = 0; i < 3; i++) { const l = K.fruit('lemon', i); l.position.set(tx + 0.05 + i * 0.07, 0.865, tz - 0.15 + (i % 2) * 0.06); g.add(l); }
    const mg = K.mug('#2f78c8'); mg.position.set(tx + 0.17, 0.865, tz + 0.05); g.add(mg);
    const vf = K.vaseFlowers(951, { vase: '#d8402f' }); vf.position.set(tx - 0.02, 0.865, tz + 0.12); g.add(vf);
  }
  return { group: g, ground: 0, lights: (opt.pendants || [-0.75, 0.75]).map(x => [x, HH - 1.12, (iz0 + iz1) / 2]) };
}
