#!/usr/bin/env python3
"""Render mode Q (moderngl-v2 default): one exposure per frame at a light supersample, with GPU motion blur from a
velocity buffer that carries CHARACTER motion as well as camera motion, then FXAA, then an area downscale.

Why (stiick_review_mgl2 / LEARNINGS.md): the shipped path (V0) draws 5 full exposures per frame (shutter accumulation)
at 1.5x = 1620x2880; on GitHub's Mesa llvmpipe ~95 % of the time is pixel shading, so 5 exposures cost ~5x. Q draws ONE
exposure and rebuilds the motion smear in post:

  geometry   the frame's mesh at t = f/fps (drawn) and at the shutter-open time t - s/2 (s = 0.23 frame, 0.253 in
             fast spans, the same shutter V0 integrates over). Both come from scene.geometry() (Python, ~0.06 s each on
             EPYC 7763). Parts are matched by their Mesh.add order and signature (vertex count, kind, slot); unmatched
             parts (a mouth or lid that swaps shape) and jumps > 0.5 m fall back to camera-only motion.
  velocity   model.vert/model.frag write a second colour target: the screen displacement over the whole shutter,
             0.8 x 2 x (clip(t) - clip(t_open)) in target pixels (V0's 5 samples span +-0.4 shutter); the sky writes the
             camera's rotation the same way.
  prepass    optional depth-only pass (same vertex shader, invariant gl_Position, same discards) so the expensive
             model.frag runs once per pixel instead of once per overlapping surface.
  blur       McGuire et al. 2012 reconstruction filter: tile max (T px) -> 3x3 neighbour max -> depth-aware gather,
             8 taps along the neighbourhood's dominant motion + 8 along the pixel's own motion (Jimenez 2014), so a
             moving arm smears OVER the still background and keeps its own direction. Runs on the graded frame.
  AA         FXAA at the supersampled size, then cv2 INTER_AREA to the output size, then a light unsharp mask
             (0.35, sigma 0.8 px) that gives back the edge crispness V0 got from 1.5x + its finish unsharp.
  look       everything else is the engine/house look as shipped: same model / costume / finish shaders and uniforms;
             finish.frag's mipOffset is set to log2(target/1620) so its AO radius and bloom mips cover the same screen
             area as V0's 1.5x target.

  cls = qmode.quality_renderer(grammar.styled_renderer(Renderer), **qmode.MODES["Q"])
  r = cls(scene, 1080, style_cfg, words); frame = r.draw(f)      # BGR uint8, output size; r.split = per-frame timing
"""
import difflib
import math
import os
import time

import numpy as np

MODES = {
    # name: supersample factor, depth prepass, motion blur, FXAA
    "Q": dict(ss=1.25, prepass=True, mblur=True, fxaa=True, sharpen=0.35),       # the default (Stage B pick)
    "Q125": dict(ss=1.25, prepass=True, mblur=True, fxaa=True),                  # Q without the output unsharp
    "Q133": dict(ss=4 / 3, prepass=True, mblur=True, fxaa=True, sharpen=0.35),
    "Q125np": dict(ss=1.25, prepass=False, mblur=True, fxaa=True),
    "Q100": dict(ss=1.0, prepass=True, mblur=True, fxaa=True),
    "Qnb": dict(ss=1.25, prepass=True, mblur=False, fxaa=True),      # diagnostics: no motion blur
    "Qnbnp": dict(ss=1.25, prepass=False, mblur=False, fxaa=True),   # diagnostics: no motion blur, no prepass
    "Qnbpo": dict(ss=1.25, prepass=True, mblur=False, fxaa=True, poff=(0.0, 1.0)),   # diagnostics: prepass, 1-unit depth offset
    "Qs": dict(ss=1.25, prepass=True, mblur=True, fxaa=True, sharpen=0.35),     # + light unsharp at the output size
    "Qpo": dict(ss=1.25, prepass=True, mblur=True, fxaa=True, poff=(0.0, 1.0)),
}
DEFAULT_MODE = "Q"
TILE = 20           # motion-blur tile size in target pixels (>= the largest blur radius we allow / 2)
TAPS = 8           # gather taps per direction (x2 directions)
SPAN = 0.8         # blur over the span V0's 5 shutter samples cover: t +- 0.4 shutter (not the full 0.23-frame shutter)
MAX_JUMP_M = 0.5    # a matched part moving further than this over the half shutter is a mismatch (camera-only)


def render_mode():
    """STIICK_RENDER_MODE: Q (default on moderngl-v2) | Q133 | Q125np | Q100 | V0 (the shipped shutter accumulation)"""
    m = (os.environ.get("STIICK_RENDER_MODE") or DEFAULT_MODE).strip()
    if m != "V0" and m not in MODES:
        raise SystemExit(f"unknown STIICK_RENDER_MODE {m!r} (V0, {', '.join(MODES)})")
    return m


def wrap(cls, mode=None):
    """the renderer class for a render mode (V0 = cls unchanged)"""
    mode = mode or render_mode()
    return cls if mode == "V0" else quality_renderer(cls, **MODES[mode])


def _even(x):
    return int(round(x / 2)) * 2


def match_prev(mT, mA):
    """per-vertex shutter-open positions for the packed vertices of mT (Mesh at t), from mA (Mesh at t_open).
    returns (prev xyz float32 [N,3], fraction of vertices matched)"""
    if not mT.count:
        return None, 1.0
    sig = lambda m: [(x.shape[0], float(x[0, 9]), float(x[0, 10])) for x in m.v]  # noqa: E731
    sT, sA = sig(mT), sig(mA) if (mA is not None and mA.count) else []
    if sT == sA:
        prev = np.concatenate([x[:, :3] for x in mA.v]).astype("f4", copy=False)
        matched = mT.count
    else:
        parts = [x[:, :3] for x in mT.v]
        matched = 0
        for ia, it, n in difflib.SequenceMatcher(None, sA, sT, autojunk=False).get_matching_blocks():
            for q in range(n):
                parts[it + q] = mA.v[ia + q][:, :3]
                matched += mT.v[it + q].shape[0]
        prev = np.concatenate(parts).astype("f4", copy=False)
    cur = np.concatenate([x[:, :3] for x in mT.v])
    jump = np.einsum("ij,ij->i", prev - cur, prev - cur) > MAX_JUMP_M ** 2
    if jump.any():
        prev = prev.copy()
        prev[jump] = cur[jump]
        matched -= int(jump.sum())
    return np.ascontiguousarray(prev, dtype="f4"), matched / mT.count


SKY_FRAG = """
in vec2 uv;
layout(location=0) out vec4 color;
layout(location=1) out vec4 vel;
uniform mat4 vpA;
uniform vec2 velScale;
void main(){
    vec3 d=ray(uv);
    color=vec4(sky(d),360.);
    vec4 c=vp*vec4(d,0.),a=vpA*vec4(d,0.);
    vel=vec4((c.w>1e-4&&a.w>1e-4)?(c.xy/c.w-a.xy/a.w)*velScale:vec2(0.),0.,1.);
}"""

PRE_FRAG = """
in vec3 P,N,Q;
flat in int k;
flat in float seedValue;
void main(){
    // exactly the fragments model.frag discards (the ink shell's front faces, the k==54 window hole)
    if(k==3&&gl_FrontFacing)discard;
    if(k==54&&seedValue==2.&&abs(Q.x)<.75&&abs(Q.z)<.33&&Q.y>.19)discard;
}"""

TILEMAX = """#version 330
uniform sampler2D velT; uniform int T; uniform ivec2 sz; out vec4 o;
void main(){
    ivec2 b=ivec2(gl_FragCoord.xy)*T;
    vec2 best=vec2(0.); float bl=0.;
    for(int y=0;y<T;y++)for(int x=0;x<T;x++){
        vec2 v=texelFetch(velT,min(b+ivec2(x,y),sz-1),0).xy;
        float l=dot(v,v);
        if(l>bl){bl=l;best=v;}
    }
    o=vec4(best,0.,1.);
}"""

NEIGHBOR = """#version 330
uniform sampler2D tileT; uniform ivec2 tsz; out vec4 o;
void main(){
    ivec2 b=ivec2(gl_FragCoord.xy);
    vec2 best=vec2(0.); float bl=0.;
    for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){
        vec2 v=texelFetch(tileT,clamp(b+ivec2(x,y),ivec2(0),tsz-1),0).xy;
        float l=dot(v,v);
        if(l>bl){bl=l;best=v;}
    }
    o=vec4(best,0.,1.);
}"""

GATHER = """#version 330
uniform sampler2D colT,velT,depT,nmT;
uniform int T; uniform vec2 sz; uniform float maxR;
out vec4 o;
const int S=%d;   // taps per direction: S along the neighbourhood's max motion, S along this pixel's own motion
vec2 cl(vec2 v){float l=length(v);return l>maxR?v*(maxR/l):v;}
float cone(float d,float r){return clamp(1.-d/r,0.,1.);}
float cyl(float d,float r){return 1.-smoothstep(.95*r,1.05*r,d);}
float soft(float za,float zb){return clamp(1.-(za-zb)/max(.04,.012*min(za,zb)),0.,1.);}
float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
void main(){
    ivec2 X=ivec2(gl_FragCoord.xy);
    vec4 cx=texelFetch(colT,X,0);
    vec2 vn=cl(.5*texelFetch(nmT,X/T,0).xy);
    float rn=length(vn);
    if(rn<.5){o=cx;return;}
    vec2 vx=cl(.5*texelFetch(velT,X,0).xy);
    float rx=max(length(vx),.5);
    float zx=texelFetch(depT,X,0).a;
    float w=1./rx;
    vec3 sum=cx.rgb*w;
    float j=ign(gl_FragCoord.xy)-.5;
    ivec2 hi=ivec2(sz)-1;
    vec2 own=length(vx)>.5?vx:vn;
    for(int i=0;i<2*S;i++){
        vec2 dir=(i&1)==0?vn:own;          // Jimenez 2014: alternate the dominant and the pixel's own direction
        float t=mix(-1.,1.,(float(i>>1)+.5+.5*j)/float(S));
        vec2 off=dir*t;
        float d=length(off);
        vec2 Y=gl_FragCoord.xy+off;
        ivec2 Yi=clamp(ivec2(floor(Y)),ivec2(0),hi);
        float zy=texelFetch(depT,Yi,0).a;
        float ry=max(length(cl(.5*texelFetch(velT,Yi,0).xy)),.5);
        float f=soft(zy,zx),b=soft(zx,zy);
        float a=f*cone(d,ry)+b*cone(d,rx)+cyl(d,ry)*cyl(d,rx)*2.;
        sum+=a*texture(colT,Y/sz).rgb;
        w+=a;
    }
    o=vec4(sum/w,1.);
}""" % TAPS

FXAA = """#version 330
uniform sampler2D tex; uniform vec2 texel; in vec2 uv; out vec4 color;
float L(vec3 c){return dot(c,vec3(.299,.587,.114));}
void main(){
    vec3 nw=clamp(texture(tex,uv+vec2(-1.,-1.)*texel).rgb,0.,1.), ne=clamp(texture(tex,uv+vec2(1.,-1.)*texel).rgb,0.,1.);
    vec3 sw=clamp(texture(tex,uv+vec2(-1.,1.)*texel).rgb,0.,1.), se=clamp(texture(tex,uv+vec2(1.,1.)*texel).rgb,0.,1.);
    vec3 m=clamp(texture(tex,uv).rgb,0.,1.);
    float lnw=L(nw),lne=L(ne),lsw=L(sw),lse=L(se),lm=L(m);
    float lo=min(lm,min(min(lnw,lne),min(lsw,lse))), hi=max(lm,max(max(lnw,lne),max(lsw,lse)));
    vec2 dir=vec2(-((lnw+lne)-(lsw+lse)),((lnw+lsw)-(lne+lse)));
    float red=max((lnw+lne+lsw+lse)*.25*.125,1./128.);
    float rc=1./(min(abs(dir.x),abs(dir.y))+red);
    dir=clamp(dir*rc,vec2(-8.),vec2(8.))*texel;
    vec3 a=.5*(clamp(texture(tex,uv+dir*(1./3.-.5)).rgb,0.,1.)+clamp(texture(tex,uv+dir*(2./3.-.5)).rgb,0.,1.));
    vec3 b=a*.5+.25*(clamp(texture(tex,uv+dir*-.5).rgb,0.,1.)+clamp(texture(tex,uv+dir*.5).rgb,0.,1.));
    float lb=L(b);
    color=vec4((lb<lo||lb>hi)?a:b,1.);
}"""


def _sub(src, old, new, count=1):
    n = src.count(old)
    if n != count:
        raise RuntimeError(f"qmode: expected {count} x {old!r} in the engine shader, found {n} (engine changed?)")
    return src.replace(old, new)


def quality_renderer(Base, ss=1.25, prepass=True, mblur=True, fxaa=True, max_blur_px=None, poff=None, sharpen=0.0):
    import cv2 as cv
    import moderngl as gl
    import engine.renderer as ER
    from engine.camera import project
    from engine.characters import _palette
    from engine.core import Mesh, V, ease, unit  # noqa: F401
    from engine.lighting import SUNS, sunlight  # noqa: F401

    class QualityRenderer(Base):
        q_cfg = dict(ss=ss, prepass=prepass, mblur=mblur, fxaa=fxaa, poff=poff, sharpen=sharpen)

        def __init__(self, scene, width, *a, **k):
            h = width * 16 // 9
            size = (_even(width * ss), _even(h * ss))
            saved = dict(ER.SUPERSAMPLE)
            ER.SUPERSAMPLE[width] = size
            try:
                super().__init__(scene, width, *a, **k)
            finally:
                ER.SUPERSAMPLE.clear(); ER.SUPERSAMPLE.update(saved)
            ctx = self.ctx
            self.size = size
            self.split = []
            self.maxR = float(max_blur_px or 40.0 * size[1] / 1920)      # half-extent cap, target px (40 px at 1080)
            src = ER._code("common.glsl").replace("#scene", scene.shader or
                                                    "\nvoid deform(inout vec3 p,inout vec3 n){}\n"
                                                    "void paint(inout vec3 col,int k,vec3 p,vec3 n,float nl,float a,float grit){}\n")
            vert = ER._code("model.vert")
            vert = _sub(vert, "in vec3 pos,nrm,uv3;", "in vec3 pos,nrm,uv3,prevPos;\nuniform mat4 vpA;\nout vec4 Cc,Ca;\ninvariant gl_Position;")
            vert = _sub(vert, "gl_Position=vp*vec4(P,1.);",
                        "gl_Position=vp*vec4(P,1.);Cc=gl_Position;vec3 PA=prevPos,NA=nrm;if(k==20)deform(PA,NA);Ca=vpA*vec4(PA,1.);")
            frag = ER._code("model.frag").replace("#costume", ER._code("costume.glsl"))
            frag = _sub(frag, "out vec4 color;", "layout(location=0) out vec4 color;\nlayout(location=1) out vec4 vel;\nin vec4 Cc,Ca;\nuniform vec2 velScale;")
            frag = _sub(frag, "color=vec4(col,dist);", "color=vec4(col,dist);vel=vec4((Cc.xy/Cc.w-Ca.xy/Ca.w)*velScale,0.,1.);")
            self.model = ctx.program(vertex_shader=src + vert, fragment_shader=src + frag)
            self.qsky = ctx.program(vertex_shader=src + ER.quad, fragment_shader=src + SKY_FRAG)
            self.qsky_vao = ctx.vertex_array(self.qsky, [])
            self.pre = ctx.program(vertex_shader=src + vert, fragment_shader=src + PRE_FRAG) if prepass else None
            for p in (self.model, self.qsky):
                ER._set_uniform(p, letters=1, field=2, shade=3, actor=4, source=5, signs=6, texel=(1 / size[0], 1 / size[1]),
                                velScale=(float(size[0]), float(size[1])))
            # finish.frag: AO radius + bloom mips over the same screen area as V0's 1620-wide target
            ER._set_uniform(self.post, mipOffset=math.log2(size[0] / 1620.0) if width == 1080 else 0.0)
            ER._set_uniform(self.model, velScale=(float(size[0]) * SPAN, float(size[1]) * SPAN))
            ER._set_uniform(self.qsky, velScale=(float(size[0]) * SPAN, float(size[1]) * SPAN))

            def vao(prog, buf, idx, prevbuf=None):
                names = [("3f", "pos", 12), ("3f", "nrm", 12), ("3f", "uv3", 12), ("f", "kind", 4), ("f", "seed", 4)]
                fmt, use = [], []
                for f_, n_, b_ in names:
                    if n_ in prog:
                        fmt.append(f_); use.append(n_)
                    else:
                        fmt.append(f"{b_}x")
                content = [(buf, " ".join(fmt), *use)]
                if "prevPos" in prog:
                    content.append((prevbuf, "3f", "prevPos") if prevbuf is not None else (buf, "3f 32x", "prevPos"))
                return ctx.vertex_array(prog, content, idx)

            m = Mesh()
            scene.world(m)
            self.qland = None
            if m.count:
                lv, li = (ctx.buffer(x) for x in m.pack())
                self.qland = (vao(self.model, lv, li), vao(self.pre, lv, li) if prepass else None)
            self.prevbuf = ctx.buffer(reserve=max(1, self.buf.size * 12 // 44), dynamic=True)
            self.qpeople = (vao(self.model, self.buf, self.idx, self.prevbuf), vao(self.pre, self.buf, self.idx, self.prevbuf) if prepass else None)

            depth_rb = self.img.depth_attachment
            self.vel = ctx.texture(size, 2, dtype="f2")
            self.vel.filter = (gl.NEAREST, gl.NEAREST); self.vel.repeat_x = self.vel.repeat_y = False
            self.img_mrt = ctx.framebuffer([self.ct, self.vel], depth_rb)
            self.pre_fb = ctx.framebuffer(depth_attachment=depth_rb) if prepass else None
            self.final_tex = self.final.color_attachments[0]
            self.final_tex.repeat_x = self.final_tex.repeat_y = False
            quad = "#version 330\n" + ER.quad
            if mblur:
                tsz = (math.ceil(size[0] / TILE), math.ceil(size[1] / TILE))
                self.tsz = tsz
                mk = lambda s: ctx.texture(s, 2, dtype="f2")  # noqa: E731
                self.tile_tex, self.nm_tex = mk(tsz), mk(tsz)
                for t_ in (self.tile_tex, self.nm_tex):
                    t_.filter = (gl.NEAREST, gl.NEAREST)
                self.tile_fb, self.nm_fb = ctx.framebuffer([self.tile_tex]), ctx.framebuffer([self.nm_tex])
                self.p_tile = ctx.program(vertex_shader=quad, fragment_shader=TILEMAX)
                self.p_nm = ctx.program(vertex_shader=quad, fragment_shader=NEIGHBOR)
                self.p_gather = ctx.program(vertex_shader=quad, fragment_shader=GATHER)
                self.v_tile, self.v_nm, self.v_gather = (ctx.vertex_array(p, []) for p in (self.p_tile, self.p_nm, self.p_gather))
                self.mb_tex = ctx.texture(size, 4, dtype="f2")
                self.mb_tex.repeat_x = self.mb_tex.repeat_y = False
                self.mb_fb = ctx.framebuffer([self.mb_tex])
                ER._set_uniform(self.p_tile, velT=8, T=TILE, sz=size)
                ER._set_uniform(self.p_nm, tileT=9, tsz=tsz)
                ER._set_uniform(self.p_gather, colT=10, velT=8, depT=11, nmT=12, T=TILE, sz=(float(size[0]), float(size[1])), maxR=self.maxR)
            self.p_fx = ctx.program(vertex_shader=quad, fragment_shader=FXAA)
            self.v_fx = ctx.vertex_array(self.p_fx, [])
            self.fx_tex = ctx.texture(size, 4)
            self.fx_fb = ctx.framebuffer([self.fx_tex])
            ER._set_uniform(self.p_fx, tex=13, texel=(1 / size[0], 1 / size[1]))
            self._geom_s = 0.0
            self._stat = {}

        # ---------------------------------------------------------------------------------------- one exposure
        def _exposure(self, t, weight, prev=None):
            """draw the frame at time t into self.img_mrt (colour + eye distance in ct, shutter displacement in vel)
            and post-process it into self.final (overwrite; weight is ignored: Q draws one exposure).
            prev = (t_open, Mesh at t_open, vp at t_open) or None (no object motion, no camera motion)."""
            ctx = self.ctx
            g0 = time.perf_counter()
            eye, basis, lens, vp, focus = project(self.current.spline(t))
            m = self.scene.geometry(t, eye, self.current)
            geom, flakes, soles = m.pack(), m.air.pack(), m.soles[:20]
            if prev is not None:
                tA, mA, vpA = prev
                pp, frac = match_prev(m, mA)
            else:
                vpA, pp, frac = vp, (np.concatenate([x[:, :3] for x in m.v]).astype("f4") if m.count else None), 1.0
            self._stat = dict(matched=round(frac, 4))
            self._geom_s += time.perf_counter() - g0
            pads = np.zeros((40, 3), "f4")
            if soles:
                pads[: 2 * len(soles)] = np.reshape(soles, (-1, 3))
            ER._set_uniform(self.model, pads=pads, count=len(soles))
            if geom is not None:
                v, i = geom
                for buf, data in [(self.buf, v), (self.idx, i), (self.prevbuf, pp)]:
                    if data.nbytes > buf.size:
                        buf.orphan(data.nbytes)
                    buf.write(data)
            loc = sunlight(eye - basis[:, 2] * focus, 12.0, self.light, self.sh.width)
            args = dict(light=self.light, eye=eye, basis=basis.T, lens=lens, vp=vp.T, localSun=loc.T, sec=t + self.scene.audio_start,
                        storm=self.storm, dawn=self.dawn, wide=ease(12, 82, focus), rimGain=self.current.rim, **m.uniforms)
            ER._set_uniform(self.model, palette=_palette(m, self.scene.cast), trace=False, vpA=vpA.T)
            self.elements = i.size if geom is not None else 0
            # dynamic (character) shadow map
            self.dynamic.use(); self.dynamic.clear()
            ctx.enable(gl.DEPTH_TEST)
            ER._set_uniform(self.depth, vp=loc.T)
            if geom is not None:
                self.cast.render(vertices=i.size)
            # colour + velocity
            self.img_mrt.depth_mask = True
            self.img_mrt.use(); self.img_mrt.clear()
            self.signs.use(6); self.letters.use(1); self.field.use(2); self.sun.use(3); self.sh.use(4)
            ctx.disable(gl.DEPTH_TEST)
            ER._set_uniform(self.qsky, vpA=vpA.T, **args)
            self.qsky_vao.render(vertices=3)
            ctx.enable(gl.DEPTH_TEST)
            ER._set_uniform(self.model, **args)
            if prepass:
                ER._set_uniform(self.pre, **{k_: v_ for k_, v_ in args.items()})
                self.pre_fb.depth_mask = True
                self.pre_fb.use()
                ctx.depth_func = "<"
                if poff:        # prepass depth a hair farther, so the colour pass's own surface always passes '<='
                    ctx.polygon_offset = tuple(poff)
                if self.qland:
                    self.qland[1].render()
                if geom is not None:
                    self.qpeople[1].render(vertices=i.size)
                if poff:
                    ctx.polygon_offset = (0.0, 0.0)
                self.img_mrt.depth_mask = False
                self.img_mrt.use()
                ctx.depth_func = "<="
            if self.qland:
                self.qland[0].render()
            if geom is not None:
                self.qpeople[0].render(vertices=i.size)
            ctx.depth_func = "<"
            self.img_mrt.depth_mask = True
            if flakes is not None and flakes.size:      # the engine's spray (house rule: projects normally have none)
                z = (eye - flakes[:, :3]) @ basis[:, 2]
                flakes[:, 4] *= np.clip((z - 0.32) / (flakes[:, 3] * 1.3 + 0.38), 0, 1)
                order = np.argsort(-z)
                fl = flakes[order[(z[order] > 0.09) & (flakes[order, 4] > 0.001)]]
                if len(fl):
                    if fl.nbytes > self.drops.size:
                        self.drops.orphan(fl.nbytes)
                    self.drops.write(fl)
                    self.img.use()
                    ctx.enable(gl.BLEND)
                    self.img.depth_mask = False
                    ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE
                    ER._set_uniform(self.snow, **args)
                    self.spray.render(mode=gl.TRIANGLE_STRIP, vertices=4, instances=len(fl))
                    self.img.depth_mask = True
                    ctx.disable(gl.BLEND)
            # house finish (grade, unsharp, DOF, AO, bloom, vignette, grain) into self.final
            ctx.disable(gl.DEPTH_TEST)
            self.final.use()
            self.ct.build_mipmaps()
            self.ct.use(5)
            blur = 0.49 + 0.46 * ease(12, 3, focus)
            ER._set_uniform(self.post, weight=1.0, focus=focus, blur=blur, **args)
            ctx.disable(gl.BLEND)
            self.fx.render(vertices=3)

        def _draw_shot(self, f, shot, still=False):
            ctx = self.ctx
            fps = self.scene.fps
            self._select(shot)
            quick = any(a <= f / fps <= b for a, b in shot.fast)
            shutter = 0.253 if quick else 0.23
            t = f / fps
            self._geom_s = 0.0
            t0 = time.perf_counter()
            prev = None
            if mblur and not still:
                g0 = time.perf_counter()
                tA = (f - shutter / 2) / fps
                eA, _, _, vpA, _ = project(shot.spline(tA))
                mA = self.scene.geometry(tA, eA, shot)
                prev = (tA, mA, vpA)
                self._geom_s += time.perf_counter() - g0
            self.final.use(); self.final.clear()
            self._exposure(t, 1.0, prev)
            src = self.final_tex
            vmax = 0.0
            if prev is not None:
                ctx.disable(gl.DEPTH_TEST); ctx.disable(gl.BLEND)
                self.vel.use(8)
                self.tile_fb.use(); self.v_tile.render(vertices=3)
                self.tile_tex.use(9)
                self.nm_fb.use(); self.v_nm.render(vertices=3)
                self.final_tex.use(10); self.ct.use(11); self.nm_tex.use(12)
                self.mb_fb.use(); self.v_gather.render(vertices=3)
                src = self.mb_tex
            if fxaa:
                ctx.disable(gl.DEPTH_TEST); ctx.disable(gl.BLEND)
                src.use(13)
                self.fx_fb.use(); self.v_fx.render(vertices=3)
                fb = self.fx_fb
            else:
                fb = self.mb_fb if prev is not None else self.final
            ctx.finish()
            t1 = time.perf_counter()
            if prev is not None:
                tm = np.frombuffer(self.tile_tex.read(), dtype="f2").reshape(self.tsz[1], self.tsz[0], 2).astype("f4")
                vmax = float(np.sqrt((tm ** 2).sum(-1)).max()) * 0.5 * 1080 / self.size[0]
            arr = np.frombuffer(fb.read(components=3), dtype="u1").reshape(self.size[1], self.size[0], 3)
            if arr.shape[:2] != (self.h, self.w):
                arr = cv.resize(arr, (self.w, self.h), interpolation=cv.INTER_AREA)
            if sharpen:     # light unsharp mask at the output size (V0 got its crispness from 1.5x + finish unsharp)
                arr = cv.addWeighted(arr, 1.0 + sharpen, cv.GaussianBlur(arr, (0, 0), 0.8), -sharpen, 0)
            frame = arr[::-1, :, ::-1].copy()
            t2 = time.perf_counter()
            g = self._geom_s
            self.split.append(dict(frame=f, shot=shot.name, samples=1, geom=g, gl=(t1 - t0) - g, read=t2 - t1, total=t2 - t0,
                                   matched=self._stat.get("matched"), blur_halfpx_max_out=round(vmax, 2)))
            return frame

    QualityRenderer.__name__ = "QualityRenderer"
    return QualityRenderer
