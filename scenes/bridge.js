// "The Bridge That Fell for a Song" rebuilt from scratch in the 2.5D cartoon engine (cartoon25d).
// Same 15 shots, same frame boundaries and the same 2025 frames (67.5 s at 30 fps) as src/videos/bridge/story.ts,
// so the existing voice / music / SFX mix fits. No captions (the Remotion version had none).
// World: river along x at y = 0 (0.6 m deep), quays at z = +-26, banks and road at y = D0, towers at z = +-27,
// the column marches toward -z four abreast; the bolt is at the near-left anchorage (z = -37).
import {makeLook} from '/cartoon/look.js';
import {drawPerson} from '/cartoon/person.js';

const L = makeLook({bg: '#bfe0ef', fog: '#d6e8ee', fogDensity: 0.0055, exposure: 1.0, bloom: [0.16, 0.4, 0.96],
                    blur: 3.0, focus: 8, fov: 50, near: 0.1, far: 240, lineWidth: 2.4, seed: 21});
const {THREE, scene, camera, renderer, dof, rnd, tex, line, brush, shade, paint, add, box, INK} = L;

// ---------------- story physics (ported from story.ts) ----------------
const FPS = 30, TOTAL = 2025, D0 = 6.0, HALF = 27, FILES = [-1.65, -0.55, 0.55, 1.65], ROW_GAP = 1.3, COUNT = 74;
const PARK = [70, D0, -75];
const clamp01 = x => Math.max(0, Math.min(1, x));
const sm = x => { const u = clamp01(x); return u * u * (3 - 2 * u); };
const easeOut = u => 1 - (1 - clamp01(u)) ** 4;
const lin = (pts, x) => { if (x <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) if (x <= pts[i][0]) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i]; return y0 + (y1 - y0) * (x - x0) / (x1 - x0); }
  return pts[pts.length - 1][1]; };
const hh = (i, k = 1) => { const s = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return s - Math.floor(s); };
const front = tau => 26 - 1.6 * (tau - 4.4);
const marchPhase = tau => ((tau % 1) + 1) % 1;
const SNAP = 34.62, DROP0 = 36.35, DROP1 = 36.95, DROP_H = 6.6;
const amp = tau => lin([[14.85, 0], [17.8, 0.07], [21.4, 0.13], [27.4, 0.26], [33.0, 0.46], [SNAP, 0.55], [SNAP + 0.35, 0.0]], tau);
const stomp = tau => lin([[21.4, 1.0], [27.4, 1.35], [33, 1.5]], tau);
const shapeZ = z => Math.abs(z) < HALF ? Math.cos(Math.PI * z / (2 * HALF)) : 0;
const dropW = z => sm((20 - z) / 26);
const dropU = tau => tau < DROP0 ? 0 : Math.min(1, ((tau - DROP0) / (DROP1 - DROP0)) ** 2);
const deckY = (z, b) => Math.abs(z) > 28 ? D0 : D0 + b.bounce * shapeZ(z) - b.drop * DROP_H * dropW(z);

// shots: frame boundaries from story.ts
const SH = [[1, 0, 130], [2, 130, 283], [3, 283, 444], [4, 444, 534], [5, 534, 643], [6, 643, 823], [7, 823, 987], [8, 987, 1134],
  [9, 1134, 1212], [10, 1212, 1303], [11, 1303, 1411], [12, 1411, 1620], [13, 1620, 1735], [14, 1735, 1863], [15, 1863, TOTAL]];
const XFADE = {9: 6, 11: 8, 12: 8, 13: 8, 14: 8, 15: 8};
const GOLDEN = new Set([11, 12, 13]);
const tauOf = (id, t) => id === 1 ? 29.5 + t : id === 13 ? t - 31 : t;
function bridgeState(id, t) {
  const tau = tauOf(id, t);
  if (id === 9 || id === 10 || id === 14) return {bounce: 0, drop: 1, snap: 1};
  if (id === 11) return {bounce: 0.75 * Math.sin(2 * Math.PI * 0.7 * (t - 43.4)), drop: 0, snap: 0};
  if (id === 12 || id === 15) return {bounce: 0, drop: 0, snap: 0};
  const bounce = -amp(tau) * Math.cos(4 * Math.PI * marchPhase(tau));
  if (id === 8) return {bounce, drop: dropU(tau), snap: clamp01((tau - SNAP) / 0.7)};
  return {bounce, drop: 0, snap: 0};
}
const ANCHOR = [-2.7, D0 + 0.62, -37];
const snapEnd = snap => { const u = easeOut(snap); return [ANCHOR[0] - 0.6 * u, ANCHOR[1] + 5.5 * u - 2.0 * u * u, ANCHOR[2] + 4.5 * u]; };

// ---------------- textures and materials ----------------
const planks = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#a8784a'; g.fillRect(0, 0, w, h);
  const n = 8, p = h / n;
  for (let i = 0; i < n; i++) { g.fillStyle = shade('#a8784a', (rnd() - 0.5) * 0.1); g.fillRect(0, i * p, w, p);
    for (let k = 0; k < 3; k++) { const y = i * p + 8 + rnd() * (p - 16); line(g, rnd() * 60, y, w - rnd() * 60, y + (rnd() - 0.5) * 6, 2, 'rgba(67,41,28,0.4)'); }
    line(g, 0, i * p, w, i * p, 5); }
}, [1, 1]);
const stone = (base, rows = 6, cols = 4) => tex(512, 512, (g, w, h) => {
  g.fillStyle = shade(base, -0.12); g.fillRect(0, 0, w, h);
  const bh = h / rows, bw = w / cols;
  for (let r = 0; r < rows; r++) for (let k = -1; k <= cols; k++) { const x = k * bw + (r % 2) * bw / 2;
    g.fillStyle = shade(base, (rnd() - 0.5) * 0.09); g.fillRect(x + 4, r * bh + 4, bw - 8, bh - 8); }
  for (let r = 0; r <= rows; r++) line(g, 0, r * bh, w, r * bh, 4);
  for (let r = 0; r < rows; r++) for (let k = 0; k <= cols; k++) { const x = k * bw + (r % 2) * bw / 2; line(g, x, r * bh, x, (r + 1) * bh, 3.5); }
});
const grassT = tex(512, 512, (g, w, h) => { g.fillStyle = '#86ad5c'; g.fillRect(0, 0, w, h); brush(g, w, h, '#9cc06a', 120, 40, 0.4); brush(g, w, h, '#6f9a4c', 90, 30, 0.35); }, [30, 14]);
const cobble = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#9a8f80'; g.fillRect(0, 0, w, h);
  for (let r = 0; r < 8; r++) for (let k = 0; k < 6; k++) { g.fillStyle = shade('#b3a794', (rnd() - 0.5) * 0.1);
    g.beginPath(); g.ellipse(k * 86 + (r % 2) * 43 + 40, r * 64 + 32, 36, 26, 0, 0, 7); g.fill(); }
  brush(g, w, h, '#7d7366', 30, 20, 0.2);
}, [2, 24]);
const waterT = tex(1024, 1024, (g, w, h) => {
  g.fillStyle = '#4f8fb0'; g.fillRect(0, 0, w, h); brush(g, w, h, '#5d9dbd', 160, 70, 0.35); brush(g, w, h, '#427f9f', 100, 60, 0.3);
  for (let i = 0; i < 45; i++) { const x = rnd() * w, y = rnd() * h, l = 24 + rnd() * 40; line(g, x, y, x + l, y + (rnd() - 0.5) * 4, 4, 'rgba(225,244,255,0.55)'); }
}, [10, 4]);
const houseTex = (wall, trim) => tex(512, 512, (g, w, h) => {
  g.fillStyle = wall; g.fillRect(0, 0, w, h); brush(g, w, h, shade(wall, 0.05), 50, 50, 0.3); brush(g, w, h, shade(wall, -0.06), 30, 40, 0.25);
  for (let r = 0; r < 2; r++) for (let k = 0; k < 3; k++) { const x = 50 + k * 160, y = 70 + r * 190;
    if (r === 1 && k === 1) continue;
    g.fillStyle = '#ffe7a8'; g.fillRect(x, y, 90, 110); g.fillStyle = '#3b5d7a'; g.fillRect(x + 6, y + 6, 78, 98);
    g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(x + 10, y + 10, 24, 40);
    line(g, x, y, x + 90, y, 6); line(g, x, y + 110, x + 90, y + 110, 7); line(g, x, y, x, y + 110, 6); line(g, x + 90, y, x + 90, y + 110, 6); line(g, x + 45, y, x + 45, y + 110, 4);
    g.fillStyle = trim; g.fillRect(x - 8, y + 110, 106, 14); }
  g.fillStyle = trim; g.fillRect(205, 300, 100, 212); g.fillStyle = shade(trim, -0.15); g.fillRect(215, 312, 80, 200);
  line(g, 205, 300, 305, 300, 6); line(g, 205, 300, 205, 512, 6); line(g, 305, 300, 305, 512, 6);
});
const roofTex = col => tex(256, 256, (g, w, h) => { g.fillStyle = col; g.fillRect(0, 0, w, h);
  for (let r = 0; r < 8; r++) { line(g, 0, r * 32, w, r * 32, 3, 'rgba(60,30,20,0.6)'); for (let k = 0; k < 6; k++) line(g, k * 46 + (r % 2) * 23, r * 32, k * 46 + (r % 2) * 23, r * 32 + 32, 2.5, 'rgba(60,30,20,0.5)'); } }, [3, 2]);
const signT = tex(1024, 576, (g, w, h) => {
  g.fillStyle = '#efe0bd'; g.fillRect(0, 0, w, h); brush(g, w, h, '#e2cfa4', 40, 60, 0.4);
  g.fillStyle = '#7a1f17'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.font = '900 150px "Arial Black", "DejaVu Sans", sans-serif'; g.fillText('BREAK STEP', w / 2, h * 0.38);
  g.font = '900 92px "Arial Black", "DejaVu Sans", sans-serif'; g.fillText('ON ALL BRIDGES', w / 2, h * 0.72);
  line(g, 14, 14, w - 14, 14, 14); line(g, w - 14, 14, w - 14, h - 14, 14); line(g, w - 14, h - 14, 14, h - 14, 14); line(g, 14, h - 14, 14, 14, 14);
});
const noteT = tex(128, 160, (g, w, h) => { g.fillStyle = INK; g.beginPath(); g.ellipse(44, 128, 30, 22, -0.4, 0, 7); g.fill(); g.fillRect(66, 20, 12, 108);
  g.beginPath(); g.moveTo(78, 20); g.quadraticCurveTo(120, 40, 104, 90); g.quadraticCurveTo(108, 52, 78, 48); g.fill(); });

const M = {
  deck: paint({map: planks}), rail: paint({color: '#6b4a32'}), iron: paint({color: '#3a3f47', roughness: 0.6, metalness: 0.3}),
  tower: paint({map: stone('#c9b48f')}), quay: paint({map: stone('#a99a82', 5, 6)}), grass: paint({map: grassT}), road: paint({map: cobble}),
  water: paint({map: waterT, roughness: 0.5, color: '#ffffff'}), splash: paint({color: '#eef8ff', emissive: '#bfe4ff', emissiveIntensity: 0.25}),
  bolt: paint({color: '#b9c0c8', roughness: 0.35, metalness: 0.5, emissive: '#30343a', emissiveIntensity: 0.4}), lug: paint({color: '#6d737c', roughness: 0.6, metalness: 0.3}), crack: paint({color: '#c8743a', emissive: '#ff8a3c', emissiveIntensity: 0.6}),
  trunk: paint({color: '#6b4a32'}), leaf: paint({color: '#5f9a48'}), leaf2: paint({color: '#4f8a3f'}), sign: paint({map: signT}),
  hat: paint({color: '#1f2026'}), plank: paint({color: '#a8784a'}), star: new THREE.MeshBasicMaterial({color: '#ffd84a', toneMapped: false}),
  flag: paint({color: '#c73a2c', side: THREE.DoubleSide}), seat: paint({color: '#b5552f'}),
  drop: new THREE.MeshBasicMaterial({color: '#bfe6ff', transparent: true, opacity: 0.85}),
};
const HOUSE = [['#e9d3a8', '#7a4a2e'], ['#d98f6a', '#5b3a2a'], ['#efe6d2', '#3d5a6e'], ['#b9c9a3', '#5a4632'], ['#e3b860', '#6b3d2a'], ['#c8b2d0', '#4a3a5a']]
  .map(([w, t]) => paint({map: houseTex(w, t)}));
const ROOF = ['#9c4a32', '#6e4b3c', '#7f3a2e', '#5a6470'].map(c => paint({map: roofTex(c)}));

// ---------------- the set ----------------
const UP = new THREE.Vector3(0, 1, 0);
const cyl = new THREE.CylinderGeometry(1, 1, 1, 10), cube = new THREE.BoxGeometry(1, 1, 1);
function seg(m, a, b, r) { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), len = d.length() || 1e-3;
  m.position.copy(A).add(B).multiplyScalar(0.5); m.scale.set(r, len, r); m.quaternion.setFromUnitVectors(UP, d.normalize()); }
const rod = (mat, r) => { const m = add(cyl, mat, [0, 0, 0]); m.userData.r = r; return m; };

// river, quays, banks, road
const water = add(new THREE.PlaneGeometry(220, 52), M.water, [0, 0, 0], [-Math.PI / 2, 0, 0], false);
for (const s of [-1, 1]) {
  add(new THREE.BoxGeometry(220, D0 + 1, 2), M.quay, [0, (D0 - 1) / 2, s * 27]);                         // quay wall, its face at |z| = 26
  const bank = add(new THREE.BoxGeometry(220, 1, 72), M.grass, [0, D0 - 0.5, s * 64]);                   // bank top at D0
  bank.receiveShadow = true;
  add(new THREE.PlaneGeometry(6, 72), M.road, [0, D0 + 0.012, s * 64], [-Math.PI / 2, 0, 0], false);
  add(new THREE.PlaneGeometry(220, 1.4), M.road, [0, D0 + 0.01, s * 28.6], [-Math.PI / 2, 0, 0], false); // riverside walk
}
// towers: two stone pillars and a lintel at each end, a flag on top
for (const s of [-1, 1]) {
  for (const x of [-3.25, 3.25]) { box(1.5, 9.2, 1.7, M.tower, [x, D0 + 4.6, s * 27], 0.05); box(1.9, 0.5, 2.0, M.tower, [x, D0 + 0.25, s * 27], 0.04); }
  box(8.0, 1.2, 1.7, M.tower, [0, D0 + 8.6, s * 27], 0.05);
  box(8.4, 0.35, 1.9, M.tower, [0, D0 + 9.35, s * 27], 0.04);
  add(new THREE.CylinderGeometry(0.05, 0.05, 2.4, 8), M.rail, [0, D0 + 10.7, s * 27]);
  const fl = new THREE.Shape(); fl.moveTo(0, 0); fl.lineTo(1.3, -0.35); fl.lineTo(0, -0.7);
  add(new THREE.ShapeGeometry(fl), M.flag, [0.05, D0 + 11.85, s * 27], [0, -Math.PI / 2 * s, 0], false);
  for (const x of [-2.7, 2.7]) box(1.3, 0.28, 1.3, M.tower, [x, D0 + 0.14, s * 37], 0.05);                 // anchorages (low plinths: the bolt stands clear above)
}
// deck, rails, posts (segments re-posed every frame)
const NSEG = 56, deckSegs = [];
for (let i = 0; i < NSEG; i++) {
  const zc = -28 + i + 0.5;
  const d = add(cube, M.deck, [0, D0, zc]); d.scale.set(5.0, 0.35, 1.02);
  const rails = [-2.45, 2.45].map(x => { const r = add(cube, M.rail, [x, D0 + 1, zc]); r.scale.set(0.1, 0.1, 1.04); return r; });
  const posts = i % 2 ? [] : [-2.45, 2.45].map(x => { const p = add(cube, M.rail, [x, D0 + 0.5, zc]); p.scale.set(0.09, 1.05, 0.09); return p; });
  deckSegs.push({zc, d, rails, posts});
}
// chains, hangers, backstays
const CH = 27, chains = [-2.7, 2.7].map(x => ({x, segs: Array.from({length: CH}, () => rod(M.iron, 0.09))}));
const hangers = []; for (const x of [-2.7, 2.7]) for (let z = -25; z <= 25; z += 2) hangers.push({x, z, m: rod(M.iron, 0.025)});
const stays = []; for (const x of [-2.7, 2.7]) for (const s of [-1, 1]) stays.push({x, s, m: rod(M.iron, 0.075)});
// the bolt at the near-left anchorage: an eye on the stay, a fat bolt through it, a crack that glows at the snap
const eye = add(new THREE.TorusGeometry(0.22, 0.065, 10, 24), M.iron, [ANCHOR[0], ANCHOR[1], ANCHOR[2]], [0, Math.PI / 2, 0]);
const boltA = add(new THREE.CylinderGeometry(0.08, 0.08, 0.55, 16), M.bolt, ANCHOR, [0, 0, Math.PI / 2]);     // the half with the head: x -0.40 .. +0.15
const boltB = add(new THREE.CylinderGeometry(0.08, 0.08, 0.25, 16), M.bolt, ANCHOR, [0, 0, Math.PI / 2]);     // the half with the nut: x +0.15 .. +0.40
const boltHead = add(new THREE.CylinderGeometry(0.17, 0.17, 0.1, 6), M.bolt, ANCHOR, [0, 0, Math.PI / 2]);
const boltNut = add(new THREE.CylinderGeometry(0.15, 0.15, 0.1, 6), M.bolt, ANCHOR, [0, 0, Math.PI / 2]);
const lugs = [-1, 1].map(s => box(0.08, 0.6, 0.5, M.lug, [ANCHOR[0] + s * 0.29, ANCHOR[1] - 0.16, ANCHOR[2]], 0.01));
const crack = add(new THREE.CylinderGeometry(0.085, 0.085, 0.03, 16), M.crack, ANCHOR, [0, 0, Math.PI / 2], false);

// the town: rows of houses on both banks, a church, trees, hills
function house(x, z, w, h, d, i, face) {
  const body = add(new THREE.BoxGeometry(w, h, d), HOUSE[i % HOUSE.length], [x, D0 + h / 2, z]);
  body.rotation.y = face; 
  const r = new THREE.CylinderGeometry(0.01, w * 0.62, 1, 4, 1); r.rotateY(Math.PI / 4); r.scale(1, h * 0.38, d / w * 1.0 + 0.0001);
  const roof = add(r, ROOF[i % ROOF.length], [x, D0 + h + h * 0.19, z]); roof.scale.set(1.18, 1, 1.12); roof.rotation.y = face;
}
let hi = 0;
// the near bank by the bridge is an open square (the aerial and bank cameras stand there); no house within 10 m of a lens
const LENS = [[17, -52], [10, -42], [5, -31], [14, -47], [4.5, -45], [-4.7, -40.4], [1.3, -36.6], [0.9, -41.2], [-2.35, -38.9], [17, -44], [PARK[0] - 0.25, PARK[2] - 9], [PARK[0] - 1.05, PARK[2] - 7.5]];
const clear = (x, z, r = 10) => LENS.every(([a, b]) => Math.hypot(x - a, z - b) > r);
for (const s of [-1, 1]) for (const [zr, h0] of [[33, 4.5], [43, 5.5], [53, 6.5]]) for (let x = -95; x <= 95; x += 7.6) {
  if (Math.abs(x) < 6 || (s < 0 && Math.abs(x) < 26) || !clear(x, s * zr)) { hi++; continue; }
  const w = 5.4 + hh(hi, 1) * 1.6, h = h0 + hh(hi, 2) * 2, d = 6;
  house(x + (hh(hi, 3) - 0.5), s * (zr + hh(hi, 4) * 1.5), w, h, d, hi, s > 0 ? 0 : Math.PI); hi++;
}
// church on the far bank
box(5, 12, 5, HOUSE[2], [-16, D0 + 6, 48.5], 0.05);
add(new THREE.ConeGeometry(3.4, 9, 4, 1), ROOF[3], [-16, D0 + 16.5, 48.5], [0, Math.PI / 4, 0]);
function tree(x, z, s = 1) { add(new THREE.CylinderGeometry(0.18 * s, 0.24 * s, 2.2 * s, 8), M.trunk, [x, D0 + 1.1 * s, z]);
  add(new THREE.SphereGeometry(1.5 * s, 14, 10), hh(x, z) > 0.5 ? M.leaf : M.leaf2, [x, D0 + 3.0 * s, z]);
  add(new THREE.SphereGeometry(1.0 * s, 12, 9), M.leaf, [x + 0.8 * s, D0 + 2.5 * s, z + 0.3 * s]); }
for (const [x, z] of [[-9, 30], [10, 30.5], [-24, 29.8], [26, 30.2], [-9, -30], [11, -30.4], [-30, -30], [30, -29.8], [44, 30], [-45, -30], [-14, -40], [-20, -50], [-9, -55], [-28, -42]]) tree(x, z, 0.9);
for (const s of [-1, 1]) for (let i = 0; i < 6; i++) add(new THREE.SphereGeometry(40, 20, 12), paint({color: i % 2 ? '#8fb172' : '#7ea463'}), [-150 + i * 60, D0 - 26, s * 118]);

// the park with the swing (shot 12)
const PX = PARK[0] + 0.55, PZ = PARK[2], PIV = [PX, D0 + 2.7, PZ];
for (const z of [PZ - 1.1, PZ + 1.1]) for (const s of [-1, 1]) { const m = rod(M.rail, 0.06); seg(m, [PX + s * 1.6, D0, z], [PX, D0 + 2.8, z], 0.06); }
{ const m = rod(M.rail, 0.07); seg(m, [PX, D0 + 2.75, PZ - 1.3], [PX, D0 + 2.75, PZ + 1.3], 0.07); }
const ropes = [-0.28, 0.28].map(dz => { const m = rod(M.trunk, 0.018); seg(m, [PIV[0], PIV[1], PIV[2] + dz], [PIV[0], PIV[1] - 2.15, PIV[2] + dz], 0.018); return m; });
const seat = add(new THREE.BoxGeometry(0.5, 0.06, 0.62), M.seat, [PX, D0 + 0.6, PZ]);
for (let x = 50; x <= 90; x += 7.2) house(x, -62, 5.8, 5 + hh(x, 9) * 2, 6, Math.round(x), 0);
for (const [x, z] of [[63, -70], [78, -69.5], [74.5, -72]]) tree(x, z, 1.0);
for (const [dx, dz, r] of [[0, 0, 0.75], [0.6, 0.2, 0.6], [-0.5, 0.25, 0.55]]) add(new THREE.SphereGeometry(r * 0.7, 12, 9), M.leaf2, [67.6 + dx, D0 + r * 0.5, -79.8 + dz]);
// the sign the officer nails up (shot 14), and a cart on the bank
const SIGN = [2.35, D0 + 1.55, -31.0];
const signParts = [add(new THREE.CylinderGeometry(0.06, 0.06, 1.6, 8), M.rail, [SIGN[0] - 0.55, D0 + 0.8, SIGN[2] + 0.05]),
  add(new THREE.CylinderGeometry(0.06, 0.06, 1.6, 8), M.rail, [SIGN[0] + 0.55, D0 + 0.8, SIGN[2] + 0.05]), box(1.6, 0.9, 0.06, M.sign, SIGN, 0.01)];   // only after the rule (shots 14-15)
const hammer = {h: add(cyl, M.rail, [0, 0, 0]), k: add(new THREE.BoxGeometry(0.16, 0.07, 0.07), M.iron, [0, 0, 0])};
const cartParts = [box(1.3, 0.5, 0.8, M.plank, [-3.8, D0 + 0.65, -38.0], 0.03, [0, 0.6, 0])];
for (const s of [-1, 1]) cartParts.push(add(new THREE.CylinderGeometry(0.35, 0.35, 0.08, 16), M.rail, [-3.8 + s * 0.42 * Math.cos(0.6), D0 + 0.35, -38.0 - s * 0.42 * Math.sin(0.6)], [Math.PI / 2, 0, -0.6 + Math.PI / 2]));

// ---------------- the lights ----------------
const hemi = new THREE.HemisphereLight('#fff6e6', '#7a8a6a', 1.15); scene.add(hemi);
const sun = new THREE.DirectionalLight('#fff1d6', 1.7); sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096); Object.assign(sun.shadow.camera, {left: -32, right: 32, top: 32, bottom: -32, near: 1, far: 160});
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03; scene.add(sun, sun.target);
const LIGHT = {
  day: {bg: '#bfe0ef', fog: '#d6e8ee', sky: '#fff6e6', ground: '#7a8a6a', hemiI: 1.15, sun: '#fff1d6', sunI: 1.7, dir: [-0.45, 0.8, -0.4], exp: 1.0, water: '#ffffff'},
  golden: {bg: '#f3c087', fog: '#f0c08e', sky: '#ffd9a8', ground: '#6a4a3a', hemiI: 0.95, sun: '#ffae5c', sunI: 2.1, dir: [-0.7, 0.32, -0.62], exp: 0.98, water: '#ffd6a6'},
};
function setLight(kind, focus) {
  const l = LIGHT[kind];
  scene.background.set(l.bg); scene.fog.color.set(l.fog);
  hemi.color.set(l.sky); hemi.groundColor.set(l.ground); hemi.intensity = l.hemiI;
  sun.color.set(l.sun); sun.intensity = l.sunI;
  sun.target.position.set(...focus); sun.position.set(focus[0] + l.dir[0] * 70, focus[1] + l.dir[1] * 70, focus[2] + l.dir[2] * 70);
  sun.target.updateMatrixWorld(); renderer.toneMappingExposure = l.exp; M.water.color.set(l.water);
}

// ---------------- the cast ----------------
// Soldiers share a few canvases (all marching in step means one drawing per look and expression), each with a shako
// painted on top of the person drawing. Pool: look x slot -> canvas + texture; redrawn only when its pose changes.
const LOOKS = [
  {seed: 3, hair: '#2b211c', top: '#3d6b48', topShade: '#2c5236'},
  {seed: 8, hair: '#6b4426', top: '#35603f', topShade: '#264a2f'},
  {seed: 13, hair: '#c9a15a', top: '#46744f', topShade: '#33593b'},
  {seed: 21, hair: '#1a1410', top: '#2f5a3c', topShade: '#20422b'},
].map(o => ({...o, apron: null, flour: false, buttons: true, collar: '#b8322a', hat: false, holding: 'none', zip: false}));
const OFFICER = {seed: 30, hair: '#4a3020', top: '#b8322a', topShade: '#8e2219', apron: null, flour: false, buttons: true, collar: '#e3c35a', hat: false, holding: 'none'};
function shako(c, pose, officer) {
  const g = c.getContext('2d'), bob = pose.bob || 0;
  g.save();
  if (pose.lean) { g.translate(700, 2065); g.rotate(pose.lean * Math.PI / 180); g.translate(-700, -2065); }
  g.translate(0, bob);
  if (pose.tilt) { g.translate(700, 1045); g.rotate(pose.tilt * Math.PI / 180); g.translate(-700, -1045); }
  const body = [[700 - 205, 700], [700 + 205, 700], [700 + 240, 440], [700 - 240, 440]];
  const poly = (pts, grow) => { g.beginPath(); const cx = 700, cy = 570; pts.forEach(([x, y], i) => { const X = x + Math.sign(x - cx) * grow, Y = y + Math.sign(y - cy) * grow; i ? g.lineTo(X, Y) : g.moveTo(X, Y); }); g.closePath(); };
  g.fillStyle = INK; poly(body, 16); g.fill();
  g.fillStyle = officer ? '#2a2230' : '#202128'; poly(body, 0); g.fill();
  g.fillStyle = 'rgba(255,255,255,0.10)'; g.fillRect(520, 452, 60, 236);
  g.fillStyle = officer ? '#d9a441' : '#b8322a'; g.fillRect(700 - 207, 640, 414, 34);
  g.fillStyle = INK; g.beginPath(); g.ellipse(700, 708, 236, 44, 0, 0, 7); g.fill();
  g.fillStyle = '#16161a'; g.beginPath(); g.ellipse(700, 702, 220, 32, 0, 0, 7); g.fill();
  g.fillStyle = INK; g.beginPath(); g.arc(700, 565, 42, 0, 7); g.fill(); g.fillStyle = '#e0b04a'; g.beginPath(); g.arc(700, 565, 32, 0, 7); g.fill();
  g.fillStyle = INK; g.beginPath(); g.arc(700, 410, officer ? 64 : 54, 0, 7); g.fill();
  g.fillStyle = officer ? '#f4f0ea' : '#3f7d4a'; g.beginPath(); g.arc(700, 410, officer ? 52 : 42, 0, 7); g.fill();
  g.restore();
}
// per frame, each look hands out canvases in order to the groups that ask (the same groups ask in the same order every
// frame of a shot, so a canvas is only redrawn when its pose really changes); at most a handful of canvases per look
const pool = new Map(), given = new Map(), used = [0, 0, 0, 0];
const newFrame = () => { given.clear(); used.fill(0); };
function poolTex(look, group, pose) {
  const gk = look + '|' + group; if (given.has(gk)) return given.get(gk);
  const key = look + '|' + (used[look]++); let p = pool.get(key);
  if (!p) { const c = document.createElement('canvas'); c.width = 1400; c.height = 2100; const t = L.texture(c); p = {c, t, sig: ''}; pool.set(key, p); }
  const sig = JSON.stringify(pose);
  if (p.sig !== sig) { drawPerson({...LOOKS[look], ...pose, into: p.c}); shako(p.c, pose, false); p.t.needsUpdate = true; p.sig = sig; }
  given.set(gk, p.t); return p.t;
}
const firstCanvas = (() => { const c = document.createElement('canvas'); c.width = 1400; c.height = 2100; return c; })();
function newPerson(canvasOrLooks, at, height, glow = 0.26) {
  const m = L.person(canvasOrLooks, at, height, glow);
  scene.children[scene.children.length - 1].visible = false;     // the engine's contact blob stays where it was made; movers rely on sun shadows
  m.userData.h = m.geometry.parameters.height; return m;
}
const soldiers = Array.from({length: COUNT}, (_, i) => { const m = newPerson(firstCanvas, [0, D0, 60 + i], 1.7 + hh(i, 6) * 0.1); m.userData.look = i % 4; return m; });
soldiers.forEach(m => L.use(m, poolTex(m.userData.look, 'A', {face: 'smirk'}))); newFrame();
const officer = newPerson({...OFFICER}, [3.35, D0, -31.55], 1.78);
const kid = newPerson({seed: 41, hair: '#7a4a24', top: '#f2c14e', topShade: '#d49a2a', apron: null, flour: false, buttons: false, hat: false, face: 'happy', holding: 'none'}, [PX, D0, PZ], 1.1);
const parent = newPerson({seed: 44, hair: '#3a2a20', top: '#5b7fb5', topShade: '#41628f', apron: null, flour: false, buttons: true, hat: false, face: 'smirk', holding: 'none'}, [PX - 2.2, D0, PZ], 1.72);
const cast = [...soldiers, officer, kid, parent];
const place = (m, x, y, z) => { m.position.set(x, y + m.userData.h / 2, z); m.visible = true; };

// whistled notes, splash drops, floating debris, dizzy stars, drips
const notes = Array.from({length: 24}, () => { const m = new THREE.Mesh(new THREE.PlaneGeometry(0.17, 0.21), new THREE.MeshBasicMaterial({map: noteT, transparent: true, depthWrite: false}));
  m.layers.set(L.AIR); scene.add(m); return m; });
const splash = Array.from({length: 90}, (_, i) => add(new THREE.IcosahedronGeometry(1, 2), M.splash, [0, -5, 0], [hh(i, 1) * 3, hh(i, 2) * 3, 0], false));
const debris = [];
for (let i = 0; i < 9; i++) debris.push({m: add(new THREE.CylinderGeometry(0.15, 0.13, 0.24, 14), M.hat, [0, 0, 0]), x: -3.4 + hh(i, 11) * 6.8, z: -23.2 + hh(i, 12) * 12, k: 'hat'});
for (let i = 0; i < 7; i++) debris.push({m: add(new THREE.BoxGeometry(1.4, 0.08, 0.22), M.plank, [0, 0, 0]), x: -4 + hh(i, 13) * 8, z: -24 + hh(i, 14) * 14, k: 'plank'});
const starShape = new THREE.Shape(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 0.045 : 0.11, a = i / 10 * Math.PI * 2; i ? starShape.lineTo(Math.sin(a) * r, Math.cos(a) * r) : starShape.moveTo(0, r); }
const stars = Array.from({length: 12}, () => add(new THREE.ShapeGeometry(starShape), M.star, [0, -5, 0], [0, 0, 0], false));
const drips = Array.from({length: 40}, () => add(new THREE.SphereGeometry(0.035, 8, 6), M.drop, [0, -5, 0], [0, 0, 0], false));
const hideAll = () => { newFrame(); cast.forEach(m => { m.visible = false; m.position.y = -50; }); notes.forEach(m => { m.visible = false; }); splash.forEach(m => { m.visible = false; });
  stars.forEach(m => { m.visible = false; }); drips.forEach(m => { m.visible = false; }); debris.forEach(d => { d.m.visible = false; }); hammer.h.visible = hammer.k.visible = false; };

// ---------------- the bridge pose ----------------
let glowAt = 0;                                               // the crack heats up in the seconds before the snap
function poseBridge(b) {
  for (const s of deckSegs) {
    const y = deckY(s.zc, b), sl = Math.atan(deckY(s.zc + 0.5, b) - deckY(s.zc - 0.5, b)), dy = 0.98;
    s.d.position.set(0, y - 0.175, s.zc); s.d.rotation.x = -sl;
    s.rails.forEach(r => { r.position.y = y + dy; r.position.z = s.zc; r.rotation.x = -sl; });
    s.posts.forEach(p => { p.position.y = y + 0.5; p.rotation.x = -sl; });
  }
  const chainY = (z) => D0 + 2.5 + 6.2 * (z / 27) ** 2 + 0.55 * b.bounce * shapeZ(z) - b.drop * DROP_H * dropW(z) * (1 - (z / 27) ** 2);
  for (const c of chains) for (let i = 0; i < CH; i++) { const z0 = -27 + i * 2, z1 = z0 + 2; seg(c.segs[i], [c.x, chainY(z0), z0], [c.x, chainY(z1), z1], 0.09); }
  for (const h of hangers) seg(h.m, [h.x, chainY(h.z), h.z], [h.x, deckY(h.z, b) + 0.02, h.z], 0.025);
  for (const st of stays) {
    let end = [st.x, ANCHOR[1] + 0.2, st.s * 37];
    if (st.x < 0 && st.s < 0 && b.snap > 0) end = snapEnd(b.snap);
    seg(st.m, [st.x, D0 + 8.7, st.s * 27], end, 0.075);
  }
  // the bolt: whole, then two halves flying apart and the eye torn off with the stay
  const u = easeOut(b.snap);
  if (b.snap > 0) { const e = snapEnd(b.snap); eye.position.set(...e); }
  else eye.position.set(...ANCHOR);
  const pa = new THREE.Vector3(ANCHOR[0] - 0.125 - 0.9 * u, ANCHOR[1] + 0.5 * u - 0.9 * u * u, ANCHOR[2] - 0.3 * u);
  const pb = new THREE.Vector3(ANCHOR[0] + 0.275 + 0.8 * u, ANCHOR[1] + 0.7 * u - 1.0 * u * u, ANCHOR[2] + 0.2 * u);
  boltA.position.copy(pa); boltA.rotation.set(0, 0, Math.PI / 2 + 5 * u);
  boltB.position.copy(pb); boltB.rotation.set(2 * u, 0, Math.PI / 2 - 4 * u);
  const ax = new THREE.Vector3(0, -1, 0).applyEuler(boltA.rotation), bx = new THREE.Vector3(0, 1, 0).applyEuler(boltB.rotation);
  boltHead.position.copy(pa).addScaledVector(ax, 0.32); boltHead.rotation.copy(boltA.rotation);
  boltNut.position.copy(pb).addScaledVector(bx, 0.17); boltNut.rotation.copy(boltB.rotation);
  crack.visible = b.snap === 0; crack.position.set(ANCHOR[0] + 0.15, ANCHOR[1], ANCHOR[2]);
  M.crack.emissiveIntensity = 0.4 + 1.4 * glowAt;
}

// ---------------- the camera (framings ported from story.ts) ----------------
const pushK = (f, f0, rate, punch = 0, n = 35) => { const x = Math.max(0, f - f0); let s = rate * x;
  if (punch > rate) for (let i = 0; i < Math.min(x, n); i++) s += (punch - rate) * Math.max(0, Math.min(1, (i + 0.5) / 8, (n - i - 0.5) / 8));
  return Math.exp(-s); };
const dolly = (pos, look, k, rest = {}) => ({pos: [0, 1, 2].map(i => look[i] + (pos[i] - look[i]) * k), look, ...rest});
const zoomS = (pos, look, fov, k, rest = {}) => ({pos, look, fov: 360 / Math.PI * Math.atan(Math.tan(fov * Math.PI / 360) * k), ...rest});
const glide = u => { const x = clamp01(u); return x * x * x * (x * (6 * x - 15) + 10); };
const full = c => ({fov: 40, roll: 0, ...c});
const cmix = (a, b, k) => ({pos: a.pos.map((v, i) => v + (b.pos[i] - v) * k), look: a.look.map((v, i) => v + (b.look[i] - v) * k), fov: a.fov + (b.fov - a.fov) * k, roll: a.roll + (b.roll - a.roll) * k});
const runKeys = (keys, f) => { let cur = full(keys[0].s(f));
  for (let i = 1; i < keys.length; i++) { const k = keys[i]; if (f < k.f) break; cur = k.cut ? full(k.s(f)) : cmix(cur, full(k.s(f)), glide((f - k.f) / (k.dur ?? 24))); }
  return cur; };
const rolled = (s, roll) => f => ({...s(f), roll});
const T = f => f / FPS;
const Fz = (id, f) => front(tauOf(id, T(f)));
const S1a = f => { const F = Fz(1, f); return dolly([7.5, D0 + 2.6, F - 13], [0, D0 + 2.4, F + 5], pushK(f, 0, 0.0025), {fov: 44}); };
const S1b = f => { const F = Fz(1, f); return dolly([1.4, D0 + 1.4, F - 7.2], [0, D0 + 1.7, F + 1.5], pushK(f, 30, 0.002), {fov: 40, roll: -0.04}); };
const S1c = f => { const F = Fz(1, f); return dolly([-0.9, D0 + 0.4, F - 4.2], [0, D0 + 0.55, F + 0.8], pushK(f, 72, 0.003), {fov: 38, roll: 0.04}); };
const S2a = f => zoomS([17, 13, -52], [0, 9, 4], 44, pushK(f, 126, 0.002));
const S2b = f => zoomS([10, 10.5, -42], [0, 8, 8], 42, pushK(f, 181, 0.002));
const S2c = f => zoomS([5, 10, -31], [0, 8.6, 30], 40, pushK(f, 237, 0.0015, 0.006, 35));
const S3a = f => { const F = Fz(3, f); return dolly([1.1, D0 + 1.45, F - 6.2], [0, D0 + 1.3, F + 0.6], pushK(f, 283, 0.0025)); };
const S3b = f => { const F = Fz(3, f); return dolly([0.5, D0 + 0.36, F - 3.5], [0, D0 + 0.3, F + 0.4], pushK(f, 333, 0.0018), {fov: 36}); };
const S4a = f => { const F = Fz(4, f); return dolly([13, D0 + 2.4, F + 7], [0, D0 + 1.2, F + 7], pushK(f, 444, 0.002)); };
const S4b = f => { const F = Fz(4, f); return dolly([9.5, D0 + 1.2, F + 5.5], [0, D0 + 0.95, F + 5.5], pushK(f, 497, 0.0015, 0.006, 30), {fov: 38, roll: -0.035}); };
const S5a = f => { const F = Fz(5, f); return dolly([0.3, D0 + 1.8, F - 4.7], [0, D0 + 1.55, F + 1.2], pushK(f, 534, 0.0025), {fov: 38}); };
const S5b = f => { const F = Fz(5, f); return dolly([-0.5, D0 + 1.7, F - 3.5], [0, D0 + 1.6, F + 0.6], pushK(f, 576, 0.002), {fov: 36, roll: 0.04}); };
const S6a = f => { const F = Fz(6, f); return dolly([0.8, D0 + 1.95, F - 2.5], [0.55, D0 + 1.85, F], pushK(f, 643, 0.003), {fov: 34}); };
const S6b = f => { const F = Fz(6, f); return dolly([5.5, D0 + 5.5, F - 9], [0, D0 + 0.8, F + 7], pushK(f, 717, 0.002), {fov: 44, roll: -0.03}); };
const S6c = f => { const F = Fz(6, f); return zoomS([3, D0 + 1.1, F - 6.2], [0, D0 + 0.8, F + 2], 40, pushK(f, 754, 0.003), {roll: 0.04}); };
const S7a = f => { const F = Fz(7, f); return zoomS([-3.0, D0 + 1.4, F - 11], [0, D0 + 1.7, F + 3], 46, pushK(f, 823, 0.002), {roll: -0.03}); };
const S7b = f => { const F = Fz(7, f); return dolly([-5.4, D0 + 4.6, F - 2.0], [-2.7, D0 + 3.4, F + 2.5], pushK(f, 871, 0.003), {fov: 40, roll: 0.02}); };
const S7c = f => { const F = Fz(7, f); return dolly([0, D0 + 1.8, F - 3.7], [0, D0 + 1.75, F + 0.3], pushK(f, 925, 0.0025), {fov: 36}); };
const S8a = f => dolly([ANCHOR[0] - 0.4, ANCHOR[1] + 0.6, ANCHOR[2] - 3.0], [ANCHOR[0], ANCHOR[1] + 0.05, ANCHOR[2]], pushK(f, 987, 0.0025, 0.006, 35), {fov: 34});
const S8b = f => { const u = glide((f - 1039) / 22); return {pos: [0.9, D0 + 2.2 + 0.3 * u, -41.2 - 0.4 * u], look: [-2.9 - 0.2 * u, ANCHOR[1] + 1.6 + 1.0 * u, -35 + 1.2 * u], fov: 38, roll: 0.04}; };
const S8c = f => dolly([4.5, 15, -45], [0, 3.2, -14], pushK(f, 1062, 0.0025), {fov: 42});
const S8d = f => dolly([7.5, 2.4, -25], [0, 2.0, -17.5], pushK(f, 1099, 0.002), {fov: 44, roll: -0.04});
const S9a = f => dolly([1.5, 0.55, -24.6], [0, 0.62, -18], pushK(f, 1128, 0.0018), {fov: 40, roll: -0.03});
const S10a = f => dolly([0.9, 0.5, -24.2], [0, 0.65, -19], pushK(f, 1208, 0.0018), {fov: 37, roll: 0.04});
const S11a = f => zoomS([14, 10.5, -47], [-1, 7, -4], 40, pushK(f, 1295, 0.0016));
const S12a = f => dolly([PARK[0] - 0.25, D0 + 1.6, PARK[2] - 9], [PARK[0] - 0.25, D0 + 1.45, PARK[2]], pushK(f, 1405, 0.001), {fov: 50});
const S12b = f => dolly([PARK[0] - 1.8, D0 + 1.8, PARK[2] - 8.5], [PARK[0] - 0.2, D0 + 1.5, PARK[2]], pushK(f, 1546, 0.0015), {fov: 50});
const S13a = f => { const F = Fz(13, f); return dolly([1.9, D0 + 1.75, F - 5.5], [0, D0 + 1.35, F + 2.5], pushK(f, 1614, 0.002), {fov: 44}); };
const S13b = f => { const F = Fz(13, f); return dolly([2.25, D0 + 1.55, F + 0.6], [-0.6, D0 + 1.25, F + 5], pushK(f, 1685, 0.0025), {fov: 42}); };
const S14a = f => dolly([-4.7, D0 + 1.5, -40.4], [-4.6, D0 + 0.85, -33], pushK(f, 1729, 0.002), {fov: 42});
const S14b = f => zoomS([1.1, D0 + 1.6, -36.6], [2.55, D0 + 1.35, -31.2], 44, pushK(f, 1770, 0.0025, 0.004, 24));
const S15a = f => dolly([1.7, D0 + 1.75, -15.5], [0, D0 + 1.5, -9], pushK(f, 1857, 0.0025), {fov: 40});
const S15b = f => dolly([-1.3, D0 + 1.6, -13], [0, D0 + 1.5, -7.5], pushK(f, 1890, 0.0015, 0.006, 32), {fov: 38});
const CRANE = [[0, 18, -16], [17, 15, -44], [0, 7, 2]];
const S15c = f => { const a = full(S15b(1932)), s = glide((f - 1932) / 93), r = 1 - s, [C, B, Lk] = CRANE;
  return {pos: [0, 1, 2].map(i => r * r * a.pos[i] + 2 * s * r * C[i] + s * s * B[i]), look: [0, 1, 2].map(i => a.look[i] + (Lk[i] - a.look[i]) * s), fov: a.fov + (44 - a.fov) * s, roll: 0}; };
const CAMS = {
  1: [{f: 0, s: S1a}, {f: 30, dur: 37, s: S1b}, {f: 72, dur: 32, s: S1c}],
  2: [{f: 126, s: S2a}, {f: 181, dur: 18, s: S2b}, {f: 237, dur: 18, s: S2c}],
  3: [{f: 283, s: S3a}, {f: 333, dur: 40, s: S3b}],
  4: [{f: 444, s: S4a}, {f: 497, cut: true, s: S4b}, {f: 497, dur: 20, s: rolled(S4b, 0.035)}],
  5: [{f: 534, s: S5a}, {f: 576, dur: 18, s: S5b}, {f: 600, dur: 20, s: rolled(S5b, -0.035)}],
  6: [{f: 643, s: S6a}, {f: 717, cut: true, s: S6b}, {f: 754, dur: 29, s: S6c}],
  7: [{f: 823, s: S7a}, {f: 871, cut: true, s: S7b}, {f: 925, cut: true, s: S7c}],
  8: [{f: 987, s: S8a}, {f: 1039, cut: true, s: S8b}, {f: 1062, cut: true, s: S8c}, {f: 1099, cut: true, s: S8d}],
  9: [{f: 1128, s: S9a}, {f: 1208, dur: 18, s: S10a}],
  11: [{f: 1295, s: S11a}],
  12: [{f: 1405, s: S12a}, {f: 1546, dur: 28, s: S12b}],
  13: [{f: 1614, s: S13a}, {f: 1685, cut: true, s: S13b}],
  14: [{f: 1729, s: S14a}, {f: 1770, cut: true, s: S14b}],
  15: [{f: 1857, s: S15a}, {f: 1890, dur: 30, s: S15b}, {f: 1932, cut: true, s: S15c}],
};
CAMS[10] = CAMS[9];
const KICKS = [[SNAP, 1], [DROP1, 1.6], [59.79, 0.5], [60.33, 0.5], [61.69, 0.7]];
const kickAt = t => { let a = 0; for (const [t0, g] of KICKS) { const n = Math.floor((t - t0) * FPS + 1e-6); if (n >= 0 && n < 7) a += g * (n % 2 ? -1 : 1) * (1 - n / 7) ** 1.5; } return a; };
// focus (what stays sharp) and how strong the depth blur is, per shot
const FOCUS = {1: f => [0, D0 + 1.6, Fz(1, f)], 3: f => f >= 333 ? [0, D0 + 0.3, Fz(3, f)] : null, 5: f => [0, D0 + 1.6, Fz(5, f)], 7: f => f >= 925 ? [0, D0 + 1.6, Fz(7, f)] : null,
  9: () => [0.6, 0.6, -21.6], 10: () => [0.6, 0.6, -21.6], 14: f => f >= 1770 ? [3.35, D0 + 1.6, -31.55] : null};
const BLUR = {1: 4.5, 2: 0, 3: 4, 4: 0, 5: 3.5, 6: 2.5, 7: 2.5, 8: 3, 9: 4.5, 10: 4.5, 11: 1.5, 12: 2.5, 13: 0, 14: 3, 15: 0};
let curZ = 1, curFocus = [0, D0, 0];
const TAN25 = Math.tan(25 * Math.PI / 180);
function applyCam(id, f) {
  const c = runKeys(CAMS[id], f), a = kickAt(T(f));
  let look = c.look;
  if (a) { const d = [0, 1, 2].map(i => c.look[i] - c.pos[i]), Ld = Math.hypot(...d), h = Math.hypot(d[0], d[2]) || 1, m = (3 / 640) * Math.tan(c.fov * Math.PI / 360) * Ld * a;
    look = [c.look[0] - d[2] / h * m, c.look[1] + 0.6 * m, c.look[2] + d[0] / h * m]; c.roll += a * 0.004; }
  camera.position.set(...c.pos); camera.up.set(0, 1, 0); camera.lookAt(...look); if (c.roll) camera.rotateZ(c.roll); camera.updateMatrixWorld(true);
  curZ = TAN25 / Math.tan(c.fov * Math.PI / 360);
  curFocus = (FOCUS[id] && FOCUS[id](f)) || c.look;
  dof.uniforms.amount.value = BLUR[id];
  return c;
}

// ---------------- the crowd, shot by shot ----------------
const faceOf = (id, t, tau, i) => {           // [slot, face]: two expressions per moment, split across the column
  const odd = i % 3 === 0, whi = i % 5 === 1;
  switch (id) {
    case 1: return odd ? 'happy' : whi ? 'smirk' : 'happy';
    case 2: case 3: return i % 2 ? 'smirk' : 'angry';
    case 4: return t < 16.1 ? (i % 2 ? 'smirk' : 'angry') : t < 17.3 ? (odd ? 'shock' : 'tired') : 'smirk';
    case 5: return t < 19.4 ? (i % 2 ? 'smirk' : 'angry') : (i % 2 ? 'happy' : 'smirk');
    case 6: return whi || (i === 2) ? 'smirk' : 'happy';
    case 7: return t < 29.3 ? (odd ? 'happy' : 'smirk') : t < 30.5 ? (i % 2 ? 'down' : 'happy') : (i % 2 ? 'down' : 'tired');
    case 8: return tau < SNAP ? (i % 2 ? 'down' : 'tired') : 'shock';
    default: return whi ? 'smirk' : 'happy';
  }
};
const whistling = (id, t, i) => (id === 1 && i % 5 === 1) || (id === 6 && ((i === 2 && t > 21.9) || (t > 23.7 && i % 5 === 1))) || (id === 13 && i % 5 === 1);
let noteN = 0;
function column(id, t, b) {
  const tau = tauOf(id, t), walkT = id === 8 ? Math.min(tau, SNAP + 0.3) : tau;
  const F = front(walkT), ph = marchPhase(walkT), st = stomp(tau), falling = id === 8 && tau >= DROP0;
  const w = ph * Math.PI * 2, marching = !(id === 8 && tau >= SNAP + 0.25);
  const march = {walk: w, bob: -Math.abs(Math.sin(w)) * 16 * st};
  for (let i = 0; i < COUNT; i++) {
    const m = soldiers[i], row = i >> 2, x0 = FILES[i & 3] + (hh(i) - 0.5) * 0.08, z = F + row * ROW_GAP + (hh(i, 2) - 0.5) * 0.1;
    if (z > 75) continue;
    let x = x0, y = deckY(z, b), face = faceOf(id, t, tau, i), pose = marching ? march : {}, rot = 0;
    if (falling) {
      const lagY = D0 + b.bounce * shapeZ(z) - dropU(tau - 0.13) * DROP_H * dropW(z);
      const u = clamp01((tau - DROP0) / (DROP1 - DROP0)), inWater = tau >= DROP1 + 0.13 && y < 0.4;
      x = x0 + (hh(i, 3) - 0.5) * 0.7 * u;
      if (inWater) { y = -0.72; face = i % 3 ? 'tired' : 'shock'; pose = {}; }
      else { y = Math.max(y, lagY); pose = {wave: 0, armL: -150}; rot = (hh(i, 4) - 0.5) * 0.9 * u; face = 'shock'; }
    }
    const slotFace = face + (pose.wave === 0 ? '-fall' : marching && !falling ? '' : '-stand');
    place(m, x, y, z); L.face(m); if (rot) m.rotateZ(rot);
    L.use(m, poolTex(m.userData.look, slotFace, {face, ...pose, blink: ((t + 0.4 * (i % 4)) % 3.1) < 0.07 && face !== 'happy'}));
    if (whistling(id, t, i) && noteN < notes.length && camera.position.distanceTo(m.position) < 16) {
      for (let n = 0; n < 2 && noteN < notes.length; n++) {
        const age = ((t + n * 0.84 + hh(i, 5)) % 1.68) / 1.68, nm = notes[noteN++];
        const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
        nm.position.set(x + right.x * (0.2 + 0.35 * age), y + 1.55 + 0.8 * age, z + right.z * (0.2 + 0.35 * age));
        nm.quaternion.copy(camera.quaternion); nm.scale.setScalar(Math.min(1, age * 6) * (age > 0.82 ? (1 - age) / 0.18 : 1) + 0.001); nm.visible = true;
      }
    }
  }
}
// sitters in the river after the fall (shots 8 end, 9, 10)
const SIT = []; for (let i = 0; i < 26; i++) SIT.push([-3.3 + hh(i, 21) * 6.6, -21.7 + Math.floor(i / 5) * 2.4 + hh(i, 22) * 1.4]);
function sitters(t) {
  SIT.forEach(([x, z], i) => {
    const m = soldiers[i], bobY = 0.03 * Math.sin(t * 2.2 + i), face = i % 3 === 0 ? 'shock' : i % 3 === 1 ? 'tired' : 'down';
    place(m, x, -0.72 + bobY, z); L.face(m); m.rotateZ((hh(i, 23) - 0.5) * 0.15);
    const v = m.userData.look * 3 + i % 3;
    L.use(m, poolTex(m.userData.look, 'sit' + (i % 3), {face, tilt: Math.round((hh(v, 24) - 0.5) * 16), armL: -20, blink: ((t + hh(v, 25) * 3) % 2.7) < 0.07}));
  });
  [0, 4, 7].forEach((i, k) => { const [x, z] = SIT[i]; for (let n = 0; n < 4; n++) { const s = stars[k * 4 + n], a = t * 3 + n * Math.PI / 2;
    s.position.set(x + Math.cos(a) * 0.35, 0.72 + 0.04 * Math.sin(a * 2), z + Math.sin(a) * 0.25); s.quaternion.copy(camera.quaternion); s.visible = true; } });
  debris.forEach((d, i) => { d.m.visible = true; d.m.position.set(d.x + 0.1 * Math.sin(t * 0.7 + i), 0.04 + 0.03 * Math.sin(t * 2 + i), d.z); d.m.rotation.set(0, i + 0.1 * t, 0); });
}
function splashAt(t) {
  splash.forEach((m, i) => {
    const d = hh(i, 31) * 0.25, tt = t - DROP1 - d;
    if (tt <= 0 || tt > 1.6) return;
    const x0 = -3.6 + hh(i, 32) * 7.2, z0 = -25 + hh(i, 33) * 20, vu = 4 + hh(i, 34) * 6, vx = (x0 / 3.6) * (1 + hh(i, 35) * 2), vz = (hh(i, 36) - 0.5) * 2.5;
    const y = vu * tt - 4.9 * tt * tt; if (y < -0.2) return;
    m.visible = true; m.position.set(x0 + vx * tt, y, z0 + vz * tt); m.scale.setScalar((0.07 + 0.16 * hh(i, 37) ** 2) * (1 - tt / 1.7));
  });
}
// the officer hammering the rule onto the sign (shot 14): blows at 59.79, 60.33 and 61.69 s
const NAIL = [SIGN[0] + 0.6, SIGN[1] + 0.32, SIGN[2] - 0.05];
function officerAt(t) {
  place(officer, 3.35, D0, -31.55); L.face(officer);
  let lift = 1;
  for (const tb of [59.79, 60.33, 61.69]) { const dt = t - tb; if (dt > -0.14 && dt < 0) lift = Math.min(lift, -dt / 0.14); else if (dt >= 0 && dt < 0.32) lift = Math.min(lift, sm(dt / 0.32)); }
  if (t < 59.2) lift = Math.min(1, 0.7 + 0.3 * sm((t - 58.6) / 0.6));
  const head = [NAIL[0] + 0.12 + 0.18 * lift, NAIL[1] + 0.42 * lift, NAIL[2] - 0.1 - 0.08 * lift];
  const grip = [head[0] + 0.12 + 0.05 * lift, head[1] - 0.26 + 0.1 * lift, head[2] - 0.08];
  hammer.k.position.set(...head); hammer.k.rotation.set(0, 0.3, -0.5 + 0.9 * lift); hammer.k.visible = true;
  seg(hammer.h, head, grip, 0.02); hammer.h.visible = true;
  L.act(officer, {face: t > 61.75 ? 'smirk' : 'angry', reach: grip, reachL: [SIGN[0] + 0.45, SIGN[1] - 0.1, SIGN[2] - 0.05], lean: -3 + 2 * lift});
  shako(officer.userData.canvas, {lean: -3 + 2 * lift}, true); officer.userData.tex.needsUpdate = true;
}
function bankSoldiers(t) {
  const spots = [[-5.8, -33.2], [-4.4, -32.4], [-3.2, -33.6], [-6.6, -31.6], [-4.9, -34.6], [-2.5, -32.0], [-7.4, -33.9], [-3.8, -30.9], [-5.6, -30.2], [-2.0, -34.3]];
  spots.forEach(([x, z], i) => {
    const m = soldiers[i], face = i % 2 ? 'down' : 'tired';
    place(m, x, D0, z); L.face(m);
    const v = m.userData.look * 2 + i % 2;
    L.use(m, poolTex(m.userData.look, 'bank' + (i % 2), {face, tilt: Math.round((hh(v, 41) - 0.5) * 14), lean: Math.round((hh(v, 42) - 0.5) * 6), blink: ((t + hh(v, 43) * 3) % 2.9) < 0.07}));
    for (let n = 0; n < 3; n++) { const k = i * 3 + n; if (k >= drips.length) break; const u = ((t * 1.3 + hh(k, 44)) % 1);
      drips[k].position.set(x + (hh(k, 45) - 0.5) * 0.5, D0 + 1.1 - u * 1.1, z - 0.05); drips[k].visible = true; }
  });
}
// tourists: out of step, wandering, gawking (shot 15)
function tourists(t) {
  const u = t - 62.1;
  for (let i = 0; i < 22; i++) {
    const m = soldiers[i], v = (hh(i, 51) - 0.5) * 1.2, x = -2.0 + hh(i, 52) * 4.0 + 0.25 * Math.sin(u * 0.8 + i), z = -11 + hh(i, 53) * 22 + v * u;
    const walking = Math.abs(v) > 0.25, ph = (u * (1.1 + hh(i, 54) * 0.8) + hh(i, 55)) * Math.PI * 2;
    const face = ['happy', 'smirk', 'happy', 'tired'][i % 4];
    const pose = {face, walk: walking ? ph : undefined, bob: walking ? -Math.abs(Math.sin(ph)) * 10 : 0, tilt: Math.sin(u * 0.9 + i) * 8,
      wave: i === 3 ? 30 + 14 * Math.sin(u * 7) : undefined, holding: i === 1 || i === 6 ? 'phone' : 'none', screen: '#bfe3ff'};
    place(m, x, D0, z); L.face(m);
    if (i < 10) L.use(m, poolTex(m.userData.look, 'T' + i, {...pose, walk: walking ? Math.round(ph * 4) / 4 : undefined, tilt: Math.round(pose.tilt), wave: pose.wave && Math.round(pose.wave)}));
    else L.use(m, poolTex(m.userData.look, face + '-stand', {face}));
  }
}
// the park swing (shot 12): pushes land at the back end of every swing, the arc grows
const PUSH = [48.79, 50.34, 51.89, 53.44], PER = 1.55, ROPE = 2.15;
function swingAt(t) {
  let A = 0.22; PUSH.forEach((tp, k) => { A += 0.15 * sm((t - tp) / 0.5); });
  const th = -A * Math.cos(2 * Math.PI * (t - PUSH[0]) / PER);
  const sx = PIV[0] + Math.sin(th) * ROPE, sy = PIV[1] - Math.cos(th) * ROPE;
  [-0.28, 0.28].forEach((dz, k) => seg(ropes[k], [PIV[0], PIV[1], PIV[2] + dz], [sx, sy, PIV[2] + dz], 0.018));
  seat.position.set(sx, sy, PIV[2]); seat.rotation.set(0, 0, th);
  // the kid sits on the seat: the hip (78% of the figure) at the seat, leaning with the ropes
  const kh = kid.userData.h; kid.visible = true;
  kid.position.set(sx - Math.sin(th) * 0.29 * kh, sy + Math.cos(th) * 0.29 * kh, PIV[2] - 0.05); L.face(kid); kid.rotateZ(-th);
  L.act(kid, {face: 'happy', armL: -40, wave: 10, blink: false});
  // the parent stands behind the back end and pushes as the seat arrives
  const back = PIV[0] - Math.sin(A) * ROPE - 0.62, near = clamp01(1 - (sx - (back + 0.35)) / 0.9);
  place(parent, back, D0, PIV[2] - 0.3); L.face(parent);
  L.act(parent, {face: 'happy', lean: 4 * near, reach: near > 0.2 ? [sx - 0.15, sy + 0.45, PIV[2] - 0.1] : undefined});
}

// ---------------- the shots ----------------
const WATER_SPEED = 0.012;
function shot(id) {
  const [, a, b] = SH[id - 1];
  return {from: a / FPS, to: b / FPS, fade: (XFADE[id + 1] || 0) / FPS, zoom: {get start() { return curZ; }, creep: 0},
    focusOn: () => curFocus,
    camera(t) {
      const f = Math.round(t * FPS);
      hideAll();
      const c = applyCam(id, f), st = bridgeState(id, t);
      setLight(GOLDEN.has(id) ? 'golden' : 'day', c.look);
      if (id === 2 && f >= 130 && f < 134) renderer.toneMappingExposure = [9, 4, 2.2, 1.4][f - 130];     // the white flash after the hook
      glowAt = id === 8 ? clamp01((t - 33.4) / 1.2) : 0; poseBridge(st); noteN = 0;
      if (id <= 8 || id === 13) column(id, t, st);
      if (id === 8) splashAt(t);
      if (id === 8 && t >= DROP1 + 0.3) debris.forEach((d, i) => { d.m.visible = true; d.m.position.set(d.x, 0.04, d.z); d.m.rotation.set(0, i, 0); });
      if (id === 9 || id === 10) { sitters(t); splashAt(t); }
      if (id === 12) swingAt(t);
      if (id === 14) { bankSoldiers(t); officerAt(t); }
      if (id === 15) tourists(t);
      kid.visible = id === 12; parent.visible = id === 12; signParts.forEach(m => { m.visible = id >= 14; }); cartParts.forEach(m => { m.visible = id === 14; });
      if (id !== 12) { kid.position.y = parent.position.y = -50; }
    }};
}
L.play({
  seconds: TOTAL / FPS, fps: FPS, fade: 0,
  shots: SH.map(([id]) => shot(id)),
  captions: [],
  world(t) { waterT.offset.set(t * WATER_SPEED, t * 0.004); },
});
