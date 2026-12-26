// STIICK r3 props: stylised bar stool, plate rack, spice shelf, oven mitt, garlic / herb bundles, paper towels, bread box,
// cake stand, egg basket, coffee pot, wall calendar, checker floor texture; yard: vegetable bed, hanging flower basket,
// pumpkins, garden hose reel, wind chime, distant hill village. All flat stylised colours (no photo textures), all
// deterministic. Every distinct object is tagged userData.prop so the in-frame census counts it.
import * as THREE from 'three';
import { rng } from './look.js';
import { mat, plate, jar, tag, jitter } from './stylize.js';
import { fluffyBush } from './foliage.js';

const sh = o => { o.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); return o; };
const lathe = (pts, seg = 24) => new THREE.LatheGeometry(pts.map(([x, y]) => new THREE.Vector2(x, y)), seg);
const cyl = (r0, r1, h, m, seg = 16) => new THREE.Mesh(new THREE.CylinderGeometry(r0, r1, h, seg), m);
function rodBetween(a, b, r, m) { const d = b.clone().sub(a); const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 8), m); c.position.copy(a).add(b).multiplyScalar(0.5); c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return c; }

// ---------- canvas textures
function canvasTex(w, h, draw) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; draw(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
const TX = {};
// checker floor: n x n tiles, two colours with a soft per-tile jitter, thin grout, a light highlight on each tile edge
export function checkerTex(a = '#efe2c6', b = '#c75b3c', n = 4, seed = 7) {
  const k = a + b + n + seed; if (TX[k]) return TX[k];
  const r = rng(seed);
  TX[k] = canvasTex(512, 512, (g, w) => {
    const s = w / n; g.fillStyle = '#d9ccb4'; g.fillRect(0, 0, w, w);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const c = jitter((i + j) % 2 ? b : a, r, 0.01, 0.05, 0.06); g.fillStyle = '#' + c.getHexString();
      g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6);
      g.fillStyle = 'rgba(255,255,255,0.16)'; g.fillRect(i * s + 3, j * s + 3, s - 6, 5); g.fillRect(i * s + 3, j * s + 3, 5, s - 6);
      g.fillStyle = 'rgba(0,0,0,0.08)'; g.fillRect(i * s + 3, j * s + s - 8, s - 6, 5);
    }
  });
  return TX[k];
}

// ---------- kitchen
// stylised bar stool: round red cushion on a wooden seat, 4 splayed tapered legs, a footrest ring (seat top at h)
export function barStool(o = {}) {
  const h = o.h ?? 0.68; const g = new THREE.Group();
  const wood = mat(o.wood || '#b8743c', { rough: 0.55 }); const cush = mat(o.cushion || '#d8402f', { rough: 0.6 });
  g.add(cyl(0.19, 0.18, 0.045, wood, 28).translateY(h - 0.065));
  const c = new THREE.Mesh(lathe([[0.001, 0], [0.175, 0], [0.185, 0.012], [0.18, 0.035], [0.15, 0.048], [0.001, 0.05]], 28), cush); c.position.y = h - 0.045; g.add(c);
  for (let i = 0; i < 4; i++) {
    const a = Math.PI / 4 + i * Math.PI / 2; const top = new THREE.Vector3(Math.cos(a) * 0.12, h - 0.08, Math.sin(a) * 0.12); const bot = new THREE.Vector3(Math.cos(a) * 0.2, 0, Math.sin(a) * 0.2);
    g.add(rodBetween(top, bot, 0.018, wood));
  }
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.165, 0.012, 8, 32), wood); ring.rotation.x = Math.PI / 2; ring.position.y = h * 0.38; g.add(ring);
  return tag(sh(g), 'stool');
}

// open plate rack: back board, 3 rails, plates standing in rows (solid colours, white rims), cup hooks below
export function plateRack(w = 0.56, rows = 3, o = {}) {
  const g = new THREE.Group(); const wood = mat(o.wood || '#f4ead6', { rough: 0.5 }); const r = rng(o.seed ?? 3);
  const H = rows * 0.25 + 0.08;
  g.add(new THREE.Mesh(new THREE.BoxGeometry(w, H, 0.015), mat(o.back || '#7fb08e', { rough: 0.6 })).translateY(H / 2).translateZ(0.008));
  for (const s of [-1, 1]) g.add(new THREE.Mesh(new THREE.BoxGeometry(0.03, H + 0.04, 0.16), wood).translateX(s * (w / 2 + 0.015)).translateY(H / 2).translateZ(0.08));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(w + 0.1, 0.04, 0.2), wood).translateY(H + 0.02).translateZ(0.09));
  const cols = o.cols || ['#f5c242', '#2f78c8', '#d8402f', '#4fa597', '#e86a9a', '#f08a3c', '#2f78c8', '#f5c242', '#d8402f', '#9a6ad6'];
  let k = 0; const n = Math.floor(w / 0.18);
  for (let row = 0; row < rows; row++) {
    const y = 0.04 + row * 0.25;
    g.add(new THREE.Mesh(new THREE.BoxGeometry(w, 0.025, 0.15), wood).translateY(y).translateZ(0.08));
    g.add(new THREE.Mesh(new THREE.BoxGeometry(w, 0.018, 0.012), wood).translateY(y + 0.06).translateZ(0.15));
    for (let i = 0; i < n; i++) {
      const p = plate(0.085, '#fbf7ee', cols[k++ % cols.length]); p.rotation.x = Math.PI / 2 - 0.2; p.position.set(-w / 2 + (i + 0.5) * w / n, y + 0.1, 0.06 + r() * 0.01); g.add(p);
    }
  }
  return tag(sh(g), 'plate rack');
}
// spice jar row on a little shelf (n jars, coloured contents, black / brass lids)
export function spiceShelf(w = 0.5, n = 7, o = {}) {
  const g = new THREE.Group(); const cols = ['#d8402f', '#f5c242', '#7a4a28', '#4fa597', '#e8763a', '#9a6ad6', '#3f9a35', '#c0392b', '#f2e2b0'];
  g.add(new THREE.Mesh(new THREE.BoxGeometry(w, 0.025, 0.1), mat(o.wood || '#b06d3a', { rough: 0.55 })).translateY(-0.0125));
  for (let i = 0; i < n; i++) { const j = jar(0.075 + (i % 3) * 0.012, 0.02, cols[(i + (o.seed ?? 0)) % cols.length], i % 2 ? '#2b2b30' : '#d9ac4a', false); j.userData.prop = 'spice jar'; j.position.set(-w / 2 + (i + 0.5) * w / n, 0, 0); g.add(j); }
  g.userData.prop = null; return sh(g);
}
export function ovenMitt(col = '#d8402f') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.85 });
  const b = new THREE.Mesh(new THREE.CapsuleGeometry(0.045, 0.1, 6, 12), m); b.scale.set(1, 1, 0.45); b.position.y = -0.1; g.add(b);
  const t = new THREE.Mesh(new THREE.CapsuleGeometry(0.02, 0.04, 4, 8), m); t.scale.set(1, 1, 0.5); t.position.set(0.05, -0.08, 0); t.rotation.z = -0.5; g.add(t);
  const cuff = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.03, 16), mat('#fbf6ea')); cuff.scale.z = 0.5; cuff.position.y = -0.02; g.add(cuff);
  return tag(sh(g), 'oven mitt');
}
export function garlicString(n = 6) {
  const g = new THREE.Group(); const m = mat('#f4ecdc', { rough: 0.7 });
  g.add(cyl(0.004, 0.004, n * 0.06 + 0.05, mat('#c9a46a')).translateY(-(n * 0.06) / 2));
  for (let i = 0; i < n; i++) { const b = new THREE.Mesh(lathe([[0.001, 0], [0.025, 0.005], [0.03, 0.025], [0.015, 0.05], [0.003, 0.065]], 12), m); b.position.set((i % 2 ? 1 : -1) * 0.018, -0.05 - i * 0.06, 0.01); b.rotation.z = Math.PI; g.add(b); }
  return tag(sh(g), 'garlic');
}
export function herbBundle(col = '#5d9a3a', seed = 3) {
  const g = new THREE.Group(); const r = rng(seed);
  for (let i = 0; i < 7; i++) { const s = new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.18, 6), mat(jitter(col, r, 0.02, 0.1, 0.1))); s.position.set((r() - 0.5) * 0.04, -0.12, (r() - 0.5) * 0.03); s.rotation.z = Math.PI + (r() - 0.5) * 0.5; g.add(s); }
  g.add(cyl(0.012, 0.012, 0.03, mat('#c8342b')).translateY(-0.02));
  return tag(sh(g), 'herb bundle');
}
export function paperTowel() {
  const g = new THREE.Group(); g.add(cyl(0.055, 0.055, 0.24, mat('#ffffff', { rough: 0.9 }), 20).translateY(0.13)); g.add(cyl(0.07, 0.07, 0.012, mat('#b06d3a')).translateY(0.006)); g.add(cyl(0.008, 0.008, 0.29, mat('#b06d3a')).translateY(0.145));
  return tag(sh(g), 'paper towels');
}
export function breadBox(col = '#d8402f') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.4 });
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.12, 0.22), m).translateY(0.06));
  const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.34, 20, 1, false, 0, Math.PI), m); lid.rotation.z = Math.PI / 2; lid.position.y = 0.12; g.add(lid);
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.035, 0.005), mat('#fbf6ea')).translateY(0.08).translateZ(0.112));
  return tag(sh(g), 'bread box');
}
export function cakeStand(col = '#f6c6d6') {
  const g = new THREE.Group(); const w = mat('#fbf8f0', { rough: 0.3 });
  g.add(new THREE.Mesh(lathe([[0.001, 0], [0.06, 0], [0.02, 0.02], [0.015, 0.09], [0.13, 0.1], [0.13, 0.11], [0.001, 0.11]]), w));
  g.add(cyl(0.1, 0.1, 0.09, mat(col, { rough: 0.6 }), 28).translateY(0.155));
  g.add(cyl(0.102, 0.102, 0.015, mat('#fff7ee', { rough: 0.5 }), 28).translateY(0.2));
  for (let i = 0; i < 8; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(0.012, 8, 6), mat('#d8402f', { rough: 0.3 })); b.position.set(Math.cos(i * 0.785) * 0.075, 0.215, Math.sin(i * 0.785) * 0.075); g.add(b); }
  return tag(sh(g), 'cake');
}
export function eggBasket(seed = 5) {
  const g = new THREE.Group(); const r = rng(seed);
  g.add(new THREE.Mesh(lathe([[0.001, 0], [0.09, 0], [0.11, 0.07], [0.105, 0.075], [0.085, 0.01], [0.001, 0.01]]), mat('#c9965a', { rough: 0.8, side: THREE.DoubleSide })));
  for (let i = 0; i < 7; i++) { const e = new THREE.Mesh(new THREE.SphereGeometry(0.026, 12, 8), mat(r() < 0.5 ? '#f6efe0' : '#e3b68a', { rough: 0.5 })); e.scale.y = 1.3; e.position.set((r() - 0.5) * 0.12, 0.05 + r() * 0.02, (r() - 0.5) * 0.12); g.add(e); }
  const h = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.007, 6, 20, Math.PI), mat('#a87a46')); h.position.y = 0.07; g.add(h);
  return tag(sh(g), 'egg basket');
}
export function coffeePot(col = '#2f78c8') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.3 });
  g.add(new THREE.Mesh(lathe([[0.001, 0], [0.07, 0], [0.075, 0.03], [0.06, 0.15], [0.045, 0.19], [0.001, 0.2]]), m));
  const sp = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.016, 0.1, 8), m); sp.position.set(0.075, 0.12, 0); sp.rotation.z = -0.7; g.add(sp);
  const hd = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.008, 6, 12, Math.PI * 1.2), mat('#2b2b30')); hd.position.set(-0.07, 0.1, 0); hd.rotation.z = Math.PI * 0.4; g.add(hd);
  g.add(new THREE.Mesh(new THREE.SphereGeometry(0.014, 8, 6), mat('#2b2b30')).translateY(0.205));
  return tag(sh(g), 'coffee pot');
}
export function wallCalendar() {
  const g = new THREE.Group(); const t = canvasTex(128, 180, (c, w, h) => {
    c.fillStyle = '#fbf6ea'; c.fillRect(0, 0, w, h); c.fillStyle = '#7fc3e0'; c.fillRect(8, 8, w - 16, 70); c.fillStyle = '#5fae3e'; c.beginPath(); c.moveTo(8, 78); c.lineTo(50, 40); c.lineTo(90, 70); c.lineTo(120, 50); c.lineTo(120, 78); c.fill();
    c.fillStyle = '#d8402f'; c.fillRect(8, 86, w - 16, 12); c.fillStyle = '#9a9a9a';
    for (let i = 0; i < 5; i++) for (let j = 0; j < 7; j++) c.fillRect(12 + j * 15, 104 + i * 14, 10, 8);
    c.fillStyle = '#d8402f'; c.beginPath(); c.arc(12 + 3 * 15 + 5, 104 + 2 * 14 + 4, 7, 0, 7); c.lineWidth = 2; c.strokeStyle = '#d8402f'; c.stroke();
  });
  g.add(new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.31), mat('#ffffff', { map: t, rough: 0.8 })));
  return tag(sh(g), 'calendar');
}
export function boots(col = '#e8b23a') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.45 });
  for (const s of [-1, 1]) { const b = new THREE.Group(); b.add(cyl(0.05, 0.055, 0.22, m).translateY(0.13)); const f = new THREE.Mesh(new THREE.CapsuleGeometry(0.05, 0.08, 4, 10), m); f.rotation.x = Math.PI / 2; f.position.set(0, 0.04, 0.05); b.add(f); b.position.x = s * 0.07; b.rotation.y = s * 0.15; g.add(b); }
  return tag(sh(g), 'boots');
}

// ---------- yard
// raised vegetable bed: plank frame, soil, rows of lettuce, cabbages, tomato plants on stakes, carrot tops, a pumpkin
export function vegBed(seed, w = 1.5, d = 0.8) {
  const r = rng(seed); const g = new THREE.Group();
  const plank = mat('#b9773f', { rough: 0.7 });
  for (const [x, z, sx, sz] of [[0, -d / 2, w, 0.05], [0, d / 2, w, 0.05], [-w / 2, 0, 0.05, d], [w / 2, 0, 0.05, d]]) g.add(new THREE.Mesh(new THREE.BoxGeometry(sx, 0.24, sz), plank).translateX(x).translateY(0.12).translateZ(z));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(w - 0.05, 0.02, d - 0.05), mat('#5a3520', { rough: 1 })).translateY(0.22));
  const top = 0.23;
  const veg = (kind, x, z) => {
    const v = new THREE.Group(); v.position.set(x, top, z);
    if (kind === 'lettuce') { for (let i = 0; i < 9; i++) { const l = new THREE.Mesh(new THREE.SphereGeometry(0.06, 10, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat(jitter(i < 4 ? '#7fc246' : '#a6d65a', r, 0.02, 0.1, 0.1), { rough: 0.7, side: THREE.DoubleSide })); l.scale.set(1, 0.9, 0.55); l.rotation.set(-0.8 + r() * 0.3, i * 0.7, 0); l.position.y = 0.02; v.add(l); } }
    if (kind === 'cabbage') { v.add(new THREE.Mesh(new THREE.SphereGeometry(0.075, 14, 10), mat('#b9dc8a', { rough: 0.6 })).translateY(0.07)); for (let i = 0; i < 5; i++) { const l = new THREE.Mesh(new THREE.SphereGeometry(0.08, 10, 8, 0, Math.PI, 0, Math.PI / 2), mat('#6fae45', { rough: 0.7, side: THREE.DoubleSide })); l.rotation.set(-1.1, i * 1.25, 0); l.position.y = 0.04; v.add(l); } }
    if (kind === 'tomato') {
      v.add(cyl(0.008, 0.008, 0.8, mat('#a87a46')).translateY(0.4));
      const b = fluffyBush(Math.round(x * 100 + z * 1000) + seed, { r: 0.2, color: '#4c9a38', cards: 10, castShadow: true }); b.userData.prop = null; b.scale.set(1, 2.4, 1); v.add(b);
      for (let i = 0; i < 6; i++) { const t = new THREE.Mesh(new THREE.SphereGeometry(0.03, 10, 8), mat(i % 3 ? '#e2382c' : '#f08a3c', { rough: 0.3 })); t.position.set((r() - 0.5) * 0.24, 0.2 + r() * 0.45, (r() - 0.5) * 0.2 + 0.08); v.add(t); }
    }
    if (kind === 'carrot') { for (let i = 0; i < 5; i++) { const t = new THREE.Mesh(new THREE.ConeGeometry(0.02, 0.16, 5), mat('#5ab43a')); t.position.set(i * 0.05 - 0.1, 0.08, 0); t.rotation.z = (r() - 0.5) * 0.4; v.add(t); const c = cyl(0.016, 0.004, 0.03, mat('#f08a1c')); c.position.set(i * 0.05 - 0.1, 0.01, 0); v.add(c); } }
    if (kind === 'pumpkin') { const p = new THREE.Mesh(new THREE.SphereGeometry(0.11, 16, 10), mat('#f08a1c', { rough: 0.5 })); p.scale.y = 0.72; p.position.y = 0.07; v.add(p); for (let i = 0; i < 6; i++) { const rib = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.004, 4, 20), mat('#d8701a')); rib.scale.y = 0.75; rib.rotation.y = i * Math.PI / 6; rib.position.y = 0.07; v.add(rib); } v.add(cyl(0.012, 0.016, 0.05, mat('#5a6a2a')).translateY(0.15)); }
    return tag(sh(v), kind === 'tomato' ? 'tomato plant' : kind);
  };
  const cols = Math.max(2, Math.round(w / 0.3));
  for (let i = 0; i < cols; i++) {
    const x = -w / 2 + (i + 0.5) * w / cols;
    g.add(veg('tomato', x, -d * 0.25));
    g.add(veg(i % 3 === 2 ? 'pumpkin' : (i % 2 ? 'cabbage' : 'lettuce'), x, d * 0.12));
    if (i % 2 === 0) g.add(veg('carrot', x, d * 0.34));
  }
  g.userData.prop = 'vegetable bed';
  return g;
}
// hanging flower basket: chains from y = 0 down to a moss basket full of flowers with trailing strands
export function hangingBasket(seed, o = {}) {
  const r = rng(seed); const g = new THREE.Group(); const drop = o.drop ?? 0.6; const chain = mat('#2b2b30', { metal: 0.5, rough: 0.4 });
  for (let i = 0; i < 3; i++) { const a = i * 2.094; g.add(rodBetween(new THREE.Vector3(0, 0, 0), new THREE.Vector3(Math.cos(a) * 0.17, -drop, Math.sin(a) * 0.17), 0.004, chain)); }
  g.add(new THREE.Mesh(lathe([[0.001, 0], [0.08, 0.005], [0.17, 0.1], [0.18, 0.13], [0.001, 0.13]]), mat('#6b4a2a', { rough: 0.9 })).translateY(-drop - 0.13));
  const fb = fluffyBush(seed, { r: 0.24, color: '#4ca63a', flowers: o.flowers || '#e8413c', cards: 14 }); fb.userData.prop = null; fb.position.y = -drop - 0.12; g.add(fb);
  for (let i = 0; i < 7; i++) {
    const a = r() * 6.28; const len = 0.25 + r() * 0.25; const s = new THREE.Group(); s.position.set(Math.cos(a) * 0.17, -drop - 0.05, Math.sin(a) * 0.17);
    for (let k = 0; k < 6; k++) { const l = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), mat(k % 2 ? (o.flowers || '#e8413c') : '#4ca63a', { rough: 0.7 })); l.position.set(Math.cos(a) * k * 0.015, -k * len / 6, Math.sin(a) * k * 0.015); s.add(l); }
    g.add(s);
  }
  return tag(sh(g), 'hanging basket');
}
export function pumpkin(seed = 1, s = 1) {
  const g = new THREE.Group(); const p = new THREE.Mesh(new THREE.SphereGeometry(0.16 * s, 18, 12), mat(seed % 3 ? '#f08a1c' : '#f5c242', { rough: 0.5 })); p.scale.y = 0.7; p.position.y = 0.11 * s; g.add(p);
  for (let i = 0; i < 6; i++) { const rib = new THREE.Mesh(new THREE.TorusGeometry(0.155 * s, 0.006 * s, 4, 24), mat('#d8701a')); rib.scale.y = 0.72; rib.rotation.y = i * Math.PI / 6; rib.position.y = 0.11 * s; g.add(rib); }
  g.add(cyl(0.015 * s, 0.02 * s, 0.06 * s, mat('#5a6a2a')).translateY(0.24 * s));
  return tag(sh(g), 'pumpkin');
}
export function hoseReel() {
  const g = new THREE.Group(); const m = mat('#3fa04a', { rough: 0.5 });
  for (const s of [-1, 1]) { const w = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.012, 6, 24), mat('#2b2b30')); w.position.set(0, 0.22, s * 0.1); g.add(w); }
  const coil = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.18, 24), m); coil.rotation.x = Math.PI / 2; coil.position.y = 0.22; g.add(coil);
  for (let i = 0; i < 6; i++) { const t = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.012, 6, 24), m); t.position.set(0, 0.22, -0.08 + i * 0.032); g.add(t); }
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.42, 0.26), mat('#2b2b30')).translateY(0.21).translateX(-0.12));
  return tag(sh(g), 'hose reel');
}
export function windChime() {
  const g = new THREE.Group(); const m = mat('#cfd3d8', { metal: 0.9, rough: 0.25 });
  g.add(cyl(0.07, 0.07, 0.015, mat('#b06d3a')).translateY(-0.1));
  for (let i = 0; i < 6; i++) { const a = i * 1.047; const t = cyl(0.008, 0.008, 0.18 + (i % 3) * 0.05, m, 8); t.position.set(Math.cos(a) * 0.05, -0.22 - (i % 3) * 0.025, Math.sin(a) * 0.05); g.add(t); }
  g.add(cyl(0.002, 0.002, 0.1, mat('#2b2b30'), 4).translateY(-0.05));
  return tag(sh(g), 'wind chime');
}
// a small house for far hillsides (two storey farmhouse, coloured siding, white trim, chimney); faces +z
export function farHouse(seed, o = {}) {
  const r = rng(seed); const g = new THREE.Group(); const W = o.w ?? 7, D = o.d ?? 6, H = o.h ?? 5.5;
  const sid = mat(o.color || ['#f3d27a', '#a9d4c9', '#f0b7a4', '#ffffff', '#b7c9ea'][seed % 5], { rough: 0.8 });
  const roof = mat(o.roof || ['#a4523a', '#5f6f86', '#7a4a3a'][seed % 3], { rough: 0.8 }); const trim = mat('#fbfaf4');
  g.add(new THREE.Mesh(new THREE.BoxGeometry(W, H, D), sid).translateY(H / 2));
  const shp = new THREE.Shape(); shp.moveTo(-D / 2 - 0.4, 0); shp.lineTo(D / 2 + 0.4, 0); shp.lineTo(0, D * 0.45); shp.closePath();
  const rg = new THREE.ExtrudeGeometry(shp, { depth: W + 0.6, bevelEnabled: false }); rg.rotateY(Math.PI / 2); rg.translate(-W / 2 - 0.3, H, 0);
  g.add(new THREE.Mesh(rg, roof));
  for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) g.add(new THREE.Mesh(new THREE.BoxGeometry(0.9, 1.1, 0.1), mat('#6f9fc8', { rough: 0.3 })).translateX(-W / 3 + i * W / 3).translateY(1.3 + j * 2.3).translateZ(D / 2 + 0.02));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(W + 0.2, 0.25, 0.2), trim).translateY(H).translateZ(D / 2));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.8, 2.5, 0.8), mat('#b8583c')).translateX(W * 0.25).translateY(H + 1.6));
  g.rotation.y = (r() - 0.5) * 0.6;
  return tag(g, 'neighbour house');
}
