// On-screen actions. Every element is a pure function of (frame, element spec, style tokens).
// Positions x/y are fractions of the frame; sizes are design units (frame = 1000 units wide).
import React from "react";
import { Img, staticFile } from "remotion";
import type { El } from "../engine/types";
import type { Tokens } from "../styles/tokens";
import { col } from "../styles/tokens";
import { clamp, lerp, prog, EASE, springPop, wobblyPath, scribbleEllipse } from "../engine/anim";
import { fam } from "../engine/fonts";
import { ICONS } from "./icons";

export type Ctx = { f: number; fps: number; H: number; t: Tokens; portrait: boolean; chars: Record<string, { x: number; y: number; scale: number; facing: number }> };

// entrance / exit envelope shared by all elements
export function envelope(e: El, c: Ctx, def: string) {
  const anim = (e.anim as string) || def;
  const f = c.f, fps = c.fps;
  let a = 1, s = 1, r = 0, dx = 0, dy = 0, p = 1;
  const d = Math.round((e.dur ?? 0.4) * fps);
  if (anim === "pop") { const k = springPop(f, e.in, fps); a = k.a; s = k.s; r = k.r * 57.3; }
  else if (anim === "fade") { a = prog(f, e.in, Math.round(fps * 0.3), EASE.smooth); }
  else if (anim === "settle") { const k = prog(f, e.in, Math.round(fps * 0.22), EASE.out); a = k; s = lerp(1.035, 1, k); }
  else if (anim === "slide") { const k = prog(f, e.in, Math.round(fps * 0.35)); a = k; dy = (1 - k) * 30; }
  else if (anim === "slide-left") { const k = prog(f, e.in, Math.round(fps * 0.4)); a = k; dx = (1 - k) * 80; }
  else if (anim === "slide-right") { const k = prog(f, e.in, Math.round(fps * 0.4)); a = k; dx = -(1 - k) * 80; }
  else if (anim === "drop") { const k = prog(f, e.in, Math.round(fps * 0.45), EASE.back); a = clamp(k * 3); dy = -(1 - k) * 120; }
  else if (anim === "write" || anim === "draw") { p = prog(f, e.in, Math.max(6, d), EASE.inOut); a = f >= e.in ? 1 : 0; }
  else if (anim === "none") { a = f >= e.in ? 1 : 0; }
  if (e.out != null) a *= 1 - prog(f, e.out - 6, 6, EASE.smooth);
  if (e.float) dy += Math.sin(((f - e.in) / fps) * Math.PI * 2 / 2.6) * 6;
  if (e.wiggle) r += Math.sin(((f - e.in) / fps) * Math.PI * 2 / 1.1) * 3;
  return { a, s, r, dx, dy, p, anim };
}

const posStyle = (e: El, c: Ctx, env: ReturnType<typeof envelope>, align = "center"): React.CSSProperties => ({
  position: "absolute", left: e.x * 1000 + env.dx, top: e.y * c.H + env.dy,
  transform: `translate(${align === "left" ? "0" : align === "right" ? "-100%" : "-50%"},-50%) rotate(${(e.rot || 0) + env.r}deg) scale(${env.s})`,
  transformOrigin: align === "left" ? "left center" : align === "right" ? "right center" : "center", opacity: env.a,
});

// "*word*" -> accent colour, "_word_" -> second accent
function marked(text: string, t: Tokens, accent: string, accent2: string): React.ReactNode[] {
  const parts = text.split(/(\*[^*]+\*|_[^_]+_)/g).filter(Boolean);
  return parts.map((s, i) => s.startsWith("*") ? <span key={i} style={{ color: accent }}>{s.slice(1, -1)}</span>
    : s.startsWith("_") && s.length > 2 ? <span key={i} style={{ color: accent2 }}>{s.slice(1, -1)}</span> : <span key={i}>{s}</span>);
}

export const Heading: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const sid = (t as any).id as string;
  const env = envelope(e, c, e.anim || (t.heading as any).anim);
  const size = e.size ?? (c.portrait ? 78 : 50);
  const display = e.font === "display";
  const font = display ? t.fonts.display : e.font && e.font !== "heading" ? e.font : t.fonts.heading;
  const color = col(t, e.color, (t.heading as any).color);
  const accent = col(t, e.accent, t.palette.accent);
  const b4 = sid === "B4", b3 = sid === "B3";
  const align = e.align || "center";
  const st: React.CSSProperties = {
    ...posStyle(e, c, env, align), fontFamily: fam(font), fontSize: size, lineHeight: 1.08, color, whiteSpace: "pre", textAlign: align as any,
    letterSpacing: b3 ? size * 0.04 : display ? size * 0.01 : 0, textTransform: b3 || e.upper ? "uppercase" : undefined, fontWeight: b4 && !display ? 900 : undefined,
  };
  if (b4) { (st as any).WebkitTextStroke = `${Math.max(2, size * 0.05)}px #15161A`; (st as any).paintOrder = "stroke fill"; st.textShadow = `${size * 0.05}px ${size * 0.07}px 0 rgba(0,0,0,0.55)`; }
  if (b3) st.textShadow = "0 0 10px rgba(255,255,255,0.35)";
  if (env.anim === "write") st.clipPath = `inset(-20% ${(1 - env.p) * 100}% -20% -5%)`;
  const lines = String(e.text).split("\n");
  const estW = Math.max(...lines.map((l) => l.replace(/[*_]/g, "").length)) * size * (display ? 0.42 : 0.56);
  const ul = e.underline ? prog(c.f, e.in + Math.round(c.fps * 0.3), Math.round(c.fps * 0.35), EASE.inOut) : 0;
  return (
    <div style={st}>
      {lines.map((l, i) => <div key={i}>{marked(l, t, accent, col(t, "navy"))}</div>)}
      {e.underline ? <svg style={{ position: "absolute", left: align === "left" ? 0 : "50%", top: "100%", overflow: "visible", transform: align === "left" ? undefined : `translateX(-50%)` }} width={estW} height={size * 0.3}>
        <path d={wobblyPath([[0, size * 0.1], [estW * 0.5, size * 0.16], [estW, size * 0.08]], e.id + "u", 2)} stroke={accent} strokeWidth={Math.max(3, size * 0.07)} fill="none" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - ul} />
      </svg> : null}
    </div>
  );
};

export const TextEl: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, e.anim || "fade");
  const size = e.size ?? (c.portrait ? 40 : 26);
  const align = e.align || "center";
  return <div style={{ ...posStyle(e, c, env, align), fontFamily: fam(e.font ? (t.fonts as any)[e.font] || e.font : t.fonts.label), fontSize: size, lineHeight: 1.25, color: col(t, e.color, t.palette.label),
    width: e.w ?? undefined, whiteSpace: e.w ? "normal" : "pre", textAlign: align as any, textTransform: (t as any).id === "B3" ? "uppercase" : undefined, letterSpacing: (t as any).id === "B3" ? size * 0.06 : 0 }}>
    {marked(String(e.text), t, col(t, e.accent, t.palette.accent), col(t, "navy"))}</div>;
};

export const Prop: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const env = envelope(e, c, e.anim || "pop");
  return <div style={{ ...posStyle(e, c, env), width: e.w ?? 260 }}><Img src={staticFile(e.src)} style={{ width: "100%", display: "block" }} /></div>;
};

export const Icon: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, e.anim || "pop");
  const size = e.size ?? (c.portrait ? 150 : 90);
  const draw = ICONS[e.name] || ICONS.question;
  const p = prog(c.f, e.in, Math.round(c.fps * 0.5), EASE.inOut);
  const sil = (t as any).id === "B3";
  const ink = col(t, e.ink, sil ? t.ink : t.ink);
  return <svg style={{ ...posStyle(e, c, env), overflow: "visible" }} width={size} height={size} viewBox="-50 -50 100 100">
    {draw({ ink, fill: col(t, e.color, sil ? t.palette.gray : t.palette.accent), paper: t.paper, p })}
  </svg>;
};

const Svg: React.FC<{ H: number; a?: number; children: React.ReactNode }> = ({ H, a = 1, children }) =>
  <svg style={{ position: "absolute", left: 0, top: 0, overflow: "visible", opacity: a }} width={1000} height={H} viewBox={`0 0 1000 ${H}`}>{children}</svg>;

export const Arrow: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, "draw");
  const [x1, y1] = [e.from[0] * 1000, e.from[1] * c.H], [x2, y2] = [e.to[0] * 1000, e.to[1] * c.H];
  const L = Math.hypot(x2 - x1, y2 - y1) || 1, bend = e.bend ?? 0.18;
  const cx = (x1 + x2) / 2 - ((y2 - y1) / L) * L * bend, cy = (y1 + y2) / 2 + ((x2 - x1) / L) * L * bend;
  const p = prog(c.f, e.in, Math.round(c.fps * (e.dur ?? 0.45)), EASE.inOut);
  const color = col(t, e.color, (t as any).id === "B1" ? t.palette.gray : t.ink);
  const w = e.width ?? (c.portrait ? 4 : 3);
  const ang = Math.atan2(y2 - cy, x2 - cx), hl = e.head ?? 18 + w * 2;
  const hp = clamp((p - 0.85) / 0.15);
  return <Svg H={c.H} a={env.a}>
    <path d={`M${x1},${y1} Q${cx},${cy} ${x2},${y2}`} stroke={color} strokeWidth={w} fill="none" strokeLinecap="round" pathLength={1} strokeDasharray={e.dashed ? "0.03 0.025" : 1} strokeDashoffset={e.dashed ? 0 : 1 - p} opacity={e.dashed ? p : 1} />
    <path d={`M${x2 - hl * Math.cos(ang - 0.5)},${y2 - hl * Math.sin(ang - 0.5)} L${x2},${y2} L${x2 - hl * Math.cos(ang + 0.5)},${y2 - hl * Math.sin(ang + 0.5)}`} stroke={color} strokeWidth={w} fill="none" strokeLinecap="round" strokeLinejoin="round" opacity={hp} />
  </Svg>;
};

export const Underline: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, "draw");
  const p = prog(c.f, e.in, Math.round(c.fps * (e.dur ?? 0.35)), EASE.inOut);
  const x = e.x * 1000, y = e.y * c.H, w = e.w ?? 300;
  return <Svg H={c.H} a={env.a}><path d={wobblyPath([[x - w / 2, y], [x, y + 4], [x + w / 2, y - 3]], e.id, 2.5)} stroke={col(t, e.color, t.palette.accent)} strokeWidth={e.width ?? 6} fill="none" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} /></Svg>;
};

export const Circle: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, "draw");
  const p = prog(c.f, e.in, Math.round(c.fps * (e.dur ?? 0.5)), EASE.inOut);
  return <Svg H={c.H} a={env.a}><path d={scribbleEllipse(e.x * 1000, e.y * c.H, (e.w ?? 200) / 2, (e.h ?? e.w ?? 200) / 2, e.id)} stroke={col(t, e.color, t.palette.accent)} strokeWidth={e.width ?? 5} fill="none" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} /></Svg>;
};

export const Counter: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, e.anim || "fade");
  const k = prog(c.f, e.in, Math.round(c.fps * (e.dur ?? 1.2)), EASE.out);
  const v = lerp(e.from ?? 0, e.to ?? 100, k);
  const txt = `${e.prefix ?? ""}${v.toLocaleString("en-US", { minimumFractionDigits: e.decimals ?? 0, maximumFractionDigits: e.decimals ?? 0 })}${e.suffix ?? ""}`;
  return <div style={{ ...posStyle(e, c, env), fontFamily: fam(t.fonts.heading), fontSize: e.size ?? (c.portrait ? 120 : 76), color: col(t, e.color, t.palette.accent), whiteSpace: "pre", fontWeight: (t as any).id === "B4" ? 900 : undefined }}>{txt}</div>;
};

export const Sticky: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, e.anim || "pop");
  const w = e.w ?? (c.portrait ? 300 : 200), h = e.h ?? w * 1.05;
  const card = e.variant === "card";
  const fill = card ? "#FFFFFF" : col(t, e.color, t.palette.note);
  const ink = (t as any).id === "B3" ? t.ink : t.ink;
  const fs = e.size ?? w * 0.19;
  return <div style={{ ...posStyle(e, c, env), width: w, height: h }}>
    <svg width={w} height={h} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
      <path d={wobblyPath([[2, 3], [w - 1, 1], [w - 2, h - 18], [w - 18, h - 1], [3, h - 2]], e.id, 1.4, true)} fill={fill} stroke={ink} strokeWidth={2} style={{ filter: "drop-shadow(2px 4px 3px rgba(0,0,0,0.12))" }} />
      {card ? <path d={`M3,4 H${w - 2}`} stroke={col(t, e.color, t.palette.accent)} strokeWidth={9} /> : <path d={`M${w - 18},${h - 1} L${w - 16},${h - 16} L${w - 2},${h - 18}`} fill="rgba(0,0,0,0.06)" stroke={ink} strokeWidth={1.4} />}
      {(e.lines ?? (card ? 2 : 3)) > 0 ? Array.from({ length: e.lines ?? (card ? 2 : 3) }, (_, i) => <path key={i} d={wobblyPath([[w * 0.14, h * (0.62 + i * 0.1)], [w * (i === 2 ? 0.6 : 0.84), h * (0.62 + i * 0.1)]], e.id + i, 1)} stroke={i ? t.palette.gray : ink} strokeWidth={i ? 1.6 : 2} />) : null}
    </svg>
    <div style={{ position: "absolute", left: 0, right: 0, top: h * 0.16, textAlign: "center", fontFamily: fam(t.fonts.heading), fontSize: fs, color: ink, lineHeight: 1.1, whiteSpace: "pre-wrap", padding: `0 ${w * 0.08}px` }}>{e.text ?? ""}</div>
  </div>;
};

export const Chart: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, "fade");
  const vals: number[] = e.values || [3, 5, 8]; const labels: string[] = e.labels || [];
  const w = e.w ?? (c.portrait ? 640 : 420), h = e.h ?? (c.portrait ? 460 : 260);
  const max = Math.max(...vals, 1), n = vals.length, bw = (w / n) * 0.56;
  const colors: string[] = (e.colors || ["gray", "yellow", "accent"]).map((x: string) => col(t, x));
  return <div style={{ ...posStyle(e, c, env), width: w, height: h + 60 }}>
    <svg width={w} height={h + 60} style={{ overflow: "visible" }}>
      <path d={wobblyPath([[0, h], [w, h]], e.id + "ax", 1.2)} stroke={t.ink} strokeWidth={3} fill="none" strokeLinecap="round" />
      {vals.map((v, i) => { const k = prog(c.f, e.in + Math.round(i * c.fps * (e.stagger ?? 0.35)), Math.round(c.fps * 0.5), EASE.out); const bh = (v / max) * (h - 20) * k; const x = (i + 0.5) * (w / n) - bw / 2;
        return <g key={i}><path d={wobblyPath([[x, h], [x, h - bh], [x + bw, h - bh], [x + bw, h]], e.id + i, 1.2)} fill={colors[i % colors.length]} stroke={t.ink} strokeWidth={2.4} strokeLinejoin="round" />
          {labels[i] ? <text x={x + bw / 2} y={h + 40} textAnchor="middle" fontFamily={t.fonts.label} fontSize={c.portrait ? 34 : 22} fill={t.palette.label}>{labels[i]}</text> : null}</g>; })}
    </svg></div>;
};

export const Shape: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const env = envelope(e, c, e.anim || "fade");
  const x = e.x * 1000, y = e.y * c.H, w = e.w ?? 200, h = e.h ?? 100;
  const fill = e.fill ? col(t, e.fill) : "none", stroke = e.stroke === "none" ? "none" : col(t, e.stroke, t.ink), sw = e.width ?? 3;
  const hand = (t as any).id === "B1" || (t as any).id === "B2";
  let d = "";
  if (e.shape === "circle") d = hand ? scribbleEllipse(x, y, w / 2, h / 2, e.id, 1.0) : `M${x - w / 2},${y} a${w / 2},${h / 2} 0 1 0 ${w},0 a${w / 2},${h / 2} 0 1 0 ${-w},0`;
  else if (e.shape === "line") d = wobblyPath([[x - w / 2, y], [x + w / 2, y + (e.h ?? 0)]], e.id, hand ? 1.5 : 0);
  else if (e.shape === "path" && e.d) d = e.d;
  else d = hand ? wobblyPath([[x - w / 2, y - h / 2], [x + w / 2, y - h / 2], [x + w / 2, y + h / 2], [x - w / 2, y + h / 2]], e.id, 1.4, true) : `M${x - w / 2},${y - h / 2} h${w} v${h} h${-w} Z`;
  return <Svg H={c.H} a={env.a}><path d={d} fill={fill} stroke={stroke} strokeWidth={sw} strokeLinejoin="round" strokeLinecap="round" /></Svg>;
};

export const Emote: React.FC<{ e: El; c: Ctx }> = ({ e, c }) => {
  const t = c.t; const ch = c.chars[e.target];
  if (!ch) return null;
  const env = envelope(e, c, "pop");
  const s = ch.scale, hx = ch.x * 1000, hy = ch.y * c.H - 205 * s;
  const sec = (c.f - e.in) / c.fps;
  const side = (e.side ?? ch.facing) as number;
  const ink = t.ink, acc = col(t, e.color, t.palette.accent);
  const k = e.kind || "sweat";
  let g: React.ReactNode = null;
  if (k === "sweat") g = <path d="M0,0 q-7,12 0,16 q7,-4 0,-16" fill="#6FA8DC" stroke={ink} strokeWidth={1.2} transform={`translate(${-side * 34},${-14 + (sec % 1) * 10})`} />;
  else if (k === "sparkle") g = <g fill={col(t, "yellow")} stroke={ink} strokeWidth={1.2}>{[[-40, -36, 1], [38, -44, 0.7], [44, -6, 0.55]].map(([x, y, z], i) => <path key={i} transform={`translate(${x},${y}) scale(${z * (0.8 + 0.25 * Math.sin(sec * 6 + i))})`} d="M0,-12 L3,-3 L12,0 L3,3 L0,12 L-3,3 L-12,0 L-3,-3 Z" />)}</g>;
  else if (k === "question" || k === "exclaim") g = <text x={side * 38} y={-30 + Math.sin(sec * 5) * 2} fontFamily="ComicNeue-Bold" fontSize={44} fill={acc} textAnchor="middle">{k === "question" ? "?" : "!"}</text>;
  else if (k === "heart") g = <path transform={`translate(${side * 36},${-40 - sec * 10}) scale(0.35)`} d="M0,34 C-40,6 -42,-22 -22,-30 C-10,-35 -2,-26 0,-18 C2,-26 10,-35 22,-30 C42,-22 40,6 0,34 Z" fill={acc} stroke={ink} strokeWidth={4} />;
  else if (k === "zzz") g = <text x={side * 30} y={-36 - (sec % 1.5) * 8} fontFamily="ComicNeue-Bold" fontSize={26} fill={t.palette.gray}>z Z</text>;
  else if (k === "idea") g = <g transform={`translate(${side * 4},-58) scale(0.36)`}>{ICONS.bulb({ ink, fill: col(t, "yellow"), paper: t.paper, p: 1 })}</g>;
  else if (k === "anger") g = <path transform={`translate(${-side * 24},-26)`} d="M-6,-2 q3,-4 0,-8 M2,-6 q4,-3 8,0 M2,2 q3,4 0,8 M-6,6 q-4,3 -8,0" stroke={acc} strokeWidth={2.4} fill="none" strokeLinecap="round" />;
  else if (k === "lines") g = <g stroke={ink} strokeWidth={2} strokeLinecap="round">{[-1, 0, 1].map((i) => <path key={i} d={`M${-side * (44 + i * 2)},${i * 14} h${-side * 14}`} />)}</g>;
  return <Svg H={c.H} a={env.a}><g transform={`translate(${hx},${hy}) scale(${s})`}><g transform={`scale(${env.s})`}>{g}</g></g></Svg>;
};
