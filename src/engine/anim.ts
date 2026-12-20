// Small, dependency-free animation helpers (all pure functions of the frame number, so any frame range
// renders identically on any machine: the parallel render depends on this).
export const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const EASE = {
  linear: (t: number) => t,
  out: (t: number) => 1 - (1 - t) ** 3,
  inOut: (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2),
  smooth: (t: number) => t * t * (3 - 2 * t),
  back: (t: number) => 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2,
};
// 0..1 progress of [f0, f0+dur) with easing
export const prog = (f: number, f0: number, dur: number, ease: (t: number) => number = EASE.out) =>
  dur <= 0 ? (f >= f0 ? 1 : 0) : ease(clamp((f - f0) / dur));

// springPop from the B1 ui kit: 0.58 -> 1.07 -> 1 scale, alpha 0 -> 1
export function springPop(f: number, f0: number, fps: number, dur = 0.42) {
  const t = (f - f0) / (dur * fps);
  if (t <= 0) return { s: 0.58, a: 0, r: -0.08 };
  if (t >= 1) return { s: 1, a: 1, r: 0 };
  if (t < 0.68) { const k = EASE.out(t / 0.68); return { s: lerp(0.58, 1.07, k), a: clamp(k * 1.6), r: lerp(-0.08, 0.02, k) }; }
  const k = EASE.inOut((t - 0.68) / 0.32);
  return { s: lerp(1.07, 1, k), a: 1, r: lerp(0.02, 0, k) };
}

// deterministic pseudo-random numbers from a string seed
export function hash(s: string) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
export function rng(seed: string | number) {
  let a = typeof seed === "number" ? seed >>> 0 : hash(seed);
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// A hand-drawn polyline: the points are joined by quadratic curves with a small seeded sideways wobble,
// the slightly irregular fine pen line of B1/B2.
export function wobblyPath(pts: [number, number][], seed: string, amp = 1.2, closed = false): string {
  const r = rng(seed);
  const P = pts.map(([x, y]) => [x + (r() - 0.5) * amp, y + (r() - 0.5) * amp]);
  if (P.length < 2) return "";
  let d = `M${P[0][0].toFixed(2)},${P[0][1].toFixed(2)}`;
  for (let i = 1; i < P.length; i++) {
    const [x0, y0] = P[i - 1], [x1, y1] = P[i];
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2, len = Math.hypot(x1 - x0, y1 - y0) || 1;
    const off = (r() - 0.5) * amp * Math.min(2.2, len / 30);
    d += ` Q${(mx - ((y1 - y0) / len) * off).toFixed(2)},${(my + ((x1 - x0) / len) * off).toFixed(2)} ${x1.toFixed(2)},${y1.toFixed(2)}`;
  }
  return closed ? d + " Z" : d;
}

// hand-drawn ellipse (slightly open, overshooting stroke like a marker circle)
export function scribbleEllipse(cx: number, cy: number, rx: number, ry: number, seed: string, turns = 1.08): string {
  const r = rng(seed); const n = 40; const pts: [number, number][] = [];
  const a0 = r() * Math.PI * 2;
  for (let i = 0; i <= n * turns; i++) {
    const a = a0 + (i / n) * Math.PI * 2; const k = 1 + (r() - 0.5) * 0.04 + (i / n) * 0.03;
    pts.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]);
  }
  return wobblyPath(pts, seed + "e", 0.8);
}

export function keyAt<T extends { f: number }>(keys: T[], f: number): number { let i = -1; for (let k = 0; k < keys.length; k++) if (keys[k].f <= f) i = k; return i; }
