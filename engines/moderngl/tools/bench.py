#!/usr/bin/env python3
"""Stage-A speed proof (moderngl-v2): render the SAME frames of a prepared ModernGL project in several render variants
and time them. Run after `ae.py prepare` (build/story-<S>/ must exist), on a GitHub runner only (Mesa llvmpipe / EGL).

  V0  as shipped: supersampled f16 target (toon.setup: 1.5x = 1620x2880 at 1080 wide), shutter accumulation
      (5 / 11 / 20 samples per frame, each sample a full Python geometry rebuild + GL pass), finish-shader unsharp,
      cv INTER_AREA downscale to 1080x1920
  V1  same target, 1 sample per frame
  V2a native 1080x1920 target, 1 sample, no anti-aliasing
  V2  native 1080x1920 target, 1 sample, + one FXAA pass on the GPU (8-bit output)
  V3  V2 + one-pass CAMERA motion blur: every pixel is put back in the world from its depth (the model pass writes
      the eye distance in alpha) and re-projected with the camera at the shutter open / close times; the colour is
      averaged over 9 taps along that screen-space path (OpenCV remap). Characters' own motion is NOT blurred.

Per frame the time is split into  geom = Python geometry (scene.geometry + Mesh.pack, every sample),
gl = everything else in the GL passes (upload, shadow, sky, world, people, post) up to ctx.finish(),
read = framebuffer readback + downscale/flip (+ FXAA read / motion blur for V2 / V3).

  python3 engines/moderngl/tools/bench.py --style H --frames auto --out bench [--variants V0,V1,V2a,V2,V3]
writes bench/timing.json, bench/<variant>_f<NNNNN>.png for the still frames, bench/sheet.jpg."""
import argparse, json, os, platform, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ae  # noqa: E402  (puts upstream-ae/src on sys.path)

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

VARIANTS = {
    "V0": dict(native=False, samples=None, fxaa=False, mblur=False, label="V0 shipped: 1.5x f16 + shutter accumulation"),
    "V1": dict(native=False, samples=1, fxaa=False, mblur=False, label="V1 1.5x f16, 1 sample"),
    "V2a": dict(native=True, samples=1, fxaa=False, mblur=False, label="V2a native 1080x1920, 1 sample, no AA"),
    "V2": dict(native=True, samples=1, fxaa=True, mblur=False, label="V2 native, 1 sample, FXAA"),
    "V3": dict(native=True, samples=1, fxaa=True, mblur=True, label="V3 native, 1 sample, FXAA + camera motion blur"),
    # render mode Q (qmode.py, the moderngl-v2 default): one exposure, light supersample, depth prepass, GPU
    # velocity-buffer motion blur (characters + camera), FXAA, INTER_AREA downscale
    "Q": dict(q="Q", label="Q 1.25x + prepass + GPU velocity motion blur (chars+camera) + FXAA"),
    "Q133": dict(q="Q133", label="Q 1.333x + prepass + GPU velocity motion blur + FXAA"),
    "Q125np": dict(q="Q125np", label="Q 1.25x, no depth prepass (correctness/speed check of the prepass)"),
    "Q100": dict(q="Q100", label="Q native 1080x1920 + prepass + GPU velocity motion blur + FXAA"),
    "Qnb": dict(q="Qnb", label="Q 1.25x + prepass + FXAA, no motion blur (diagnostics)"),
    "Qnbnp": dict(q="Qnbnp", label="Q 1.25x + FXAA, no prepass, no motion blur (diagnostics)"),
    "Qnbpo": dict(q="Qnbpo", label="Q 1.25x + prepass with a 1-unit polygon offset + FXAA, no motion blur (diagnostics)"),
    "Qs": dict(q="Qs", label="Q + light unsharp (0.35, sigma 0.8) at 1080x1920"),
    "Qpo": dict(q="Qpo", label="Q 1.25x + prepass with a 1-unit polygon offset + GPU velocity motion blur + FXAA"),
}


def cpu_model():
    try:
        for l in subprocess.check_output(["lscpu"], text=True).splitlines():
            if l.startswith("Model name:"):
                return l.split(":", 1)[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return platform.processor()


def run_variant(name, cfg, scene, frames, stills, out, style_cfg, words):
    import cv2 as cv
    import numpy as np
    import moderngl
    import engine.core as EC
    import engine.renderer as ER
    from engine.camera import project
    import grammar

    ss_shipped = dict(ER.SUPERSAMPLE)
    if cfg.get("native"):
        ER.SUPERSAMPLE[1080] = (1080, 1920)
    T = dict(geom=0.0)
    if not getattr(scene, "_bench", False):
        orig_geom = scene.geometry

        def geom(*a, **k):
            t0 = time.perf_counter(); m = orig_geom(*a, **k); T_ref[0]["geom"] += time.perf_counter() - t0; return m
        scene.geometry = geom; scene._bench = True
    if not getattr(EC.Mesh, "_bench", False):
        orig_pack = EC.Mesh.pack

        def pack(self):
            t0 = time.perf_counter(); r = orig_pack(self); T_ref[0]["geom"] += time.perf_counter() - t0; return r
        EC.Mesh.pack = pack; EC.Mesh._bench = True
    T_ref[0] = T

    Base = grammar.styled_renderer(ER.Renderer)
    t_setup = time.perf_counter()
    if cfg.get("q"):
        import qmode
        Bench = qmode.quality_renderer(Base, **qmode.MODES[cfg["q"]])
        return _timed(name, cfg, Bench, scene, frames, stills, out, style_cfg, words, t_setup, ss_shipped)

    class Bench(Base):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            ctx = self.ctx
            self.fx_prog = ctx.program(vertex_shader="#version 330\n" + ER.quad, fragment_shader=FXAA)
            self.fx_vao = ctx.vertex_array(self.fx_prog, [])
            self.out_tex = ctx.texture((self.w, self.h), 4)
            self.out_fb = ctx.framebuffer([self.out_tex])
            self.split = []

        def _draw_shot(self, f, shot, still=False):
            fps = self.scene.fps
            self.final.use(); self.final.clear()
            self._select(shot)
            quick = any(a <= f / fps <= b for a, b in shot.fast)
            rush = any(a <= f / fps <= b for a, b in shot.rush)
            n = (20 if rush else 11 if quick else 5)
            if cfg["samples"]:
                n = cfg["samples"]
            shutter = 0.253 if quick else 0.23
            g0 = T["geom"]; t0 = time.perf_counter()
            for i in range(n):
                t = (f + ((i + 0.5) / n - 0.5) * shutter) / fps
                self._exposure(t, 1.0 / n)
            self.ctx.finish()
            t1 = time.perf_counter()
            if cfg["fxaa"]:
                self.out_fb.use(); self.ctx.disable(moderngl.DEPTH_TEST); self.ctx.disable(moderngl.BLEND)
                self.final.color_attachments[0].use(7)
                self.fx_prog["tex"].value = 7
                self.fx_prog["texel"].value = (1 / self.w, 1 / self.h)
                self.fx_vao.render(vertices=3)
                arr = np.frombuffer(self.out_fb.read(components=3), dtype="u1").reshape(self.h, self.w, 3)
            else:
                arr = np.frombuffer(self.final.read(components=3), dtype="u1").reshape(self.final.height, self.final.width, 3)
                if arr.shape[:2] != (self.h, self.w):
                    arr = cv.resize(arr, (self.w, self.h), interpolation=cv.INTER_AREA)
            if cfg["mblur"]:
                arr = self.camera_blur(arr, f, shot, shutter)
            frame = arr[::-1, :, ::-1].copy()
            t2 = time.perf_counter()
            gt = T["geom"] - g0
            self.split.append(dict(frame=f, samples=n, geom=gt, gl=(t1 - t0) - gt, read=t2 - t1, total=t2 - t0))
            return frame

        def camera_blur(self, arr, f, shot, shutter, taps=9, max_px=80.0):
            """arr: GL-origin RGB u1 at w x h; returns the camera-motion-blurred image (same orientation)."""
            H, W = self.h, self.w
            raw = np.frombuffer(self.img.read(components=4, dtype="f2"), dtype="f2").reshape(self.img.height, self.img.width, 4)
            dist = raw[:, :, 3].astype("f4")
            if dist.shape != (H, W):
                dist = cv.resize(dist, (W, H), interpolation=cv.INTER_NEAREST)
            fps = self.scene.fps
            eye, basis, lens, vp, _ = project(shot.spline(f / fps))
            ys, xs = np.mgrid[0:H, 0:W].astype("f4")
            u = (xs + 0.5) / W * 2 - 1; v = (ys + 0.5) / H * 2 - 1
            d = np.stack([u * 0.5625 * lens, v * lens, -np.ones_like(u)], -1) @ basis.T.astype("f4")
            d /= np.linalg.norm(d, axis=-1, keepdims=True)
            P = eye.astype("f4") + d * dist[..., None]
            Ph = np.concatenate([P, np.ones_like(dist)[..., None]], -1)

            def to_px(t):
                _, _, _, vpt, _ = project(shot.spline(t))
                c = Ph @ vpt.T.astype("f4")
                w = np.where(np.abs(c[..., 3]) < 1e-4, 1e-4, c[..., 3])
                return (c[..., 0] / w * 0.5 + 0.5) * W - 0.5, (c[..., 1] / w * 0.5 + 0.5) * H - 0.5
            x0, y0 = to_px((f - shutter / 2) / fps)
            x1, y1 = to_px((f + shutter / 2) / fps)
            dx, dy = x1 - x0, y1 - y0
            ln = np.sqrt(dx * dx + dy * dy)
            k = np.where(ln > max_px, max_px / np.maximum(ln, 1e-6), 1.0)
            dx = (dx * k).astype("f4"); dy = (dy * k).astype("f4")
            self.blur_px = float(np.percentile(ln, 95))
            if self.blur_px < 0.5:
                return arr
            src = arr.astype("f4"); acc = np.zeros_like(src)
            for i in range(taps):
                s = i / (taps - 1) - 0.5
                acc += cv.remap(src, (xs + dx * s).astype("f4"), (ys + dy * s).astype("f4"), cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
            return np.clip(acc / taps + 0.5, 0, 255).astype("u1")

    return _timed(name, cfg, Bench, scene, frames, stills, out, style_cfg, words, t_setup, ss_shipped)


def _timed(name, cfg, Bench, scene, frames, stills, out, style_cfg, words, t_setup, ss_shipped):
    import cv2 as cv
    import engine.renderer as ER
    r = Bench(scene, 1080, style_cfg, words)
    info = dict(GL_RENDERER=r.ctx.info["GL_RENDERER"], GL_VERSION=r.ctx.info["GL_VERSION"],
                target=list(r.final.size), output=[r.w, r.h], supersample_shipped=ss_shipped.get(1080))
    try:
        r.draw(frames[0])                       # warm-up: shader compile, static shadow map
        setup = time.perf_counter() - t_setup
        r.split.clear()
        t0 = time.perf_counter()
        blur = {}
        for f in frames:
            im = r.draw(f)
            if cfg.get("mblur"):
                blur[f] = round(getattr(r, "blur_px", 0.0), 2)
            if f in stills:
                cv.imwrite(str(out / f"{name}_f{f:05}.png"), im)
                if cfg.get("q") and getattr(r, "vel", None) is not None:      # diagnostics: velocity + pre-blur frame
                    import numpy as np
                    vv = np.frombuffer(r.vel.read(), dtype="f2").reshape(r.size[1], r.size[0], 2).astype("f4")
                    mag = np.sqrt((vv ** 2).sum(-1))
                    ang = (np.degrees(np.arctan2(vv[..., 1], vv[..., 0])) % 360) / 2
                    hsv = np.dstack([ang, np.full_like(ang, 255), np.clip(mag * 8, 0, 255)]).astype("u1")
                    cv.imwrite(str(out / f"{name}_f{f:05}_vel.png"), cv.cvtColor(hsv, cv.COLOR_HSV2BGR)[::-1])
                    pre = np.frombuffer(r.final.read(components=3), dtype="u1").reshape(r.size[1], r.size[0], 3)[::-1, :, ::-1]
                    cv.imwrite(str(out / f"{name}_f{f:05}_preblur.png"), pre)
                    json.dump(dict(max=float(mag.max()), p99=float(np.percentile(mag, 99)), nan=int(np.isnan(mag).sum())),
                              open(out / f"{name}_f{f:05}_vel.json", "w"))
        wall = time.perf_counter() - t0
    finally:
        r.ctx.release()
        ER.SUPERSAMPLE.clear(); ER.SUPERSAMPLE.update(ss_shipped)
    sp = r.split
    mean = lambda k: sum(x[k] for x in sp) / len(sp)  # noqa: E731
    res = dict(variant=name, label=cfg["label"], **info, frames=len(frames), setup_s=round(setup, 2), wall_s=round(wall, 2),
               s_per_frame=round(wall / len(frames), 3),
               split_mean_s=dict(geom=round(mean("geom"), 3), gl=round(mean("gl"), 3), read=round(mean("read"), 3), total=round(mean("total"), 3)),
               samples=sorted({x["samples"] for x in sp}), q_cfg=getattr(r, "q_cfg", None), per_frame=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items()} for x in sp])
    if blur:
        res["camera_blur_p95_px"] = blur
    print(f"{name}: {res['s_per_frame']} s/frame  split {res['split_mean_s']}  target {info['target']}  setup {res['setup_s']} s", flush=True)
    return res


T_ref = [None]


def sheet(out, names, stills, frame_info):
    import cv2 as cv
    import numpy as np
    rows = []
    for f in stills:
        ims = []
        for n in names:
            p = out / f"{n}_f{f:05}.png"
            im = cv.imread(str(p)) if p.exists() else np.zeros((1920, 1080, 3), "u1")
            small = cv.resize(im, (432, 768), interpolation=cv.INTER_AREA)
            # 2x nearest crop of the centre-upper area (aliasing / blur check)
            h, w = im.shape[:2]
            cy, cx = int(h * 0.42), w // 2
            crop = cv.resize(im[cy - 96:cy + 96, cx - 108:cx + 108], (432, 384), interpolation=cv.INTER_NEAREST)
            tile = np.vstack([np.full((40, 432, 3), 255, "u1"), small, crop])
            cv.putText(tile, f"{n} f{f}", (8, 28), cv.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv.LINE_AA)
            ims.append(tile)
            ims.append(np.full((tile.shape[0], 6, 3), 255, "u1"))
        rows.append(np.hstack(ims[:-1]))
    cv.imwrite(str(out / "sheet.jpg"), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 90])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="H")
    ap.add_argument("--frames", default="auto", help="auto = 20 frames around the camera report's fastest frame | A-B")
    ap.add_argument("--variants", default="V0,V2,Q,Q133,Qs")
    ap.add_argument("--out", default="bench")
    a = ap.parse_args()
    ae.gl_patch()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    story = ae.BUILD / f"story-{a.style}"
    style_cfg = json.load(open(story / "style.json"))
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    scene = ae.load_scene(story)          # toon.setup() sets engine.renderer.SUPERSAMPLE[1080] = 1.5x
    N = len(scene.frames())
    cam = None
    for p in (story / "camera.json", ae.BUILD / "story" / "camera.json"):
        if p.exists():
            cam = json.load(open(p)); break
    if a.frames == "auto":
        if not cam:
            sys.exit("no camera.json for --frames auto")
        ff = cam["fastest"]["frame"]
        A = max(0, min(N - 20, ff - 12)); B = A + 19
    else:
        A, B = map(int, a.frames.split("-"))
        ff = (A + B) // 2
    frames = list(range(A, B + 1))
    stills = sorted({A, ff})
    print(f"frames {A}-{B} ({len(frames)}), stills {stills}, fastest {cam and cam.get('fastest')}", flush=True)
    names = [n.strip() for n in a.variants.split(",") if n.strip()]
    results = []
    for n in names:
        results.append(run_variant(n, VARIANTS[n], scene, frames, stills, out, style_cfg, words))
    shots = sorted({scene.shot(f).name for f in frames})
    base = next((x for x in results if x["variant"] == "V0"), None)
    for x in results:
        if base:
            x["speedup_vs_V0"] = round(base["s_per_frame"] / x["s_per_frame"], 2)
    info = dict(cpu=cpu_model(), nproc=os.cpu_count(), python=platform.python_version(), project_frames=N,
                frames=[A, B], frame_times_s=[round(A / 30, 3), round(B / 30, 3)], stills=stills, shots=shots,
                camera_fastest=cam and cam.get("fastest"), runner=os.environ.get("RUNNER_NAME"), run_id=os.environ.get("GITHUB_RUN_ID"),
                sha=os.environ.get("GITHUB_SHA"))
    checks = {}
    import cv2 as cv
    import numpy as np
    for a_, b_ in (("Q", "Q125np"), ("Q", "V0"), ("Q133", "V0"), ("V2", "V0"), ("Qnb", "Qnbnp"), ("Qnbpo", "Qnbnp"), ("Qpo", "Q125np"), ("Qpo", "V0"), ("Qs", "V0")):
        for f in stills:
            pa, pb = out / f"{a_}_f{f:05}.png", out / f"{b_}_f{f:05}.png"
            if pa.exists() and pb.exists():
                x, y = cv.imread(str(pa)).astype("i2"), cv.imread(str(pb)).astype("i2")
                d = np.abs(x - y).max(-1)
                checks[f"{a_}_vs_{b_}_f{f}"] = dict(mean_abs=round(float(np.abs(x - y).mean()), 3), pct_gt8=round(float((d > 8).mean() * 100), 3),
                                                     max=int(d.max()))
    info["checks"] = checks
    json.dump(dict(info=info, variants=results), open(out / "timing.json", "w"), indent=1)
    sheet(out, names, stills, info)
    print(json.dumps(dict(info=info, table=[(x["variant"], x["s_per_frame"], x["split_mean_s"], x.get("speedup_vs_V0")) for x in results]), indent=1))


if __name__ == "__main__":
    main()
