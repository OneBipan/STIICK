// Procedural stick figure, one component for every style. The look comes from the style tokens:
// B1 fine irregular pen line, two curved hair tufts, close-set vertical oval eyes, small oval hands/feet;
// B2 round white head, dot eyes, single fine ink line, soft floor shadow;
// B3 faceless light-grey thick silhouettes on black;
// B4 white circular head, tiny eyes, black stick limbs, rounded white cartoon gloves.
import React from "react";
import { POSES, Pose } from "./poses";
import { clamp, lerp, prog, EASE, wobblyPath, hash } from "../engine/anim";
import type { Tokens } from "../styles/tokens";
import { col } from "../styles/tokens";
import type { CharState } from "../engine/types";

type P = [number, number];
const UA = 48, FA = 46, TH = 52, SH = 50, TORSO = 70, R = 27;

function ik(root: P, target: P, l1: number, l2: number, bend: number): [P, P, P] {
  let dx = target[0] - root[0], dy = target[1] - root[1];
  let d = Math.hypot(dx, dy);
  const minR = Math.abs(l1 - l2) + 2, maxR = l1 + l2 - 1.5;
  if (d < 1e-4) { dx = 1; dy = 0; d = minR; }
  const dc = clamp(d, minR, maxR); dx = (dx / d) * dc; dy = (dy / d) * dc; d = dc;
  const ux = dx / d, uy = dy / d;
  const along = (l1 * l1 - l2 * l2 + d * d) / (2 * d);
  const h = Math.sqrt(Math.max(0, l1 * l1 - along * along));
  const mid: P = [root[0] + along * ux - bend * h * uy, root[1] + along * uy + bend * h * ux];
  return [root, mid, [root[0] + dx, root[1] + dy]];
}

type Skel = { hip: P; neck: P; sh: P; head: P; headTilt: number; bA: P[]; fA: P[]; bL: P[]; fL: P[]; lift: number };

function solve(p: Pose, mod: { waveX?: number; tapY?: number; breathe?: number }): Skel {
  const lean = (p.lean * Math.PI) / 180;
  const hip: P = [0, 0];
  const neck: P = [Math.sin(lean) * TORSO, -Math.cos(lean) * TORSO + (mod.breathe || 0)];
  const sh: P = [neck[0] - Math.sin(lean) * 8, neck[1] + Math.cos(lean) * 8];
  const head: P = [neck[0] + Math.sin(lean) * (R + 3), neck[1] - Math.cos(lean) * (R + 3)];
  const fT: P = [p.fA.t[0] + (mod.waveX || 0), p.fA.t[1] + (mod.tapY || 0)];
  const bA = ik(sh, [sh[0] + p.bA.t[0], sh[1] + p.bA.t[1]], UA, FA, p.bA.bend);
  const fA = ik(sh, [sh[0] + fT[0], sh[1] + fT[1]], UA, FA, p.fA.bend);
  const bL = ik(hip, p.bL.t, TH, SH, p.bL.bend);
  const fL = ik(hip, p.fL.t, TH, SH, p.fL.bend);
  return { hip, neck, sh, head, headTilt: p.head, bA, fA, bL, fL, lift: p.lift || 0 };
}
const lp = (a: P, b: P, t: number): P => [lerp(a[0], b[0], t), lerp(a[1], b[1], t)];
function mix(a: Skel, b: Skel, t: number): Skel {
  const m = (x: P[], y: P[]) => x.map((p, i) => lp(p, y[i], t));
  return { hip: lp(a.hip, b.hip, t), neck: lp(a.neck, b.neck, t), sh: lp(a.sh, b.sh, t), head: lp(a.head, b.head, t),
    headTilt: lerp(a.headTilt, b.headTilt, t), bA: m(a.bA, b.bA), fA: m(a.fA, b.fA), bL: m(a.bL, b.bL), fL: m(a.fL, b.fL), lift: lerp(a.lift, b.lift, t) };
}

// ------------------------------------------------------------------ state over time
export type Resolved = { pose: string; prev: string; pp: number; face: string; x: number; y: number; facing: number; scale: number;
  walking: boolean; walkPhase: number; look: string; poseF: number };

export function resolveChar(keys: CharState[], f: number, fps: number, defScale: number): Resolved {
  let pose = "stand", prev = "stand", poseF = -999, poseDur = 8, face = "neutral", x = 0.5, y = 0.8, facing = 1, scale = defScale, look = "";
  let fromX = x, fromY = y, moveF = -999, moveDur = 1, walk = false;
  keys.forEach((k, i) => {
    if (k.f > f) return;
    if (i === 0) { x = k.x ?? x; y = k.y ?? y; fromX = x; fromY = y; pose = prev = k.pose || pose; face = k.face || face; facing = (k.facing as number) ?? facing; scale = k.scale ?? scale; look = k.look ?? look; return; }
    if (k.pose && k.pose !== pose) {
      prev = pose; pose = k.pose; poseF = k.f; poseDur = k.dur && !(k.x !== undefined || k.y !== undefined) ? k.dur : 8;
    }
    if (k.face) face = k.face;
    if (k.facing) facing = k.facing;
    if (k.scale) scale = k.scale;
    if (k.look !== undefined) look = k.look;
    if (k.x !== undefined || k.y !== undefined) {
      const t = prog(k.f, moveF, moveDur, EASE.inOut);
      const cx = lerp(fromX, x, t), cy = lerp(fromY, y, t);
      fromX = cx; fromY = cy; x = k.x ?? cx; y = k.y ?? cy; moveF = k.f; moveDur = Math.max(1, k.dur ?? Math.round(fps * 0.8)); walk = !!k.walk;
    }
  });
  const mt = prog(f, moveF, moveDur, EASE.inOut);
  const cx = lerp(fromX, x, mt), cy = lerp(fromY, y, mt);
  const moving = mt > 0 && mt < 1;
  const pp = prog(f, poseF, poseDur, EASE.inOut);
  const traveled = Math.abs(cx - fromX) * 1000 + Math.abs(cy - fromY) * 600;
  return { pose, prev: pp >= 1 ? pose : prev, pp, face, x: cx, y: cy, facing, scale, walking: walk && moving, walkPhase: traveled / (46 * scale) * Math.PI, look, poseF };
}

// ------------------------------------------------------------------ drawing
type Look = { hair?: string; accessory?: string; accent?: string; tone?: string; seat?: boolean; name?: string };

export const Stickman: React.FC<{ t: Tokens; st: Resolved; look: Look; f: number; fps: number; H: number; id: string; alpha?: number }> = ({ t, st, look, f, fps, H, id, alpha = 1 }) => {
  const c = t.character as any;
  const sil = !!c.silhouette;
  const ink = sil ? col(t, look.tone, c.fill) : t.ink;
  const lw = c.line;
  const P0 = POSES[st.prev] || POSES.stand, P1 = POSES[st.pose] || POSES.stand;
  const seed = hash(id) % 1000;
  const sec = f / fps;
  const anim = (p: Pose) => {
    const m: any = { breathe: Math.sin((sec + seed) * Math.PI * 2 / 3.2) * 1.1 };
    if (p.anim === "wave") m.waveX = Math.sin(sec * Math.PI * 2 / 0.5) * 13;
    if (p.anim === "tap") m.tapY = -Math.abs(Math.sin(sec * Math.PI * 2 / 0.7)) * 7;
    return m;
  };
  let sk = mix(solve(P0, anim(P0)), solve(P1, anim(P1)), st.pp);
  // walking: legs and arms swing, body bobs
  let bob = 0;
  if (st.walking) {
    const ph = st.walkPhase;
    const foot = (s: number): P => [Math.sin(ph + s) * 24, 101 - Math.max(0, -Math.cos(ph + s)) * 13];
    sk = { ...sk, bL: ik([0, 0], foot(Math.PI), TH, SH, -1), fL: ik([0, 0], foot(0), TH, SH, -1),
      bA: ik(sk.sh, [sk.sh[0] - Math.sin(ph) * 20, sk.sh[1] + 84], UA, FA, 1), fA: ik(sk.sh, [sk.sh[0] + Math.sin(ph) * 20, sk.sh[1] + 84], UA, FA, 1) };
    bob = Math.abs(Math.sin(ph)) * 3;
  }
  // ground lock: the lower foot stands on y = 0
  const ground = Math.max(sk.bL[2][1], sk.fL[2][1]);
  let lift = sk.lift;
  if (P1.anim === "bounce") lift += Math.abs(Math.sin(sec * Math.PI / 0.42)) * 22 * st.pp;
  const shake = (P1.anim === "shake" ? Math.sin(f * 1.9) * 1.5 : 0) * st.pp;
  const nod = P1.anim === "nod" ? Math.sin(sec * Math.PI * 2 / 0.9) * 6 * st.pp : 0;
  const oy = -ground - lift - bob;
  const blink = (f + seed * 7) % Math.round(fps * (3.1 + (seed % 7) / 10)) < 3;
  const gaze = st.look || (st.pp > 0.5 ? P1.gaze : P0.gaze) || "forward";
  const seat = (P1.seat && st.pp > 0.5) || (P0.seat && st.pp <= 0.5);

  const line = (pts: P[], k: string, w = lw) => sil
    ? <path key={k} d={"M" + pts.map((p) => p.join(",")).join(" L")} stroke={ink} strokeWidth={w} fill="none" strokeLinecap="round" strokeLinejoin="round" />
    : <path key={k} d={t.character.face === "b4" ? "M" + pts.map((p) => p.map((v) => v.toFixed(2)).join(",")).join(" L") : wobblyPath(pts, id + k, 0.9)} stroke={ink} strokeWidth={w} fill="none" strokeLinecap="round" strokeLinejoin="round" />;

  const hand = (p: P, k: string, ang: number) => {
    if (sil || c.hands === "none") return null;
    if (c.hands === "glove") return <g key={k} transform={`translate(${p[0]},${p[1]}) rotate(${ang})`}>
      <ellipse cx={3} cy={0} rx={8.6} ry={7.2} fill={t.palette.white} stroke={ink} strokeWidth={2.4} />
      <ellipse cx={1} cy={-6} rx={3} ry={2.4} fill={t.palette.white} stroke={ink} strokeWidth={2} /></g>;
    return <ellipse key={k} cx={p[0]} cy={p[1]} rx={4.6} ry={3.8} transform={`rotate(${ang} ${p[0]} ${p[1]})`} fill="#FFFFFF" stroke={ink} strokeWidth={lw * 0.8} />;
  };
  const footEl = (p: P, k: string) => {
    if (sil || c.feet === "none") return null;
    if (c.feet === "black") return <ellipse key={k} cx={p[0] + 5} cy={p[1] - 1} rx={9} ry={4.2} fill={ink} />;
    return <ellipse key={k} cx={p[0] + 5} cy={p[1] - 2} rx={8.5} ry={3.8} fill="#FFFFFF" stroke={ink} strokeWidth={lw * 0.8} />;
  };
  const ang = (a: P, b: P) => (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI;

  const shadow = c.shadow === "line" ? <path d={wobblyPath([[-30, 2], [-4, 2.6], [32, 1.6]], id + "sh", 0.6)} stroke={t.palette.gray} strokeWidth={1.3} fill="none" strokeLinecap="round" opacity={0.7} />
    : c.shadow === "soft" ? <ellipse cx={4} cy={3} rx={34} ry={6.5} fill="rgba(40,32,24,0.10)" />
    : c.shadow === "dark" ? <ellipse cx={4} cy={3} rx={36} ry={7} fill="rgba(0,0,0,0.32)" /> : null;
  const stool = seat && look.seat !== false ? (
    <g opacity={0.95}>{line([[-26, oy + 4], [30, oy + 4]], "seat", lw * 1.1)}{line([[-20, oy + 5], [-24, 0]], "sl1")}{line([[24, oy + 5], [28, 0]], "sl2")}</g>) : null;

  const T = (p: P): P => [p[0] + shake, p[1] + oy];
  const bA = sk.bA.map(T), fA = sk.fA.map(T), bL = sk.bL.map(T), fL = sk.fL.map(T);
  const hip = T(sk.hip), neck = T(sk.neck), head = T(sk.head);
  const s = st.scale;
  return (
    <g transform={`translate(${st.x * 1000},${st.y * H}) scale(${s * st.facing},${s})`} opacity={alpha}>
      {shadow}
      {stool}
      {line(bL, "bL", sil ? lw * 1.1 : lw)}
      {line(bA, "bA")}
      {line([hip, neck], "torso", sil ? lw * 1.6 : lw)}
      {line(fL, "fL", sil ? lw * 1.1 : lw)}
      {footEl(bL[2], "bF")}{footEl(fL[2], "fF")}
      {hand(bA[2], "bH", ang(bA[1], bA[2]))}
      {look.accessory === "tie" && !sil ? <path d={`M${neck[0]},${neck[1] + 6} l-4,6 l4,22 l4,-22 z`} fill={col(t, look.accent, t.palette.accent)} stroke={ink} strokeWidth={1.2} /> : null}
      {look.accessory === "scarf" && !sil ? <path d={`M${neck[0] - 12},${neck[1] + 2} q12,7 24,0 l-2,6 q-10,6 -20,0 z M${neck[0] + 4},${neck[1] + 6} l5,22 l6,-2 l-4,-21 z`} fill={col(t, look.accent, t.palette.accent)} stroke={ink} strokeWidth={1.2} /> : null}
      <Head t={t} at={head} tilt={sk.headTilt + nod} face={st.face} gaze={gaze} blink={blink} look={look} ink={ink} lw={lw} sil={sil} id={id} />
      {line(fA, "fA")}
      {hand(fA[2], "fH", ang(fA[1], fA[2]))}
    </g>
  );
};

const Head: React.FC<{ t: Tokens; at: P; tilt: number; face: string; gaze: string; blink: boolean; look: Look; ink: string; lw: number; sil: boolean; id: string }> = ({ t, at, tilt, face, gaze, blink, look, ink, lw, sil, id }) => {
  const c = t.character as any;
  if (sil) return <circle cx={at[0]} cy={at[1]} r={R + 3} fill={ink} />;
  const gx = gaze === "viewer" ? 0 : 5.5, gy = gaze === "up" ? -4 : gaze === "down" ? 3 : 0;
  const acc = col(t, look.accent, t.palette.accent);
  const hair = look.hair ?? c.hair;
  const style = c.face as string;
  const eyeRx = style === "b1" ? 2.5 : style === "b4" ? 2.6 : 1.9, eyeRy = style === "b1" ? 4.1 : style === "b4" ? 3.4 : 2.8;
  const ex = style === "b1" ? 5.2 : 6;
  const closed = blink || gaze === "closed" || face === "sleepy" || face === "laugh";
  const big = face === "shocked" || face === "scared";
  const eyes = closed
    ? <g stroke={ink} strokeWidth={1.8} fill="none" strokeLinecap="round">
        {face === "laugh" ? <><path d={`M${gx - ex - 3},${-1 + gy} q3,-4 6,0`} /><path d={`M${gx + ex - 3},${-1 + gy} q3,-4 6,0`} /></>
          : <><path d={`M${gx - ex - 3},${-2 + gy} h6`} /><path d={`M${gx + ex - 3},${-2 + gy} h6`} /></>}</g>
    : face === "love"
      ? <g fill={t.palette.accent}>{[-ex, ex].map((dx) => <path key={dx} d={`M${gx + dx},${1 + gy} l-4,-4 a2.2,2.2 0 0 1 4,-2.5 a2.2,2.2 0 0 1 4,2.5 z`} />)}</g>
      : <g fill={ink}>{[-ex, ex].map((dx) => <ellipse key={dx} cx={gx + dx} cy={-2 + gy} rx={eyeRx * (big ? 1.35 : 1)} ry={eyeRy * (big ? 1.3 : 1)} />)}</g>;
  const brow = (l: [number, number, number, number], r: [number, number, number, number]) =>
    <g stroke={ink} strokeWidth={1.7} strokeLinecap="round"><path d={`M${gx + l[0]},${l[1]} L${gx + l[2]},${l[3]}`} /><path d={`M${gx + r[0]},${r[1]} L${gx + r[2]},${r[3]}`} /></g>;
  const brows = face === "angry" || face === "determined" ? brow([-10, -14 + gy, -3, -10 + gy], [3, -10 + gy, 10, -14 + gy])
    : face === "worried" || face === "sad" || face === "cry" || face === "scared" ? brow([-10, -10 + gy, -3, -14 + gy], [3, -14 + gy, 10, -10 + gy])
    : face === "surprised" || face === "shocked" ? brow([-10, -15 + gy, -3, -17 + gy], [3, -17 + gy, 10, -15 + gy])
    : face === "thinking" || face === "smirk" ? brow([-9, -12 + gy, -3, -12 + gy], [3, -15 + gy, 10, -13 + gy]) : null;
  const m = gx + 0.5, my = 10 + gy * 0.5;
  const mouth = (() => {
    switch (face) {
      case "happy": return <path d={`M${m - 6},${my - 2} q6,7 12,0`} stroke={ink} strokeWidth={1.9} fill="none" strokeLinecap="round" />;
      case "love": return <path d={`M${m - 6},${my - 2} q6,7 12,0`} stroke={ink} strokeWidth={1.9} fill="none" strokeLinecap="round" />;
      case "grin": case "laugh": return <path d={`M${m - 8},${my - 3} q8,${face === "laugh" ? 14 : 11} 16,0 z`} fill={ink} stroke={ink} strokeWidth={1.4} strokeLinejoin="round" />;
      case "sad": case "cry": return <path d={`M${m - 6},${my + 3} q6,-6 12,0`} stroke={ink} strokeWidth={1.9} fill="none" strokeLinecap="round" />;
      case "surprised": return <ellipse cx={m} cy={my + 1} rx={3.2} ry={4} fill={ink} />;
      case "shocked": case "scared": return <path d={`M${m - 5},${my + 4} q0,-8 5,-8 q5,0 5,8 q-5,3 -10,0 z`} fill={ink} />;
      case "angry": return <path d={`M${m - 6},${my + 2} q6,-3 12,0`} stroke={ink} strokeWidth={2} fill="none" strokeLinecap="round" />;
      case "worried": return <path d={`M${m - 7},${my + 1} q2,-3 4,0 q2,3 4,0 q2,-3 4,0`} stroke={ink} strokeWidth={1.7} fill="none" strokeLinecap="round" />;
      case "thinking": return <path d={`M${m - 1},${my + 1} h6`} stroke={ink} strokeWidth={1.8} strokeLinecap="round" />;
      case "smirk": return <path d={`M${m - 5},${my + 1} q6,1 10,-4`} stroke={ink} strokeWidth={1.8} fill="none" strokeLinecap="round" />;
      case "sleepy": return <ellipse cx={m} cy={my + 1} rx={2} ry={1.6} fill={ink} />;
      case "determined": return <path d={`M${m - 6},${my} h12`} stroke={ink} strokeWidth={2} strokeLinecap="round" />;
      default: return <path d={`M${m - 4},${my} q4,1.6 8,0`} stroke={ink} strokeWidth={1.8} fill="none" strokeLinecap="round" />;
    }
  })();
  const hairEl = (() => {
    switch (hair) {
      case "tufts": return <g stroke={ink} strokeWidth={lw * 0.85} fill="none" strokeLinecap="round"><path d={`M-3,${-R + 1} q-4,-9 -11,-11`} /><path d={`M3,${-R + 0.5} q2,-10 9,-12`} /></g>;
      case "spiky": return <path d={`M-20,${-R + 9} l3,-12 l6,7 l4,-12 l6,9 l5,-11 l4,11 l6,-6 l1,12`} stroke={ink} strokeWidth={lw * 0.8} fill="none" strokeLinejoin="round" />;
      case "long": return <path d={`M${-R + 3},-2 q-2,-30 ${R - 3},-${R - 1} q${R + 1},2 ${R - 1},${R - 4} M${-R + 2},-4 q-6,16 -2,30 M${R - 2},-6 q6,16 2,30`} stroke={ink} strokeWidth={lw * 0.85} fill="none" strokeLinecap="round" />;
      case "bun": return <circle cx={-14} cy={-R - 4} r={8} fill={t.palette.white} stroke={ink} strokeWidth={lw * 0.85} />;
      case "cap": return <path d={`M${-R + 2},-13 q2,-${R - 8} ${R - 2},-${R - 9} q${R - 4},1 ${R - 2},${R - 11} h16 q2,4 -2,5 h-${2 * R + 12} z`} fill={acc} stroke={ink} strokeWidth={lw * 0.8} strokeLinejoin="round" />;
      case "beanie": return <path d={`M${-R + 1},-12 q1,-${R - 10} ${R - 1},-${R - 9} q${R - 2},1 ${R - 1},${R - 9} z`} fill={acc} stroke={ink} strokeWidth={lw * 0.8} />;
      default: return null;
    }
  })();
  const fill = (c.fill as string) || "#FFFFFF";
  return (
    <g transform={`translate(${at[0]},${at[1]}) rotate(${tilt})`}>
      <circle r={R} fill={fill} stroke={ink} strokeWidth={style === "b4" ? lw * 0.9 : lw} />
      {style === "b4" ? <path d={`M${-R + 3},6 a${R - 2},${R - 2} 0 0 0 ${R + 6},${R - 9} a${R + 4},${R + 4} 0 0 1 -${R + 6},-${R - 9} z`} fill="rgba(40,50,70,0.16)" /> : null}
      {hairEl}
      {style !== "none" ? <>{brows}{eyes}{mouth}</> : null}
      {face === "cry" ? <path d={`M${gx - ex},${4} q-2,6 0,9 q2,-3 0,-9`} fill="#6FA8DC" /> : null}
      {look.accessory === "glasses" ? <g stroke={ink} strokeWidth={1.5} fill="none"><circle cx={gx - ex} cy={-2} r={5.5} /><circle cx={gx + ex} cy={-2} r={5.5} /><path d={`M${gx - ex + 5.5},-2 h${2 * ex - 11}`} /></g> : null}
    </g>
  );
};
