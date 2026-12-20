// Style backgrounds and finishes.
// B1 near-white paper with an extremely faint broad grid that stops above the caption band.
// B2 warm matte paper (optional wood table / floor / wall band).
// B3 dark field with vignette; the television finish is a separate overlay applied once to the composite.
// B4 painted 2D settings with ink contours: night | interior | street | day | dark.
import React from "react";
import type { Tokens } from "./tokens";
import { col } from "./tokens";
import { rng, wobblyPath } from "../engine/anim";

export const Background: React.FC<{ t: Tokens; H: number; bg: Record<string, any>; bandTop: number; seed: string }> = ({ t, H, bg, bandTop, seed }) => {
  const id = (t as any).id as string;
  const paper = bg.color ? col(t, bg.color) : t.paper;
  if (id === "B1") {
    const g = t.grid as any; const lines: React.ReactNode[] = [];
    if (bg.grid !== false) {
      const top = bg.gridTo ? bg.gridTo * H : bandTop;
      for (let x = g.spacing; x < 1000; x += g.spacing) lines.push(<path key={"x" + x} d={`M${x},0 V${top}`} />);
      for (let y = g.spacing; y < top; y += g.spacing) lines.push(<path key={"y" + y} d={`M0,${y} H1000`} />);
    }
    return <svg width={1000} height={H} style={{ position: "absolute", left: 0, top: 0 }}><rect width={1000} height={H} fill={paper} /><g stroke={g.color} strokeWidth={g.width}>{lines}</g>{ground(t, H, bg, seed)}</svg>;
  }
  if (id === "B2") {
    return <svg width={1000} height={H} style={{ position: "absolute", left: 0, top: 0 }}>
      <defs><filter id="paper-grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves={2} seed={7} /><feColorMatrix values="0 0 0 0 0.35  0 0 0 0 0.28  0 0 0 0 0.2  0 0 0 0.07 0" /></filter></defs>
      <rect width={1000} height={H} fill={paper} />
      {bg.wall ? <rect width={1000} height={(bg.wallTo ?? 0.7) * H} fill={col(t, bg.wall === true ? "wall" : bg.wall)} /> : null}
      {ground(t, H, bg, seed)}
      <rect width={1000} height={H} filter="url(#paper-grain)" />
    </svg>;
  }
  if (id === "B3") {
    return <svg width={1000} height={H} style={{ position: "absolute", left: 0, top: 0 }}>
      <defs><radialGradient id="b3v" cx="50%" cy="45%" r="75%"><stop offset="0%" stopColor="#151718" /><stop offset="70%" stopColor={paper} /><stop offset="100%" stopColor="#030303" /></radialGradient></defs>
      <rect width={1000} height={H} fill="url(#b3v)" />{ground(t, H, bg, seed)}</svg>;
  }
  return <B4Setting t={t} H={H} bg={bg} seed={seed} />;
};

// optional ground line / table / floor for any style (bg.ground)
function ground(t: Tokens, H: number, bg: Record<string, any>, seed: string): React.ReactNode {
  const id = (t as any).id; const gy = (bg.groundY ?? 0.78) * H;
  if (!bg.ground || bg.ground === "none") return null;
  if (bg.ground === "line") return <path d={wobblyPath([[60, gy], [500, gy + 2], [940, gy - 1]], seed + "g", 1.5)} stroke={id === "B3" ? t.palette.dim : t.palette.gray} strokeWidth={2} fill="none" strokeLinecap="round" />;
  const wood = col(t, "wood", "#CDA67C"), dark = col(t, "woodDark", "#B48A5F");
  if (bg.ground === "table") {
    const r = rng(seed + "t"); const planks: React.ReactNode[] = [];
    for (let i = 1; i < 4; i++) { const y = gy + ((H - gy) * i) / 4; planks.push(<path key={i} d={wobblyPath([[0, y], [1000, y + (r() - 0.5) * 4]], seed + i, 1.2)} stroke={dark} strokeWidth={1.6} fill="none" />); }
    return <g><rect x={0} y={gy} width={1000} height={H - gy} fill={wood} />{planks}<path d={wobblyPath([[0, gy], [1000, gy]], seed + "te", 1)} stroke={t.ink} strokeWidth={2.4} fill="none" /></g>;
  }
  if (bg.ground === "floor") {
    const lines: React.ReactNode[] = [];
    for (let i = -6; i <= 6; i++) lines.push(<path key={i} d={`M${500 + i * 40},${gy} L${500 + i * 190},${H}`} stroke={dark} strokeWidth={1.4} />);
    return <g><rect x={0} y={gy} width={1000} height={H - gy} fill={wood} />{lines}<path d={wobblyPath([[0, gy], [1000, gy]], seed + "fe", 1)} stroke={t.ink} strokeWidth={2.2} fill="none" /></g>;
  }
  return null;
}

const B4Setting: React.FC<{ t: Tokens; H: number; bg: Record<string, any>; seed: string }> = ({ t, H, bg, seed }) => {
  const P = t.palette as any; const ink = "#14161B"; const setting = bg.setting || "night";
  const r = rng(seed + setting);
  const day = setting === "day";
  const skyTop = day ? "#8FB8D6" : P.sky, skyLow = day ? "#DCE8EE" : P.skyLow;
  const gy = (bg.groundY ?? (setting === "interior" ? 0.74 : 0.8)) * H;
  const buildings = (y0: number, n: number, hMin: number, hMax: number, fill: string, shade: string, lit: number) => {
    const out: React.ReactNode[] = []; let x = -20;
    for (let i = 0; i < n && x < 1020; i++) {
      const w = 90 + r() * 120, h = hMin + r() * (hMax - hMin), top = y0 - h;
      const wins: React.ReactNode[] = [];
      for (let wy = top + 24; wy < y0 - 30; wy += 38) for (let wx = x + 16; wx < x + w - 24; wx += 30)
        if (r() < lit) wins.push(<rect key={`${wx},${wy}`} x={wx} y={wy} width={14} height={20} fill={day ? "#BFD3E0" : P.yellow} opacity={day ? 0.9 : 0.75 + r() * 0.25} />);
        else if (!day) wins.push(<rect key={`${wx},${wy}`} x={wx} y={wy} width={14} height={20} fill="#1E2738" />);
      out.push(<g key={i}><rect x={x} y={top} width={w} height={h + 4} fill={fill} stroke={ink} strokeWidth={3} /><rect x={x + w * 0.8} y={top} width={w * 0.2} height={h + 4} fill={shade} />{wins}</g>);
      x += w + 6 + r() * 24;
    }
    return out;
  };
  return <svg width={1000} height={H} style={{ position: "absolute", left: 0, top: 0 }}>
    <defs>
      <linearGradient id="b4sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={skyTop} /><stop offset="100%" stopColor={skyLow} /></linearGradient>
      <radialGradient id="b4glow"><stop offset="0%" stopColor={P.yellow} stopOpacity={0.55} /><stop offset="100%" stopColor={P.yellow} stopOpacity={0} /></radialGradient>
    </defs>
    <rect width={1000} height={H} fill={setting === "interior" ? P.wall : "url(#b4sky)"} />
    {setting === "dark" ? null : setting === "interior" ? <g>
      <rect x={560} y={H * 0.16} width={300} height={H * 0.3} fill="url(#b4sky)" stroke={ink} strokeWidth={5} /><circle cx={800} cy={H * 0.22} r={22} fill={P.cream} opacity={0.9} />
      <path d={`M710,${H * 0.16} V${H * 0.46} M560,${H * 0.31} H860`} stroke={ink} strokeWidth={4} />
      <circle cx={180} cy={H * 0.28} r={180} fill="url(#b4glow)" />
      <path d={`M150,${H * 0.2} h60 l-12,-40 h-36 z`} fill={P.yellow} stroke={ink} strokeWidth={3} /><path d={`M180,${H * 0.2} V${gy}`} stroke={ink} strokeWidth={4} />
      <rect x={0} y={gy} width={1000} height={H - gy} fill={P.floor} /><path d={`M0,${gy} H1000`} stroke={ink} strokeWidth={4} />
      <rect x={0} y={gy - 16} width={1000} height={16} fill="#33404F" stroke={ink} strokeWidth={3} />
    </g> : <g>
      {!day ? <g><circle cx={790} cy={H * 0.14} r={46} fill={P.cream} opacity={0.92} /><circle cx={790} cy={H * 0.14} r={110} fill={P.cream} opacity={0.07} /></g> : <circle cx={200} cy={H * 0.12} r={50} fill="#FFF3C4" />}
      {buildings(gy - H * 0.05, 9, H * 0.12, H * 0.3, day ? "#B6C2C9" : "#26324A", day ? "#9DAAB2" : "#1D2738", 0.25)}
      {buildings(gy, 8, H * 0.08, H * 0.22, day ? "#C9B79C" : "#33415C", day ? "#B19F84" : "#28344B", 0.35)}
      <rect x={0} y={gy} width={1000} height={H - gy} fill={day ? "#8C9A7A" : P.floor} /><path d={`M0,${gy} H1000`} stroke={ink} strokeWidth={4} />
      {setting === "street" ? <g><rect x={0} y={gy + (H - gy) * 0.35} width={1000} height={(H - gy) * 0.3} fill="#22272F" />
        {[100, 350, 600, 850].map((x) => <rect key={x} x={x} y={gy + (H - gy) * 0.49} width={80} height={6} fill={P.cream} opacity={0.7} />)}
        <path d={`M860,${gy} V${gy - H * 0.3} q0,-20 -40,-20`} stroke={ink} strokeWidth={8} fill="none" /><circle cx={812} cy={gy - H * 0.3 - 14} r={14} fill={P.yellow} stroke={ink} strokeWidth={3} />
        <path d={`M812,${gy - H * 0.3} L740,${gy} H884 Z`} fill={P.yellow} opacity={0.12} /></g> : null}
    </g>}
  </svg>;
};

// B3 television finish: scanlines, vignette, slight beam flicker. One pass on the whole composite.
export const Television: React.FC<{ H: number; f: number; intensity: number }> = ({ H, f, intensity }) => {
  const fl = 0.5 + 0.5 * Math.sin(f * 2.3) * Math.sin(f * 0.7);
  return <div style={{ position: "absolute", left: 0, top: 0, width: 1000, height: H, pointerEvents: "none" }}>
    <div style={{ position: "absolute", inset: 0, background: `repeating-linear-gradient(to bottom, rgba(0,0,0,${0.22 * intensity}) 0px, rgba(0,0,0,${0.22 * intensity}) 1px, rgba(0,0,0,0) 1px, rgba(0,0,0,0) 3px)` }} />
    <div style={{ position: "absolute", inset: 0, background: `radial-gradient(ellipse at 50% 46%, rgba(0,0,0,0) 55%, rgba(0,0,0,${0.55 * intensity + 0.2}) 100%)` }} />
    <div style={{ position: "absolute", inset: 0, background: `rgba(255,255,255,${0.012 + 0.012 * fl * intensity})` }} />
  </div>;
};

// B3 cut: a brief signal displacement for the first frames of a scene (kept out of the caption band)
export const SignalCut: React.FC<{ H: number; k: number; seed: string; bandTop: number }> = ({ H, k, seed, bandTop }) => {
  const r = rng(seed + k);
  return <svg width={1000} height={H} style={{ position: "absolute", left: 0, top: 0, pointerEvents: "none" }}>
    {Array.from({ length: 7 }, (_, i) => { const y = r() * (bandTop - 40); return <rect key={i} x={r() * 300 - 150} y={y} width={1000} height={4 + r() * 22} fill="#E8E8E4" opacity={0.08 + r() * 0.12} />; })}
  </svg>;
};
