// The one composition. Every project renders through this component; the style tokens decide the look.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import type { Timeline, Scene, El, Cue } from "./types";
import { tokens, SAFE, Tokens } from "../styles/tokens";
import { Background, Television, SignalCut } from "../styles/Backgrounds";
import { Stickman, resolveChar } from "../characters/Stickman";
import { Heading, TextEl, Prop, Icon, Arrow, Underline, Circle, Counter, Sticky, Chart, Shape, Emote, Ctx } from "../elements/Elements";
import { loadFonts, fam } from "./fonts";
import { EASE, prog, lerp, keyAt } from "./anim";

loadFonts();

export function captionGeometry(t: Tokens, portrait: boolean, H: number) {
  const c = t.caption as any;
  const size = c.size[portrait ? "9:16" : "16:9"] as number;
  const x = portrait ? (SAFE.left + (1 - SAFE.left - SAFE.right) / 2) * 1000 : 500;
  const y = portrait ? H * (1 - SAFE.bottom) - size * 0.75 - 12 : H * (c.y16x9 as number);
  const maxW = portrait ? 1000 * (1 - SAFE.left - SAFE.right) : 900;
  return { size, x, y, maxW, bandTop: y - size * 0.5 - 50 };
}

const visible = (e: El, f: number) => f >= e.in && (e.out == null || f < e.out);

const SceneView: React.FC<{ s: Scene; f: number; c: Omit<Ctx, "chars">; tl: Timeline; bandTop: number }> = ({ s, f, c, tl, bandTop }) => {
  const t = c.t;
  // characters first: emotes need their positions
  const chars: Ctx["chars"] = {};
  const defScale = c.portrait ? 2.0 : 1.05;
  const resolved: Record<string, ReturnType<typeof resolveChar>> = {};
  for (const e of s.elements) if (e.type === "character" && f >= e.in) {
    const st = resolveChar(e.keys, f, c.fps, e.scale ?? defScale);
    resolved[e.id] = st; chars[e.char || e.id] = { x: st.x, y: st.y, scale: st.scale, facing: st.facing };
  }
  const ctx: Ctx = { ...c, chars };
  // camera: style push across the scene + authored keys
  const push = ((t.camera as any).push as number) * prog(f, s.start, s.end - s.start, EASE.smooth);
  let z = 1, fx = 0.5, fy = 0.5;
  const ki = keyAt(s.camera, f);
  if (ki >= 0) {
    const k = s.camera[ki], p0 = ki > 0 ? s.camera[ki - 1] : { zoom: 1, x: 0.5, y: 0.5 };
    const p = prog(f, k.f, k.dur, EASE.inOut);
    z = lerp(p0.zoom, k.zoom, p); fx = lerp(p0.x, k.x, p); fy = lerp(p0.y, k.y, p);
  }
  z *= 1 + push;
  const tf = `translate(${500}px,${c.H / 2}px) scale(${z}) translate(${-fx * 1000}px,${-fy * c.H}px)`;
  const items = s.elements.filter((e) => visible(e, f)).map((e) => {
    switch (e.type) {
      case "character": {
        const st = resolved[e.id]; if (!st) return null;
        const a = e.in > s.start ? prog(f, e.in, 6, EASE.smooth) : 1;
        const out = e.out != null ? 1 - prog(f, e.out - 6, 6, EASE.smooth) : 1;
        return <svg key={e.id} width={1000} height={c.H} viewBox={`0 0 1000 ${c.H}`} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
          <Stickman t={t} st={st} look={{ ...(tl.cast[e.char || e.id] || {}), ...(e.look || {}) }} f={f} fps={c.fps} H={c.H} id={e.char || e.id} alpha={a * out} /></svg>;
      }
      case "heading": return <Heading key={e.id} e={e} c={ctx} />;
      case "text": return <TextEl key={e.id} e={e} c={ctx} />;
      case "prop": return <Prop key={e.id} e={e} c={ctx} />;
      case "icon": return <Icon key={e.id} e={e} c={ctx} />;
      case "arrow": return <Arrow key={e.id} e={e} c={ctx} />;
      case "underline": return <Underline key={e.id} e={e} c={ctx} />;
      case "circle": return <Circle key={e.id} e={e} c={ctx} />;
      case "counter": return <Counter key={e.id} e={e} c={ctx} />;
      case "sticky": return <Sticky key={e.id} e={e} c={ctx} />;
      case "chart": return <Chart key={e.id} e={e} c={ctx} />;
      case "shape": return <Shape key={e.id} e={e} c={ctx} />;
      case "emote": return <Emote key={e.id} e={e} c={ctx} />;
      default: return null;
    }
  });
  return <div style={{ position: "absolute", left: 0, top: 0, width: 1000, height: c.H, overflow: "hidden" }}>
    <div style={{ position: "absolute", left: 0, top: 0, width: 1000, height: c.H, transform: tf, transformOrigin: "0 0" }}>
      <Background t={t} H={c.H} bg={s.bg} bandTop={bandTop} seed={tl.project + s.id} />
      {items}
    </div>
  </div>;
};

const Caption: React.FC<{ cue: Cue; f: number; t: Tokens; g: ReturnType<typeof captionGeometry> }> = ({ cue, f, t, g }) => {
  const c = t.caption as any;
  const a = Math.min(prog(f, cue.start, 3, EASE.smooth), 1 - prog(f, cue.end - 3, 3, EASE.smooth));
  const st: React.CSSProperties = {
    position: "absolute", left: g.x, top: g.y, transform: "translate(-50%,-50%)", whiteSpace: "nowrap", maxWidth: g.maxW + 60,
    fontFamily: fam(c.font), fontSize: g.size, color: c.color, lineHeight: 1.2, opacity: a, textTransform: c.upper ? "uppercase" : undefined,
    letterSpacing: c.upper ? g.size * 0.02 : 0, fontWeight: c.font === "Nunito" ? 900 : undefined,
  };
  if (c.box === "pill") Object.assign(st, { background: c.boxColor, padding: `${g.size * 0.22}px ${g.size * 0.55}px`, borderRadius: g.size * 0.42, boxShadow: "0 3px 0 rgba(43,38,34,0.12)" });
  if (c.box === "glow") st.textShadow = "0 0 10px rgba(255,255,255,0.45), 0 0 2px rgba(255,255,255,0.6)";
  if (c.box === "outline") { (st as any).WebkitTextStroke = `${g.size * 0.11}px #101114`; (st as any).paintOrder = "stroke fill"; st.textShadow = `0 ${g.size * 0.06}px 0 rgba(0,0,0,0.6)`; }
  return <div style={st}>{cue.text}</div>;
};

export const Video: React.FC<Timeline> = (tl) => {
  const f = useCurrentFrame();
  const t = tokens(tl.style);
  const portrait = tl.aspect === "9:16";
  const H = (1000 * tl.height) / tl.width;
  const g = captionGeometry(t, portrait, H);
  const scenes = tl.scenes || [];
  let k = scenes.findIndex((s) => f >= s.start && f < s.end);
  if (k < 0) k = scenes.length - 1;
  const s = scenes[k];
  const c = { f, fps: tl.fps, H, t, portrait };
  const tr = s?.transition || "cut";
  const T = tr === "cut" || tr === "signal" ? 0 : Math.round(tl.fps * 0.3);
  const inT = k > 0 && T > 0 && f - s.start < T;
  const p = inT ? prog(f, s.start, T, EASE.inOut) : 1;
  let curStyle: React.CSSProperties = {};
  if (inT && tr === "fade") curStyle = { opacity: p };
  if (inT && tr === "slide") curStyle = { transform: `translateX(${(1 - p) * 1000}px)` };
  if (inT && tr === "wipe") curStyle = { clipPath: `inset(0 ${(1 - p) * 100}% 0 0)` };
  const cue = tl.captions ? (tl.cues || []).find((q) => f >= q.start && f < q.end) : undefined;
  const tv = (t as any).television as number | undefined;
  return (
    <AbsoluteFill style={{ backgroundColor: t.paper }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: 1000, height: H, transform: `scale(${tl.width / 1000})`, transformOrigin: "0 0", overflow: "hidden" }}>
        {s ? <>
          {inT ? <div style={{ position: "absolute", inset: 0, transform: tr === "slide" ? `translateX(${-p * 1000}px)` : undefined }}><SceneView s={scenes[k - 1]} f={f} c={c} tl={tl} bandTop={g.bandTop} /></div> : null}
          <div style={{ position: "absolute", inset: 0, ...curStyle }}><SceneView s={s} f={f} c={c} tl={tl} bandTop={g.bandTop} /></div>
          {tr === "signal" && k > 0 && f - s.start < 4 ? <SignalCut H={H} k={f - s.start} seed={s.id} bandTop={g.bandTop} /> : null}
        </> : null}
        {tl.label && tl.style === "B3" ? <div style={{ position: "absolute", left: 60, top: portrait ? H * 0.06 : 36, fontFamily: fam("Poppins-Bold"), fontSize: portrait ? 22 : 14, letterSpacing: 3, color: "#6E7073", textTransform: "uppercase" }}>{tl.label}</div> : null}
        {cue ? <Caption cue={cue} f={f} t={t} g={g} /> : null}
        {tv ? <Television H={H} f={f} intensity={tv} /> : null}
      </div>
    </AbsoluteFill>
  );
};
