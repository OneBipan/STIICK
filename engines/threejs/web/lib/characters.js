// STIICK stick-figure cast, built from code (no external assets): white sphere heads with a drawn TOI-style face,
// cloth-tube sleeves and trousers, 4-digit white gloves, solid hair shapes, an indigo inverted-hull outline.
// Heads and gloves are bright white but lit (PBR + small emissive floor + fresnel rim), so they shade with the scene
// and never read as flat 255 white. Characters cast and receive shadows. Poses are hand/foot targets solved with
// analytic two-bone IK, so the same rig serves stills and animation. No idle sway: nothing moves unless a pose says so.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { addRim } from './look.js';
import { drawFace, EXPR, TALK, FW, FH } from './face.js';
import { tex as KT } from './stylize.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

// ---------- rigs: body proportions live in world/characters/<id>.json ("body"), never in code. spec.rig = the build
// name (boy / man / woman / grandma) that picks the torso profile; spec.body = the measured proportions (metres; the
// character faces +Z, its left hand is +X).
// torso lathe profiles: [radius, y] from hem up to the neck (z squashed by `depth`)
function torsoProfile(kind, rig, cut) {
  const { hipY, shY, neckY } = rig;
  if (cut === 'dress') {   // A-line dress from knee to neck
    const hem = rig.hipY - rig.leg[0] * (rig.hem ?? 0.75);
    return [[0.001, hem], [0.255, hem], [0.25, hem + 0.03], [0.2, hipY], [0.165, hipY + 0.13], [0.16, hipY + 0.22], [0.175, shY - 0.07], [0.165, shY - 0.01], [0.12, shY + 0.03], [0.055, neckY - 0.01], [0.001, neckY]];
  }
  if (cut === 'blouse') {
    return [[0.001, hipY - 0.05], [0.14, hipY - 0.05], [0.145, hipY], [0.135, hipY + 0.12], [0.15, shY - 0.1], [0.15, shY - 0.02], [0.11, shY + 0.03], [0.05, neckY - 0.01], [0.001, neckY]];
  }
  const s = kind === 'boy' ? 0.82 : 1;
  return [[0.001, hipY - 0.06 * s], [0.135 * s, hipY - 0.06 * s], [0.145 * s, hipY], [0.15 * s, hipY + (shY - hipY) * 0.45], [0.16 * s, shY - 0.07 * s], [0.15 * s, shY - 0.005], [0.11 * s, shY + 0.03 * s], [0.05, neckY - 0.01], [0.001, neckY]];
}

// ---------- cast: no looks in code. Every character is built from its world/characters/<id>.json record (see world.js
// characterSpec), so the same id always builds the same model.

// ---------- materials ----------
export const LOOK = { headEmissive: 0.3, gloveEmissive: 0.3, rim: 0.7, shade: 0.85, shadeCol: [0.78, 0.74, 0.95], keyView: { value: new THREE.Vector3(0, 0.6, 0.8) } };
// white head / glove: lit PBR + a soft key-light gradient into a lavender shade side (stronger head modelling, TOI-like)
// + a fresnel rim that is brightest on the shade side. uKeyView (key light direction in view space) is updated per frame.
function whiteMat(emissive, sh0 = {}) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.5, metalness: 0, emissive: 0xfbf8ff, emissiveIntensity: emissive });
  const sc = sh0.shade_color ?? LOOK.shadeCol, sv = sh0.shade ?? LOOK.shade, rv = sh0.rim ?? LOOK.rim;
  m.userData.toon = { shade: sv, shadeCol: sc, rim: rv, emissive };
  const shadeCol = { value: new THREE.Color(...sc) }, shade = { value: sv }, rim = { value: rv }, rimCol = { value: new THREE.Color(0xeef3ff) };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, { uKeyView: LOOK.keyView, uShadeCol: shadeCol, uShade: shade, rimStrength: rim, rimColor: rimCol });
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec3 uKeyView; uniform vec3 uShadeCol; uniform float uShade; uniform float rimStrength; uniform vec3 rimColor;')
      .replace('#include <opaque_fragment>',
        'vec3 nV = normalize(normal); float kd = dot(nV, normalize(uKeyView)); float lit = smoothstep(-0.45, 0.65, kd);\n' +
        'outgoingLight *= mix(vec3(1.0), mix(uShadeCol, vec3(1.0), lit), uShade);\n' +
        'float rimF = pow(1.0 - clamp(dot(nV, normalize(vViewPosition)), 0.0, 1.0), 2.6);\n' +
        'outgoingLight += rimColor * diffuseColor.rgb * rimF * rimStrength * (0.45 + 0.75 * (1.0 - lit));\n#include <opaque_fragment>');
  };
  m.customProgramCacheKey = () => 'toonwhite';
  return m;
}
// cloth: flat garment colour multiplied by a white fabric map carrying soft seams and fold creases (kind tube / torso)
function fabricMap(kind) { const t = KT.fabric(kind); t.flipY = false; t.needsUpdate = true; return t; }
function cloth(hex, rough = 0.82, kind = null, pattern = null) {
  const m = new THREE.MeshStandardMaterial({ color: new THREE.Color(hex), roughness: rough, metalness: 0 });
  if (pattern) { m.map = pattern; m.color = new THREE.Color(0xffffff); }
  else if (kind) m.map = fabricMap(kind);
  return addRim(m, 0.35);
}

function rod(a, b, r, mat) {
  const d = b.clone().sub(a); const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 6), mat);
  m.position.copy(a).add(b).multiplyScalar(0.5); m.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); return m;
}

// ---------- two-bone IK ----------
function ik2(S, T, a, b, pole) {
  const d = T.clone().sub(S); let L = d.length();
  const dir = d.normalize();
  L = Math.min(Math.max(L, Math.abs(a - b) + 1e-3), a + b - 1e-3);
  const x = (a * a - b * b + L * L) / (2 * L);
  const h = Math.sqrt(Math.max(0, a * a - x * x));
  const p = pole.clone().sub(S); const perp = p.sub(dir.clone().multiplyScalar(p.dot(dir)));
  if (perp.lengthSq() < 1e-8) perp.set(0, 0, -1);
  perp.normalize();
  const E = S.clone().add(dir.clone().multiplyScalar(x)).add(perp.multiplyScalar(h));
  const W = S.clone().add(dir.multiplyScalar(L));
  return { E, W };
}

// tube along shoulder-elbow-wrist (a quadratic through the elbow)
function limbGeo(S, E, W, r, seg = 18) {
  const C = E.clone().multiplyScalar(2).sub(S.clone().add(W).multiplyScalar(0.5));
  const curve = new THREE.QuadraticBezierCurve3(S, C, W);
  return new THREE.TubeGeometry(curve, seg, r, 14, false);
}

// ---------- glove hands ----------
// hand frame: X = fingers, Y = back of the hand, T = thumb side. curls 0 straight .. 1 fist, for 3 fingers
const HAND_SHAPES = {   // curl per finger (index, middle, ring) 0 straight .. 1 fist; spread fan; thumb direction in the hand frame
  open:  { curl: [0.06, 0.1, 0.16], spread: 0.3, thumb: [0.55, 0.05, 0.8] },
  relax: { curl: [0.28, 0.42, 0.56], spread: 0.14, thumb: [0.6, -0.3, 0.6] },
  rest:  { curl: [0.2, 0.32, 0.46], spread: 0.1, thumb: [0.65, -0.2, 0.55] },
  lean:  { curl: [0.12, 0.18, 0.26], spread: 0.18, thumb: [0.6, -0.15, 0.7] },
  fist:  { curl: [0.95, 1.0, 1.0], spread: 0.0, thumb: [0.35, -0.55, 0.4] },
  peace: { curl: [0.0, 0.05, 1.0], spread: 0.34, thumb: [0.25, -0.7, 0.45] },
  point: { curl: [0.0, 0.95, 1.0], spread: 0.0, thumb: [0.3, -0.6, 0.45] },
  thumb: { curl: [0.95, 1.0, 1.0], spread: 0.0, thumb: [-0.15, 0.25, 0.97] },
  hold:  { curl: [0.5, 0.6, 0.7], spread: 0.08, thumb: [0.65, 0.35, 0.55] },
};
// soft cartoon glove: rounded palm + back-of-hand dome, 3 fingers of 3 tapering phalanges with joint balls (smooth bends,
// no creases), a 2-segment opposable thumb. Finger curl is spread over the 3 joints (more at the middle joint), and each
// finger curls a little more than the one before it so poses read natural rather than robotic.
function gloveGroup(shape, scale, mat) {
  const sh = HAND_SHAPES[shape] || HAND_SHAPES.relax;
  const g = new THREE.Group(); const s = scale;
  const palm = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), mat);
  palm.scale.set(0.054 * s, 0.03 * s, 0.056 * s); palm.position.set(0.045 * s, 0, 0); g.add(palm);
  const back = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 12), mat);
  back.scale.set(0.045 * s, 0.022 * s, 0.048 * s); back.position.set(0.05 * s, 0.01 * s, 0); g.add(back);
  const fr = 0.0185 * s; const L = [0.032 * s, 0.026 * s, 0.02 * s]; const rr = [1.0, 0.94, 0.88];
  const capsule = (r, len) => { const c = new THREE.CapsuleGeometry(r, len, 6, 14); c.rotateZ(-Math.PI / 2); c.translate(len / 2, 0, 0); return c; };
  const segGeo = L.map((l, i) => capsule(fr * rr[i], l));
  const ball = new THREE.SphereGeometry(fr * 1.02, 14, 10);
  for (let i = 0; i < 3; i++) {
    const zOff = (0.026 - i * 0.026) * s;
    const base = new THREE.Group(); base.position.set(0.088 * s - Math.abs(i - 1) * 0.004 * s, 0, zOff);
    base.rotation.y = -(1 - i) * sh.spread * 0.55;
    const c = sh.curl[i]; const jc = [c * 1.0, c * 1.25, c * 0.9];
    let parent = base;
    for (let k = 0; k < 3; k++) {
      const j = new THREE.Group(); if (k) j.position.set(L[k - 1], 0, 0); j.rotation.z = -jc[k] * 1.05; parent.add(j);
      j.add(new THREE.Mesh(segGeo[k], mat)); if (k) j.add(new THREE.Mesh(ball, mat));
      parent = j;
    }
    g.add(base);
  }
  const t = new THREE.Vector3(...sh.thumb).normalize();
  const th = new THREE.Group(); th.position.set(0.028 * s, -0.006 * s, 0.036 * s); th.quaternion.setFromUnitVectors(V(1, 0, 0), t);
  th.add(new THREE.Mesh(capsule(fr * 1.08, 0.03 * s), mat));
  const tj = new THREE.Group(); tj.position.set(0.03 * s, 0, 0); tj.rotation.z = -0.35; th.add(tj); tj.add(new THREE.Mesh(capsule(fr, 0.022 * s), mat)); tj.add(new THREE.Mesh(ball, mat));
  g.add(th);
  g.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return g;
}

// orient a hand frame at W: fingers along `fwd`, palm facing `palm`; side -1 right hand, +1 left hand
function handBasis(fwd, palm, side) {
  const X = fwd.clone().normalize();
  let Y = palm.clone().multiplyScalar(-1);
  Y.sub(X.clone().multiplyScalar(Y.dot(X)));
  if (Y.lengthSq() < 1e-6) Y = V(0, 1, 0).sub(X.clone().multiplyScalar(X.y));
  Y.normalize();
  const T = X.clone().cross(Y).multiplyScalar(side > 0 ? 1 : -1);   // thumb side
  // group axes: x = X, y = Y, z = T  (if T flips handedness, mirror the hand via scale.z)
  const m = new THREE.Matrix4().makeBasis(X, Y, X.clone().cross(Y));
  const q = new THREE.Quaternion().setFromRotationMatrix(m);
  return { q, mirror: side > 0 ? 1 : -1, T };
}

// ---------- hair ----------
function hairMeshes(kind, R, colorHex) {
  const mat = new THREE.MeshStandardMaterial({ color: new THREE.Color(colorHex).multiplyScalar(1.25), roughness: 0.45, metalness: 0, map: KT.hair(kind) });
  addRim(mat, 0.5);
  const out = [];
  const shell = (r, phiS, phiL, thS, thL) => new THREE.Mesh(new THREE.SphereGeometry(r, 40, 24, phiS, phiL, thS, thL), mat);
  if (kind === 'short') {
    const top = shell(R * 1.045, 0, Math.PI * 2, 0, 1.0); top.rotation.x = -0.32; out.push(top);
    const back = shell(R * 1.04, Math.PI * 0.92, Math.PI * 1.16, 0.5, 1.15);  // sides + back down to the ears
    out.push(back);
    const rnd = [[0.1, 0.93, 0.42, 0.38], [-0.28, 0.9, 0.34, 0.33], [0.36, 0.86, 0.26, 0.3], [-0.02, 0.99, 0.02, 0.4]];
    for (const [x, y, z, s] of rnd) {
      const t = new THREE.Mesh(new THREE.SphereGeometry(R * s, 18, 12), mat);
      t.scale.set(1.2, 0.55, 1); t.position.set(x * R, y * R, z * R); t.rotation.z = x * 0.6; out.push(t);
    }
  } else if (kind === 'bun') {
    const top = shell(R * 1.05, 0, Math.PI * 2, 0, 1.05); top.rotation.x = -0.3; out.push(top);
    out.push(shell(R * 1.045, Math.PI * 0.92, Math.PI * 1.16, 0.4, 1.25));
    const bun = new THREE.Mesh(new THREE.SphereGeometry(R * 0.43, 26, 18), mat);
    bun.position.set(0, R * 0.92, -R * 0.42); bun.scale.set(1, 0.9, 1); out.push(bun);
    for (const sx of [-1, 1]) {                        // soft waves over the ears
      const w = new THREE.Mesh(new THREE.SphereGeometry(R * 0.32, 18, 12), mat);
      w.position.set(sx * R * 0.86, R * 0.18, -R * 0.12); w.scale.set(0.55, 1, 1); out.push(w);
    }
  } else if (kind === 'bob') {
    const top = shell(R * 1.06, 0, Math.PI * 2, 0, 1.08); top.rotation.x = -0.22; out.push(top);
    const sides = shell(R * 1.13, Math.PI * 0.78, Math.PI * 1.44, 0.35, 1.75);  // jaw-length bob
    out.push(sides);
    const fringe = new THREE.Mesh(new THREE.SphereGeometry(R * 1.075, 32, 10, Math.PI * 0.2, Math.PI * 0.6, 0.45, 0.5), mat);
    fringe.rotation.y = 0; out.push(fringe);
  } else if (kind === 'long') {                      // shoulder-length waves with a side part and a flip at the ends
    const top = shell(R * 1.065, 0, Math.PI * 2, 0, 1.1); top.rotation.x = -0.2; top.rotation.z = 0.08; out.push(top);
    const sides = shell(R * 1.12, Math.PI * 0.74, Math.PI * 1.52, 0.3, 1.95); out.push(sides);
    for (const sx of [-1, 1]) {
      const lock = new THREE.Mesh(new THREE.CapsuleGeometry(R * 0.26, R * 1.0, 8, 16), mat);
      lock.position.set(sx * R * 0.92, -R * 0.55, -R * 0.12); lock.rotation.z = sx * 0.18; lock.scale.set(1, 1, 1.25); out.push(lock);
      const flip = new THREE.Mesh(new THREE.SphereGeometry(R * 0.27, 16, 12), mat); flip.position.set(sx * R * 1.08, -R * 1.12, -R * 0.08); flip.scale.set(1.1, 0.7, 1.2); out.push(flip);
    }
    const back = new THREE.Mesh(new THREE.SphereGeometry(R * 1.02, 32, 16, 0, Math.PI * 2, Math.PI * 0.4, Math.PI * 0.45), mat); back.position.set(0, -R * 0.3, -R * 0.25); back.scale.set(1.08, 1.4, 0.9); out.push(back);
    const fringe = new THREE.Mesh(new THREE.SphereGeometry(R * 1.08, 32, 10, Math.PI * 0.1, Math.PI * 0.55, 0.4, 0.55), mat); out.push(fringe);
  } else if (kind === 'cap') {
    out.push(shell(R * 1.035, Math.PI * 0.92, Math.PI * 1.16, 0.75, 0.95));       // hair under the cap at the back
  }
  out.forEach(m => { m.castShadow = true; m.receiveShadow = true; m.userData.ink = true; });
  return out;
}

// ---------- strand hair (r3): long hair modelled as ~60 tapered locks that leave a side part, sweep over the scalp
// and fall to the shoulders with a flip at the ends; an inner layer fills the gaps; a side-swept bang crosses the forehead
// above the brows. Per-lock colour jitter + a crown highlight; thin ink on every lock reads as drawn strand lines.
const dirLL = (lat, lon) => V(Math.sin(lon) * Math.cos(lat), Math.sin(lat), Math.cos(lon) * Math.cos(lat));
function lockTube(pts, r0, r1, cols, segs = 22, rad = 7) {
  const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  const g = new THREE.TubeGeometry(curve, segs, 1, rad, false); const p = g.attributes.position; const per = rad + 1; const v = new THREE.Vector3();
  const col = new Float32Array(p.count * 3);
  for (let i = 0; i <= segs; i++) {
    const t = i / segs; const c = curve.getPointAt(t);
    const rr = (r0 + (r1 - r0) * t) * (0.75 + 0.5 * Math.sin(Math.PI * Math.min(1, t * 1.15)));   // swell in the middle
    const cc = cols(t);
    for (let j = 0; j < per; j++) { const k = i * per + j; v.fromBufferAttribute(p, k).sub(c); v.multiplyScalar(rr); v.y *= 1.0; v.add(c); p.setXYZ(k, v.x, v.y, v.z); col.set([cc.r, cc.g, cc.b], k * 3); }
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3)); g.computeVertexNormals();
  return g;
}
function strandHair(R, colorHex, o = {}) {
  const r = (() => { let a = 1234567; return () => { a = (a * 16807) % 2147483647; return a / 2147483647; }; })();
  const base = new THREE.Color(colorHex); const D2R = Math.PI / 180;
  const part = (o.part ?? 22) * D2R; const len = o.len ?? 1.15;           // len: how far below the head centre the ends fall (x R)
  const geos = [];
  const colFn = (j) => (t) => { const c = base.clone(); const hsl = {}; c.getHSL(hsl); const hl = t > 0.12 && t < 0.32 ? 0.1 * Math.sin((t - 0.12) / 0.2 * Math.PI) : 0; c.setHSL(hsl.h, hsl.s, Math.min(0.9, hsl.l * (0.86 + j * 0.28) + hl - t * 0.05)); return c; };
  const lock = (phi, layer) => {                                      // phi: longitude where the lock falls (0 = face)
    const side = Math.sign(Math.sin(phi - part)) || 1;
    const back = Math.cos(phi) < -0.3;
    const root = back ? dirLL((78 + r() * 8) * D2R, phi + (r() - 0.5) * 0.3).multiplyScalar(R * 0.99)
      : dirLL((62 + r() * 22) * D2R, part + side * 0.08).multiplyScalar(R * 0.99);
    const out = R * (layer ? 1.06 : 1.13 + r() * 0.04);
    const pts = [root,
      dirLL(52 * D2R, part + (phi - part) * 0.45).multiplyScalar(R * (layer ? 1.03 : 1.08)),
      dirLL(18 * D2R, phi).multiplyScalar(out),
      dirLL(-18 * D2R, phi).multiplyScalar(out * 1.02)];
    const h = Math.max(0.15, Math.abs(Math.sin(phi)));   // locks at the sides fall a bit further out than at the back
    const ring = (y, rad) => V(Math.sin(phi) * rad, y, Math.cos(phi) * rad);
    pts.push(ring(-R * 0.62, R * (1.04 + 0.04 * h)));
    pts.push(ring(-R * (len - 0.1), R * (1.06 + 0.08 * h)));
    pts.push(ring(-R * len, R * (1.22 + 0.1 * h)).add(V(0, R * 0.06, 0)));   // flip outward at the ends
    geos.push(lockTube(pts, R * (layer ? 0.15 : 0.13), R * 0.045, colFn(r()), 24, 7));
  };
  const N = o.n ?? 44;
  for (let i = 0; i < N; i++) { const phi = (62 + (i + r() * 0.5) * (236 / N)) * D2R; lock(phi, 0); }
  for (let i = 0; i < Math.round(N * 0.45); i++) { const phi = (70 + (i + r()) * (220 / Math.round(N * 0.45))) * D2R; lock(phi, 1); }
  // side-swept bang: from the part across the forehead (above the brows) to the far temple, then down that side
  for (let k = 0; k < 7; k++) {
    const f = k / 6; const a0 = part - 0.05;
    const pts = [dirLL((66 + f * 10) * D2R, a0).multiplyScalar(R * 0.99), dirLL((56 - f * 6) * D2R, a0 - 0.55).multiplyScalar(R * 1.08),
      dirLL((44 - f * 8) * D2R, -0.95 - f * 0.2).multiplyScalar(R * 1.1), dirLL((22 - f * 6) * D2R, -1.35 - f * 0.15).multiplyScalar(R * 1.12),
      dirLL(-12 * D2R, -1.5 - f * 0.12).multiplyScalar(R * 1.13), V(Math.sin(-1.55 - f * 0.1) * R * 1.12, -R * 0.62, Math.cos(-1.55 - f * 0.1) * R * 1.12)];
    geos.push(lockTube(pts, R * 0.14, R * 0.05, colFn(0.55 + f * 0.3), 24, 7));
  }
  const m = new THREE.MeshStandardMaterial({ color: base.clone().multiplyScalar(1.0).setRGB(1, 1, 1), vertexColors: true, roughness: 0.5, metalness: 0 });
  addRim(m, 0.45);
  const mesh = new THREE.Mesh(mergeGeometries(geos), m); mesh.castShadow = mesh.receiveShadow = true; mesh.userData.ink = true;
  // scalp underlayer (darker, no outline) so no skin shows between locks
  const cap = new THREE.Mesh(new THREE.SphereGeometry(R * 1.015, 32, 16, 0, Math.PI * 2, 0, 1.25), new THREE.MeshStandardMaterial({ color: base.clone().multiplyScalar(0.7), roughness: 0.7 }));
  cap.rotation.x = -0.35; cap.castShadow = true;
  return { locks: mesh, cap };
}

// ---------- the character ----------
export class Character {
  constructor(name, spec, ctx) {
    this.name = name; this.spec = spec; this.ctx = ctx;
    if (!spec.body) throw new Error(`character ${name}: no body proportions (build it from its world/characters record)`);
    const rig = this.rig = { ...spec.body, ...(spec.hem ? { hem: spec.hem } : {}) };
    this.root = new THREE.Group(); this.root.name = name;
    this.upper = new THREE.Group();                         // pivots at the hips (lean)
    this.upper.position.y = rig.hipY;
    this.root.add(this.upper);
    this.mats = {
      head: whiteMat(spec.shading?.head_emissive ?? LOOK.headEmissive, spec.shading), glove: whiteMat(spec.shading?.glove_emissive ?? spec.shading?.head_emissive ?? LOOK.gloveEmissive, spec.shading),
      shirt: cloth(spec.shirt, 0.82, 'tube'), torso: cloth(spec.shirt, 0.82, 'torso', spec.pattern ? (() => { const t = KT.polka(spec.shirt, spec.pattern, 6).clone(); t.repeat.set(4, 2.5); t.needsUpdate = true; return t; })() : null),
      pants: cloth(spec.pants || spec.legs || '#333', 0.82, 'tube'), shoes: cloth(spec.shoes, 0.5),
      legs: cloth(spec.legs || spec.pants || '#333', 0.7),
    };
    this.build();
    this.state = { expr: 'neutral', mouth: null, blink: false, gaze: [0, 0] };
    this.faceKey = '';
  }

  U(o) { o.position.y -= this.rig.hipY; this.upper.add(o); return o; }   // add in root coordinates into the upper body
  ink(o) { o.traverse(m => { if (m.isMesh) m.userData.inkWanted = true; }); return o; }
  // give every flagged mesh an inverted-hull child in the ink material (once)
  applyInk(inkMat) {
    const todo = [];
    this.root.traverse(m => { if (m.isMesh && m.userData.inkWanted && !m.userData.hull) todo.push(m); });
    const scaled = {};
    const matFor = k => { if (!k || k === 1) return inkMat; if (!scaled[k]) { scaled[k] = inkMat.clone(); scaled[k].uniforms.inkColor.value = inkMat.uniforms.inkColor.value; scaled[k].uniforms.res.value = inkMat.uniforms.res.value; scaled[k].uniforms.px.value = inkMat.uniforms.px.value * k; } return scaled[k]; };
    for (const m of todo) {
      const h = new THREE.Mesh(m.geometry, matFor(m.userData.inkScale)); h.castShadow = false; h.receiveShadow = false; h.userData.isHull = true;
      m.add(h); m.userData.hull = h;
    }
  }

  build() {
    const { rig, spec, mats } = this;
    // torso
    const prof = torsoProfile(spec.rig, rig, spec.cut).map(([r, y]) => new THREE.Vector2(r, y));
    const tg = new THREE.LatheGeometry(prof, 40); tg.scale(1, 1, 0.78);
    const torso = new THREE.Mesh(tg, mats.torso);
    torso.castShadow = torso.receiveShadow = true;
    this.ink(this.U(torso));
    if (spec.cut === 'blouse') {                             // jeans seat under the blouse
      const hp = [[0.001, rig.hipY - 0.16], [0.13, rig.hipY - 0.16], [0.14, rig.hipY - 0.02], [0.13, rig.hipY + 0.06], [0.001, rig.hipY + 0.06]].map(([r, y]) => new THREE.Vector2(r, y));
      const hg = new THREE.LatheGeometry(hp, 32); hg.scale(1, 1, 0.8);
      const hips = new THREE.Mesh(hg, mats.pants); hips.castShadow = hips.receiveShadow = true; this.ink(this.U(hips));
    } else if (spec.cut !== 'dress') {
      const hp = [[0.001, rig.hipY - 0.14], [0.125 * (spec.rig === 'boy' ? 0.85 : 1), rig.hipY - 0.12], [0.13 * (spec.rig === 'boy' ? 0.85 : 1), rig.hipY - 0.02], [0.001, rig.hipY - 0.01]].map(([r, y]) => new THREE.Vector2(r, y));
      const hg = new THREE.LatheGeometry(hp, 32); hg.scale(1, 1, 0.8);
      const hips = new THREE.Mesh(hg, mats.pants); hips.castShadow = hips.receiveShadow = true; this.ink(hips); this.root.add(hips);
    }
    if (spec.cardigan) {                                     // open cardigan over the dress (two front panels + back)
      const cm = cloth(spec.cardigan, 0.9);
      const cp = [[0.17, rig.hipY + 0.02], [0.175, rig.hipY + 0.2], [0.185, rig.shY - 0.07], [0.172, rig.shY - 0.005], [0.125, rig.shY + 0.035], [0.065, rig.neckY - 0.005]].map(([r, y]) => new THREE.Vector2(r, y));
      const cg = new THREE.LatheGeometry(cp, 40, Math.PI * 0.12, Math.PI * 1.76); cg.scale(1, 1, 0.8);
      const card = new THREE.Mesh(cg, cm); card.castShadow = card.receiveShadow = true;
      this.ink(this.U(card));
    }
    if (spec.hood) {                                         // hood rolled down behind the neck + drawstrings + pocket
      const hood = new THREE.Mesh(new THREE.TorusGeometry(0.085, 0.04, 12, 28), mats.shirt);
      hood.rotation.x = Math.PI / 2 - 0.35; hood.position.set(0, rig.neckY - 0.015, -0.035); hood.scale.set(1.15, 1, 1);
      hood.castShadow = hood.receiveShadow = true; this.ink(this.U(hood));
      const sm = cloth('#f4f4f4', 0.7);
      for (const sx of [-1, 1]) {
        const s = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.11, 8), sm);
        s.position.set(sx * 0.03, rig.shY - 0.06, 0.11); s.rotation.x = -0.18; s.castShadow = true; this.U(s);
      }
      const pocket = new THREE.Mesh(new RoundedBoxGeometry(0.17, 0.065, 0.02, 2, 0.01), cloth('#2a62c2'));
      pocket.position.set(0, rig.hipY + 0.07, 0.113); pocket.rotation.x = -0.12; pocket.castShadow = true; this.ink(this.U(pocket));
    }
    if (spec.collar) {
      const c = new THREE.Mesh(new THREE.TorusGeometry(0.068, 0.017, 8, 24, Math.PI * 1.6), cloth(spec.collar, 0.75));
      c.rotation.x = Math.PI / 2 - 0.25; c.rotation.z = Math.PI * 0.7; c.position.set(0, rig.neckY - 0.01, 0.0);
      c.castShadow = true; this.ink(this.U(c));
      const btn = new THREE.Mesh(new THREE.SphereGeometry(0.008, 8, 6), cloth('#e8e8e0'));
      btn.position.set(0, rig.shY - 0.07, 0.128); this.U(btn);
    }
    if (spec.pearls) {
      const pm = new THREE.MeshStandardMaterial({ color: 0xf6f1ea, roughness: 0.25, metalness: 0.05, emissive: 0xf6f1ea, emissiveIntensity: 0.15 });
      for (let i = 0; i < 17; i++) {
        const a = -Math.PI / 2 + (i - 8) * 0.12;
        const p = new THREE.Mesh(new THREE.SphereGeometry(0.0115, 10, 8), pm);
        p.position.set(Math.cos(a) * 0.082, rig.neckY - 0.045 - Math.cos((i - 8) * 0.19) * 0.03 + 0.03, -Math.sin(a) * 0.082 * 0.95 + 0.012);
        p.castShadow = true; this.U(p);
      }
    }
    if (spec.bag) {                                          // mail satchel on the left hip + strap across the chest
      const bm = cloth(spec.bag, 0.75);
      const bag = new THREE.Mesh(new RoundedBoxGeometry(0.3, 0.24, 0.1, 3, 0.025), bm);
      bag.position.set(0.2, rig.hipY + 0.02, 0.02); bag.rotation.y = 0.25; bag.castShadow = bag.receiveShadow = true;
      this.ink(this.U(bag));
      const flap = new THREE.Mesh(new RoundedBoxGeometry(0.31, 0.12, 0.02, 2, 0.008), cloth('#5e3e25', 0.7));
      flap.position.set(0.212, rig.hipY + 0.09, 0.075); flap.rotation.y = 0.25; flap.castShadow = true; this.U(flap);
    }
    // neck
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.04, 0.08, 14), mats.head);
    neck.position.y = rig.neckY + 0.015; neck.castShadow = true; this.U(neck);

    // head
    this.head = new THREE.Group(); this.head.position.y = rig.headY;
    this.U(this.head);
    this.canvas = document.createElement('canvas'); this.canvas.width = FW; this.canvas.height = FH;
    this.faceTex = new THREE.CanvasTexture(this.canvas);
    this.faceTex.colorSpace = THREE.SRGBColorSpace; this.faceTex.anisotropy = 8;
    const hm = mats.head; hm.map = this.faceTex; hm.emissiveMap = this.faceTex;
    const headMesh = new THREE.Mesh(new THREE.SphereGeometry(rig.R, 64, 48), hm);
    headMesh.castShadow = headMesh.receiveShadow = true; this.head.add(headMesh); this.ink(headMesh);
    if (spec.hair === 'strands') {
      const { locks, cap } = strandHair(rig.R, spec.hairColor, spec.hairOpts || {});
      this.head.add(cap); this.head.add(locks); this.ink(locks); locks.userData.inkScale = spec.outline?.hair_scale ?? 0.42;
    } else if (spec.hair) for (const h of hairMeshes(spec.hair, rig.R, spec.hairColor)) { this.head.add(h); this.ink(h); }
    if (spec.hair === 'cap') {                           // postal cap: tall soft crown, front panel, button, curved brim
      const cm = cloth(spec.capColor, 0.7); const R = rig.R;
      const crown = new THREE.Mesh(new THREE.SphereGeometry(R * 1.06, 40, 20, 0, Math.PI * 2, 0, 1.25), cm);
      crown.scale.set(1.02, 1.12, 1.02); crown.position.y = R * 0.06; crown.rotation.x = -0.12; crown.castShadow = true; this.head.add(crown); this.ink(crown);
      const band = new THREE.Mesh(new THREE.CylinderGeometry(R * 1.015, R * 1.03, R * 0.16, 40, 1, true), cloth('#1b2a4a', 0.7)); band.position.y = R * 0.3; band.rotation.x = -0.12; this.head.add(band);
      const btn = new THREE.Mesh(new THREE.SphereGeometry(R * 0.09, 12, 8), cm); btn.position.set(0, R * 1.22, -R * 0.12); this.head.add(btn);
      const brimShape = new THREE.Shape(); brimShape.absellipse(0, 0, R * 0.72, R * 0.55, 0, Math.PI, false); brimShape.lineTo(-R * 0.72, 0);
      const bg = new THREE.ExtrudeGeometry(brimShape, { depth: R * 0.05, bevelEnabled: true, bevelThickness: R * 0.02, bevelSize: R * 0.02, bevelSegments: 2 });
      bg.rotateX(Math.PI / 2); const brim = new THREE.Mesh(bg, cm); brim.position.set(0, R * 0.32, R * 0.8); brim.rotation.x = 0.28; brim.castShadow = true; this.head.add(brim); this.ink(brim);
      const badge = new THREE.Mesh(new THREE.CircleGeometry(R * 0.13, 24), new THREE.MeshStandardMaterial({ color: 0xf2d27a, roughness: 0.3, metalness: 0.8 }));
      badge.position.set(0, R * 0.62, R * 0.97); badge.rotation.x = -0.45; this.head.add(badge);
    }
    if (spec.glasses) {
      const gm = new THREE.MeshStandardMaterial({ color: new THREE.Color(spec.glasses), roughness: 0.35, metalness: 0.6 });
      const R = rig.R;
      for (const sx of [-1, 1]) {
        const lon = sx * 19.5 * Math.PI / 180, lat = 4 * Math.PI / 180;
        const rim = new THREE.Mesh(new THREE.TorusGeometry(R * 0.25, R * 0.02, 8, 36), gm);
        rim.position.set(Math.sin(lon) * Math.cos(lat) * R * 1.07, Math.sin(lat) * R * 1.07, Math.cos(lon) * Math.cos(lat) * R * 1.07);
        rim.lookAt(rim.position.clone().multiplyScalar(2)); this.head.add(rim);
        const lo = (19.5 + 14.5) * Math.PI / 180;
        const a = V(Math.sin(lo) * R * 1.05, Math.sin(lat) * R * 1.05, Math.cos(lo) * R * 1.05);
        const b = V(sx * R * 1.01, Math.sin(lat) * R * 0.9, -R * 0.05); a.x *= sx;
        this.head.add(rod(a, b, R * 0.014, gm));
      }
      const bridge = new THREE.Mesh(new THREE.TorusGeometry(R * 0.06, R * 0.014, 6, 12, Math.PI), gm);
      bridge.position.set(0, Math.sin(4 * Math.PI / 180) * R * 1.02 + R * 0.01, R * 1.035); this.head.add(bridge);
    }
    if (spec.earrings) {
      const em = new THREE.MeshStandardMaterial({ color: new THREE.Color(spec.earrings), roughness: 0.3, metalness: 0.8 });
      for (const sx of [-1, 1]) { const e = new THREE.Mesh(new THREE.SphereGeometry(rig.R * 0.06, 10, 8), em); e.position.set(sx * rig.R * 0.99, -rig.R * 0.28, 0.0); this.head.add(e); }
    }
    this.limbs = new THREE.Group(); this.root.add(this.limbs);   // rebuilt by pose()
  }

  // pose: { lean, turn, headYaw, headPitch, armR:{hand:[x,y,z], pole:[...], shape, palm:[...]}, armL, legR:{foot,pole}, legL, prop }
  pose(p = {}) {
    const { rig, spec, mats } = this;
    this.upper.rotation.set(p.lean ?? 0, p.twist ?? 0, p.tilt ?? 0);
    this.head.rotation.set(p.headPitch ?? 0, p.headYaw ?? 0, p.headRoll ?? 0, 'YXZ');
    for (const c of [...this.limbs.children]) { this.limbs.remove(c); c.traverse(o => o.geometry?.dispose?.()); }
    this.limbs.clear();
    this.upper.updateMatrixWorld(true); this.root.updateMatrixWorld(true);
    const upperM = new THREE.Matrix4().copy(this.upper.matrix);          // upper -> root
    const k = (rig.arm[0] + rig.arm[1]) / 0.52;
    this.handWorld = {};
    for (const side of [-1, 1]) {
      const key = side < 0 ? 'armR' : 'armL';
      const a = p[key] || {};
      const S = V(side * rig.shX, rig.shY - 0.035, -0.005);                // in root coords (before lean)
      const def = { hand: [side * (rig.shX + 0.045), rig.shY - (rig.arm[0] + rig.arm[1]) * 0.9, 0.04], pole: [side * 0.3, rig.shY - 0.25, -0.35], shape: 'relax', palm: [-side, 0, 0.2] };
      const hand = V(...(a.hand || def.hand)), pole = V(...(a.pole || def.pole));
      // targets are given in the upper-body frame (they lean with the body); convert all to root frame
      const toRoot = v => v.clone().sub(V(0, rig.hipY, 0)).applyMatrix4(upperM);
      const S2 = toRoot(S), T2 = toRoot(hand), P2 = toRoot(pole);
      const { E, W } = ik2(S2, T2, rig.arm[0], rig.arm[1], P2);
      const sleeve = new THREE.Mesh(limbGeo(S2, E, W, rig.sleeve), mats.shirt);
      sleeve.castShadow = sleeve.receiveShadow = true; this.limbs.add(sleeve); this.ink(sleeve);
      const shoulderBall = new THREE.Mesh(new THREE.SphereGeometry(rig.sleeve * 1.02, 16, 12), mats.shirt);
      shoulderBall.position.copy(S2); shoulderBall.castShadow = true; this.limbs.add(shoulderBall);
      const fwd = W.clone().sub(E).normalize();
      const cuff = new THREE.Mesh(new THREE.CylinderGeometry(rig.sleeve * 1.12, rig.sleeve * 1.12, 0.035, 16, 1, false), cloth(spec.cuff || spec.shirt, 0.9));
      cuff.position.copy(W).add(fwd.clone().multiplyScalar(-0.012));
      cuff.quaternion.setFromUnitVectors(V(0, 1, 0), fwd); cuff.castShadow = true; this.limbs.add(cuff); this.ink(cuff);
      const palmDir = V(...(a.palm || def.palm)).applyMatrix4(new THREE.Matrix4().extractRotation(upperM));
      const fingerDir = a.fingers ? V(...a.fingers).applyMatrix4(new THREE.Matrix4().extractRotation(upperM)).normalize() : fwd;
      const hb = handBasis(fingerDir, palmDir, side);
      const glove = gloveGroup(a.shape || def.shape, rig.hand * 1.05, mats.glove);
      glove.position.copy(W).add(fwd.clone().multiplyScalar(0.0));
      glove.quaternion.copy(hb.q);
      // thumb side: built on +z; flip for the hand whose thumb lies on -z of the basis
      if (hb.T.dot(new THREE.Vector3(0, 0, 1).applyQuaternion(hb.q)) < 0) glove.scale.z = -1;
      this.limbs.add(glove); this.ink(glove); glove.traverse(o => { if (o.isMesh) o.userData.inkScale = spec.outline?.glove_scale ?? 0.6; });
      glove.updateMatrixWorld(true);
      this.handWorld[side < 0 ? 'R' : 'L'] = { W: W.clone(), fwd: fingerDir.clone(), palm: palmDir.clone() };
    }
    // legs
    for (const side of [-1, 1]) {
      const key = side < 0 ? 'legR' : 'legL';
      const l = p[key] || {};
      const H = V(side * rig.hipX, rig.hipY - 0.04, 0);
      const foot = V(...(l.foot || [side * (rig.hipX + 0.02), 0.075, 0.0]));
      const pole = V(...(l.pole || [side * rig.hipX, rig.hipY * 0.5, 0.6]));
      const { E, W } = ik2(H, foot, rig.leg[0], rig.leg[1], pole);
      const dressed = spec.cut === 'dress';
      const legMat = dressed ? mats.legs : mats.pants;
      const tube = new THREE.Mesh(limbGeo(H, E, W, dressed ? rig.legR * 0.9 : rig.legR), legMat);
      tube.castShadow = tube.receiveShadow = true; this.limbs.add(tube); this.ink(tube);
      const shoe = new THREE.Mesh(new RoundedBoxGeometry(0.1 * rig.hand, 0.075, 0.19 * rig.hand, 3, 0.035), mats.shoes);
      shoe.position.set(W.x, W.y - 0.0375, W.z + 0.04 * rig.hand); shoe.rotation.y = l.yaw ?? side * -0.08;
      shoe.castShadow = shoe.receiveShadow = true; this.limbs.add(shoe); this.ink(shoe);
      if (spec.sole) {
        const so = new THREE.Mesh(new RoundedBoxGeometry(0.104 * rig.hand, 0.02, 0.194 * rig.hand, 2, 0.008), cloth(spec.sole, 0.6));
        so.position.set(W.x, W.y - 0.065, W.z + 0.04 * rig.hand); so.rotation.y = shoe.rotation.y; this.limbs.add(so);
      }
    }
    if (p.prop === 'phone') this.addPhone(p.phoneOffset);
  }

  addPhone(off = [0, 0.02, 0.02]) {
    const R = this.handWorld.R, L = this.handWorld.L;
    const mid = R.W.clone().add(L.W).multiplyScalar(0.5);
    const g = new THREE.Group();
    const body = new THREE.Mesh(new RoundedBoxGeometry(0.085, 0.165, 0.012, 3, 0.006), new THREE.MeshStandardMaterial({ color: 0x23242a, roughness: 0.35, metalness: 0.5 }));
    body.castShadow = true; g.add(body); this.ink(body);
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.075, 0.15), new THREE.MeshStandardMaterial({ color: 0x0c0c12, roughness: 0.1, emissive: 0x6c7cff, emissiveIntensity: 0.6 }));
    screen.position.z = 0.0065; g.add(screen);
    g.position.copy(mid).add(V(...off));
    // screen faces the head
    const headPos = V(0, this.rig.headY, 0.05);
    g.lookAt(this.root.localToWorld(headPos.clone()));
    this.limbs.add(g);
  }

  // face state; redraws the canvas only when something changed
  setFace({ expr, mouth, blink, gaze } = {}) {
    const st = { ...(EXPR[expr || this.state.expr] || EXPR.neutral), blink: !!blink };
    const key = [expr, mouth, blink, gaze?.join(',')].join('|');
    if (key === this.faceKey) return;
    this.faceKey = key;
    drawFace(this.canvas, this.spec.face || {}, st, mouth, gaze);
    this.faceTex.needsUpdate = true;
  }
}

export { TALK };
