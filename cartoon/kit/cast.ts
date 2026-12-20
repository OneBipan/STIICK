// STIICK cartoon kit: the cast of any short as lit flat cards in the 3D world.
// The machinery is the bridge short's cast.ts (mromidev/claude-animated-shorts templates/bridge/cast.ts, MIT), kept as
// is: the canvas pool, lit Actor cards (cardShade), unlit Fx cards, drawing tiers by distance, the sun-side crescent,
// blinks every 0.5-2.3 s plus one across every expression swap, reactions 2 f before their word, front/side views by
// walking direction, planted strides, tight contact shadows + day sun tails. The soldier/river/park crowds of the
// bridge are replaced by three generic kinds driven by the project file: actors, marching groups and standing crowds.
import * as THREE from "three";
import {
  Pen, bodyFront, bodySide, soldier, townsfolk, RIFLEMAN, OFFICER, KID, PARENT, SKINS, fxNote, fxBurst, fxSplash, fxPuff, fxStars, fxCreak, fxRing,
  fxShadow, fxContact, Outfit, Expr, FrontOpts, SideOpts,
} from "./toon";
import { NOINK } from "./ink";
import { cardShade, blobMaterial, CARD_K } from "./cardshade";
import { FPS } from "./story";
import { S, along, actAt, whereIs, clamp01, smooth, shown } from "./motion";
import type { Act, OutfitSpec } from "./spec";

// ---------------- canvas pool (upstream) ----------------
type Entry = { cv: HTMLCanvasElement; tex: THREE.CanvasTexture; w: number; h: number };
export type Req = { key: string; w: number; h: number; k: number; draw: (p: Pen) => void; tex?: THREE.CanvasTexture };
const makeEntry = (w: number, h: number): Entry => {
  const cv = document.createElement("canvas");
  cv.width = w; cv.height = h;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return { cv, tex, w, h };
};
export class Pool {
  private live = new Map<string, Entry>();
  private free: Entry[] = [];
  private reqs: Req[] = [];
  req(key: string, w: number, h: number, k: number, draw: (p: Pen) => void) {
    const r: Req = { key: `${w}x${h}|${key}`, w, h, k, draw };
    this.reqs.push(r);
    return r;
  }
  flush() {
    const want = new Map<string, Req[]>();
    for (const r of this.reqs) { const l = want.get(r.key); if (l) l.push(r); else want.set(r.key, [r]); }
    for (const [key, e] of this.live) if (!want.has(key)) { this.live.delete(key); this.free.push(e); }
    for (const [key, rs] of want) {
      let e = this.live.get(key);
      if (!e) {
        const r = rs[0], i = this.free.findIndex((x) => x.w === r.w && x.h === r.h);
        e = i >= 0 ? this.free.splice(i, 1)[0] : makeEntry(r.w, r.h);
        const g = e.cv.getContext("2d")!;
        g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, e.w, e.h); g.setTransform(r.k, 0, 0, r.k, 0, 0);
        r.draw(new Pen(g));
        e.tex.needsUpdate = true;
        this.live.set(key, e);
      }
      for (const r of rs) r.tex = e.tex;
    }
    this.reqs = [];
  }
}

// ---------------- sprite meshes (upstream) ----------------
const blank = (() => { const c = document.createElement("canvas"); c.width = c.height = 2; return new THREE.CanvasTexture(c); })();
export const SU = 0.00216; // metres per design unit: 1000 units = 2.16 m
const BODY = (() => { const g = new THREE.PlaneGeometry(600 * SU, 1000 * SU); g.translate(0, (975 - 500) * SU, 0); return g; })();
const CARD = new THREE.PlaneGeometry(1, 1);
export class Actor {
  mesh: THREE.Mesh; mat: THREE.MeshLambertMaterial; dmat: THREE.MeshDepthMaterial; r: Req | null = null;
  constructor(parent: THREE.Object3D, geo: THREE.BufferGeometry = BODY) {
    this.mat = cardShade(new THREE.MeshLambertMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide }));
    this.mat.alphaToCoverage = false;
    this.dmat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: blank, alphaTest: 0.5, side: THREE.DoubleSide });
    this.mesh = new THREE.Mesh(geo, this.mat);
    this.mesh.customDepthMaterial = this.dmat;
    this.mesh.onBeforeRender = (r) => { const rt = r.getRenderTarget(); CARD_K.uPx.value = (rt ? rt.height : r.domElement.height) / 1920; };
    this.mesh.castShadow = false; this.mesh.receiveShadow = true; this.mesh.visible = false;
    this.mesh.rotation.order = "YXZ"; this.mesh.renderOrder = 1; this.mesh.layers.set(NOINK);
    parent.add(this.mesh);
  }
  bind() { const t = this.r?.tex; if (t) { this.mat.map = t; this.dmat.map = t; } }
}
export class Fx {
  mesh: THREE.Mesh; mat: THREE.MeshBasicMaterial; soft: THREE.MeshBasicMaterial; blob: THREE.MeshBasicMaterial; r: Req | null = null;
  constructor(parent: THREE.Object3D) {
    this.mat = new THREE.MeshBasicMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide });
    this.mat.alphaToCoverage = false;
    this.soft = new THREE.MeshBasicMaterial({ map: blank, transparent: true, depthWrite: false, side: THREE.DoubleSide });
    this.blob = blobMaterial(blank);
    this.mesh = new THREE.Mesh(CARD, this.mat);
    this.mesh.visible = false; this.mesh.layers.set(NOINK);
    parent.add(this.mesh);
  }
  use(soft: boolean) { this.mesh.material = soft ? this.soft : this.mat; }
  bind() {
    const t = this.r?.tex;
    if (!t) return;
    if (this.r!.key.includes("|blob|")) {
      if (t.generateMipmaps) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; t.needsUpdate = true; }
      this.blob.map = t; this.mesh.material = this.blob; this.mesh.renderOrder = 0.5;
    }
    else { this.mat.map = t; this.soft.map = t; this.mesh.renderOrder = 0; }
  }
}

// ---------------- placements ----------------
export type Place = {
  key: string; draw: (p: Pen) => void; x: number; y: number; z: number;
  scale?: number; mirror?: boolean; yaw?: number; roll?: number; size?: [number, number, number];
};
export type FxPlace = { key: string; cw: number; ch: number; draw: (p: Pen) => void; x: number; y: number; z: number; w: number; h: number; flat?: boolean; rot?: number; soft?: boolean };
export type CamInfo = { pos: THREE.Vector3; right: THREE.Vector3; sun: THREE.Vector3 };
export type Stage = { places: Place[]; fx: FxPlace[] };

const hh = (i: number, s = 0) => { const v = Math.sin(i * 127.1 + s * 311.7) * 43758.5453; return v - Math.floor(v); };
const q = (v: number, n = 120) => Math.round(v * n) / n;
const seedOf = (i: number) => ((i * 5 + 3) % 7) + 1;
const tier = (d: number): [number, number, number] =>
  d < 3.2 ? [1800, 3000, 3.0] : d < 6.5 ? [1080, 1800, 1.8] : d < 16 ? [480, 800, 0.8] : [240, 400, 0.4];
const SUN = new THREE.Vector3(0.5, 0.75, -0.4).normalize();
const tmp = new THREE.Vector3();
let LNAME: "day" | "golden" = "day";
const light2D = (cam: CamInfo, mirror: boolean) => {
  const sx = SUN.dot(cam.right) * (mirror ? -1 : 1), sy = -SUN.y;
  return Math.round(Math.atan2(sy, sx) / (Math.PI / 4)) * (Math.PI / 4);
};
const viewOf = (cam: CamInfo, x: number, z: number, dx: number, dz: number) => {
  const tx = cam.pos.x - x, tz = cam.pos.z - z, tl = Math.hypot(tx, tz) || 1;
  const c = (tx * dx + tz * dz) / tl;
  return { side: c < 0.57, mirror: dx * cam.right.x + dz * cam.right.z < 0, fs: Math.round(Math.sqrt(Math.max(0, 1 - c * c)) * 20) / 20 };
};
const LEAD = 2 / FPS;
const LID = [0.5, 1, 1, 0.5];
const lidAt = (t: number, i: number, swaps: number[] = []) => {
  const f = Math.round(t * FPS);
  for (const ts of swaps) { const k = f - Math.round((ts - LEAD) * FPS) + 1; if (k >= 0 && k < 4) return LID[k]; }
  let s = Math.round(-60 * hh(i, 9));
  for (let n = 0; s <= f && n < 400; n++) {
    const k = f - s;
    if (k >= 0 && k < 4) return LID[k];
    s += Math.round(15 + 54 * hh(i * 31 + n, 13));
  }
  return 0;
};
const fkey = (o: object) => JSON.stringify(o, (_k, v) => (typeof v === "number" ? q(v) : v));
type Who = { i: number; o: Outfit; okey: string };
const person = (cam: CamInfo, who: Who, x: number, y: number, z: number, view: { side: boolean; mirror: boolean }, fo: FrontOpts, so: SideOpts, scale = 1): Place => {
  const d = cam.pos.distanceTo(tmp.set(x, y + 1.2, z)) / scale;
  const [w, h, k] = tier(d);
  const mirror = view.side && view.mirror, light = light2D(cam, mirror), seed = seedOf(who.i);
  const f2: FrontOpts = { ...fo, light, seed }, s2: SideOpts = { ...so, light, seed };
  const key = view.side ? `S|${who.okey}|${fkey(s2)}` : `F|${who.okey}|${fkey(f2)}`;
  return { key, x, y, z, scale, mirror, draw: (p) => (view.side ? bodySide(p, who.o, s2) : bodyFront(p, who.o, f2)), size: [w, h, k] };
};
const CONTACT: Record<"day" | "golden", [number, number, number]> = { day: [0.2, 0.21, 0.33], golden: [0.24, 0.2, 0.33] };
const TAIL: [number, number, number] = [0.42, 0.44, 0.62];
const toSrgb = (v: number) => { const c = clamp01(v); return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055; };
const hexOf = (c: [number, number, number], k: number) => "#" + c.map((v) => Math.round(255 * toSrgb(1 - (1 - v) * k)).toString(16).padStart(2, "0")).join("");
const blob = (out: Stage, x: number, y: number, z: number, sc = 1, k = 1) => {
  const hl = Math.hypot(SUN.x, SUN.z) || 1, ox = -SUN.x / hl, oz = -SUN.z / hl, rot = Math.atan2(-ox, -oz);
  if (LNAME === "day") {
    const el = Math.asin(Math.min(0.99, Math.max(0.1, SUN.y)));
    const len = Math.min(2.4, Math.max(0.5, 1.6 / Math.tan(el))) * sc, h = len + 0.55 * sc, c = 0.3 * h;
    const tc = hexOf(TAIL, k);
    out.fx.push({ key: `blob|shadow|${tc}`, cw: 128, ch: 256, draw: (p) => fxShadow(p, tc), x: x + ox * c, y: y + 0.018, z: z + oz * c, w: 0.72 * sc, h, flat: true, rot });
  }
  const cc = hexOf(CONTACT[LNAME], k);
  out.fx.push({ key: `blob|contact|${cc}`, cw: 128, ch: 128, draw: (p) => fxContact(p, cc), x: x + ox * 0.03 * sc, y: y + 0.022, z: z + oz * 0.03 * sc, w: 0.52 * sc, h: 0.4 * sc, flat: true, rot });
};

// ---------------- outfits ----------------
const PRESET: Record<string, (v: number) => Outfit> = {
  soldier: (v) => soldier(v), rifleman: () => ({ ...RIFLEMAN }), officer: () => ({ ...OFFICER }), kid: () => ({ ...KID }), parent: () => ({ ...PARENT }),
  townsfolk: (v) => townsfolk(v),
};
/** "townsfolk:3" | "kid" | { base: "townsfolk:1", jacket: "#...", hat: "cap", cap: "#..." , skin: 2 } */
export const outfitOf = (s: OutfitSpec): Outfit => {
  const one = (name: string) => { const [n, v] = name.split(":"); return (PRESET[n] ?? PRESET.townsfolk)(Number(v) || 0); };
  if (typeof s === "string") return one(s);
  const { base, ...rest } = s as { base?: string } & Record<string, unknown>;
  const o: Outfit = { ...(base ? one(base) : { jacket: "#3f6fb5", pants: "#3b3f52", boots: "#4a3426", skin: SKINS[0] }), ...(rest as Partial<Outfit>) };
  if (typeof (rest as { skin?: unknown }).skin === "number") o.skin = SKINS[(rest as { skin: number }).skin % SKINS.length];
  return o;
};

// ---------------- generic cast ----------------
const visibleIn = (shots: number[] | undefined, show: unknown, id: number, t: number) => (!shots || shots.includes(id)) && shown(show, t);
/** 0 = hammer up .. 1 = struck: 4 f wind-up, held ~7 f at the top, a 1-frame strike on the word (upstream hammerK) */
const hammerK = (t: number, hits: number[]) => {
  let k = 1;
  for (const th of hits) {
    const n = (t - th) * FPS;
    if (n >= -11 && n < -7) k = Math.min(k, 1 - smooth((n + 11) / 4));
    else if (n >= -7 && n < 0) k = 0;
  }
  return k;
};
const swapsOf = (acts: Act[] | undefined) => (acts ?? []).filter((a) => a.expr !== undefined).map((a) => a.t + LEAD);
const exprOf = (e: string | undefined): Expr => (e ?? "neutral") as Expr;
const waveOf = (w: boolean | number | undefined, t: number, i: number) => (w === undefined || w === false ? undefined : typeof w === "number" ? w : q(Math.sin(t * 9 + i * 1.3), 30));

const OUT_A = (S.cast.actors ?? []).map((a, i) => ({ a, i: 300 + i, o: outfitOf(a.outfit), swaps: swapsOf(a.acts) }));
const OUT_G = (S.cast.groups ?? []).map((g, gi) => ({ g, gi, os: g.outfits.map(outfitOf) }));
const OUT_C = (S.cast.crowds ?? []).map((c, ci) => {
  const r = (k: number, s: number) => hh(ci * 977 + k, s + (c.seed ?? 0));
  const spots: [number, number][] = [];
  for (let k = 0, tries = 0; spots.length < c.count && tries < c.count * 40; tries++, k++) {
    let x: number, z: number;
    if (c.ring) { const [cx, cz, r0, r1] = c.ring, a = r(k, 1) * Math.PI * 2, d = r0 + (r1 - r0) * r(k, 2); x = cx + Math.cos(a) * d; z = cz + Math.sin(a) * d; }
    else { const [x0, z0, x1, z1] = c.area ?? [-5, -5, 5, 5]; x = x0 + (x1 - x0) * r(k, 1); z = z0 + (z1 - z0) * r(k, 2); }
    if ((c.avoid ?? []).some(([ax, az, ar]) => Math.hypot(x - ax, z - az) < ar)) continue;
    if (spots.some(([sx, sz]) => Math.hypot(x - sx, z - sz) < 0.75)) continue;
    spots.push([x, z]);
  }
  return { c, ci, spots, os: c.outfits.map(outfitOf) };
});

const actors = (id: number, t: number, cam: CamInfo, out: Stage) => {
  for (const { a, i, o, swaps } of OUT_A) {
    if (!visibleIn(a.shots, a.show, id, t)) continue;
    const st = actAt(a.acts, t + LEAD), p = along(a.x, a.z, a.y ?? 0, a.moves, a.yaw, t), sc = a.scale ?? (o.build === "kid" ? 0.72 : 1);
    const walking = p.moving && st.mode !== "sit" && st.mode !== "fall";
    const mode = walking ? p.mode : st.mode === "stroll" || st.mode === "march" ? "stand" : st.mode ?? "stand";
    const step = p.mode === "march" ? 0.8 : 0.7, phase = walking ? q((p.dist / (2 * step)) % 1, 120) : 0;
    const expr = exprOf(st.expr), blink = expr !== "whistle" ? lidAt(t, i, swaps) : 0;
    const hop = st.hop ? Math.max(0, Math.sin(t * 7 + i)) * st.hop : 0;
    let dx = p.dx, dz = p.dz;
    if (st.yaw !== undefined) { dx = Math.sin((st.yaw * Math.PI) / 180); dz = Math.cos((st.yaw * Math.PI) / 180); }
    const view = walking || st.side ? viewOf(cam, p.x, p.z, dx, dz) : { side: false, mirror: false, fs: 1 };
    const prop = st.prop === "hammer" ? (["hammer", q(hammerK(t, a.hits ?? []), 30)] as ["hammer", number]) : (st.prop ?? null);
    const fo: FrontOpts = { phase, expr, mode: mode as FrontOpts["mode"], look: st.look ?? 0, blink, prop, tilt: st.tilt ?? 0, wave: waveOf(st.wave, t, i), facing: st.facing ?? 0, lift: 60 };
    const so: SideOpts = { phase, expr, mode: walking ? "march" : "stand", blink, stomp: p.mode === "march" ? 1 : 0.55, stride: (p.mode === "march" ? 1 : 0.875) * view.fs };
    out.places.push(person(cam, { i, o, okey: `a${i}` }, p.x, p.y + hop, p.z, mode === "fall" || mode === "sit" ? { side: false, mirror: false } : view, fo, so, sc));
    if (mode !== "fall") blob(out, p.x, p.y, p.z, sc * (mode === "sit" ? 1.05 : 1), hop > 0 ? 0.6 : 1);
    for (const th of a.hits ?? []) if (t >= th && t < th + 5 / FPS) {
      const u = (t - th) / (5 / FPS);
      out.fx.push({ key: `burst${q(u, 30)}`, cw: 500, ch: 500, draw: (pp) => fxBurst(pp, q(u, 30)), x: p.x + cam.right.x * 0.55 * sc, y: p.y + 1.45 * sc, z: p.z + cam.right.z * 0.55 * sc, w: 0.9 * sc, h: 0.9 * sc });
    }
  }
};

const groups = (id: number, t: number, cam: CamInfo, out: Stage) => {
  for (const { g, gi, os } of OUT_G) {
    if (!visibleIn(g.shots, g.show, id, t)) continue;
    const p = along(g.x, g.z, g.y ?? 0, g.moves, g.dir, t), st = actAt(g.acts, t + LEAD), gap = g.gap ?? 1.3, sp = g.spacing ?? 1.1;
    const march = g.march ?? true, walking = p.moving, step = march ? 0.8 : 0.7, phase = walking ? q((p.dist / (2 * step)) % 1, 120) : 0;
    const rx = p.dz, rz = -p.dx; // file axis (right of the heading)
    const n = g.rows * g.files;
    for (let k = 0; k < n; k++) {
      const row = Math.floor(k / g.files), file = k % g.files, i = gi * 1000 + k;
      const off = (file - (g.files - 1) / 2) * sp + (hh(i) - 0.5) * 0.08, back = row * gap + (hh(i, 2) - 0.5) * 0.1;
      const x = p.x + rx * off - p.dx * back, z = p.z + rz * off - p.dz * back;
      const o = os[(k * 7 + (k >> 2)) % os.length], okey = `g${gi}_${(k * 7 + (k >> 2)) % os.length}`;
      const ex = st.expr ?? (g.exprs ? g.exprs[k % g.exprs.length] : "grin");
      const mode = walking ? (march ? "march" : "stroll") : (st.mode ?? "stand");
      const expr = exprOf(ex), blink = expr !== "whistle" ? lidAt(t, i, swapsOf(g.acts)) : 0;
      const view = walking ? viewOf(cam, x, z, p.dx, p.dz) : { side: false, mirror: false, fs: 1 };
      const fo: FrontOpts = { phase, expr, mode: mode as FrontOpts["mode"], look: st.look ?? 0, blink, lift: 60, wave: waveOf(st.wave, t, i) };
      const so: SideOpts = { phase, expr, mode: walking ? "march" : "stand", blink, stomp: march ? 1 : 0.55, stride: (march ? 1 : 0.875) * view.fs };
      out.places.push(person(cam, { i, o, okey }, x, p.y, z, mode === "sit" || mode === "fall" ? { side: false, mirror: false } : view, fo, so));
      if (mode !== "fall") blob(out, x, p.y, z);
    }
  }
};

const crowds = (id: number, t: number, cam: CamInfo, out: Stage) => {
  for (const { c, ci, spots, os } of OUT_C) {
    if (!visibleIn(c.shots, c.show, id, t)) continue;
    const on = (c.cheer ?? []).some(([a, b]) => t >= a - LEAD && t < b);
    const exprs = (c.exprs ?? ["smile", "grin", "laugh", "smile_closed"]) as Expr[];
    spots.forEach(([x, z], k) => {
      const i = 2000 + ci * 100 + k, kid = !!c.kidEvery && k % c.kidEvery === c.kidEvery - 1;
      const o = kid ? KID : os[k % os.length], sc = kid ? 0.72 : 1, hop = kid && on ? Math.max(0, Math.sin(t * 7 + i)) * 0.18 : 0;
      const fo: FrontOpts = { mode: "stand", expr: exprs[k % exprs.length], wave: k % 3 === 2 || !on ? undefined : q(Math.sin(t * 9 + i * 1.3), 30), blink: lidAt(t, i) };
      const y = c.y ?? 0;
      out.places.push(person(cam, { i, o, okey: kid ? "kid" : `c${ci}_${k % os.length}` }, x, y + hop, z, { side: false, mirror: false }, fo, {}, sc));
      blob(out, x, y, z, sc, hop > 0 ? 0.6 : 1);
    });
  }
};

// ---------------- effects ----------------
const effects = (id: number, t: number, cam: CamInfo, out: Stage) => {
  for (const e of S.fx) {
    if (e.shots && !e.shots.includes(id)) continue;
    const dur = e.dur ?? 0.5, end = e.until ?? (e.loop ? e.t + dur : e.t + dur);
    if (t < e.t || t >= end) continue;
    const u = e.loop ? q(((t - e.t) % e.loop) / e.loop, 30) : q((t - e.t) / dur, 30);
    let [x, y, z] = e.pos ?? [0, 0, 0];
    if (e.actor) { const w = whereIs(e.actor, t); x += w[0]; y += w[1] + (e.dy ?? 0); z += w[2]; }
    const s = e.size ?? 1;
    switch (e.kind) {
      case "burst": out.fx.push({ key: `burst${u}`, cw: 500, ch: 500, draw: (p) => fxBurst(p, u, e.col), x, y, z, w: s, h: s, rot: e.rot }); break;
      case "splash": out.fx.push({ key: `splash${u}`, cw: 800, ch: 800, draw: (p) => fxSplash(p, u), x, y, z, w: s, h: s }); break;
      case "puff": out.fx.push({ key: `puff${u}`, cw: 400, ch: 400, draw: (p) => fxPuff(p, u), x, y, z, w: s, h: s, soft: false }); break;
      case "stars": out.fx.push({ key: `stars${u}`, cw: 420, ch: 210, draw: (p) => fxStars(p, u), x, y, z, w: s, h: s / 2 }); break;
      case "ring": out.fx.push({ key: `ring${u}`, cw: 600, ch: 600, draw: (p) => fxRing(p, u), x, y: y + 0.03, z, w: s, h: s, flat: true }); break;
      case "creak": out.fx.push({ key: `creak${u}`, cw: 300, ch: 300, draw: (p) => fxCreak(p, u), x, y, z, w: s, h: s, rot: e.rot ?? 0 }); break;
      case "note": {
        const kind = Math.floor(t * 2) % 2, pop = Math.min(1, u * 7) * (u > 0.82 ? (1 - u) / 0.18 : 1);
        out.fx.push({ key: `note${kind}`, cw: 220, ch: 260, draw: (p) => fxNote(p, kind), x: x + cam.right.x * (0.2 + 0.3 * u), y: y + 0.85 * u, z: z + cam.right.z * (0.2 + 0.3 * u), w: 0.17 * s * pop, h: 0.2 * s * pop });
        break;
      }
      default: break;
    }
  }
};

/** everything with a face in shot `id` at time t */
export const stage = (id: number, t: number, light: "day" | "golden", cam: CamInfo): Stage => {
  const out: Stage = { places: [], fx: [] };
  LNAME = light;
  SUN.copy(cam.sun).normalize();
  actors(id, t, cam, out);
  groups(id, t, cam, out);
  crowds(id, t, cam, out);
  effects(id, t, cam, out);
  return out;
};
