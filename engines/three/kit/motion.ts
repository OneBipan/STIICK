// STIICK cartoon kit: where every actor and group stands at story time t (seconds). Shared by the camera (follow
// keys, focus points) and the cast. Walks are constant speed (planted feet need a steady pace), so the walk phase
// comes straight from the distance covered.
import type { Act, Move, Spec, V3 } from "./spec";
import SPEC from "../../project/story.json";

export const S = SPEC as unknown as Spec;
export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (x: number) => { const u = clamp01(x); return u * u * (3 - 2 * u); };

export type Pose = { x: number; y: number; z: number; dx: number; dz: number; moving: boolean; dist: number; mode: "stroll" | "march" };
/** position along a list of moves (each from the previous end point), heading and the distance walked so far */
export const along = (x0: number, z0: number, y0: number, moves: Move[] | undefined, yaw: number | undefined, t: number): Pose => {
  let x = x0, z = z0, y = y0, dist = 0, dx = 0, dz = -1, moving = false, mode: "stroll" | "march" = "stroll";
  if (yaw !== undefined) { dx = Math.sin((yaw * Math.PI) / 180); dz = Math.cos((yaw * Math.PI) / 180); }
  for (const m of moves ?? []) {
    if (t < m.t) break;
    const ex = m.to[0], ez = m.to[1], ey = m.y ?? y, L = Math.hypot(ex - x, ez - z), u = clamp01((t - m.t) / Math.max(m.dur, 1e-3));
    if (L > 1e-3) { dx = (ex - x) / L; dz = (ez - z) / L; }
    mode = m.mode ?? "stroll";
    if (u < 1) { moving = true; dist += L * u; x += (ex - x) * u; z += (ez - z) * u; y += (ey - y) * u; break; }
    dist += L; x = ex; z = ez; y = ey;
  }
  return { x, y, z, dx, dz, moving, dist, mode };
};

const ACTORS = new Map((S.cast.actors ?? []).map((a) => [a.id, a]));
const GROUPS = new Map((S.cast.groups ?? []).map((g) => [g.id, g]));
/** world position of an actor or a group's centre at time t (for camera follow / focus) */
export const whereIs = (id: string, t: number): V3 => {
  const a = ACTORS.get(id);
  if (a) { const p = along(a.x, a.z, a.y ?? 0, a.moves, a.yaw, t); return [p.x, p.y, p.z]; }
  const g = GROUPS.get(id);
  if (g) { const p = along(g.x, g.z, g.y ?? 0, g.moves, g.dir, t); return [p.x, p.y, p.z]; }
  return [0, 0, 0];
};
export const scaleOf = (id: string) => ACTORS.get(id)?.scale ?? 1;

/** show = [from, until?] or a list of such windows (seconds) */
export const shown = (show: unknown, t: number): boolean => {
  if (!Array.isArray(show) || !show.length) return true;
  const wins = (Array.isArray(show[0]) ? show : [show]) as (number | null | undefined)[][];
  return wins.some(([a, b]) => t >= (a ?? -1e9) && (b === undefined || b === null || t < b));
};
/** the act state at t: every act at or before t, merged in order (a later act overrides only the fields it sets) */
export const actAt = (acts: Act[] | undefined, t: number): Act => {
  const out: Act = { t: 0 };
  for (const a of acts ?? []) { if (a.t > t) break; Object.assign(out, a); }
  return out;
};
