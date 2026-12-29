#!/usr/bin/env python3
"""Style C camera grammar for the ModernGL engine (nocodehack/animation-engine), after mromidev/claude-animated-shorts
templates/bridge/story.ts (MIT). The engine itself is not modified: this module wraps a finished Scene.

  * creep   : every frame of a shot pushes in `creep` per frame (mromidev pushK: 0.15-0.35 %/f, exp(-rate * frames)),
              done as a lens zoom on the shot's own camera spline (fov column), so it is real 3D framing
  * punch   : on a key word the push rate rises to `rate` (0.6 %/f) for `n` frames with 8-frame soft edges (pushK punch),
              starting 2 frames before the word (mromidev: reactions land 0-3 f before the word)
  * kicks   : impact flip-shakes: the image offset flips sign every frame, ~3 px per unit at 1280 px height, roll
              +-0.23 deg per unit, decaying to 0 over 7 frames (story.ts kickAt / camAt), done on the finished frame
  * xfade   : crossfade of x frames centred on a shot start (story.ts layersAt: the old shot stays at alpha 1, the new
              one fades in with alpha (f - (a - x/2) + 1) / (x + 1))
  * no captions (mromidev's rule)

House style (style H, the default; settings in build/story-H/style.json, written by ae.py from project.json):
  * creep 0 by default (no constant push), shots stay as wide as the scene frames them
  * lens    : per-shot widening of the lens ({"shot name" or "*": factor}, 1.2 = 20 % wider), tan(fov/2) * factor
  * bump    : a punch-in that eases IN to `zoom` (<= 1.25, gentle, never a full close-up) so it peaks on the word,
              holds, and eases back OUT to the shot's own framing (smoothstep edges), at most 2 per short
  * kicks + crossfades exactly as style C
  * dof     : extra background blur on close / medium shots (the engine's own depth-of-field pass, its `blur`
              uniform raised by up to 1 + dof when the focus distance is under ~10 m; wide shots are unchanged)
  * captions: off by default; when on, the engine's one-word Fredoka pop captions, placed per shot in the band
              (lower third, low, top, high) that covers the least of the characters' heads and bodies, found from the
              engine's own character mask at three moments of the shot

The zoom changes only the fov column of each Shot spline, so the engine's camera check (eye path speed / jerk /
rotation) still measures the same eye path; the kick and crossfade are 2D effects on the rendered frame.

Used two ways:
  * build/story-C/scene.py imports this file (copied as stiick_grammar.py) and returns apply(scene, style.json), so
    the engine's own CLI (still, check) sees the zooming camera;
  * engines/moderngl/tools/ae.py renders style C frames with StyledRenderer (kicks + crossfades on top).
"""
import math

import numpy as np

FPS = 30


def _ramp_table(rate, creep, n):
    """cumulative extra push of a punch, per frame since it started (pushK's soft-edged sum), on a 0.05 f grid"""
    x = np.arange(0, n + 1, 0.05)
    w = np.clip(np.minimum(np.minimum(1.0, (x + 0.5) / 8), (n - x - 0.5) / 8), 0, 1) * max(0.0, rate - creep)
    c = np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 * 0.05)])
    return x, c


class GrammarSpline:
    """The engine's camera spline (scipy CubicSpline over [eye xyz, aim dir xyz, focus, fov, bank]) with the push-in
    applied to the fov column. Derivatives (nu > 0) are the original ones: the engine only reads the eye columns."""

    def __init__(self, base, start_frame, creep, punches, bumps=(), lens=1.0):
        self.base, self.a, self.creep, self.lens = base, start_frame, creep, float(lens)
        self.p = [(fp, *_ramp_table(rate, creep, n)) for fp, rate, n in punches]
        self.bumps = list(bumps)          # (peak frame, ln zoom, in frames, hold frames, out frames)

    def push(self, t):
        f = np.asarray(t, float) * FPS
        x = f - self.a
        s = self.creep * np.maximum(x, 0)
        for fp, gx, gc in self.p:
            s = s + np.interp(f - fp, gx, gc, left=0.0, right=gc[-1])
        for peak, lz, n_in, hold, n_out in self.bumps:
            s = s + lz * bump_env(f, peak, n_in, hold, n_out)
        return np.exp(s)

    def __call__(self, t, nu=0, extrapolate=None):
        y = self.base(t, nu) if extrapolate is None else self.base(t, nu, extrapolate)
        if nu:
            return y
        y = np.array(y, float, copy=True)
        z = self.push(t)
        fov = y[..., 7]
        y[..., 7] = np.rad2deg(2 * np.arctan(np.tan(np.deg2rad(fov) / 2) * self.lens / z))
        return y


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def bump_env(f, peak, n_in, hold, n_out):
    """0 -> 1 over n_in frames ending at `peak`, 1 for `hold` frames, 1 -> 0 over n_out frames (smoothstep edges)"""
    f = np.asarray(f, float)
    up = _smooth((f - (peak - n_in)) / max(1.0, n_in))
    down = 1 - _smooth((f - (peak + hold)) / max(1.0, n_out))
    return np.minimum(up, down)


def lens_for(cfg, name):
    L = cfg.get("lens", 1.0)
    if isinstance(L, dict):
        return float(L.get(name, L.get("*", 1.0)))
    return float(L or 1.0)


def apply(scene, cfg):
    """Wrap every shot's spline with the style C push-in. cfg = build/story-C/style.json (times in seconds)."""
    creep = float(cfg.get("creep", 0.0025))
    starts = [round(s.start * scene.fps) for s in scene.shots]
    ends = starts[1:] + [round(scene.length * scene.fps)]
    for s, a, b in zip(scene.shots, starts, ends):
        if isinstance(s.spline, GrammarSpline):
            continue
        punches = []
        for p in cfg.get("punch", []):
            fp = p["t"] * FPS - 2
            if a <= fp + 2 < b:
                punches.append((fp, float(p.get("rate", 0.006)), int(p.get("n", 35))))
        bumps = []
        for p in cfg.get("bumps", []):
            peak = p["t"] * FPS
            if a <= peak < b:
                bumps.append((peak, math.log(min(1.25, max(1.0, float(p.get("zoom", 1.12))))), float(p.get("in", 12)),
                              float(p.get("hold", 12)), float(p.get("out", 24))))
        s.spline = GrammarSpline(s.spline, a, creep, punches, bumps, lens_for(cfg, s.name))
    scene.stiick_style = dict(cfg)
    return scene


def kick_at(t, kicks):
    a = 0.0
    for t0, g in kicks:
        n = math.floor((t - t0) * FPS + 1e-6)
        if 0 <= n < 7:
            a += g * (-1 if n % 2 else 1) * (1 - n / 7) ** 1.5
    return a


def xfade_spans(scene, cfg):
    """[(shot_index, first_frame, last_frame_exclusive, x)] for each crossfaded shot start"""
    x = cfg.get("xfade", 0)
    out = []
    for k, s in enumerate(scene.shots):
        if k == 0:
            continue
        n = int(x.get(s.name, x.get("*", 0)) if isinstance(x, dict) else x)
        if n > 0:
            a = round(s.start * scene.fps)
            out.append((k, a - n // 2, a + (n - n // 2), n))
    return out


def dof_gain(focus, dof):
    """house depth of field: 1 on wide shots (focus >= 10 m), up to 1 + dof on close ones (focus <= 4 m)"""
    if not dof:
        return 1.0
    return 1.0 + float(dof) * float(_smooth((10.0 - focus) / 6.0))


def blur_scale(focus, bg_blur=1.0, close_blur=None):
    """scale on the engine's OWN background blur: bg_blur on wide / medium shots, close_blur on true close-ups (focus
    under ~3.4 units, full at 2.4). 1 / 1 = the engine as shipped; 0 / 0.3 = crisp sets with a hint of blur only very
    close (us-test, TOI look 2026-12-24)"""
    if close_blur is None:
        close_blur = bg_blur
    return float(bg_blur) + (float(close_blur) - float(bg_blur)) * float(_smooth((3.4 - focus) / 1.0))


CAPTION_BANDS = (0.80, 0.70, 0.13, 0.22)     # centre heights as a fraction of the frame, in order of preference


def styled_renderer(Base):
    """A subclass of the engine's Renderer that adds the kicks and crossfades, the house depth of field and (only when
    switched on) safe-zone captions."""
    import cv2 as cv
    import engine.renderer as ER

    class StyledRenderer(Base):
        def __init__(self, scene, width, cfg, words=()):
            super().__init__(scene, width, ())
            self.cfg = cfg
            self.kicks = [(float(k[0]), float(k[1])) for k in cfg.get("kicks", [])]
            self.spans = xfade_spans(scene, cfg)
            self.cap_words = [w for w in words if w["s"] >= scene.audio_start] if cfg.get("captions") else []
            self.zones = {}
            self.dof = float(cfg.get("dof", 0) or 0)
            self.bg_blur = float(cfg.get("bg_blur", 1.0))
            self.close_blur = float(cfg.get("close_blur", self.bg_blur))
            # the house depth of field acts through the engine's module-level _set_uniform. The hook is installed once
            # per process and looks up the renderer that owns the program, so a second renderer in the same process
            # (mgl-bench renders several variants in one process) gets its own settings, not the engine's raw blur.
            # (Before 2026-12-29 only the FIRST renderer of a process got them: Stage-A bench variants after V0 drew
            # the engine's raw background blur, which us-test's house style switches off.)
            if not hasattr(ER, "_stiick_dof_owners"):
                ER._stiick_dof_owners = {}
                orig = ER._set_uniform

                def set_uniform(p, **args):
                    me = ER._stiick_dof_owners.get(id(p))
                    if me is not None and "blur" in args and "focus" in args:
                        f = float(args["focus"])
                        args["blur"] = float(args["blur"]) * dof_gain(f, me.dof) * blur_scale(f, me.bg_blur, me.close_blur)
                    return orig(p, **args)

                ER._set_uniform = set_uniform
            ER._stiick_dof_owners[id(self.post)] = self       # neutral settings (0 / 1 / 1) leave the blur as is

        def caption_zone(self, k):
            """the band for shot k: least character coverage (heads count 4x), sampled at 25/50/75 % of the shot"""
            if k in self.zones:
                return self.zones[k]
            shot = self.scene.shots[k]
            r = self.scene.frames(shot.name)
            H = self.h
            score = np.zeros(len(CAPTION_BANDS))
            for q in (0.25, 0.5, 0.75):
                f = int(r.start + q * (len(r) - 1))
                self.final.use(); self.final.clear()
                self._select(shot)
                self._exposure(f / self.scene.fps, 1.0)
                ids = self._mask()[..., 0]
                for idx in [v for v in np.unique(ids) if v]:
                    ys, xs = np.nonzero(ids == idx)
                    top, bot = ys.min(), ys.max()
                    head = ys < top + 0.4 * (bot - top + 1)
                    for j, c in enumerate(CAPTION_BANDS):
                        y0, y1 = (c - 0.07) * H, (c + 0.07) * H
                        inside = (ys >= y0) & (ys <= y1)
                        score[j] += inside.sum() + 3 * (inside & head).sum()
            j = int(np.argmin(score + np.arange(len(CAPTION_BANDS)) * 1e-6))     # ties go to the preferred band
            self.zones[k] = CAPTION_BANDS[j]
            print(f"captions: shot {shot.name} -> band {CAPTION_BANDS[j]:.2f} (character px per band {score.astype(int).tolist()})", flush=True)
            return self.zones[k]

        def caption(self, frame, f, k):
            # engine.export.caption (pinned commit) with the band chosen per shot instead of the fixed 0.685
            from engine.export import _label
            from engine.core import ease
            words, t = self.cap_words, f / self.scene.fps + self.scene.audio_start
            i = next((i for i in reversed(range(len(words))) if words[i]["s"] <= t + 0.016), -1)
            if i < 0 or t > words[i]["e"] + 0.3:
                return
            word = words[i]["w"].strip('" ')
            if i and words[i - 1]["w"].lower() in "the a an on in one to of his your he it are you and so is".split() \
                    and words[i]["s"] - words[i - 1]["s"] < 0.3 and len(word) + len(words[i - 1]["w"]) <= 10:
                word = words[i - 1]["w"] + " " + word
            if not word:
                return
            im = _label(word)
            H, W = frame.shape[:2]
            dt = t - words[i]["s"]
            pop = 0.94 + 0.14 * ease(0, 0.044, dt) - 0.08 * ease(0.044, 0.109, dt)
            scale = min(W * 0.00054, W * 0.86 / im.shape[1]) * pop
            w, h = [max(1, round(a * scale)) for a in im.shape[1::-1]]
            data = cv.resize(im, (w, h), interpolation=cv.INTER_AREA if scale < 1 else cv.INTER_CUBIC)
            x = (W - w) // 2
            y = int(np.clip(self.caption_zone(k) * H - h // 2, 0, H - h))
            roi = frame[y: y + h, x: x + w]
            roi[:] = roi + data[:, :, 3:] / 255.0 * (data[:, :, 2::-1].astype(float) - roi)

        def _draw_shot(self, f, shot, still=False):
            # the engine's Renderer.draw (engine/renderer/__init__.py at the pinned commit), with the shot given
            # instead of looked up and without the caption
            self.final.use()
            self.final.clear()
            self._select(shot)
            quick = any(a <= f / self.scene.fps <= b for a, b in shot.fast)
            rush = any(a <= f / self.scene.fps <= b for a, b in shot.rush)
            samples = (10 if rush else 5 if quick else 2) if self.w == 540 else (20 if rush else 11 if quick else 5)
            if self.w == 2160:
                samples *= 2
            if still:
                samples = 1
            shutter = 0.253 if quick else 0.23
            for i in range(samples):
                t = (f + ((i + 0.5) / samples - 0.5) * shutter) / self.scene.fps
                self._exposure(t, 1.0 / samples)
            arr = np.frombuffer(self.final.read(components=3), dtype="u1").reshape(self.final.height, self.final.width, 3)
            return cv.resize(arr, (self.w, self.h), interpolation=cv.INTER_AREA)[::-1, :, ::-1].copy()

        def draw(self, f, still=False):
            k_now = self.scene.shots.index(self.scene.shot(f))
            if self.cap_words:
                self.caption_zone(k_now)        # decided before the frame is drawn (it uses the same buffers)
            span = next((x for x in self.spans if x[1] <= f < x[2]), None)
            if span is None:
                frame = self._draw_shot(f, self.scene.shot(f), still)
            else:
                k, a, b, n = span
                old = self._draw_shot(f, self.scene.shots[k - 1], still)
                new = self._draw_shot(f, self.scene.shots[k], still)
                alpha = (f - a + 1) / (n + 1)
                frame = np.clip(old.astype(np.float32) * (1 - alpha) + new.astype(np.float32) * alpha + 0.5, 0, 255).astype(np.uint8)
            k = kick_at(f / self.scene.fps, self.kicks)
            if k:
                px = 3.0 * self.h / 1280 * k
                M = cv.getRotationMatrix2D((self.w / 2, self.h / 2), math.degrees(0.004 * k), 1.0)
                M[0, 2] += px
                M[1, 2] -= 0.6 * px
                frame = cv.warpAffine(frame, M, (self.w, self.h), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
            if self.cap_words:
                self.caption(frame, f, k_now)
            return frame

    return StyledRenderer
