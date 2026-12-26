// STIICK stylised kit (toi-v2 r2): procedural canvas textures in clean saturated colours (no photo textures), and
// procedural props built in code: trees (round, blossom, pine), bushes, flower beds, grass clumps, picket fence,
// stepping stones, hills + tree lines, clouds, sky; kitchen dressing (plates, bowls, mugs, jars, spice rack, pots, pans,
// utensils, curtains, rugs, framed pictures, potted herbs, fruit). Deterministic: every random draw comes from a seeded
// rng. Every placed prop group is tagged userData.prop = '<kind>' so the renderer can count the props in frame.
import * as THREE from 'three';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { rng } from './look.js';
import { fluffyTree, fluffyBush, treeLine as _treeLine } from './foliage.js';

// ---------------------------------------------------------------- colour helpers
const C = h => new THREE.Color(h);
export function jitter(hex, r, dh = 0.03, ds = 0.08, dl = 0.08) {
  const c = C(hex); const hsl = {}; c.getHSL(hsl);
  c.setHSL((hsl.h + (r() - 0.5) * dh + 1) % 1, Math.min(1, Math.max(0, hsl.s + (r() - 0.5) * ds)), Math.min(1, Math.max(0, hsl.l + (r() - 0.5) * dl)));
  return c;
}
const css = c => '#' + c.getHexString();

// ---------------------------------------------------------------- canvas textures
function canvasTex(w, h, draw, opts = {}) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const g = cv.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = opts.linear ? THREE.NoColorSpace : THREE.SRGBColorSpace;
  t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
  return t;
}
const TEX = new Map();
const memo = (k, f) => { if (!TEX.has(k)) TEX.set(k, f()); return TEX.get(k); };

export const tex = {
  gingham: (a = '#d8402f', b = '#ffffff', n = 8) => memo('ging' + a + b + n, () => canvasTex(256, 256, (g, w) => {
    g.fillStyle = b; g.fillRect(0, 0, w, w); const s = w / n;
    g.globalAlpha = 0.55; g.fillStyle = a;
    for (let i = 0; i < n; i += 2) { g.fillRect(i * s, 0, s, w); g.fillRect(0, i * s, w, s); }
    g.globalAlpha = 1; for (let i = 0; i < n; i += 2) for (let j = 0; j < n; j += 2) g.fillRect(i * s, j * s, s, s);
  })),
  polka: (bg = '#2f78c8', dot = '#ffffff', n = 6) => memo('polka' + bg + dot + n, () => canvasTex(256, 256, (g, w) => {
    g.fillStyle = bg; g.fillRect(0, 0, w, w); g.fillStyle = dot; const s = w / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const x = (i + (j % 2) * 0.5) * s, y = (j + 0.5) * s; g.beginPath(); g.arc(x % w, y, s * 0.17, 0, 7); g.fill(); if (x + s * 0.2 > w) { g.beginPath(); g.arc(x - w, y, s * 0.17, 0, 7); g.fill(); } }
  })),
  stripes: (cols = ['#f3e6c8', '#e7d3a8'], n = 8, vertical = true) => memo('str' + cols.join() + n + vertical, () => canvasTex(256, 256, (g, w) => {
    const s = w / n; for (let i = 0; i < n; i++) { g.fillStyle = cols[i % cols.length]; if (vertical) g.fillRect(i * s, 0, s, w); else g.fillRect(0, i * s, w, s); }
  })),
  planks: (base = '#c98a4e', seed = 3, rows = 6) => memo('pl' + base + seed + rows, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); const h = w / rows;
    for (let i = 0; i < rows; i++) {
      let x = -r() * 200;
      while (x < w) {
        const L = 150 + r() * 260; const c = jitter(base, r, 0.02, 0.1, 0.12);
        g.fillStyle = css(c); g.fillRect(x, i * h, L, h);
        g.strokeStyle = 'rgba(80,40,15,0.18)'; g.lineWidth = 1.5;
        for (let k = 0; k < 4; k++) { const y = i * h + h * (0.2 + r() * 0.6); g.beginPath(); g.moveTo(x + 6, y); g.bezierCurveTo(x + L * 0.3, y + (r() - 0.5) * 8, x + L * 0.7, y + (r() - 0.5) * 8, x + L - 6, y); g.stroke(); }
        g.fillStyle = 'rgba(60,30,10,0.55)'; g.fillRect(x, i * h, 3, h); x += L;
      }
      g.fillStyle = 'rgba(60,30,10,0.55)'; g.fillRect(0, i * h, w, 3);
    }
  })),
  tiles: (base = '#5fa79a', grout = '#f2efe6', cols = 4, rows = 8, seed = 5, offset = true) => memo('ti' + base + grout + cols + rows + seed + offset, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); g.fillStyle = grout; g.fillRect(0, 0, w, w);
    const tw = w / cols, th = w / rows, gp = 5;
    for (let j = 0; j < rows; j++) for (let i = -1; i <= cols; i++) {
      const x = i * tw + (offset && j % 2 ? tw / 2 : 0), y = j * th;
      const c = jitter(base, r, 0.015, 0.08, 0.1); g.fillStyle = css(c); g.fillRect(x + gp / 2, y + gp / 2, tw - gp, th - gp);
      g.fillStyle = 'rgba(255,255,255,0.22)'; g.fillRect(x + gp / 2, y + gp / 2, tw - gp, (th - gp) * 0.18);
    }
  })),
  hex: (cols = ['#d9682f', '#e07a3a', '#cc5a2a'], grout = '#f0d5b0', seed = 7) => memo('hx' + cols.join() + seed, () => canvasTex(512, 512 * Math.sqrt(3) / 1.5 * 0.75 | 0, (g, w, h) => {
    const r = rng(seed); g.fillStyle = grout; g.fillRect(0, 0, w, h);
    const n = 6, R = w / n / 1.5, H = Math.sqrt(3) * R;
    for (let i = -1; i <= n + 1; i++) for (let j = -1; j <= h / H + 1; j++) {
      const cx = i * 1.5 * R, cy = j * H + (i % 2 ? H / 2 : 0);
      g.fillStyle = css(jitter(cols[(r() * cols.length) | 0], r, 0.02, 0.1, 0.1)); g.beginPath();
      for (let k = 0; k < 6; k++) { const a = k * Math.PI / 3; g.lineTo(cx + Math.cos(a) * (R - 3), cy + Math.sin(a) * (R - 3)); }
      g.fill();
    }
  })),
  clapboard: (base = '#f2d98d', seed = 2) => memo('cb' + base + seed, () => canvasTex(256, 512, (g, w, h) => {
    const r = rng(seed); const n = 8, s = h / n;
    for (let i = 0; i < n; i++) {
      const gr = g.createLinearGradient(0, i * s, 0, (i + 1) * s);
      const c = jitter(base, r, 0.005, 0.03, 0.03);
      gr.addColorStop(0, css(c.clone().offsetHSL(0, 0, -0.10))); gr.addColorStop(0.18, css(c)); gr.addColorStop(1, css(c.clone().offsetHSL(0, 0, 0.04)));
      g.fillStyle = gr; g.fillRect(0, i * s, w, s);
      g.fillStyle = 'rgba(70,50,30,0.35)'; g.fillRect(0, i * s, w, 3);
    }
  })),
  shingles: (base = '#a3573a', seed = 4) => memo('sh' + base + seed, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); const rows = 10, h = w / rows;
    for (let j = 0; j < rows; j++) {
      let x = j % 2 ? -25 : 0;
      while (x < w) {
        const L = 40 + r() * 30; g.fillStyle = css(jitter(base, r, 0.02, 0.12, 0.14)); g.fillRect(x, j * h, L, h);
        g.fillStyle = 'rgba(40,20,10,0.45)'; g.fillRect(x, j * h, 3, h); x += L;
      }
      const gr = g.createLinearGradient(0, j * h, 0, (j + 1) * h); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(30,15,5,0.35)');
      g.fillStyle = gr; g.fillRect(0, j * h, w, h);
    }
  })),
  grass: (seed = 9) => memo('gr' + seed, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); g.fillStyle = '#5fb233'; g.fillRect(0, 0, w, w);
    for (let i = 0; i < 70; i++) { const c = jitter('#62b536', r, 0.04, 0.15, 0.14); g.fillStyle = css(c); g.globalAlpha = 0.45; g.beginPath(); g.ellipse(r() * w, r() * w, 20 + r() * 60, 12 + r() * 40, r() * 3, 0, 7); g.fill(); }
    g.globalAlpha = 1;
    for (let i = 0; i < 2600; i++) {
      const x = r() * w, y = r() * w, L = 5 + r() * 9; const c = jitter(r() < 0.5 ? '#3f8f22' : '#8bd04a', r, 0.05, 0.1, 0.12);
      g.strokeStyle = css(c); g.lineWidth = 1.6; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (r() - 0.5) * 4, y - L); g.stroke();
    }
  })),
  gravel: (seed = 11) => memo('gv' + seed, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); g.fillStyle = '#b8a385'; g.fillRect(0, 0, w, w);
    for (let i = 0; i < 1400; i++) {
      const c = jitter(['#d9cbb2', '#a58f71', '#c7b89c', '#8c7a63', '#e8e0d0'][(r() * 5) | 0], r, 0.02, 0.05, 0.08);
      const x = r() * w, y = r() * w, s = 2 + r() * 6;
      g.fillStyle = 'rgba(60,45,30,0.4)'; g.beginPath(); g.ellipse(x + 1.2, y + 1.5, s, s * 0.7, 0, 0, 7); g.fill();
      g.fillStyle = css(c); g.beginPath(); g.ellipse(x, y, s, s * 0.7, r() * 3, 0, 7); g.fill();
    }
  })),
  stone: (base = '#d8c4a0', seed = 13) => memo('st' + base + seed, () => canvasTex(256, 256, (g, w) => {
    const r = rng(seed); g.fillStyle = base; g.fillRect(0, 0, w, w);
    for (let i = 0; i < 30; i++) { g.fillStyle = css(jitter(base, r, 0.02, 0.06, 0.12)); g.globalAlpha = 0.5; g.beginPath(); g.ellipse(r() * w, r() * w, 10 + r() * 30, 8 + r() * 20, r() * 3, 0, 7); g.fill(); }
    g.globalAlpha = 1;
  })),
  brick: (base = '#b4553a', seed = 17) => memo('br' + base + seed, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); g.fillStyle = '#e3d6c3'; g.fillRect(0, 0, w, w); const rows = 16, h = w / rows, L = w / 4;
    for (let j = 0; j < rows; j++) for (let i = -1; i < 5; i++) { g.fillStyle = css(jitter(base, r, 0.02, 0.1, 0.12)); g.fillRect(i * L + (j % 2) * L / 2 + 3, j * h + 3, L - 6, h - 6); }
  })),
  rug: (cols = ['#c7402f', '#f1e2c2', '#2f6f8c', '#e9a93a'], seed = 19) => memo('rug' + cols.join() + seed, () => canvasTex(512, 256, (g, w, h) => {
    g.fillStyle = cols[0]; g.fillRect(0, 0, w, h);
    g.fillStyle = cols[1]; g.fillRect(14, 14, w - 28, h - 28);
    g.fillStyle = cols[2]; g.fillRect(26, 26, w - 52, h - 52);
    g.fillStyle = cols[1];
    for (let i = 0; i < 9; i++) { const cx = 60 + i * 49; g.beginPath(); g.moveTo(cx, h / 2 - 50); g.lineTo(cx + 22, h / 2); g.lineTo(cx, h / 2 + 50); g.lineTo(cx - 22, h / 2); g.fill(); }
    g.fillStyle = cols[3];
    for (let i = 0; i < 9; i++) { const cx = 60 + i * 49; g.beginPath(); g.arc(cx, h / 2, 9, 0, 7); g.fill(); }
    g.strokeStyle = cols[3]; g.lineWidth = 6; g.strokeRect(40, 40, w - 80, h - 80);
  })),
  leaves: (base = '#4fa33a', seed = 23, blossom = null) => memo('lv' + base + seed + blossom, () => canvasTex(512, 512, (g, w) => {
    const r = rng(seed); g.fillStyle = css(C(base).offsetHSL(0, 0, -0.03)); g.fillRect(0, 0, w, w);
    for (let i = 0; i < 900; i++) {
      const x = r() * w, y = r() * w, s = 9 + r() * 12, a = r() * 6.28;
      const c = blossom && r() < 0.45 ? jitter(r() < 0.65 ? blossom : '#ffffff', r, 0.02, 0.08, 0.06) : jitter(base, r, 0.03, 0.08, 0.1);
      g.fillStyle = css(c); g.beginPath(); g.ellipse(x, y, s, s * 0.55, a, 0, 7); g.fill();
      if (i % 3 === 0) { g.strokeStyle = 'rgba(20,50,10,0.12)'; g.lineWidth = 1; g.beginPath(); g.moveTo(x - Math.cos(a) * s * 0.7, y - Math.sin(a) * s * 0.7); g.lineTo(x + Math.cos(a) * s * 0.7, y + Math.sin(a) * s * 0.7); g.stroke(); }
    }
  })),
  bark: () => memo('bark', () => canvasTex(128, 256, (g, w, h) => {
    const r = rng(29); g.fillStyle = '#7a4c2c'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 40; i++) { g.strokeStyle = r() < 0.5 ? 'rgba(50,28,12,0.6)' : 'rgba(160,110,70,0.5)'; g.lineWidth = 2 + r() * 3; const x = r() * w; g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + 8, h * 0.3, x - 8, h * 0.6, x + 4, h); g.stroke(); }
  })),
  sky: (top = '#3d8fe6', mid = '#7cbcf2', bot = '#d4ecfb') => memo('sky' + top + mid + bot, () => canvasTex(16, 512, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, top); gr.addColorStop(0.55, mid); gr.addColorStop(1, bot); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  })),
  picture: (kind = 0) => memo('pic' + kind, () => canvasTex(256, 200, (g, w, h) => {
    const r = rng(31 + kind);
    if (kind % 3 === 0) {          // landscape: hills + sun
      const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#7cc4f0'); gr.addColorStop(1, '#e8f6ff'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.fillStyle = '#f7c948'; g.beginPath(); g.arc(w * 0.75, h * 0.3, 22, 0, 7); g.fill();
      for (const [c, y] of [['#6fbf4a', 0.62], ['#3f9a3a', 0.75], ['#2f7a2c', 0.88]]) { g.fillStyle = c; g.beginPath(); g.moveTo(0, h); for (let x = 0; x <= w; x += 16) g.lineTo(x, h * y - Math.sin(x * 0.03 + y * 9) * 14 - r() * 4); g.lineTo(w, h); g.fill(); }
    } else if (kind % 3 === 1) {   // flowers in a vase
      g.fillStyle = '#f3e9d2'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#3a7bbf'; g.fillRect(w * 0.42, h * 0.55, w * 0.16, h * 0.4);
      for (let i = 0; i < 9; i++) { g.fillStyle = ['#e0453a', '#f2b632', '#e86a9a', '#ffffff'][i % 4]; g.beginPath(); g.arc(w * (0.3 + r() * 0.4), h * (0.15 + r() * 0.35), 14, 0, 7); g.fill(); }
      g.strokeStyle = '#3f8f2a'; g.lineWidth = 3; for (let i = 0; i < 6; i++) { g.beginPath(); g.moveTo(w * 0.5, h * 0.6); g.lineTo(w * (0.3 + r() * 0.4), h * 0.3); g.stroke(); }
    } else {                       // a family snapshot: simple round-headed figures
      g.fillStyle = '#f6d9a8'; g.fillRect(0, 0, w, h); g.fillStyle = '#9fd0e8'; g.fillRect(0, 0, w, h * 0.6);
      for (let i = 0; i < 3; i++) { const x = w * (0.28 + i * 0.22); g.fillStyle = ['#2f6fd6', '#7a4b9c', '#3f7d4e'][i]; g.fillRect(x - 16, h * 0.55, 32, h * 0.4); g.fillStyle = '#ffffff'; g.beginPath(); g.arc(x, h * 0.45, 20, 0, 7); g.fill(); g.strokeStyle = '#2a0f66'; g.lineWidth = 3; g.stroke(); }
    }
  })),
  // clothing: white base with soft shading, seams and fold creases; multiply with the garment colour
  fabric: (kind = 'tube') => memo('fab' + kind, () => canvasTex(256, 256, (g, w, h) => {
    const r = rng(kind.length * 7 + 3);
    g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h);
    const crease = (x0, y0, x1, y1, a = 0.28, lw = 3) => { g.strokeStyle = `rgba(40,20,70,${a})`; g.lineWidth = lw; g.lineCap = 'round'; g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo((x0 + x1) / 2 + (r() - 0.5) * 18, (y0 + y1) / 2 + (r() - 0.5) * 18, x1, y1); g.stroke(); };
    if (kind === 'tube') {            // u (x) along the limb, v (y) around it: elbow/knee folds in the middle, cuff ribbing at the end
      for (let i = 0; i < 4; i++) { const x = w * (0.42 + i * 0.05); crease(x, h * (0.05 + r() * 0.2), x + 10, h * (0.3 + r() * 0.15)); crease(x + 6, h * (0.55 + r() * 0.1), x - 4, h * (0.8 + r() * 0.15)); }
      g.fillStyle = 'rgba(40,20,70,0.10)'; g.fillRect(0, h * 0.0, w, h * 0.12); g.fillRect(0, h * 0.88, w, h * 0.12);
      for (let x = w * 0.9; x < w; x += 6) { g.fillStyle = 'rgba(40,20,70,0.18)'; g.fillRect(x, 0, 2, h); }
    } else {                          // torso lathe: u around (0 = back, .5 = front?), v up the body
      for (let i = 0; i < 6; i++) { const x = r() * w; crease(x, h * 0.02, x + (r() - 0.5) * 30, h * (0.12 + r() * 0.12), 0.25, 2.5); }
      for (let i = 0; i < 5; i++) { const x = r() * w; crease(x, h * 0.55, x + 20, h * 0.75, 0.16, 2.5); }
      g.fillStyle = 'rgba(40,20,70,0.12)'; g.fillRect(0, 0, w, h * 0.07);
      for (let x = 0; x < w; x += 7) { g.fillStyle = 'rgba(40,20,70,0.10)'; g.fillRect(x, 0, 2, h * 0.07); }
      for (const sx of [0.25, 0.75]) { g.strokeStyle = 'rgba(40,20,70,0.22)'; g.lineWidth = 2; g.setLineDash([6, 5]); g.beginPath(); g.moveTo(w * sx, 0); g.lineTo(w * sx, h); g.stroke(); g.setLineDash([]); }
    }
  })),
  hair: (kind = 'short') => memo('hair' + kind, () => canvasTex(512, 256, (g, w, h) => {
    const r = rng(kind.length * 11 + 1);
    g.fillStyle = '#b8b8b8'; g.fillRect(0, 0, w, h);
    // sphere uv: x = longitude, y = polar from the top. Highlight band across the crown, strand lines running down.
    const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#d0d0d0'); gr.addColorStop(0.18, '#ffffff'); gr.addColorStop(0.3, '#cfcfcf'); gr.addColorStop(0.7, '#9a9a9a'); gr.addColorStop(1, '#8a8a8a');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 160; i++) { const x = r() * w; g.strokeStyle = r() < 0.5 ? 'rgba(40,25,20,0.22)' : 'rgba(255,255,255,0.35)'; g.lineWidth = 1.5 + r() * 2; g.beginPath(); g.moveTo(x, h * r() * 0.2); g.bezierCurveTo(x + 10, h * 0.3, x - 10, h * 0.6, x + (r() - 0.5) * 20, h * (0.6 + r() * 0.4)); g.stroke(); }
  })),
};

// ---------------------------------------------------------------- materials
export function mat(hex, o = {}) {
  const m = new THREE.MeshStandardMaterial({ color: C(hex), roughness: o.rough ?? 0.72, metalness: o.metal ?? 0, map: o.map || null, envMapIntensity: o.env ?? 1.0, side: o.side ?? THREE.FrontSide, vertexColors: !!o.vc });
  if (o.emissive) { m.emissive = C(o.emissive); m.emissiveIntensity = o.ei ?? 1; }
  if (o.fog === false) m.fog = false;
  m.userData.uvScale = o.scale ?? 1; m.userData.rot = o.rot ?? 0;
  return m;
}
// saturate any material's albedo (used on the CC0 photo-scanned glTF props so they sit in the stylised palette)
export function satBoost(m, k = 1.5, tint = null) {
  if (m.userData.satBoost) return m;
  m.userData.satBoost = true;
  if (tint) m.color = m.color.clone().multiply(C(tint));
  const prev = m.onBeforeCompile;
  m.onBeforeCompile = (sh, r) => {
    prev?.call(m, sh, r);
    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      { float l = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722)); diffuseColor.rgb = max(vec3(0.0), mix(vec3(l), diffuseColor.rgb, ${k.toFixed(3)})) * ${(1.0 + (k - 1) * 0.15).toFixed(3)}; }`);
  };
  const prevKey = m.customProgramCacheKey?.bind(m);
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + 'sat' + k;
  m.needsUpdate = true;
  return m;
}

// ---------------------------------------------------------------- geometry helpers
function colorize(geo, c) {
  const n = geo.attributes.position.count; const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; }
  geo.setAttribute('color', new THREE.BufferAttribute(a, 3)); return geo;
}
function prep(geo) { const g = geo.index ? geo.toNonIndexed() : geo; if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2)); for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', 'color'].includes(k)) g.deleteAttribute(k); return g; }
export function merge(geos) { return mergeGeometries(geos.map(prep), false); }
export function tag(o, kind) { o.userData.prop = kind; return o; }
function shadow(o, cast = true, recv = true) { o.traverse(m => { if (m.isMesh) { m.castShadow = cast; m.receiveShadow = recv; } }); return o; }

// lumpy blob (leaf clump / bush): icosahedron with seeded radial noise and spherical uvs
export function blobGeo(r, rad, detail = 2, lump = 0.18, sq = [1, 1, 1]) {
  let g = new THREE.IcosahedronGeometry(rad, detail);
  g.deleteAttribute('normal'); g.deleteAttribute('uv'); g = mergeVertices(g);      // shared vertices -> smooth normals
  const p = g.attributes.position; const v = new THREE.Vector3();
  const ph = [r() * 6, r() * 6, r() * 6];
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i); const n = v.clone().normalize();
    const k = 1 + lump * (Math.sin(n.x * 4.1 + ph[0]) * Math.sin(n.y * 3.7 + ph[1]) * Math.sin(n.z * 4.3 + ph[2]) + 0.35 * Math.sin(n.x * 9 + n.z * 7 + ph[1]));
    v.multiplyScalar(k); v.set(v.x * sq[0], v.y * sq[1], v.z * sq[2]); p.setXYZ(i, v.x, v.y, v.z);
    const ax = Math.abs(n.x), ay = Math.abs(n.y), az = Math.abs(n.z);           // box projection in metres (no pole smear)
    const tile = 0.9 * Math.max(0.35, rad);
    if (ay >= ax && ay >= az) { uv[i * 2] = v.x / tile; uv[i * 2 + 1] = v.z / tile; }
    else if (ax >= az) { uv[i * 2] = v.z / tile; uv[i * 2 + 1] = v.y / tile; }
    else { uv[i * 2] = v.x / tile; uv[i * 2 + 1] = v.y / tile; }
  }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.computeVertexNormals();
  return g;
}

// ---------------------------------------------------------------- nature
const LEAF_MATS = {};
function leafMat(base, blossom, seed) {
  const k = base + blossom + seed;
  if (!LEAF_MATS[k]) LEAF_MATS[k] = mat('#ffffff', { map: tex.leaves(base, seed, blossom), rough: 0.85, vc: true });
  return LEAF_MATS[k];
}
let barkMat = null;

// leaf cards: small alpha-tested leaf quads (cut-outs, no blending) scattered over clump surfaces to break the silhouette
// a sprig: 7 leaves fanned from a stem, white with soft grey veins (tinted per instance)
const leafCardTex = () => memo('leafcard', () => canvasTex(128, 128, (g, w) => {
  g.clearRect(0, 0, w, w); const r = rng(77);
  const leaf = (cx, cy, a, L, shade) => { g.save(); g.translate(cx, cy); g.rotate(a); g.fillStyle = shade; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(L * 0.35, -L * 0.28, L * 0.8, -L * 0.18, L, 0); g.bezierCurveTo(L * 0.8, L * 0.18, L * 0.35, L * 0.28, 0, 0); g.fill(); g.strokeStyle = 'rgba(90,90,90,0.55)'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(L * 0.1, 0); g.lineTo(L * 0.9, 0); g.stroke(); g.restore(); };
  for (let i = 0; i < 7; i++) { const a = -Math.PI / 2 + (i - 3) * 0.42 + (r() - 0.5) * 0.2; const sh = 200 + ((r() * 55) | 0); leaf(w * 0.5, w * 0.92, a, w * (0.42 + r() * 0.12), `rgb(${sh},${sh},${sh})`); }
}));
const cardMat = {};
function leafCards(r, clumps, per, size, cols) {
  const k = 'c'; if (!cardMat[k]) { cardMat[k] = new THREE.MeshStandardMaterial({ color: 0xffffff, map: leafCardTex(), alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.8 }); }
  const n = clumps.length * per; const m = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), cardMat[k], n);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), up = new THREE.Vector3(0, 0, 1), d = new THREE.Vector3(), q2 = new THREE.Quaternion();
  let i = 0;
  for (const [c, rad] of clumps) for (let j = 0; j < per; j++) {
    d.set(r() * 2 - 1, r() * 2 - 0.7, r() * 2 - 1).normalize();
    p.copy(c).addScaledVector(d, rad * (0.88 + r() * 0.2));
    q.setFromUnitVectors(up, d); q2.setFromAxisAngle(d, r() * 6.28); q.premultiply(q2);
    const sc = size * (0.7 + r() * 0.6); M.compose(p, q, s.set(sc, sc, sc)); m.setMatrixAt(i, M);
    const top = (d.y + 1) / 2; const col = jitter(cols[(r() * cols.length) | 0], r, 0.03, 0.1, 0.12); col.multiplyScalar(0.8 + top * 0.35); m.setColorAt(i, col); i++;
  }
  m.count = i; m.castShadow = true; m.receiveShadow = true; m.userData.noOcclude = true;
  return m;
}

// tree: kind 'round' (maple/oak), 'blossom' (dogwood / cherry), 'pine'. Returns a Group (2-3 meshes).
export function tree(seed, o = {}) {
  const r = rng(seed); const kind = o.kind || 'round'; const H = o.h ?? 5;
  const grp = new THREE.Group();
  barkMat = barkMat || mat('#ffffff', { map: tex.bark(), rough: 0.9 });
  if (kind !== 'pine') return fluffyTree(seed, o);
  if (kind === 'pine') {
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(H * 0.025, H * 0.04, H * 0.3, 8), barkMat); trunk.position.y = H * 0.15; grp.add(trunk);
    const geos = []; const tiers = 4 + (r() * 2 | 0);
    for (let i = 0; i < tiers; i++) {
      const t = i / tiers; const rad = H * (0.3 - t * 0.22) * (0.9 + r() * 0.2); const hh = H * 0.34;
      const cg = new THREE.ConeGeometry(rad, hh, 9, 2); const p = cg.attributes.position;
      for (let k = 0; k < p.count; k++) { const y = p.getY(k); if (y < -hh * 0.45) { const a = Math.atan2(p.getZ(k), p.getX(k)); const d = 1 + 0.12 * Math.sin(a * 9 + i); p.setX(k, p.getX(k) * d); p.setZ(k, p.getZ(k) * d); p.setY(k, y - 0.06 * H * (0.5 + 0.5 * Math.sin(a * 9 + i))); } }
      cg.computeVertexNormals(); cg.translate(0, H * (0.3 + t * 0.62), 0);
      colorize(cg, jitter(o.color || '#2f7d3a', r, 0.02, 0.1, 0.1).offsetHSL(0, 0, t * 0.05)); geos.push(cg);
    }
    const f = new THREE.Mesh(merge(geos), mat('#ffffff', { rough: 0.85, vc: true, map: tex.leaves('#2f7d3a', 41) })); grp.add(f);
  } else {
    // trunk + 2-3 branches as tapered tubes
    const tg = [];
    const top = new THREE.Vector3((r() - 0.5) * 0.3, H * 0.55, (r() - 0.5) * 0.3);
    const trunkCurve = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0, 0), new THREE.Vector3((r() - 0.5) * 0.2, H * 0.25, (r() - 0.5) * 0.2), top]);
    tg.push(taperTube(trunkCurve, H * 0.045, H * 0.028, 10));
    const nb = 3 + (r() * 2 | 0);
    for (let i = 0; i < nb; i++) {
      const a = i / nb * 6.28 + r(); const e = new THREE.Vector3(Math.cos(a) * H * 0.22, H * (0.68 + r() * 0.12), Math.sin(a) * H * 0.22);
      tg.push(taperTube(new THREE.CatmullRomCurve3([top.clone().multiplyScalar(0.8), top.clone().lerp(e, 0.5).add(new THREE.Vector3(0, H * 0.04, 0)), e]), H * 0.022, H * 0.01, 6));
    }
    grp.add(new THREE.Mesh(merge(tg), barkMat));
    const base = o.color || (kind === 'blossom' ? '#6fae45' : '#4f9e34');
    const geos = [], clumpList = []; const nc = o.clumps ?? (kind === 'blossom' ? 20 : 17);
    const crownR = H * (o.crown ?? (kind === 'blossom' ? 0.36 : 0.34)), cy = H * (kind === 'blossom' ? 0.72 : 0.7);
    for (let i = 0; i < nc; i++) {
      const u = r() * 6.28, v = (r() - 0.35) * 1.6; const d = crownR * (0.5 + r() * 0.42);
      const c = new THREE.Vector3(Math.cos(u) * Math.cos(v) * d, cy + Math.sin(v) * d * 0.75, Math.sin(u) * Math.cos(v) * d);
      const rad = crownR * (0.3 + r() * 0.2);
      const bg = blobGeo(r, rad, 2, 0.22, [1, 0.82, 1]); bg.translate(c.x, c.y, c.z);
      const shade = 0.82 + 0.25 * ((c.y - cy) / crownR + 0.5);
      colorize(bg, new THREE.Color(1, 1, 1).multiplyScalar(Math.min(1.1, shade)).multiply(jitter('#ffffff', r, 0, 0, 0.12)));
      geos.push(bg); clumpList.push([c, rad]);
    }
    const per = o.cards ?? 60;
    if (per > 0) grp.add(leafCards(r, clumpList, per, Math.min(0.7, H * 0.07), kind === 'blossom' ? [o.blossom || '#f4a6c6', '#ffffff', o.blossom || '#f4a6c6', '#79b84a'] : [base, '#6cbf3c', '#3f8f2a']));
    const f = new THREE.Mesh(merge(geos), leafMat(base, kind === 'blossom' ? (o.blossom || '#f4a6c6') : null, seed % 5));
    grp.add(f);
  }
  shadow(grp, o.castShadow ?? true);
  return tag(grp, 'tree');
}
function taperTube(curve, r0, r1, rad = 8) {
  const g = new THREE.TubeGeometry(curve, 10, 1, rad, false); const p = g.attributes.position; const n = g.attributes.normal;
  const segs = 10; const per = rad + 1;
  for (let i = 0; i <= segs; i++) {
    const t = i / segs; const c = curve.getPointAt(t); const rr = r0 + (r1 - r0) * t;
    for (let j = 0; j < per; j++) { const k = i * per + j; const v = new THREE.Vector3().fromBufferAttribute(p, k).sub(c).multiplyScalar(rr).add(c); p.setXYZ(k, v.x, v.y, v.z); }
  }
  g.computeVertexNormals(); return g;
}

// bush: a few blobs (optionally flowering: coloured dots texture)
export function bush(seed, o = {}) {
  if (!o.legacy) return fluffyBush(seed, o);
  const r = rng(seed); const R = o.r ?? 0.5; const geos = []; const n = o.n ?? 4;
  for (let i = 0; i < n; i++) {
    const a = r() * 6.28, d = R * 0.45 * r();
    const bg = blobGeo(r, R * (0.55 + r() * 0.3), 2, 0.2, [1, 0.85, 1]); bg.translate(Math.cos(a) * d, R * 0.6 + r() * R * 0.15, Math.sin(a) * d);
    colorize(bg, new THREE.Color(1, 1, 1).multiplyScalar(0.9 + r() * 0.2)); geos.push(bg);
  }
  const m = new THREE.Mesh(merge(geos), leafMat(o.color || '#3f9a35', o.flowers || null, (seed % 3) + 10));
  m.castShadow = m.receiveShadow = true; const g = new THREE.Group(); g.add(m);
  if ((o.cards ?? 40) > 0) g.add(leafCards(r, [[new THREE.Vector3(0, R * 0.62, 0), R * 0.78]], o.cards ?? 40, R * 0.16, o.flowers ? [o.color || '#3f9a35', o.flowers, '#4fae3a'] : [o.color || '#3f9a35', '#5cb83e', '#2f7f2a']));
  return tag(g, 'bush');
}

// flower bed: n flowers (stem + coloured head + 2 leaves) as instanced meshes with per-instance colour
const FLOWER_PALETTE = ['#e8413c', '#f5c242', '#f07fb2', '#9a6ad6', '#ffffff', '#ff8a3d', '#e35d9b', '#5d8ff0'];
let flowerGeo = null;
export function flowerBed(seed, w, d, o = {}) {
  const r = rng(seed); const n = o.n ?? Math.round(w * d * 60);
  if (!flowerGeo) {
    const head = new THREE.IcosahedronGeometry(1, 1); head.scale(1, 0.6, 1);
    const petals = []; for (let k = 0; k < 5; k++) { const p = new THREE.SphereGeometry(0.75, 8, 6); p.scale(1, 0.35, 0.6); p.translate(0.9, 0, 0); p.rotateY(k * 2 * Math.PI / 5); petals.push(p); }
    flowerGeo = { head: merge([...petals]), center: new THREE.SphereGeometry(0.45, 8, 6), stem: new THREE.CylinderGeometry(0.08, 0.1, 1, 5).translate(0, 0.5, 0), leaf: new THREE.SphereGeometry(1, 6, 4).scale(1, 0.15, 0.45).translate(0.9, 0, 0) };
  }
  const pal = o.palette || FLOWER_PALETTE;
  const heads = new THREE.InstancedMesh(flowerGeo.head, mat('#ffffff', { rough: 0.6 }), n);
  const cents = new THREE.InstancedMesh(flowerGeo.center, mat('#f7d23e', { rough: 0.6 }), n);
  const stems = new THREE.InstancedMesh(flowerGeo.stem, mat('#3d8f2a', { rough: 0.8 }), n);
  const leaves = new THREE.InstancedMesh(flowerGeo.leaf, mat('#4ca635', { rough: 0.8 }), n * 2);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), e = new THREE.Euler();
  for (let i = 0; i < n; i++) {
    const x = (r() - 0.5) * w, z = (r() - 0.5) * d; const h = (o.h ?? 0.28) * (0.6 + r() * 0.7); const hs = (o.size ?? 0.035) * (0.7 + r() * 0.6);
    stems.setMatrixAt(i, M.compose(p.set(x, 0, z), q.identity(), s.set(hs * 1.2, h, hs * 1.2)));
    e.set((r() - 0.5) * 0.6, r() * 6.28, (r() - 0.5) * 0.6); q.setFromEuler(e);
    heads.setMatrixAt(i, M.compose(p.set(x, h, z), q, s.set(hs, hs, hs)));
    cents.setMatrixAt(i, M.compose(p.set(x, h + hs * 0.2, z), q, s.set(hs, hs, hs)));
    heads.setColorAt(i, jitter(pal[(r() * pal.length) | 0], r, 0.02, 0.1, 0.08));
    for (let k = 0; k < 2; k++) { e.set(0, r() * 6.28, 0.3 + r() * 0.4); q.setFromEuler(e); leaves.setMatrixAt(i * 2 + k, M.compose(p.set(x, h * (0.25 + r() * 0.3), z), q, s.setScalar(hs * 1.6))); }
  }
  const g = new THREE.Group(); for (const m of [heads, cents, stems, leaves]) { m.castShadow = true; m.receiveShadow = true; g.add(m); }
  return tag(g, 'flower bed');
}

// grass clumps: crossed tapered blades, instanced over a rectangle (avoid list of [x0,x1,z0,z1] rects)
let clumpGeo = null;
export function grassClumps(seed, x0, x1, z0, z1, n, o = {}) {
  const r = rng(seed);
  if (!clumpGeo) {
    const blades = [];
    for (let k = 0; k < 7; k++) {
      const b = new THREE.BufferGeometry(); const h = 0.7 + (k % 3) * 0.2, w = 0.09;
      b.setAttribute('position', new THREE.Float32BufferAttribute([-w, 0, 0, w, 0, 0, (k % 2 ? 0.12 : -0.12), h, 0], 3)); b.computeVertexNormals();
      b.rotateZ((k - 3) * 0.12); b.rotateY(k * 0.9); b.translate(Math.cos(k * 2.3) * 0.12, 0, Math.sin(k * 2.3) * 0.12); blades.push(b);
    }
    clumpGeo = merge(blades);
  }
  const m = new THREE.InstancedMesh(clumpGeo, mat('#ffffff', { rough: 0.85, side: THREE.DoubleSide }), n);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
  let i = 0, guard = 0;
  while (i < n && guard++ < n * 20) {
    const x = x0 + r() * (x1 - x0), z = z0 + r() * (z1 - z0);
    if ((o.avoid || []).some(([a, b, c, d]) => x > a && x < b && z > c && z < d)) continue;
    const sc = (o.size ?? 0.16) * (0.6 + r() * 0.8);
    q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), r() * 6.28);
    m.setMatrixAt(i, M.compose(p.set(x, o.y ?? 0, z), q, s.set(sc, sc * (0.8 + r() * 0.6), sc)));
    m.setColorAt(i, jitter(r() < 0.25 ? '#8fd34e' : '#4caa2c', r, 0.05, 0.12, 0.14)); i++;
  }
  m.count = i; m.castShadow = false; m.receiveShadow = true; m.userData.noOcclude = true;
  return m;
}

// picket fence along x from xa to xb at z (white), with optional gate gap [g0, g1]
export function picketFence(xa, xb, z, o = {}) {
  const H = o.h ?? 1.0; const sp = 0.16; const g = new THREE.Group();
  const white = mat(o.color || '#fbfaf5', { rough: 0.55 });
  const pk = new THREE.BufferGeometry();
  const shape = new THREE.Shape(); shape.moveTo(-0.045, 0); shape.lineTo(0.045, 0); shape.lineTo(0.045, H - 0.08); shape.lineTo(0, H); shape.lineTo(-0.045, H - 0.08); shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.025, bevelEnabled: false });
  const xs = []; for (let x = xa; x <= xb; x += sp) if (!(o.gap && x > o.gap[0] && x < o.gap[1])) xs.push(x);
  const inst = new THREE.InstancedMesh(geo, white, xs.length); const M = new THREE.Matrix4();
  xs.forEach((x, i) => inst.setMatrixAt(i, M.makeTranslation(x, 0, z)));
  inst.castShadow = inst.receiveShadow = true; g.add(inst);
  const rails = o.gap ? [[xa, o.gap[0]], [o.gap[1], xb]] : [[xa, xb]];
  for (const [a, b] of rails) for (const y of [H * 0.25, H * 0.7]) { const rm = new THREE.Mesh(new THREE.BoxGeometry(b - a, 0.07, 0.035), white); rm.position.set((a + b) / 2, y, z - 0.03); shadow(rm); g.add(rm); }
  for (let x = xa; x <= xb + 0.01; x += 1.8) { if (o.gap && x > o.gap[0] && x < o.gap[1]) continue; const pm = new THREE.Mesh(new THREE.BoxGeometry(0.1, H + 0.08, 0.1), white); pm.position.set(x, (H + 0.08) / 2, z - 0.02); shadow(pm); g.add(pm); }
  return tag(g, 'fence');
}

// stepping stones / flagstones along a path from a to b (xz)
export function steppingStones(seed, pts, o = {}) {
  const r = rng(seed); const g = new THREE.Group(); const m = mat('#ffffff', { map: tex.stone(o.color || '#dcc7a3'), rough: 0.85 });
  const curve = new THREE.CatmullRomCurve3(pts.map(([x, z]) => new THREE.Vector3(x, 0, z)));
  const n = o.n ?? 12;
  for (let i = 0; i < n; i++) {
    const c = curve.getPointAt((i + 0.5) / n);
    for (let k = 0; k < (o.across ?? 2); k++) {
      const shape = new THREE.Shape(); const R = (o.size ?? 0.32) * (0.75 + r() * 0.4); const sides = 7;
      for (let s = 0; s < sides; s++) { const a = s / sides * 6.28; const rr = R * (0.8 + r() * 0.3); s ? shape.lineTo(Math.cos(a) * rr, Math.sin(a) * rr) : shape.moveTo(Math.cos(a) * rr, Math.sin(a) * rr); }
      const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.05, bevelEnabled: true, bevelThickness: 0.015, bevelSize: 0.02, bevelSegments: 1 }); geo.rotateX(-Math.PI / 2);
      const st = new THREE.Mesh(geo, m); st.position.set(c.x + (k - ((o.across ?? 2) - 1) / 2) * (o.size ?? 0.32) * 1.9 + (r() - 0.5) * 0.08, 0.0, c.z + (r() - 0.5) * 0.08); st.rotation.y = r() * 6;
      st.receiveShadow = true; st.castShadow = false; g.add(st);
    }
  }
  return tag(g, 'path');
}

// distant hills (layered ridges) with tree lines: atmospheric perspective comes from the scene fog
export function hills(seed, o = {}) {
  const r = rng(seed); const g = new THREE.Group();
  const layers = o.layers || [{ z: -60, h: 9, col: '#5aa83f', trees: 70 }, { z: -95, h: 16, col: '#4c9a52', trees: 60 }, { z: -150, h: 34, col: '#6d9bb5', trees: 0 }];
  for (const L of layers) {
    const W = Math.abs(L.z) * 2.6; const seg = L.ridges ? 160 : 60;
    const geo = new THREE.PlaneGeometry(W, L.h * 2, seg, 8); const p = geo.attributes.position;
    const ph = r() * 10;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i); const ridge = L.ridges ? L.h * (0.45 + 0.25 * Math.abs(Math.sin(x / W * 17 + ph)) + 0.2 * Math.abs(Math.sin(x / W * 41 + ph * 3)) + 0.1 * Math.sin(x / W * 90 + ph)) : L.h * (0.55 + 0.3 * Math.sin(x / W * 9 + ph) + 0.15 * Math.sin(x / W * 23 + ph * 2) + (L.peaks ? 0.6 * Math.max(0, Math.sin(x / W * 14 + ph)) ** 3 : 0));
      const yy = (y / (L.h * 2) + 0.5) * ridge; p.setXYZ(i, x, yy, -Math.pow(y / L.h, 2) * 3);
    }
    geo.computeVertexNormals();
    const hm = new THREE.Mesh(geo, mat(L.col, { rough: 0.95, map: L.trees ? tex.grass(51) : null, emissive: L.col, ei: o.glow ?? 0.25 })); hm.position.set(o.x ?? 0, -0.5, L.z); hm.receiveShadow = false; g.add(hm);
    if (L.snow) { /* snowcaps unused (US hills) */ }
    if (L.trees) {
      const t = [];
      for (let i = 0; i < L.trees; i++) {
        const x = (r() - 0.5) * W * 0.9; const ridge = L.h * (0.55 + 0.3 * Math.sin(x / W * 9 + ph) + 0.15 * Math.sin(x / W * 23 + ph * 2));
        const pine = r() < 0.45; const s = L.h * (0.12 + r() * 0.1);
        const tg = pine ? new THREE.ConeGeometry(s * 0.35, s * 1.3, 7).translate(0, s * 0.65, 0) : blobGeo(r, s * 0.5, 1, 0.15, [1, 1.1, 1]).translate(0, s * 0.5, 0);
        tg.translate(x, ridge * (0.55 + r() * 0.4) - 0.5, -0.5);
        colorize(tg, jitter(pine ? '#2c6e3a' : '#3f8f32', r, 0.03, 0.1, 0.1)); t.push(tg);
      }
      const tm = new THREE.Mesh(merge(t), mat('#ffffff', { vc: true, rough: 0.9 })); tm.position.set(o.x ?? 0, 0, L.z + 1); g.add(tm);
    }
  }
  return tag(g, 'hills');
}

// stylised cumulus: clusters of spheres, bright, unshadowed
export function cloud(seed, s = 6) {
  const r = rng(seed); const geos = [];
  for (let i = 0; i < 7; i++) { const sg = new THREE.SphereGeometry(s * (0.32 + r() * 0.25), 14, 10); sg.translate((i - 3) * s * 0.28 + (r() - 0.5) * s * 0.2, (r() * 0.25 + (3 - Math.abs(i - 3)) * 0.07) * s, (r() - 0.5) * s * 0.2); geos.push(sg); }
  const flat = merge(geos); flat.scale(1, 0.75, 0.5);
  const m = new THREE.Mesh(flat, mat('#ffffff', { rough: 1, emissive: '#f2f7ff', ei: 0.8, fog: false }));
  return tag(m, 'cloud');
}

// ---------------------------------------------------------------- kitchen / home props
const lathe = (pts, seg = 28) => new THREE.LatheGeometry(pts.map(([x, y]) => new THREE.Vector2(x, y)), seg);
export function plate(r, rim = '#2f78c8', base = '#fbf7ee') {
  const g = new THREE.Group();
  const body = new THREE.Mesh(lathe([[0.001, 0], [r * 0.6, 0], [r * 0.62, 0.006], [r * 0.98, 0.018], [r, 0.022], [r * 0.97, 0.024], [r * 0.6, 0.01], [0.001, 0.01]], 32), mat(base, { rough: 0.3 }));
  const ring = new THREE.Mesh(new THREE.TorusGeometry(r * 0.86, r * 0.07, 6, 32), mat(rim, { rough: 0.35 })); ring.rotation.x = -Math.PI / 2; ring.position.y = 0.017; ring.scale.z = 0.25;
  g.add(body, ring); return tag(shadow(g), 'plate');
}
export function bowl(r, col = '#e8763a', inner = '#fbf4e6') {
  const g = new THREE.Group();
  const m = new THREE.Mesh(lathe([[0.001, 0], [r * 0.45, 0], [r * 0.5, 0.01], [r * 0.85, r * 0.35], [r, r * 0.62], [r * 0.95, r * 0.64], [r * 0.8, r * 0.38], [r * 0.4, r * 0.06], [0.001, r * 0.06]], 28), mat(col, { rough: 0.35, side: THREE.DoubleSide }));
  g.add(m); return tag(shadow(g), 'bowl');
}
export function mug(col = '#d8402f') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.35 });
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.038, 0.1, 18, 1, true), m).translateY(0.05));
  g.add(new THREE.Mesh(new THREE.CircleGeometry(0.04, 16).rotateX(-Math.PI / 2), mat('#5a3220')).translateY(0.08));
  const h = new THREE.Mesh(new THREE.TorusGeometry(0.026, 0.008, 6, 14, Math.PI * 1.3), m); h.position.set(0.045, 0.05, 0); h.rotation.z = -Math.PI * 0.65; g.add(h);
  m.side = THREE.DoubleSide; return tag(shadow(g), 'mug');
}
export function jar(h = 0.18, r = 0.06, content = '#f3e2b5', lid = '#d8402f', label = true) {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 20), mat(content, { rough: 0.45 })).translateY(h / 2));
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(r * 1.04, r * 1.04, h * 0.14, 20), mat(lid, { rough: 0.4 })).translateY(h + h * 0.05));
  g.add(new THREE.Mesh(new THREE.SphereGeometry(r * 0.25, 10, 6), mat(lid, { rough: 0.4 })).translateY(h + h * 0.14));
  if (label) g.add(new THREE.Mesh(new THREE.CylinderGeometry(r * 1.01, r * 1.01, h * 0.32, 20, 1, true), mat('#fbf6e8', { rough: 0.6 })).translateY(h * 0.5));
  return tag(shadow(g), 'jar');
}
export function pot(col = '#c0392b', r = 0.11, h = 0.12, handle = 'side') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.35, metal: 0.1 });
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.95, h, 24, 1, true), Object.assign(m, { side: THREE.DoubleSide })).translateY(h / 2));
  g.add(new THREE.Mesh(new THREE.CircleGeometry(r * 0.95, 20).rotateX(-Math.PI / 2), mat('#3a3a40')).translateY(0.005));
  if (handle === 'side') for (const s of [-1, 1]) { const t = new THREE.Mesh(new THREE.TorusGeometry(r * 0.2, r * 0.05, 6, 12, Math.PI), m); t.position.set(s * r * 1.05, h * 0.8, 0); t.rotation.z = s * Math.PI / 2; t.rotation.y = Math.PI / 2; g.add(t); }
  else { const hd = new THREE.Mesh(new THREE.BoxGeometry(r * 1.6, 0.02, 0.03), mat('#2b2b30')); hd.position.set(r * 1.75, h * 0.8, 0); g.add(hd); }
  return tag(shadow(g), handle === 'side' ? 'pot' : 'pan');
}
export function pan(col = '#2e2e34', r = 0.12) {         // hanging frying pan, disc faces +z
  const g = new THREE.Group(); const m = mat(col, { rough: 0.4, metal: 0.4 });
  const d = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.85, 0.035, 24), m); d.rotation.x = Math.PI / 2; g.add(d);
  const hd = new THREE.Mesh(new THREE.BoxGeometry(0.025, r * 1.5, 0.015), mat('#7a4a28')); hd.position.y = r * 1.65; g.add(hd);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.015, 0.004, 6, 10), mat('#8a8a90', { metal: 0.8, rough: 0.3 })); ring.position.y = r * 2.45; g.add(ring);
  return tag(shadow(g), 'pan');
}
export function utensil(kind = 'spoon', col = '#c98a4e') {    // hanging utensil, top at y = 0, hangs down
  const g = new THREE.Group(); const m = mat(col, { rough: 0.5 }); const steel = mat('#cfd3d8', { metal: 0.9, rough: 0.25 });
  const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.01, 0.22, 8), kind === 'whisk' || kind === 'ladle' ? steel : m); handle.position.y = -0.12; g.add(handle);
  if (kind === 'spoon') { const h = new THREE.Mesh(new THREE.SphereGeometry(0.03, 12, 8), m); h.scale.set(1, 1.4, 0.4); h.position.y = -0.26; g.add(h); }
  if (kind === 'spatula') { const h = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.08, 0.008), m); h.position.y = -0.27; g.add(h); }
  if (kind === 'ladle') { const h = new THREE.Mesh(new THREE.SphereGeometry(0.04, 12, 8, 0, 6.3, Math.PI / 2, Math.PI / 2), steel); h.position.y = -0.24; g.add(h); }
  if (kind === 'whisk') for (let i = 0; i < 4; i++) { const w = new THREE.Mesh(new THREE.TorusGeometry(0.03, 0.002, 4, 16), steel); w.scale.y = 2; w.position.y = -0.29; w.rotation.y = i * Math.PI / 4; g.add(w); }
  return tag(shadow(g), kind);
}
export function fruit(kind, seed = 1) {
  const r = rng(seed); const g = new THREE.Group();
  if (kind === 'apple') { const a = new THREE.Mesh(new THREE.SphereGeometry(0.04, 16, 12), mat(jitter('#d42a24', r, 0.02, 0.05, 0.08), { rough: 0.35 })); a.scale.y = 0.9; a.position.y = 0.036; g.add(a); const st = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.02, 5), mat('#5a3a1a')); st.position.y = 0.075; g.add(st); }
  if (kind === 'orange') { const a = new THREE.Mesh(new THREE.SphereGeometry(0.042, 16, 12), mat('#f08a1c', { rough: 0.5 })); a.position.y = 0.04; g.add(a); }
  if (kind === 'lemon') { const a = new THREE.Mesh(new THREE.SphereGeometry(0.035, 14, 10), mat('#f6d33a', { rough: 0.5 })); a.scale.set(1.35, 1, 1); a.position.y = 0.033; g.add(a); }
  if (kind === 'pear') { const a = new THREE.Mesh(lathe([[0.001, 0], [0.035, 0.01], [0.04, 0.035], [0.025, 0.07], [0.018, 0.09], [0.001, 0.1]], 16), mat('#a8c83a', { rough: 0.5 })); g.add(a); }
  if (kind === 'banana') { const c = new THREE.CatmullRomCurve3([new THREE.Vector3(-0.09, 0.03, 0), new THREE.Vector3(0, 0.0, 0.0), new THREE.Vector3(0.09, 0.035, 0)]); const b = new THREE.Mesh(new THREE.TubeGeometry(c, 12, 0.02, 8), mat('#f5d23a', { rough: 0.5 })); b.position.y = 0.02; g.add(b); }
  return tag(shadow(g), kind);
}
export function fruitBowl(seed, r = 0.16, col = '#2f78c8') {
  const rr = rng(seed); const g = new THREE.Group(); const b = bowl(r, col); b.userData.prop = null; g.add(b);
  const kinds = ['apple', 'orange', 'lemon', 'apple', 'pear', 'orange', 'apple'];
  for (let i = 0; i < 7; i++) { const a = i / 7 * 6.28; const f = fruit(kinds[i], seed + i); f.userData.prop = null; f.position.set(Math.cos(a) * r * 0.45, r * 0.28 + (i % 2) * 0.02, Math.sin(a) * r * 0.45); f.rotation.set(rr(), rr() * 6, rr()); g.add(f); }
  const bn = fruit('banana'); bn.userData.prop = null; bn.position.set(0, r * 0.5, 0); bn.rotation.y = 0.6; g.add(bn);
  return tag(g, 'fruit bowl');
}
export function pottedPlant(seed, o = {}) {
  const r = rng(seed); const g = new THREE.Group(); const ph = o.h ?? 0.14, pr = o.r ?? 0.07;
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(pr, pr * 0.78, ph, 18), mat(o.pot || '#c8643a', { rough: 0.7 })).translateY(ph / 2));
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(pr * 1.1, pr * 1.1, ph * 0.18, 18), mat(o.pot || '#c8643a', { rough: 0.7 })).translateY(ph * 0.92));
  const geos = []; const n = o.leaves ?? 7;
  for (let i = 0; i < n; i++) { const bg = blobGeo(r, pr * (0.55 + r() * 0.3), 1, 0.15, [1, 1.15, 1]); bg.translate((r() - 0.5) * pr * 1.2, ph + pr * (0.5 + r() * 0.9), (r() - 0.5) * pr * 1.2); colorize(bg, new THREE.Color(1, 1, 1).multiplyScalar(0.85 + r() * 0.25)); geos.push(bg); }
  g.add(new THREE.Mesh(merge(geos), leafMat(o.color || '#3f9a35', o.flowers || null, seed % 4 + 20)));
  return tag(shadow(g), 'potted plant');
}
export function vaseFlowers(seed, o = {}) {
  const r = rng(seed); const g = new THREE.Group();
  g.add(new THREE.Mesh(lathe([[0.001, 0], [0.045, 0], [0.06, 0.06], [0.04, 0.14], [0.03, 0.17], [0.038, 0.19], [0.001, 0.19]], 20), mat(o.vase || '#3a8fd0', { rough: 0.3 })));
  const fb = flowerBed(seed, 0.12, 0.12, { n: 9, h: 0.33, size: 0.03, palette: o.palette }); fb.userData.prop = null; g.add(fb);
  return tag(shadow(g), 'flowers');
}
// a gingham curtain panel hanging in folds from a rod (width w, drop h); top at y = 0, hangs to -h, in the xy plane
export function curtain(w, h, o = {}) {
  const geo = new THREE.PlaneGeometry(w, h, 40, 6); const p = geo.attributes.position; const folds = o.folds ?? Math.max(3, Math.round(w / 0.12));
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i); p.setZ(i, Math.sin((x / w + 0.5) * folds * 2 * Math.PI) * 0.035 * (1 + (o.tie && y < -h * 0.1 ? 0 : 0))); }
  geo.translate(0, -h / 2, 0); geo.computeVertexNormals();
  const t = tex.gingham(o.color || '#d8402f', '#ffffff', 8).clone(); t.needsUpdate = true; t.repeat.set(w / 0.24, h / 0.24);
  const m = new THREE.Mesh(geo, mat('#ffffff', { map: t, rough: 0.85, side: THREE.DoubleSide }));
  return tag(shadow(m), 'curtain');
}
export function framedPicture(kind, w = 0.34, h = 0.27, frame = '#7a4a28') {
  const g = new THREE.Group(); const fm = mat(frame, { rough: 0.5 });
  const b = 0.03; for (const [x, y, ww, hh] of [[0, h / 2 + b / 2, w + 2 * b, b], [0, -h / 2 - b / 2, w + 2 * b, b], [-w / 2 - b / 2, 0, b, h], [w / 2 + b / 2, 0, b, h]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(ww, hh, 0.03), fm); m.position.set(x, y, 0.015); g.add(m); }
  const pic = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat('#ffffff', { map: tex.picture(kind), rough: 0.6 })); pic.position.z = 0.008; g.add(pic);
  return tag(shadow(g), 'picture');
}
export function rug(w, d, o = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.012, d), mat('#ffffff', { map: tex.rug(o.cols, o.seed ?? 19), rough: 0.95 }));
  m.position.y = 0.006; m.receiveShadow = true; return tag(m, 'rug');
}
export function cuttingBoard(w = 0.32, d = 0.2) {
  const g = new THREE.Group(); g.add(new THREE.Mesh(new RoundedBox(w, 0.022, d), mat('#d79a5a', { rough: 0.6, map: tex.planks('#d79a5a', 8, 3) })).translateY(0.011));
  return tag(shadow(g), 'cutting board');
}
function RoundedBox(w, h, d) { return new THREE.BoxGeometry(w, h, d); }
export function bread() {
  const g = new THREE.Group(); const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.06, 0.14, 6, 12), mat('#c98a3e', { rough: 0.7 })); m.rotation.z = Math.PI / 2; m.scale.set(1, 1, 0.8); m.position.y = 0.05; g.add(m);
  for (let i = 0; i < 3; i++) { const c = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.01, 0.07), mat('#f3dca8')); c.position.set(-0.06 + i * 0.06, 0.1, 0); c.rotation.y = 0.5; g.add(c); }
  return tag(shadow(g), 'bread');
}
export function teaTowel(w = 0.22, h = 0.34, col = '#2f78c8') {
  const t = tex.stripes(['#ffffff', '#ffffff', col, '#ffffff'], 12, false);
  const geo = new THREE.PlaneGeometry(w, h, 6, 8); const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin(p.getX(i) / w * 9) * 0.008);
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, mat('#ffffff', { map: t, rough: 0.9, side: THREE.DoubleSide })); return tag(shadow(m), 'tea towel');
}
export function cookbook(col = '#c0392b') {
  const g = new THREE.Group(); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.24, 0.035), mat(col, { rough: 0.6 })).translateY(0.12));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.23, 0.03), mat('#fbf6e8')).translateY(0.12).translateZ(0.004));
  return tag(shadow(g), 'book');
}

// tiny lawn flowers (daisies / clover / buttercups) scattered over the grass
export function lawnFlowers(seed, x0, x1, z0, z1, n, o = {}) {
  const fb = flowerBed(seed, x1 - x0, z1 - z0, { n, h: o.h ?? 0.07, size: o.size ?? 0.016, palette: o.palette || ['#ffffff', '#ffffff', '#f7d23e', '#ffffff', '#c9a0f0'] });
  fb.position.set((x0 + x1) / 2, o.y ?? 0, (z0 + z1) / 2); fb.userData.prop = null; fb.traverse(m => { m.userData.noOcclude = true; m.castShadow = false; });
  return fb;
}

// hanging pot rack: brass rectangle on chains with pans and pots on S-hooks (top of the chains at y = 0)
export function potRack(w = 1.0, d = 0.4, drop = 0.45) {
  const g = new THREE.Group(); const br = mat('#d9ac4a', { rough: 0.3, metal: 1 });
  for (const [x0, z0, x1, z1] of [[-w / 2, -d / 2, w / 2, -d / 2], [-w / 2, d / 2, w / 2, d / 2], [-w / 2, -d / 2, -w / 2, d / 2], [w / 2, -d / 2, w / 2, d / 2], [-w / 2, 0, w / 2, 0]]) {
    const L = Math.hypot(x1 - x0, z1 - z0); const b = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, L, 8), br); b.rotation.z = Math.PI / 2; b.rotation.y = Math.atan2(-(z1 - z0), x1 - x0); b.position.set((x0 + x1) / 2, -drop, (z0 + z1) / 2); g.add(b);
  }
  for (const [x, z] of [[-w / 2, -d / 2], [w / 2, -d / 2], [-w / 2, d / 2], [w / 2, d / 2]]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, drop, 5), br); c.position.set(x * 0.9, -drop / 2, z * 0.9); g.add(c); }
  const items = [pan('#c86a3a', 0.11), utensil('ladle'), pot('#d8402f', 0.09, 0.11), utensil('whisk'), pan('#2e2e34', 0.1)];
  items.forEach((it, i) => {
    const x = -w / 2 + 0.08 + i * (w - 0.16) / (items.length - 1); const z = i % 2 ? d / 2 : -d / 2;
    if (it.userData.prop === 'pot') { it.rotation.z = Math.PI / 2; it.position.set(x, -drop - 0.1, z); }
    else if (it.userData.prop === 'pan') { it.rotation.y = Math.PI / 2 + (i % 2 ? 0.45 : -0.45); it.position.set(x, -drop - 0.03 - 0.11 * 2.45, z); }
    else it.position.set(x, -drop - 0.02, z);
    g.add(it);
  });
  return tag(shadow(g), 'pot rack');
}

// ---------------------------------------------------------------- more yard / kitchen props
export function pathLight(col = '#2b2b30') {
  const g = new THREE.Group(); const m = mat(col, { rough: 0.4, metal: 0.5 });
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.32, 6), m).translateY(0.16));
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.08, 8), mat('#fff3cf', { emissive: '#ffe7a8', ei: 0.9 })).translateY(0.36));
  g.add(new THREE.Mesh(new THREE.ConeGeometry(0.075, 0.05, 8), m).translateY(0.425));
  return tag(shadow(g), 'path light');
}
export function birdhouse() {
  const g = new THREE.Group(); const w = mat('#ffffff', { map: tex.planks('#e8b04a', 41, 3) });
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.5, 8), mat('#7a4a28')).translateY(0.75));
  g.add(new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.24, 0.2), w).translateY(1.62));
  const roof = new THREE.Mesh(new THREE.ConeGeometry(0.2, 0.14, 4), mat('#c8342b')); roof.rotation.y = Math.PI / 4; roof.position.y = 1.81; g.add(roof);
  const hole = new THREE.Mesh(new THREE.CircleGeometry(0.03, 12), mat('#2b1a10')); hole.position.set(0, 1.65, 0.101); g.add(hole);
  return tag(shadow(g), 'birdhouse');
}
export function bicycle(col = '#2fa0c8') {
  const g = new THREE.Group(); const fm = mat(col, { rough: 0.35, metal: 0.3 }), tm = mat('#25252b', { rough: 0.6 });
  for (const x of [-0.42, 0.42]) { const w = new THREE.Mesh(new THREE.TorusGeometry(0.3, 0.025, 8, 28), tm); w.position.set(x, 0.33, 0); g.add(w); const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.05, 8), mat('#d0d0d0', { metal: 0.8 })); hub.rotation.x = Math.PI / 2; hub.position.set(x, 0.33, 0); g.add(hub); }
  const bar = (a, b) => { const d = new THREE.Vector3().subVectors(b, a); const c = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, d.length(), 6), fm); c.position.copy(a).add(b).multiplyScalar(0.5); c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); g.add(c); };
  const P = (x, y) => new THREE.Vector3(x, y, 0);
  bar(P(-0.42, 0.33), P(-0.05, 0.33)); bar(P(-0.05, 0.33), P(-0.12, 0.72)); bar(P(-0.12, 0.72), P(0.32, 0.72)); bar(P(-0.05, 0.33), P(0.32, 0.72)); bar(P(0.32, 0.72), P(0.42, 0.33)); bar(P(0.32, 0.72), P(0.3, 0.9)); bar(P(-0.42, 0.33), P(-0.12, 0.72));
  const seat = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.04, 0.1), tm); seat.position.set(-0.14, 0.78, 0); g.add(seat);
  const hb = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.42, 6), tm); hb.rotation.x = Math.PI / 2; hb.position.set(0.3, 0.92, 0); g.add(hb);
  const bsk = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.14, 0.26), mat('#c9965a')); bsk.position.set(0.44, 0.84, 0); g.add(bsk);
  return tag(shadow(g), 'bicycle');
}
export function shaker(col = '#ffffff') {
  const g = new THREE.Group(); g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.025, 0.08, 12), mat(col, { rough: 0.3 })).translateY(0.04));
  g.add(new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 6, 0, 6.3, 0, Math.PI / 2), mat('#d0d4da', { metal: 0.8, rough: 0.25 })).translateY(0.08));
  return tag(shadow(g), 'shaker');
}
export function cookieJar() {
  const g = new THREE.Group(); g.add(new THREE.Mesh(lathe([[0.001, 0], [0.08, 0], [0.095, 0.06], [0.09, 0.15], [0.06, 0.17], [0.001, 0.17]], 24), mat('#f3e9d6', { rough: 0.3 })));
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.03, 20), mat('#2f78c8', { rough: 0.3 })).translateY(0.18));
  g.add(new THREE.Mesh(new THREE.SphereGeometry(0.02, 10, 8), mat('#2f78c8')).translateY(0.21));
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.096, 0.096, 0.03, 24, 1, true), mat('#d8402f')); band.position.y = 0.09; g.add(band);
  return tag(shadow(g), 'cookie jar');
}
export function cookiesPlate() {
  const g = new THREE.Group(); const p = plate(0.11, '#f5c242'); p.userData.prop = null; g.add(p);
  for (let i = 0; i < 6; i++) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.012, 14), mat('#c98a3e', { rough: 0.7 })); c.position.set(Math.cos(i) * 0.05, 0.03 + (i % 2) * 0.012, Math.sin(i) * 0.05); c.rotation.x = (i % 3 - 1) * 0.2; g.add(c); }
  return tag(shadow(g), 'cookies');
}
export function bottle(col = '#3f9a35', h = 0.26) {
  const g = new THREE.Group(); g.add(new THREE.Mesh(lathe([[0.001, 0], [0.035, 0], [0.035, h * 0.62], [0.012, h * 0.8], [0.012, h], [0.001, h]], 16), mat(col, { rough: 0.15 })));
  g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.036, h * 0.22, 16, 1, true), mat('#fbf6e8')).translateY(h * 0.32));
  return tag(shadow(g), 'bottle');
}
export function knifeBlock() {
  const g = new THREE.Group(); const b = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.2, 0.14), mat('#ffffff', { map: tex.planks('#a8642f', 51, 3) })); b.rotation.x = -0.3; b.position.y = 0.1; g.add(b);
  for (let i = 0; i < 4; i++) { const h = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.08, 0.025), mat('#2b2b30')); h.position.set(-0.035 + i * 0.023, 0.23, -0.03 + (i % 2) * 0.03); h.rotation.x = -0.3; g.add(h); }
  return tag(shadow(g), 'knife block');
}
export function radio() {
  const g = new THREE.Group(); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.15, 0.1), mat('#4fa597', { rough: 0.35 })).translateY(0.075));
  const sp = new THREE.Mesh(new THREE.CircleGeometry(0.05, 18), mat('#f3e9d6')); sp.position.set(-0.06, 0.075, 0.051); g.add(sp);
  const dial = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.02, 12), mat('#d9ac4a', { metal: 0.8, rough: 0.3 })); dial.rotation.x = Math.PI / 2; dial.position.set(0.07, 0.075, 0.055); g.add(dial);
  return tag(shadow(g), 'radio');
}
export function calendar() {
  const g = new THREE.Group(); const t = canvasTex(128, 192, (c, w, h) => { c.fillStyle = '#fbf6e8'; c.fillRect(0, 0, w, h); c.fillStyle = '#6fbf4a'; c.fillRect(6, 6, w - 12, 70); c.fillStyle = '#f7c948'; c.beginPath(); c.arc(90, 30, 14, 0, 7); c.fill(); c.fillStyle = '#c8342b'; c.fillRect(0, 80, w, 14); c.fillStyle = '#9a8f7a'; for (let i = 0; i < 5; i++) for (let j = 0; j < 7; j++) c.fillRect(8 + j * 16, 104 + i * 16, 10, 8); c.fillStyle = '#c8342b'; c.fillRect(8 + 3 * 16, 104 + 2 * 16, 10, 8); });
  const p = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.36), mat('#ffffff', { map: t })); p.position.z = 0.004; g.add(p);
  return tag(g, 'calendar');
}
export function wallPhone() {
  const g = new THREE.Group(); g.add(new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.2, 0.06), mat('#f2c84b', { rough: 0.35 })).translateZ(0.03));
  const hs = new THREE.Mesh(new THREE.CapsuleGeometry(0.02, 0.16, 6, 10), mat('#f2c84b', { rough: 0.35 })); hs.position.set(-0.07, 0, 0.07); g.add(hs);
  const cord = new THREE.Mesh(new THREE.TorusGeometry(0.03, 0.006, 6, 30, Math.PI * 6), mat('#f2c84b')); cord.scale.set(0.6, 3, 0.6); cord.position.set(-0.07, -0.25, 0.07); g.add(cord);
  return tag(shadow(g), 'wall phone');
}
export function dogBowl() { const g = new THREE.Group(); const b = bowl(0.09, '#d8402f'); b.userData.prop = null; g.add(b); g.add(new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.01, 16), mat('#8a5a32')).translateY(0.035)); return tag(g, 'dog bowl'); }

// layered tree line (fluffy broadleaf + pines) behind a set
export function treeLine(seed, rows) { return _treeLine(seed, rows, (sd, o) => tree(sd, { kind: 'pine', castShadow: false, ...o })); }

// self-lit copy of a material: adds albedo x k (after lighting) so a set seen through a window reads as bright daylight
// (keeps the source material's shader patches; maps, vertex and instance colours all carry through diffuseColor)
const SELF = new Map();
export function selfLit(src, k = 0.5) {
  if (Array.isArray(src)) return src.map(m => selfLit(m, k));
  if (!src || src.userData?.selfLit || !src.isMeshStandardMaterial) return src;
  const key = src.uuid + k; if (SELF.has(key)) return SELF.get(key);
  const m = src.clone(); m.userData = { ...src.userData, selfLit: k };
  const prev = src.onBeforeCompile; const prevKey = src.customProgramCacheKey?.bind(src);
  m.onBeforeCompile = (sh, r) => { prev?.call(src, sh, r); sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight += diffuseColor.rgb * ' + k.toFixed(3) + ';\n#include <opaque_fragment>'); };
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + 'self' + k;
  SELF.set(key, m); return m;
}
