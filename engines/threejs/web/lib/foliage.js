// STIICK foliage (toi-v2 r3): fluffy broadleaf trees and bushes built from many overlapping leaf-cluster blobs.
// Each crown = a dark inner core + N cluster blobs (one InstancedMesh, per-cluster colour = soft top-light / bottom-shade
// gradient) + many alpha-tested leaf cards (one InstancedMesh, cut-outs only, no blending) spread over every cluster.
// Normals are bent toward the crown / cluster outward direction in the vertex shader (classic foliage normal trick) so a
// whole crown shades softly like one fluffy mass instead of faceted cards. Visible trunk + branches (tapered tubes) reach
// into the crown so they show through the gaps. Blossom trees tint a share of the clusters pink / white.
// Deterministic: everything comes from a seeded rng.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { rng } from './look.js';

const C = h => new THREE.Color(h);
function jit(c, r, dl = 0.08, ds = 0.06, dh = 0.015) {
  const o = C(c); const h = {}; o.getHSL(h);
  o.setHSL((h.h + (r() - 0.5) * dh + 1) % 1, Math.min(1, Math.max(0, h.s + (r() - 0.5) * ds)), Math.min(1, Math.max(0, h.l + (r() - 0.5) * dl)));
  return o;
}

// leaf-cluster card: 9 rounded leaves fanned around a centre, each with a soft light-to-dark gradient and a vein;
// greyscale so the instance colour tints it (green leaves or pink / white blossom)
let CARD_TEX = null;
function cardTex() {
  if (CARD_TEX) return CARD_TEX;
  const S = 256, cv = document.createElement('canvas'); cv.width = cv.height = S; const g = cv.getContext('2d');
  const r = rng(4242); g.clearRect(0, 0, S, S);
  const leaf = (cx, cy, a, L, W, l0, l1) => {
    g.save(); g.translate(cx, cy); g.rotate(a);
    const gr = g.createLinearGradient(0, -W, 0, W); gr.addColorStop(0, `rgb(${l1},${l1},${l1})`); gr.addColorStop(1, `rgb(${l0},${l0},${l0})`);
    g.fillStyle = gr; g.beginPath(); g.moveTo(0, 0);
    g.bezierCurveTo(L * 0.25, -W, L * 0.75, -W * 0.95, L, 0); g.bezierCurveTo(L * 0.75, W * 0.95, L * 0.25, W, 0, 0); g.fill();
    g.strokeStyle = `rgba(0,0,0,0.16)`; g.lineWidth = 2; g.beginPath(); g.moveTo(L * 0.08, 0); g.lineTo(L * 0.85, 0); g.stroke();
    g.restore();
  };
  const n = 11;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + (r() - 0.5) * 0.35; const L = S * (0.34 + r() * 0.12);
    const l0 = 150 + ((r() * 40) | 0); leaf(S / 2, S / 2, a, L, L * 0.36, l0, Math.min(255, l0 + 80));
  }
  for (let i = 0; i < 5; i++) { const a = r() * 6.28; const L = S * (0.22 + r() * 0.08); leaf(S / 2, S / 2, a, L, L * 0.4, 215, 255); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  CARD_TEX = t; return t;
}

// material whose shading normal is bent toward a per-instance outward direction aOut (mesh space) by uOutMix
function foliageMat(o = {}) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.92, metalness: 0, map: o.card ? cardTex() : null, alphaTest: o.card ? 0.42 : 0, side: o.card ? THREE.DoubleSide : THREE.FrontSide, envMapIntensity: 0.9 });
  const mix = o.mix ?? 0.5;
  m.onBeforeCompile = sh => {
    sh.uniforms.uOutMix = { value: mix };
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aOut;\nuniform float uOutMix;')
      .replace('#include <defaultnormal_vertex>', '#include <defaultnormal_vertex>\ntransformedNormal = normalize(mix(normalize(transformedNormal), normalize(normalMatrix * aOut), uOutMix));');
    if (o.card) sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( vNormal );\nvec3 nonPerturbedNormal = normal;');
  };
  m.customProgramCacheKey = () => 'foliage' + (o.card ? 'c' : 'b') + mix;
  return m;
}
const MATS = {};
const fmat = (k, o) => (MATS[k] = MATS[k] || foliageMat(o));
let BARK = null;
function barkMat() {
  if (BARK) return BARK;
  const cv = document.createElement('canvas'); cv.width = 64; cv.height = 256; const g = cv.getContext('2d'); const r = rng(9);
  g.fillStyle = '#7a4e2e'; g.fillRect(0, 0, 64, 256);
  for (let i = 0; i < 26; i++) { g.strokeStyle = r() < 0.5 ? 'rgba(60,34,18,0.55)' : 'rgba(150,104,66,0.45)'; g.lineWidth = 2 + r() * 3; const x = r() * 64; g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + 6, 80, x - 6, 170, x + (r() - 0.5) * 10, 256); g.stroke(); }
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.repeat.set(2, 3);
  BARK = new THREE.MeshStandardMaterial({ color: 0xffffff, map: t, roughness: 0.9 }); return BARK;
}

function taper(curve, r0, r1, rad = 8, segs = 10) {
  const g = new THREE.TubeGeometry(curve, segs, 1, rad, false); const p = g.attributes.position; const per = rad + 1; const v = new THREE.Vector3();
  for (let i = 0; i <= segs; i++) { const t = i / segs; const c = curve.getPointAt(t); const rr = r0 + (r1 - r0) * t; for (let j = 0; j < per; j++) { const k = i * per + j; v.fromBufferAttribute(p, k).sub(c).multiplyScalar(rr).add(c); p.setXYZ(k, v.x, v.y, v.z); } }
  g.computeVertexNormals(); return g;
}

// clusters: [{c: Vector3, rad, col: Color, out: Vector3}] -> {blobs, cards} instanced meshes
function crownMeshes(r, clusters, crownC, o) {
  const blobGeo = new THREE.IcosahedronGeometry(1, o.detail ?? 2);
  const nb = clusters.length;
  const blobs = new THREE.InstancedMesh(blobGeo, fmat('blob' + (o.blobMix ?? 0.45), { mix: o.blobMix ?? 0.45 }), nb);
  const outB = new Float32Array(nb * 3);
  const M = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), e = new THREE.Euler();
  clusters.forEach((k, i) => {
    e.set(r() * 6, r() * 6, r() * 6); q.setFromEuler(e);
    M.compose(k.c, q, s.set(k.rad * 0.86, k.rad * 0.74, k.rad * 0.86)); blobs.setMatrixAt(i, M);
    blobs.setColorAt(i, (k.blobCol || k.col).clone().multiplyScalar(o.blobDark ?? 0.68));
    outB.set([k.out.x, k.out.y, k.out.z], i * 3);
  });
  blobGeo.setAttribute('aOut', new THREE.InstancedBufferAttribute(outB, 3));
  blobs.castShadow = o.castShadow ?? true; blobs.receiveShadow = true;
  const per = o.cards ?? 26;
  const nc = nb * per; const cg = new THREE.PlaneGeometry(1, 1);
  const cards = new THREE.InstancedMesh(cg, fmat('card' + (o.cardMix ?? 0.72), { card: true, mix: o.cardMix ?? 0.72 }), Math.max(1, nc));
  const outC = new Float32Array(Math.max(1, nc) * 3); const d = new THREE.Vector3(), p = new THREE.Vector3(), z = new THREE.Vector3(0, 0, 1), q2 = new THREE.Quaternion(), w = new THREE.Vector3();
  let i = 0;
  for (const k of clusters) for (let j = 0; j < per; j++) {
    d.set(r() * 2 - 1, r() * 2 - 0.85, r() * 2 - 1).normalize();
    p.copy(k.c).addScaledVector(d, k.rad * (0.55 + r() * 0.4));
    // card faces mostly outward, tilted randomly
    w.copy(d).add(new THREE.Vector3((r() - 0.5) * 1.2, (r() - 0.5) * 1.2, (r() - 0.5) * 1.2)).normalize();
    q.setFromUnitVectors(z, w); q2.setFromAxisAngle(w, r() * 6.28); q.premultiply(q2);
    const sc = k.rad * (o.cardSize ?? 0.95) * (0.75 + r() * 0.5);
    M.compose(p, q, s.set(sc, sc, sc)); cards.setMatrixAt(i, M);
    const top = Math.max(0, Math.min(1, (p.y - (crownC.y - k.crownR)) / (2 * k.crownR)));
    const base = (k.alt && r() < 0.8) ? k.alt : k.col;
    cards.setColorAt(i, jit('#' + base.getHexString(), r, 0.08).multiplyScalar(0.84 + top * 0.3));
    const ow = d.clone().multiplyScalar(0.55).add(k.out.clone().multiplyScalar(0.45)).normalize();
    outC.set([ow.x, ow.y, ow.z], i * 3); i++;
  }
  cg.setAttribute('aOut', new THREE.InstancedBufferAttribute(outC, 3));
  cards.count = i; cards.castShadow = o.cardShadow ?? false; cards.receiveShadow = true; cards.userData.noOcclude = true;
  return { blobs, cards };
}

// broadleaf tree. o: h, kind 'round'|'blossom', color, blossom (tint), crown (radius / h), clusters, cards, castShadow
export function fluffyTree(seed, o = {}) {
  const r = rng(seed); const H = o.h ?? 6; const kind = o.kind || 'round';
  const grp = new THREE.Group();
  const crownR = H * (o.crown ?? (kind === 'blossom' ? 0.36 : 0.34));
  const cy = H * (kind === 'blossom' ? 0.68 : 0.68);
  const crownC = new THREE.Vector3((r() - 0.5) * H * 0.05, cy, (r() - 0.5) * H * 0.05);
  const base = o.color || (kind === 'blossom' ? '#6fae45' : '#4f9e34');
  const bl = o.blossom || '#f4a6c6';
  const nc = o.clusters ?? (H > 6 ? 34 : 26);
  const clusters = [];
  for (let i = 0; i < nc; i++) {
    // points on / inside an ellipsoid shell, flatter at the bottom
    const u = r() * Math.PI * 2, v = Math.asin(r() * 1.7 - 0.75);
    const d = crownR * (0.55 + r() * 0.38);
    const c = new THREE.Vector3(Math.cos(u) * Math.cos(v) * d, Math.sin(v) * d * 0.78, Math.sin(u) * Math.cos(v) * d).add(crownC);
    const rad = crownR * (0.3 + r() * 0.16);
    const out = c.clone().sub(crownC).normalize();
    const shade = 0.78 + 0.34 * Math.max(0, Math.min(1, (c.y - crownC.y) / crownR * 0.5 + 0.5));
    let col = jit(base, r, 0.1, 0.08, 0.03).multiplyScalar(shade);
    let alt = null;
    let blobCol = null;
    if (kind === 'blossom') { const p = r(); if (p < 0.8) { alt = jit(r() < 0.72 ? bl : '#ffffff', r, 0.06).multiplyScalar(0.9 + shade * 0.12); blobCol = alt.clone().lerp(col, 0.35); } }
    else if (o.flowers && r() < 0.3) alt = jit(o.flowers, r, 0.06);
    clusters.push({ c, rad, col, alt, blobCol, out, crownR });
  }
  // dark inner core so the gaps read as deep foliage, not sky
  const coreGeo = new THREE.IcosahedronGeometry(1, 2); const cn = coreGeo.attributes.position.count; const co = new Float32Array(cn * 3);
  for (let i = 0; i < cn; i++) co[i * 3 + 1] = 1;
  coreGeo.setAttribute('aOut', new THREE.BufferAttribute(co, 3));
  const coreMat = foliageMat({ mix: 0.3 }); coreMat.color = C(base).multiplyScalar(0.5);
  const core = new THREE.Mesh(coreGeo, coreMat);
  core.position.copy(crownC); core.scale.set(crownR * 0.72, crownR * 0.55, crownR * 0.72); core.castShadow = o.castShadow ?? true; core.receiveShadow = true; grp.add(core);
  const { blobs, cards } = crownMeshes(r, clusters, crownC, { cards: o.cards ?? (H > 6 ? 44 : 36), castShadow: o.castShadow, cardSize: o.cardSize });
  grp.add(blobs, cards);
  // trunk + branches toward the lower / outer clusters (they show between clusters, like a real canopy)
  const tg = [];
  const top = crownC.clone().add(new THREE.Vector3(0, crownR * 0.1, 0));
  const fork = new THREE.Vector3(crownC.x * 0.5 + (r() - 0.5) * 0.15, H * 0.42, crownC.z * 0.5 + (r() - 0.5) * 0.15);
  tg.push(taper(new THREE.CatmullRomCurve3([new THREE.Vector3(0, -0.05, 0), new THREE.Vector3((r() - 0.5) * 0.12 * H / 6, H * 0.2, (r() - 0.5) * 0.12 * H / 6), fork]), H * 0.045, H * 0.032, 10));
  tg.push(taper(new THREE.CatmullRomCurve3([fork, fork.clone().lerp(top, 0.5).add(new THREE.Vector3((r() - 0.5) * 0.3, 0, (r() - 0.5) * 0.3)), top]), H * 0.032, H * 0.012, 8));
  const low = clusters.slice().sort((a, b) => a.c.y - b.c.y).slice(0, Math.min(clusters.length, o.branches ?? 9));
  for (const k of low) {
    const end = k.c.clone().lerp(crownC, 0.12);
    const st = fork.clone().lerp(top, r() * 0.5);
    const mid = st.clone().lerp(end, 0.5).add(new THREE.Vector3(0, H * 0.05, 0));
    tg.push(taper(new THREE.CatmullRomCurve3([st, mid, end]), H * 0.017, H * 0.005, 6, 8));
    // a twig off each branch
    const tw = end.clone().add(new THREE.Vector3((r() - 0.5) * k.rad, k.rad * 0.4, (r() - 0.5) * k.rad));
    tg.push(taper(new THREE.CatmullRomCurve3([mid, mid.clone().lerp(tw, 0.5), tw]), H * 0.008, H * 0.003, 5, 5));
  }
  const trunk = new THREE.Mesh(mergeGeometries(tg), barkMat());
  trunk.castShadow = o.castShadow ?? true; trunk.receiveShadow = true; grp.add(trunk);
  grp.userData.prop = 'tree';
  return grp;
}

// fluffy bush: 5-9 clusters on a low dome + leaf cards; optional flower tint on a share of the clusters
export function fluffyBush(seed, o = {}) {
  const r = rng(seed); const R = o.r ?? 0.5; const grp = new THREE.Group();
  const crownC = new THREE.Vector3(0, R * 0.62, 0);
  const n = o.n ? Math.max(5, o.n + 3) : 7; const clusters = [];
  for (let i = 0; i < n; i++) {
    const a = r() * 6.28, d = R * (0.2 + r() * 0.42);
    const c = new THREE.Vector3(Math.cos(a) * d, R * (0.45 + r() * 0.4), Math.sin(a) * d);
    const out = c.clone().sub(new THREE.Vector3(0, R * 0.1, 0)).normalize();
    const shade = 0.82 + 0.3 * (c.y / R - 0.45) / 0.4;
    const col = jit(o.color || '#3f9a35', r, 0.1, 0.08, 0.03).multiplyScalar(shade);
    const alt = o.flowers && r() < 0.55 ? jit(o.flowers, r, 0.06) : null;
    clusters.push({ c, rad: R * (0.42 + r() * 0.16), col, alt, out, crownR: R });
  }
  const { blobs, cards } = crownMeshes(r, clusters, crownC, { cards: o.cards ?? 20, detail: 1, cardSize: 0.72, castShadow: o.castShadow });
  grp.add(blobs, cards);
  grp.userData.prop = 'bush';
  return grp;
}

// layered tree line: rows of trees receding (each row a little smaller), mixed broadleaf + pine via `pine` callback
export function treeLine(seed, rows, pine) {
  const r = rng(seed); const g = new THREE.Group();
  for (const row of rows) {
    const n = Math.round((row.x1 - row.x0) / row.step);
    for (let i = 0; i <= n; i++) {
      const x = row.x0 + i * row.step + (r() - 0.5) * row.step * 0.6; const z = row.z + (r() - 0.5) * (row.dz ?? 4);
      if (row.skip && row.skip(x, z)) continue;
      const h = row.h * (0.8 + r() * 0.4);
      const isPine = r() < (row.pine ?? 0.35);
      const greens = row.greens || ['#4f9e34', '#5aa83a', '#3f8f32', '#66b23e'];
      const col = greens[(r() * greens.length) | 0];
      const t = isPine ? pine(1000 + seed * 100 + i + row.z * 7, { h: h * 1.15, color: row.pineColor || '#2f7d3a' })
        : fluffyTree(1000 + seed * 100 + i + Math.round(row.z * 13), { h, color: col, kind: (row.blossom && r() < row.blossom) ? 'blossom' : 'round', blossom: r() < 0.5 ? '#f7c6dc' : '#ffffff', clusters: row.clusters ?? 16, cards: row.cards ?? 12, branches: 4, castShadow: false });
      t.position.set(x, row.y ?? 0, z); t.rotation.y = r() * 6.28; t.traverse(m => { if (m.isMesh) m.castShadow = false; });
      t.userData.prop = null; g.add(t);
    }
  }
  return g;
}
