// STIICK cartoon kit: the timeline of any short, read from the project's resolved story file
// (src/project/story.json, written by engines/three/tools/resolve.py from projects/<name>/project.json + the voice's words).
// The camera grammar is the bridge short's (mromidev/claude-animated-shorts templates/bridge/story.ts), kept as is:
// symmetric smootherstep glides of 18-40 f centred on their word, hard cuts on big reframes, every hold creeps
// (pushK), punch pushes on punch words, 7-frame flip kicks on impacts, thin-lens DOF per beat, crossfades at place
// changes and a 4-frame white flash after the hook. Only WHERE the cameras are comes from the project file.
import { S, whereIs, scaleOf } from "./motion";
import type { CamKey, Focus, V3 as SV3 } from "./spec";

export type V3 = SV3;
export const FPS = S.fps;
export const TOTAL = S.total;
/** ground level of the kit's worlds (upstream build.ts reads it as the default house base) */
export const D0 = 0;
export type Light = "day" | "golden";
export type ShotDef = { id: number; a: number; b: number; light: Light; sunAz?: number; sunEl?: number };
export const SHOTS: ShotDef[] = S.shots.map((s) => ({ id: s.id, a: s.a, b: s.b, light: s.light, sunAz: s.sunAz, sunEl: s.sunEl }));
export const XFADE: Record<number, number> = Object.fromEntries(S.shots.filter((s) => s.xfade).map((s) => [s.id, s.xfade!]));
export const FLASH_AT = S.flash ?? -100;

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (x: number) => { const u = clamp01(x); return u * u * (3 - 2 * u); };
export const easeOut = (u: number) => 1 - (1 - clamp01(u)) ** 4;

export const shotAt = (f: number) => SHOTS.find((s) => f >= s.a && f < s.b) ?? SHOTS[SHOTS.length - 1];
/** layers to draw at frame f: base shot, plus the next shot fading in during a crossfade (upstream layersAt) */
export const layersAt = (f: number): { id: number; alpha: number }[] => {
  for (const s of SHOTS) {
    const x = XFADE[s.id];
    if (x && s.id > 1 && f >= s.a - x / 2 && f < s.a + x / 2) return [{ id: s.id - 1, alpha: 1 }, { id: s.id, alpha: (f - (s.a - x / 2) + 1) / (x + 1) }];
  }
  return [{ id: shotAt(f).id, alpha: 1 }];
};

// ---------------- camera (upstream grammar) ----------------
export type Cam = { pos: V3; look: V3; fov: number; roll: number };
type Shot = Partial<Cam> & { pos: V3; look: V3 };
/** reference camera ease: symmetric smootherstep */
export const glide = (u: number) => { const x = clamp01(u); return x * x * x * (x * (6 * x - 15) + 10); };
const mix = (a: Cam, b: Cam, k: number): Cam => ({
  pos: a.pos.map((v, i) => v + (b.pos[i] - v) * k) as V3, look: a.look.map((v, i) => v + (b.look[i] - v) * k) as V3,
  fov: a.fov + (b.fov - a.fov) * k, roll: a.roll + (b.roll - a.roll) * k,
});
const full = (c: Shot): Cam => ({ fov: 40, roll: 0, ...c });
const T = (f: number) => f / FPS;
/** push-in factor since f0 (upstream pushK) */
const pushK = (f: number, f0: number, rate: number, punch = 0, n = 35) => {
  const x = Math.max(0, f - f0);
  let s = rate * x;
  if (punch > rate) for (let i = 0; i < Math.min(x, n); i++) s += (punch - rate) * Math.max(0, Math.min(1, (i + 0.5) / 8, (n - i - 0.5) / 8));
  return Math.exp(-s);
};
const dolly = (pos: V3, look: V3, k: number, rest: Partial<Cam> = {}): Shot =>
  ({ pos: [look[0] + (pos[0] - look[0]) * k, look[1] + (pos[1] - look[1]) * k, look[2] + (pos[2] - look[2]) * k], look, ...rest });
const zoom = (pos: V3, look: V3, fov: number, k: number, rest: Partial<Cam> = {}): Shot =>
  ({ pos, look, fov: (360 / Math.PI) * Math.atan(Math.tan((fov * Math.PI) / 360) * k), ...rest });

/** the framing a key describes at frame f (push measured from the key's own start frame) */
const framing = (k: CamKey, f: number): Shot => {
  let pos = k.pos, look = k.look;
  if (k.follow) {
    const w = whereIs(k.follow, T(f)), y = k.followY ? w[1] : 0;
    pos = [pos[0] + w[0], pos[1] + y, pos[2] + w[2]]; look = [look[0] + w[0], look[1] + y, look[2] + w[2]];
  }
  const kk = pushK(f, k.f, k.push ?? 0.002, k.punch ?? 0, k.punchN ?? 35), fov = k.fov ?? 40, roll = k.roll ?? 0;
  return k.zoom ? zoom(pos, look, fov, kk, { roll }) : dolly(pos, look, kk, { fov, roll });
};
const CAMS: Record<number, CamKey[]> = Object.fromEntries(S.shots.map((s) => [s.id, s.cams]));
const run = (keys: CamKey[], f: number) => {
  let cur = full(framing(keys[0], f));
  for (let i = 1; i < keys.length; i++) {
    const k = keys[i];
    if (f < k.f) break;
    if (k.cut) { cur = full(framing(k, f)); continue; }
    const u = glide((f - k.f) / (k.dur ?? 24)), to = full(framing(k, f));
    if (k.via && u < 1) {
      // crane: the lens rides a quadratic Bezier from the old framing through `via`, the look point glides straight
      const r = 1 - u, a = cur.pos, C = k.via;
      cur = { ...mix(cur, to, u), pos: [0, 1, 2].map((j) => r * r * a[j] + 2 * u * r * C[j] + u * u * to.pos[j]) as V3 };
    } else cur = mix(cur, to, u);
  }
  return cur;
};

// impact kicks (upstream): the image offset flips sign every frame, decays to 0 in 7 f, roll +-0.23 deg per unit
const KICKS: [number, number][] = S.kicks;
export const kickAt = (t: number) => {
  let a = 0;
  for (const [t0, g] of KICKS) {
    const n = Math.floor((t - t0) * FPS + 1e-6);
    if (n >= 0 && n < 7) a += g * (n % 2 ? -1 : 1) * (1 - n / 7) ** 1.5;
  }
  return a;
};
export const camAt = (id: number, f: number): Cam => {
  const c = run(CAMS[id], f), a = kickAt(T(f));
  if (!a) return c;
  const d: V3 = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]];
  const L = Math.hypot(...d), h = Math.hypot(d[0], d[2]) || 1;
  const m = (3 / 640) * Math.tan((c.fov * Math.PI) / 360) * L * a;
  return { ...c, look: [c.look[0] - (d[2] / h) * m, c.look[1] + 0.6 * m, c.look[2] + (d[0] / h) * m], roll: c.roll + a * 0.004 };
};
export const keyEnd = (id: number, f: number) => {
  let e = 0;
  for (const k of CAMS[id]) if (f >= k.f) e = k.f + (k.cut ? 0 : k.dur ?? 24);
  return Math.max(f, e);
};

// ---------------- lens ----------------
export type Dof = { f: number; dur?: number; cInf: number; focus?: (f: number) => V3 };
const focusFn = (fo?: Focus): ((f: number) => V3) | undefined => {
  if (!fo) return undefined;
  if (Array.isArray(fo)) return () => fo as V3;
  const id = fo.actor, dy = fo.dy ?? 1.6 * scaleOf(id);
  return (f) => { const w = whereIs(id, T(f)); return [w[0], w[1] + dy, w[2]]; };
};
export const DOF: Dof[] = (S.dof.length ? S.dof : [{ f: 0, cInf: 0 }]).map((d) => ({ f: d.f, dur: d.dur, cInf: d.cInf, focus: focusFn(d.focus) }));
export const dofAt = (f: number) => {
  let i = 0; while (i + 1 < DOF.length && f >= DOF[i + 1].f) i++;
  const d = DOF[i], p = DOF[Math.max(0, i - 1)];
  const k = d.dur ? Math.min(1, (f - d.f) / d.dur) : 1;
  return { cInf: p.cInf + (d.cInf - p.cInf) * k, focus: d.focus };
};
export const focusAt = (id: number, f: number): V3 => {
  const d = dofAt(f);
  return d.focus ? d.focus(f) : camAt(id, f).look;
};
export type Fg = { a: number; b: number; kit: string; pos: V3; s?: number; yaw?: number };
export const FOREGROUND: Fg[] = S.foreground;
