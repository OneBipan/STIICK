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

    def __init__(self, base, start_frame, creep, punches):
        self.base, self.a, self.creep = base, start_frame, creep
        self.p = [(fp, *_ramp_table(rate, creep, n)) for fp, rate, n in punches]

    def push(self, t):
        x = np.asarray(t, float) * FPS - self.a
        s = self.creep * np.maximum(x, 0)
        for fp, gx, gc in self.p:
            s = s + np.interp(np.asarray(t, float) * FPS - fp, gx, gc, left=0.0, right=gc[-1])
        return np.exp(s)

    def __call__(self, t, nu=0, extrapolate=None):
        y = self.base(t, nu) if extrapolate is None else self.base(t, nu, extrapolate)
        if nu:
            return y
        y = np.array(y, float, copy=True)
        z = self.push(t)
        fov = y[..., 7]
        y[..., 7] = np.rad2deg(2 * np.arctan(np.tan(np.deg2rad(fov) / 2) / z))
        return y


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
        s.spline = GrammarSpline(s.spline, a, creep, punches)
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


def styled_renderer(Base):
    """A subclass of the engine's Renderer that adds the kicks and crossfades and draws no captions."""
    import cv2 as cv

    class StyledRenderer(Base):
        def __init__(self, scene, width, cfg):
            super().__init__(scene, width, ())
            self.cfg = cfg
            self.kicks = [(float(k[0]), float(k[1])) for k in cfg.get("kicks", [])]
            self.spans = xfade_spans(scene, cfg)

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
            return frame

    return StyledRenderer
