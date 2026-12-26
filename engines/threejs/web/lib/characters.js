// STIICK stick-figure cast, built from code (no external assets): white sphere heads with a drawn TOI-style face,
// cloth-tube sleeves and trousers, 4-digit white gloves, solid hair shapes, an indigo inverted-hull outline.
// Heads and gloves are bright white but lit (PBR + small emissive floor + fresnel rim), so they shade with the scene
// and never read as flat 255 white. Characters cast and receive shadows. Poses are hand/foot targets solved with
// analytic two-bone IK, so the same rig serves stills and animation. No idle sway: nothing moves unless a pose says so.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { addRim } from './look.js';
import { drawFace, EXPR, TALK, FW, FH } from './face.js';
import { tex as KT } from './stylize.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

// ---------- rigs (metres; character faces +Z, its left hand is +X) ----------
const RIGS = {
  boy:     { R: 0.205, headY: 0.975, neckY: 0.76, shY: 0.715, shX: 0.125, hipY: 0.43, hipX: 0.068, arm: [0.185, 0.175], leg: [0.21, 0.20], sleeve: 0.046, legR: 0.052, hand: 0.82 },
  man:     { R: 0.215, headY: 1.455, neckY: 1.215, shY: 1.17, shX: 0.165, hipY: 0.80, hipX: 0.085, arm: [0.27, 0.25], leg: [0.39, 0.37], sleeve: 0.052, legR: 0.062, hand: 1.0 },
  woman:   { R: 0.21, headY: 1.41, neckY: 1.18, shY: 1.135, shX: 0.15, hipY: 0.78, hipX: 0.08, arm: [0.26, 0.24], leg: [0.38, 0.36], sleeve: 0.047, legR: 0.05, hand: 0.93 },
  grandma: { R: 0.212, headY: 1.36, neckY: 1.13, shY: 1.09, shX: 0.155, hipY: 0.74, hipX: 0.085, arm: [0.25, 0.23], leg: [0.36, 0.34], sleeve: 0.05, legR: 0.045, hand: 0.93 },
};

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

// ---------- cast specs (US cast for the us-test story) ----------
export const CAST = {
  Max:     { rig: 'boy', shirt: '#2f6fd6', pants: '#2b3a55', shoes: '#f2f2f2', sole: '#d33a2c', hair: null, hood: true,
             face: { browW: 5.0 } },
  Dad:     { rig: 'man', shirt: '#3f7d4e', pants: '#5b4a3a', shoes: '#3a2a20', hair: 'short', hairColor: '#4a2f1c', collar: '#3f7d4e',
             face: { browW: 5.4, hairColor: '#4a2f1c' } },
  Grandma: { rig: 'grandma', cut: 'dress', shirt: '#7a4b9c', legs: '#c9b8a8', shoes: '#5a3c56', hair: 'bun', hairColor: '#c3c3cc', glasses: '#8a6a3a', pearls: true, cardigan: '#e9dcc6',
             face: { lashes: true, eyeshadow: '#a487d0', blush: 'rgba(240,160,185,0.85)', lips: '#c2507a', wrinkles: true, bags: true, browW: 4.0 } },
  Neighbor:{ rig: 'woman', cut: 'dress', hem: 0.55, shirt: '#e8513f', pattern: '#ffffff', legs: '#34477e', shoes: '#f4c542', hair: 'long', hairColor: '#8a4b23', earrings: '#f0c75a', cardigan: '#f6d77a',
             face: { lashes: true, blush: 'rgba(245,150,170,0.9)', lips: '#d8456a', browW: 4.0, browColor: '#5a2e14' } },
  Mailman: { rig: 'man', shirt: '#8fbbe8', pants: '#26385e', shoes: '#1d1d22', hair: 'cap', hairColor: '#3a2a22', capColor: '#26385e', bag: '#7a5232',
             face: { moustache: true, hairColor: '#3a2a22', browW: 5.2 } },
};

// ---------- materials ----------
export const LOOK = { headEmissive: 0.3, gloveEmissive: 0.3, rim: 0.7 };
function whiteMat(emissive) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.5, metalness: 0, emissive: 0xfbf8ff, emissiveIntensity: emissive });
  return addRim(m, LOOK.rim);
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
const HAND_SHAPES = {
  open:  { curl: [0.05, 0.05, 0.1], spread: 0.22, thumb: [0.6, 0.0, 0.75] },
  relax: { curl: [0.35, 0.4, 0.45], spread: 0.1, thumb: [0.55, -0.35, 0.55] },
  fist:  { curl: [1.0, 1.0, 1.0], spread: 0.0, thumb: [0.35, -0.55, 0.4] },
  peace: { curl: [0.0, 0.0, 1.0], spread: 0.32, thumb: [0.25, -0.7, 0.45] },
  point: { curl: [0.0, 1.0, 1.0], spread: 0.0, thumb: [0.3, -0.6, 0.45] },
  thumb: { curl: [1.0, 1.0, 1.0], spread: 0.0, thumb: [-0.15, 0.25, 0.97] },
  hold:  { curl: [0.55, 0.6, 0.65], spread: 0.05, thumb: [0.65, 0.35, 0.55] },
};
function gloveGroup(shape, scale, mat) {
  const sh = HAND_SHAPES[shape] || HAND_SHAPES.relax;
  const g = new THREE.Group();
  const s = scale;
  const palm = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 14), mat);
  palm.scale.set(0.05 * s, 0.026 * s, 0.05 * s); palm.position.set(0.045 * s, 0, 0);
  g.add(palm);
  const fr = 0.0175 * s, L1 = 0.036 * s, L2 = 0.03 * s;
  const capsule = (len) => { const c = new THREE.CapsuleGeometry(fr, len, 6, 12); c.rotateZ(-Math.PI / 2); c.translate(len / 2, 0, 0); return c; };
  const g1 = capsule(L1), g2 = capsule(L2);
  for (let i = 0; i < 3; i++) {
    const zOff = (0.024 - i * 0.024) * s;          // index (i=0) nearest the thumb (+T)
    const base = new THREE.Group(); base.position.set(0.085 * s, 0, zOff);
    base.rotation.y = -(1 - i) * sh.spread * 0.5;   // fan
    const c = sh.curl[i];
    const seg1 = new THREE.Mesh(g1, mat); seg1.rotation.z = -c * 1.45; base.add(seg1);
    const j = new THREE.Group(); j.position.set(L1, 0, 0); seg1.add(j);
    const seg2 = new THREE.Mesh(g2, mat); seg2.rotation.z = -c * 1.35; j.add(seg2);
    g.add(base);
  }
  const t = new THREE.Vector3(...sh.thumb).normalize();
  const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(fr * 1.05, 0.045 * s, 6, 12), mat);
  thumb.geometry.rotateZ(-Math.PI / 2); thumb.geometry.translate(0.0225 * s + fr, 0, 0);
  thumb.position.set(0.03 * s, -0.004 * s, 0.035 * s);
  thumb.quaternion.setFromUnitVectors(V(1, 0, 0), t);
  g.add(thumb);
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

// ---------- the character ----------
export class Character {
  constructor(name, spec, ctx) {
    this.name = name; this.spec = spec; this.ctx = ctx;
    const rig = this.rig = { ...RIGS[spec.rig], ...(spec.hem ? { hem: spec.hem } : {}) };
    this.root = new THREE.Group(); this.root.name = name;
    this.upper = new THREE.Group();                         // pivots at the hips (lean)
    this.upper.position.y = rig.hipY;
    this.root.add(this.upper);
    this.mats = {
      head: whiteMat(LOOK.headEmissive), glove: whiteMat(LOOK.gloveEmissive),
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
    for (const m of todo) {
      const h = new THREE.Mesh(m.geometry, inkMat); h.castShadow = false; h.receiveShadow = false; h.userData.isHull = true;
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
    if (spec.hair) for (const h of hairMeshes(spec.hair, rig.R, spec.hairColor)) { this.head.add(h); this.ink(h); }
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
      this.limbs.add(glove); this.ink(glove);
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
