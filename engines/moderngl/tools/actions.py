"""STIICK action library for the ModernGL engine (nocodehack/animation-engine, pinned in locks/animation-engine.json).
The engine itself is not modified. Its only movement helpers are walk(), gesture() and turn(); walk(wave=...) is the
engine's hello-wave (the right hand goes overhead and wobbles), so it must never stand in for a story action. Real
actions are built here on the engine's own pose(m, t, spec, o, yaw, feet=[(heel, plant_id), ...], hands=[world point
for side -1, world point for side +1]) (engine/SCENE_API.md, "Cast and movement").

Copied into every story folder as stiick_actions.py by ae.py prepare; a scene imports it next to itself:

    import stiick_actions as act
    script = act.Script(HERE)                          # actions.json (from project.json "actions") + words.json
    wall = act.Surface("pip_house.west_wall", point=(4.5, 0, -10), normal=(-1, 0, 0), size=(6.0, 6.7))
    march = act.Walk("march", pip, frm, to, t_start, t_arrive)        # walk, brake, settle to a planted stance
    bang = act.Knock("bang", march, wall, hits=script.hits("bang"))   # fist meets the wall exactly on each hit
    def animate(m, t):
        head, H = march.pose(m, t, act=[bang], turn=..., expression=...)
    scene.stiick_actions = [march, bang, act.Event("load-lands", T_HIT, radius=0.6)]

Every action records what it really drew each frame (m.stiick_log, written while the scene builds the frame's mesh),
so engines/moderngl/tools/action_check.py measures the actual geometry, not the intent:
  walk  : feet planted and still (stable plant ids) and standing (feet side by side) within 0.4 s of arrival
  knock : the fist's front surface within 0.03 m of the target surface at every hit, hand inside the safe area and not
          occluded (depth test), body facing the surface (yaw within 30 deg), head not inside the surface
  push  : the same at contact start, middle and end; grab: hand within 0.03 m of the grip point; point: aim error
  event : a falling / moving object's point projected inside the frame and visible at its event time

Contact times are snapped to frame times (fps 30) so the touching frame is a real frame of the film.
"""
import json
import re
from math import atan2, cos, pi, sin
from pathlib import Path

import numpy as np

from engine.animation import steps
from engine.characters import pose as engine_pose
import engine.characters as _EC
from engine.characters.presets import _STYLES
from engine.core import V, ease, lerp, roll, rot, tilt, up

FPS = 30
FIST_R = 0.083          # engine mitten(): the hand ball's radius around the hand point
HAT_R = 0.52            # widest head part (knit hat brim 0.51 + outline)


def snap(t):
    """a time moved onto the nearest frame time"""
    return round(float(t) * FPS) / FPS


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


# ----------------------------------------------------------------------------------------------- rig mirror
def rig(spec):
    """the engine pose()'s proportions for a cast member (engine/characters/__init__.py at the pinned commit)"""
    who = _STYLES.index(spec.style)
    return dict(who=who, phase=min(who, 13), L={4: 1.184, 5: 1.59, 6: 1.48}.get(who, 1.36), w={4: 0.50, 5: 0.31, 7: 0.417}.get(who, 0.36))


SWAY = 0.0   # house rule (user 2026-12-22): no always-on hip / head sway. 0 freezes the engine pose()'s sin(4t) / sin(6t)
             # sway (pose is drawn with its clock held at 0); 1 = the engine as shipped


def _st(t):
    return t * SWAY


def _draw(m, t, spec, o, yaw, **kw):
    """draw an actor: a stiick_acting.Look draws itself (no sway, acting face); an engine CharacterSpec goes to the
    engine's pose() with its sway clock frozen unless SWAY = 1"""
    if hasattr(spec, "draw"):
        return spec.draw(m, t, o, yaw, **kw)
    for k in ("face", "gaze", "shift", "thumbs"):
        kw.pop(k, None)
    head, H = engine_pose(m, _st(t), spec, o, yaw, **kw)
    hook = getattr(_EC, "EXTRAS_HOOK", None)          # stiick_toon design extras (bun, glasses, skirt, cap ...)
    if hook is not None:
        hook(m, t, spec, o, yaw, head, H, lean=kw.get("lean", 0.0), bank=kw.get("bank", 0.0), bob=kw.get("bob", 0.0),
             expression=kw.get("expression"))
    return head, H


def _scale(spec):
    return float(getattr(spec, "scale", 1.0) or 1.0)


def _sc(spec, o, p):
    """a rig point of an unscaled rig mapped onto a spec drawn at spec.scale about its ground point o"""
    s = _scale(spec)
    if s == 1.0:
        return p
    o = np.asarray(o, float)
    return o + (np.asarray(p, float) - o) * s


def body_frame(t, spec, o, yaw, lean=0.0, bank=0.0, bob=0.0):
    """hip point and body axes exactly as pose() builds them"""
    if hasattr(spec, "frame"):
        return spec.frame(t, o, yaw, lean, bank, bob)
    t = _st(t)
    r = rig(spec)
    A = rot(yaw)
    B = A @ roll(bank) @ tilt(lean)
    sw = float(getattr(_EC, "SWAY", 1.0))
    hip = np.asarray(o, float) + A @ V(sw * 0.031 * sin(t * 4 + r["phase"]), r["L"] + sw * 0.014 * sin(t * 6 + r["phase"]) + bob, 0)
    return _sc(spec, o, hip), A, B


def shoulder(t, spec, o, yaw, d, lean=0.0, bank=0.0, bob=0.0):
    if hasattr(spec, "frame"):
        return spec.shoulder(t, o, yaw, d, lean, bank, bob)
    r = rig(spec)
    hip, A, B = body_frame(t, spec, o, yaw, lean, bank, bob)
    return hip + B @ V(min(0.39, r["w"] * 0.92) * d, 0.872, 0.034) * _scale(spec)


def rest_hand(t, spec, o, yaw, d, lean=0.0, bank=0.0, bob=0.0):
    """where pose() puts a hand that is given no target (hanging at the side)"""
    if hasattr(spec, "frame"):
        return spec.rest_hand(t, o, yaw, d, lean, bank, bob)
    r = rig(spec)
    hip, A, B = body_frame(t, spec, o, yaw, lean, bank, bob)
    sw = float(getattr(_EC, "SWAY", 1.0))
    return hip + B @ V(d * (r["w"] + 0.136), 0.036 + sw * 0.05 * sin(5 * _st(t) + d), 0.094) * _scale(spec)


def head_point(t, spec, o, yaw, lean=0.0, bank=0.0, bob=0.0):
    if hasattr(spec, "frame"):
        return spec.head_point(t, o, yaw, lean, bank, bob)
    hip, A, B = body_frame(t, spec, o, yaw, lean, bank, bob)
    return hip + B @ V(0, 1.49, 0.082) * _scale(spec)


def log(m, **row):
    """record what this frame really drew (read by action_check.py through scene.geometry)"""
    if not hasattr(m, "stiick_log"):
        m.stiick_log = []
    m.stiick_log.append(row)


def event(m, name, point):
    """log the world point of a moving / falling object for an Event check"""
    log(m, kind="event", name=name, p=[float(x) for x in point])


# ----------------------------------------------------------------------------------------------- script + targets
class Script:
    """project.json "actions" (copied to actions.json by ae.py prepare) with times resolved on words.json.
    Each entry: {"id", "who", "do": walk|knock|push|grab|point|event, "word"/"t", "nth", "offset", "hits", "every", ...}"""

    def __init__(self, folder):
        folder = Path(folder)
        self.words = json.loads((folder / "words.json").read_text(encoding="utf-8-sig"))
        p = folder / "actions.json"
        self.items = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        s = folder / "script.txt"
        self.script = re.findall(r"\S+", s.read_text(encoding="utf-8-sig")) if s.exists() else []
        lp = folder / "lines.json"
        self.lines = [re.findall(r"\S+", x) for x in json.loads(lp.read_text(encoding="utf-8"))] if lp.exists() else [self.script]
        fp = folder / "fit.json"
        # exact line starts / lengths from voice.py (sample-accurate; whisper's word starts can lag a line's real start)
        self.fit = json.loads(fp.read_text())["lines"] if fp.exists() else None
        # script token -> heard word index (difflib alignment, so a word heard as two, or two as one, shifts nothing)
        import difflib
        a = [_norm(x) for x in self.script]
        b = [_norm(x["w"]) for x in self.words]
        self.map = [None] * len(a)
        for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            for n in range(j - i):
                self.map[i + n] = min(l - 1, k + n) if l > k else max(0, k - 1) if k else 0

    def get(self, id):
        for a in self.items:
            if a.get("id") == id:
                return a
        raise KeyError(f"project.json actions has no id {id!r}")

    def word(self, w, nth=1, end=False):
        k = 0
        for x in self.words:
            if _norm(x["w"]) == _norm(w):
                k += 1
                if k == nth:
                    return float(x["e" if end else "s"])
        hits = [i for i, x in enumerate(self.script) if _norm(x) == _norm(w)]
        if len(hits) >= nth and self.words:
            x = self.words[min(len(self.words) - 1, round(hits[nth - 1] * len(self.words) / max(1, len(self.script))))]
            return float(x["e" if end else "s"])
        raise KeyError(f"word {w!r} not in the narration")

    def lw(self, line, w=None, nth=1, end=False):
        """time of the nth `w` inside script line `line` (1-based); w=None -> the line's first word (end=True: last word's end)"""
        off = sum(len(x) for x in self.lines[: line - 1])
        toks = self.lines[line - 1]
        fit = self.fit[line - 1] if self.fit and len(self.fit) >= line else None
        if w is None and fit is not None:
            return float(fit["start"]) + (float(fit["len"]) - 0.05 if end else 0.0)
        if w is None:
            i = len(toks) - 1 if end else 0
        else:
            hits = [i for i, x in enumerate(toks) if _norm(x) == _norm(w)]
            if len(hits) < nth:
                raise KeyError(f"line {line} has no {nth}. {w!r}: {' '.join(toks)}")
            i = hits[nth - 1]
        k = self.map[off + i] if self.map else None
        if k is None:
            k = min(len(self.words) - 1, round((off + i) * len(self.words) / max(1, len(self.script))))
        t = float(self.words[k]["e" if end else "s"])
        if fit is not None:                       # a heard word never leaves its own line
            t = min(max(t, float(fit["start"])), float(fit["start"]) + float(fit["len"]))
        return t

    def time(self, spec, key=None):
        """a time spec: number, {"t"}, or {"word", "nth", "offset", "end"}; key picks a sub-dict of an action"""
        s = spec.get(key, spec) if key else spec
        if isinstance(s, (int, float)):
            return float(s)
        if "t" in s:
            t = float(s["t"])
        elif "line" in s:
            t = self.lw(int(s["line"]), s.get("word"), s.get("nth", 1), s.get("end", False))
        else:
            t = self.word(s["word"], s.get("nth", 1), s.get("end", False))
        return t + float(s.get("offset", 0.0))

    def hits(self, id):
        """hit / contact times of an action: "hits" n spaced "every" s from its word, or an explicit "times" list"""
        a = self.get(id)
        if "times" in a:
            return [snap(self.time(x) if not isinstance(x, (int, float)) else x) for x in a["times"]]
        t0 = self.time(a)
        n, every = int(a.get("hits", 1)), float(a.get("every", 0.3))
        return [snap(t0 + k * every) for k in range(n)]


class Surface:
    """a flat target: a point on it, its outward normal (towards the actor) and optional size (along it, height)"""

    def __init__(self, name, point, normal, size=None):
        self.name = name
        self.point = np.asarray(point, float)
        n = np.asarray(normal, float)
        self.normal = n / np.linalg.norm(n)
        self.size = size

    def distance(self, p):
        return float(np.dot(np.asarray(p, float) - self.point, self.normal))

    def project(self, p):
        p = np.asarray(p, float)
        return p - self.normal * self.distance(p)

    def spec(self):
        return dict(name=self.name, point=self.point.tolist(), normal=self.normal.tolist(), size=self.size)


# ----------------------------------------------------------------------------------------------- walk / stand
class Walk:
    """Walk from `frm` to `to` (ground points), starting from a planted stance at t_start, braking into the last step,
    arriving at t_arrive and closing the feet into a planted stance over `settle` s. Before t_start and after the
    settle the actor STANDS: both feet planted side by side with stable plant ids (the engine's feet check holds them
    to < 2 px), hands hanging, no stride pose. The stride is adjusted so a whole number of steps fits exactly.

    pose(m, t, act=[actions], **pose_args) draws the actor (engine pose) and logs it; contact actions in `act` move
    the hands. step_times() gives the foot landings (for step sounds)."""

    kind = "walk"

    def __init__(self, id, spec, frm, to, t_start, t_arrive, stride=0.85, brake=0.6, settle=0.3, lift=0.12,
                 stand_lean=0.0, who=None):
        self.id, self.spec, self.who = id, spec, who or spec.name
        frm, to = np.asarray(frm, float), np.asarray(to, float)
        d = to - frm
        d[1] = 0
        D = float(np.linalg.norm(d))
        self.yaw = atan2(d[0], d[2])
        self.A = rot(self.yaw)
        self.K = max(1, int(round(D / stride - 0.5)))
        self.stride = D / (self.K + 0.5)
        self.t_start, self.t_arrive = float(t_start), float(t_arrive)
        self.T = self.t_arrive - self.t_start
        if self.T <= 0.3:
            raise ValueError(f"walk {id}: arrival must be after the start")
        self.brake = min(brake, 0.6 * self.T)
        self.cad = (self.K + 1) / (self.T - self.brake / 2)
        self.settle, self.lift, self.stand_lean = float(settle), float(lift), float(stand_lean)
        self.origin, self.stop = frm, to
        self.t_settled = self.t_arrive + self.settle
        self.front = -1 if self.K % 2 == 0 else 1          # the foot that lands on the last step

    # clock with a braking last stretch: phase -1 (stance) .. K (last step lands, speed 0)
    def _clock(self, t):
        u = t - self.t_start
        if u <= 0:
            return 0.0
        W = self.T - self.brake
        b = min(self.brake, max(0.0, u - W))
        return min(u, W) + b - b * b / (2 * self.brake)

    def phase(self, t):
        if t >= self.t_arrive:
            return float(self.K)            # exact, so the last plant keeps its id (no float drift past the step)
        if t <= self.t_start:
            return -1.0
        return min(float(self.K), -1.0 + self.cad * self._clock(t))

    def speed(self, t):
        """0..1, the walk's share of full speed (blends gait hands / bob / lean in and out)"""
        u = t - self.t_start
        if u <= 0 or t >= self.t_arrive:
            return 0.0
        W = self.T - self.brake
        return ease(0, 0.3, u) * (1.0 if u < W else 1 - (u - W) / self.brake)

    def _z(self, p):
        s = self.stride
        if p <= -1:
            return 0.0
        if p <= 0:
            return 0.25 * s * (p + 1)          # the first step is half a stride from the stance
        if p <= 1:
            return 0.25 * s + 0.75 * s * p
        return s * p

    def _at(self, j, d):
        return self.origin + self.A @ V(0.17 * d, 0, max(j + 0.5, 0.0) * self.stride)

    def state(self, t):
        """(ground point o, feet [(heel, plant_id), ...], gait share g, phase)"""
        p = self.phase(t)
        feet = steps(p, self._at)
        z = self._z(p)
        if t > self.t_arrive:
            u = ease(self.t_arrive, self.t_settled, t)
            r = 1 if self.front == -1 else 0                   # index of the rear foot (side order -1, +1)
            d = (-1, 1)[r]
            a, b = self._at(self.K - 1, d), self.origin + self.A @ V(0.17 * d, 0, (self.K + 0.5) * self.stride)
            heel = lerp(a, b, u) + up * self.lift * sin(pi * u)
            feet = list(feet)
            feet[r] = (heel, None if 0 < u < 1 else (self.K - 1 if u <= 0 else self.K + 1))
            z = self.K * self.stride + 0.5 * self.stride * u
        o = self.origin + self.A @ V(0, 0, z)
        return o, feet, self.speed(t), p

    def body_yaw(self, t):
        """the body's yaw at t (a walk keeps its heading; after it settles, yaw_fn may turn the body; a Stand too)"""
        f = getattr(self, "yaw_fn", None)
        if f is not None and t > self.t_settled:
            return float(f(t))
        return self.yaw

    def head_at(self, t):
        """the actor's head point (a gaze target)"""
        o, feet, g, p = self.state(t)
        return head_point(t, self.spec, o, self.body_yaw(t), self.stand_lean)

    def pose(self, m, t, act=(), lean=None, bob_add=0.0, **pose_args):
        o, feet, g, p = self.state(t)
        yaw = self.body_yaw(t)
        A = rot(yaw)
        swing = cos(p * pi)
        bob = g * 0.07 * sin(p * pi) ** 2 + bob_add
        lean = (g * 0.043 + (1 - g) * self.stand_lean) if lean is None else lean
        bank = g * 0.054 * swing
        hands = []
        sc = float(getattr(self.spec, "scale", 1.0))
        for d in (-1, 1):
            gait = o + A @ (V(0.476 * d, 1.52 + 0.13 * swing ** 2, 0.12 + d * swing * 0.48) * sc)
            hands.append(lerp(rest_hand(t, self.spec, o, yaw, d, lean, bank, bob), gait, g))
        poses = getattr(_EC, "HAND_POSES_NOW", None)
        if poses is not None:
            for d in (-1, 1):
                poses.pop((self.spec.name, d), None)
        for a in act:
            side, point, w = a.hand(t, self, o)
            if point is not None and w > 0:
                i = (side + 1) // 2
                hands[i] = lerp(hands[i], point, w)
                hp = getattr(a, "hand_pose", None)
                if poses is not None and hp and w > 0.35:
                    poses[(self.spec.name, side)] = hp
        head, H = _draw(m, t, self.spec, o, yaw, feet=feet, hands=hands, bob=bob, lean=lean, bank=bank,
                              id=pose_args.pop("id", None), **pose_args)
        log(m, kind="pose", actor=self.who, walk=self.id, o=o.tolist(), yaw=float(yaw), head=[float(x) for x in head],
            hands=[[float(x) for x in h] for h in hands], feet=[[[float(x) for x in f[0]], None if f[1] is None else int(f[1])] for f in feet])
        return head, H

    def shoulder(self, t, d):
        o, feet, g, p = self.state(t)
        lean = g * 0.043 + (1 - g) * self.stand_lean
        return shoulder(t, self.spec, o, self.body_yaw(t), d, lean, g * 0.054 * cos(p * pi), g * 0.07 * sin(p * pi) ** 2)

    def step_times(self):
        """foot landings: integer phases 0..K, plus the settle step's landing"""
        out = []
        for k in range(0, self.K + 1):
            # invert the clock numerically (monotone)
            lo, hi = self.t_start, self.t_arrive
            for _ in range(50):
                mid = (lo + hi) / 2
                if self.phase(mid) < k:
                    lo = mid
                else:
                    hi = mid
            out.append(round(hi, 3))
        return out + [round(self.t_settled, 3)]

    def spec_dict(self):
        return dict(id=self.id, do="walk", who=self.who, t_start=self.t_start, t_arrive=self.t_arrive, t_settled=self.t_settled,
                    yaw=self.yaw, stop=self.stop.tolist(), steps=self.K, stride=self.stride, cadence=self.cad)


class Stand(Walk):
    """an actor who stays planted at `at` (feet side by side, stable plant ids, toes held at the base yaw) facing `yaw`;
    yaw_fn(t) (optional) turns the BODY a little towards what the actor reaches for while the feet stay planted
    (keep it within ~0.8 rad of yaw). Same pose()/act API as Walk."""

    def __init__(self, id, spec, at, yaw, stand_lean=0.0, who=None, yaw_fn=None):
        at = np.asarray(at, float)
        fwd = rot(yaw) @ V(0, 0, 1)
        super().__init__(id, spec, at - fwd * 0.85 * 1.5, at, 1e6, 1e6 + 1, stand_lean=stand_lean, who=who)
        # never walks: the stance at the stop point, both feet planted
        self.origin = at - self.A @ V(0, 0, (self.K + 0.5) * self.stride)
        self.t_start = self.t_arrive = self.t_settled = -1e6
        self.yaw_fn = yaw_fn
        self.base_yaw = float(yaw)

    def body_yaw(self, t):
        return float(self.yaw_fn(t)) if self.yaw_fn is not None else self.yaw

    def state(self, t):
        o = self.stop
        feet = [(o + self.A @ V(0.17 * d, 0, 0), 10_000 + d, self.A) for d in (-1, 1)]
        return o, feet, 0.0, 0.0

    def spec_dict(self):
        return dict(id=self.id, do="stand", who=self.who, yaw=self.yaw, stop=self.stop.tolist())


class Turn(Walk):
    """turn on the spot from yaw0 to yaw1 between t0 and t1: the body turns (eased) while the feet step round one after
    the other (each lifts, swings to the new heading and re-plants with a new plant id). Before t0 / after t1 it stands."""

    def __init__(self, id, spec, at, yaw0, yaw1, t0, t1, who=None, stand_lean=0.0, lift=0.08):
        at = np.asarray(at, float)
        super().__init__(id, spec, at - rot(yaw0) @ V(0, 0, 1.3), at, 1e6, 1e6 + 1, stand_lean=stand_lean, who=who)
        self.stop, self.yaw0, self.yaw1 = at, float(yaw0), float(yaw1)
        self.t0, self.t1 = snap(t0), snap(t1)
        self.t_start = self.t_arrive = self.t_settled = -1e6
        self.lift2 = lift
        self.yaw = self.yaw1

    def body_yaw(self, t):
        return lerp(self.yaw0, self.yaw1, ease(self.t0, self.t1, t))

    def state(self, t):
        o = self.stop
        tm = (self.t0 + self.t1) / 2
        feet = []
        for d, (a, b) in zip((-1, 1), ((self.t0, tm), (tm, self.t1))):
            u = ease(a, b, t)
            y = lerp(self.yaw0, self.yaw1, u)
            A = rot(y)
            p = o + A @ V(0.17 * d, 0, 0) + up * self.lift2 * sin(pi * u)
            pid = (20_000 + d) if u <= 0 else (30_000 + d) if u >= 1 else None
            feet.append((p, pid, A))
        return o, feet, 0.0, 0.0

    def spec_dict(self):
        return dict(id=self.id, do="stand", who=self.who, yaw=self.yaw1, stop=self.stop.tolist(), turn=[self.t0, self.t1])


class Seq:
    """one actor made of segments in time (Walk / Stand / Turn ...), each active from its `since` time: segments =
    [(since, segment)]. Same pose()/act API; act items see the Seq as their actor (Grab / Point / Gesture actor=seq)."""

    kind = "seq"

    def __init__(self, who, spec, segments):
        self.who, self.spec = who, spec
        self.segs = sorted(segments, key=lambda x: x[0])

    def seg(self, t):
        cur = self.segs[0][1]
        for since, s in self.segs:
            if t >= since:
                cur = s
        return cur

    @property
    def stand_lean(self):
        return self.segs[0][1].stand_lean

    def state(self, t):
        return self.seg(t).state(t)

    def body_yaw(self, t):
        return self.seg(t).body_yaw(t)

    def shoulder(self, t, d):
        return self.seg(t).shoulder(t, d)

    def head_at(self, t):
        return self.seg(t).head_at(t)

    def pose(self, m, t, act=(), **kw):
        seg, me = self.seg(t), self

        class _Wrap:
            def __init__(self, a):
                self.a = a
                self.hand_pose = getattr(a, "hand_pose", None)

            def hand(self, tt, actor, o):
                return self.a.hand(tt, me if actor is seg else actor, o)
        return seg.pose(m, t, act=[_Wrap(a) for a in act], **kw)


# ----------------------------------------------------------------------------------------------- contact actions
class _Contact:
    side = -1

    def _target_from_stance(self, actor, surface, side, up_off, inward):
        """a point on the surface in front of the actor's shoulder (at its settled stance)"""
        t = actor.t_settled + 0.5 if actor.t_settled > -1e5 else 0.0
        sh = actor.shoulder(t, side)
        q = sh + up * up_off + actor.A @ V(-side * inward, 0, 0)
        return surface.project(q)

    def spec_dict(self):
        raise NotImplementedError


class Knock(_Contact):
    """Knock (or bang) on a surface: the fist travels to the surface and touches it exactly at each hit time (snapped
    to frames), recoils between hits, then the arm drops back. side -1 = the actor's left hand, +1 = right; pick the
    hand nearer the camera. `at` overrides the contact point (else in front of the shoulder, a little above it)."""

    kind = "knock"
    hand_pose = "fist"      # stiick_toon glove pose while this action holds the hand

    def __init__(self, id, actor, surface, hits, side=-1, at=None, windup=0.3, strike=0.12, back=0.17, recoil=0.12,
                 ret=0.45, up_off=0.1, inward=0.1):
        self.id, self.actor, self.surface, self.side = id, actor, surface, side
        self.hits = sorted(snap(h) for h in hits)
        self.windup, self.strike, self.back, self.recoil, self.ret = windup, strike, back, recoil, ret
        self.P = surface.project(at) if at is not None else self._target_from_stance(actor, surface, side, up_off, inward)

    def fist(self, dist):
        """fist centre for a fist-surface gap `dist` (the wrist lifts a little as it pulls back)"""
        return self.P + self.surface.normal * (FIST_R + dist) + up * 0.25 * dist

    def gap(self, t):
        """(gap to the surface in m, arm weight 0..1)"""
        h = self.hits
        t1, tn = h[0], h[-1]
        if t < t1 - self.windup or t > tn + self.recoil + self.ret:
            return self.back, 0.0
        if t < t1 - self.strike:
            return self.back, ease(t1 - self.windup, t1 - self.strike, t)
        if t <= t1:
            u = (t - (t1 - self.strike)) / self.strike
            return self.back * (1 - u * u), 1.0
        for a, b in zip(h, h[1:]):
            if a <= t <= b:
                return min(self.back, 0.5 * (b - a)) * sin(pi * (t - a) / (b - a)), 1.0
        if t <= tn + self.recoil:
            return self.back * sin(pi / 2 * (t - tn) / self.recoil), 1.0
        return self.back, 1 - ease(tn + self.recoil, tn + self.recoil + self.ret, t)

    def hand(self, t, actor, o):
        if actor is not self.actor:
            return self.side, None, 0.0
        g, w = self.gap(t)
        return self.side, self.fist(g), w

    def puff(self, m, t, size=0.05, k=24, c=0.0, n=5, floor=0.0):
        """a small burst of SOLID flecks where the fist meets the surface on each hit (house rule: no translucent powder;
        stiick_fx.flecks), already a little open on the impact frame: makes the contact read at grazing camera angles"""
        import stiick_fx as fx
        for j, h in enumerate(self.hits):
            fx.flecks(m, t, h, self.P + self.surface.normal * 0.06, self.surface.normal, n=n, k=k, c=c, size=size, seed=31 + j, floor=floor)

    def spec_dict(self):
        return dict(id=self.id, do=self.kind, who=self.actor.who, side=self.side, times=self.hits, surface=self.surface.spec(),
                    contact=self.P.tolist(), mode="surface")


class Push(Knock):
    """Push a surface: the open hand reaches it at t0, presses until t1, releases. Contact checked at t0, middle, t1."""

    kind = "push"
    hand_pose = "open"      # stiick_toon glove pose while this action holds the hand

    def __init__(self, id, actor, surface, t0, t1, side=-1, at=None, reach=0.35, ret=0.4, back=0.2, up_off=0.0, inward=0.05):
        self.t0, self.t1, self.reach = snap(t0), snap(t1), reach
        super().__init__(id, actor, surface, [t0, t1], side, at, back=back, ret=ret, up_off=up_off, inward=inward)
        self.hits = [self.t0, snap((self.t0 + self.t1) / 2), self.t1]

    def gap(self, t):
        if t < self.t0 - self.reach or t > self.t1 + self.ret:
            return self.back, 0.0
        if t < self.t0:
            u = ease(self.t0 - self.reach, self.t0, t)
            return self.back * (1 - u), min(1.0, 2 * u)
        if t <= self.t1:
            return 0.0, 1.0
        u = ease(self.t1, self.t1 + self.ret, t)
        return self.back * u, 1 - u


class Grab(_Contact):
    """Grab an object: the hand reaches the grip point at t0, holds it (follows grip(t)) until t1, then lets go
    (follow=True keeps the hand on the object, e.g. carried; else the arm drops back). grip: point or callable(t)."""

    kind = "grab"
    hand_pose = "hold"      # stiick_toon glove pose while this action holds the hand

    def __init__(self, id, actor, grip, t0, t1, side=-1, reach=0.35, ret=0.4):
        self.id, self.actor, self.side = id, actor, side
        self.grip = grip if callable(grip) else (lambda t, p=np.asarray(grip, float): p)
        self.t0, self.t1, self.reach, self.ret = snap(t0), snap(t1), reach, ret
        self.hits = [self.t0, self.t1]

    def hand(self, t, actor, o):
        if actor is not self.actor or t < self.t0 - self.reach or t > self.t1 + self.ret:
            return self.side, None, 0.0
        if t < self.t0:
            return self.side, self.grip(self.t0), ease(self.t0 - self.reach, self.t0, t)
        if t <= self.t1:
            return self.side, self.grip(t), 1.0
        return self.side, self.grip(self.t1), 1 - ease(self.t1, self.t1 + self.ret, t)

    def spec_dict(self):
        return dict(id=self.id, do="grab", who=self.actor.who, side=self.side, times=self.hits, mode="point",
                    grip={str(t): [float(x) for x in self.grip(t)] for t in self.hits})


class Point(_Contact):
    """Point at a target (world point or callable(t)) from t0 to t1: the arm extends from the shoulder towards it."""

    kind = "point"
    hand_pose = "point"      # stiick_toon glove pose while this action holds the hand

    def __init__(self, id, actor, target, t0, t1, side=-1, reach=0.72, ramp=0.3):
        self.id, self.actor, self.side = id, actor, side
        self.target = target if callable(target) else (lambda t, p=np.asarray(target, float): p)
        self.t0, self.t1, self.reach, self.ramp = snap(t0), snap(t1), reach, ramp
        self.hits = [self.t0, snap((self.t0 + self.t1) / 2), self.t1]

    def hand(self, t, actor, o):
        if actor is not self.actor or t < self.t0 - self.ramp or t > self.t1 + self.ramp:
            return self.side, None, 0.0
        sh = actor.shoulder(t, self.side)
        d = self.target(t) - sh
        p = sh + d / max(1e-6, np.linalg.norm(d)) * self.reach
        w = ease(self.t0 - self.ramp, self.t0, t) * (1 - ease(self.t1, self.t1 + self.ramp, t))
        return self.side, p, w

    def spec_dict(self):
        return dict(id=self.id, do="point", who=self.actor.who, side=self.side, times=self.hits, mode="aim",
                    target={str(t): [float(x) for x in self.target(t)] for t in self.hits})


class Event:
    """a moment that must be visible on screen: the scene logs the object's point with event(m, name, p) every frame;
    the check projects it at time t (snapped) and requires it inside the safe area and not hidden (radius = how big
    the object is, for the depth test)."""

    kind = "event"

    def __init__(self, id, t, radius=0.3, name=None):
        self.id, self.t, self.radius, self.name = id, snap(t), float(radius), name or id

    def spec_dict(self):
        return dict(id=self.id, do="event", name=self.name, times=[self.t], radius=self.radius)


def describe(actions):
    return [a.spec_dict() for a in actions]
