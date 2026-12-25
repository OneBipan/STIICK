"""STIICK one-take camera (after the OneTake kit's K / T / L keyframes; code only, engine unmodified). Copied into each
story folder as stiick_onetake.py by ae.py prepare.

One camera that never cuts. Keys (times in seconds):
  cam.K(t, aim, dist, yaw, pitch, fov)          orbit key around a WORLD point: the eye sits `dist` from `aim`, at
                                                horizontal angle `yaw` (deg, 0 = on the +z side, unwrap past 360) and
                                                `pitch` (deg, + = above), vertical field of view `fov` (deg)
  cam.T(t, target, offset, dist, yaw, pitch, fov)  FOLLOW key: aim = target(t) + offset (a moving actor / prop)
  cam.E(t, eye, aim, fov)                       an exact eye point (doorway threading): converted to an orbit key
  cam.hold(t0, t1)                              a deliberate camera hold (also where the clip cache splits windows)
  bank=None (default) = automatic: a small roll into fast arcs (<= max_bank deg) that unwinds on arrival; a number adds
  to it. Between keys every parameter blends (ease per key, default smooth), then the whole path is Gaussian smoothed
  (sd seconds), like the kit's track().

Rules checked by check(): a lens change of more than 3 deg needs at least 0.6 units of eye travel during it; the eye
never enters a solid box (walls, furniture: `solids`) and keeps `clear` units from it (doorways are the gaps between
boxes); the fastest move is reported (build/camera.json) so a range render can cover it.

shots(Shot, ...) returns the engine Shot list: ONE continuous path cut into time windows at the holds (each window
carries every key, so the smoothed path is identical across a window edge and nothing jumps). The clip cache keys
each window on its own frames, so a fix inside one window re-renders only that window.
"""
import json
from math import cos, pi, radians, sin

import numpy as np

FPS = 30


def _smooth01(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class OneTake:
    def __init__(self, length, sd=0.12, max_bank=3.5, bank_gain=0.9):
        self.length, self.sd, self.max_bank, self.bank_gain = float(length), float(sd), float(max_bank), float(bank_gain)
        self.keys, self.holds = [], []
        self._path = None

    # ---- keys ----
    def K(self, t, aim, dist, yaw, pitch, fov=40.0, bank=0.0, ease="smooth"):
        a = np.asarray(aim, float)
        self.keys.append(dict(t=float(t), aim=(lambda tt, a=a: a), dist=float(dist), yaw=float(yaw), pitch=float(pitch),
                              fov=float(fov), bank=float(bank or 0.0), ease=ease, kind="K"))
        self._path = None
        return self

    def T(self, t, target, offset, dist, yaw, pitch, fov=40.0, bank=0.0, ease="smooth"):
        off = np.asarray(offset, float)
        self.keys.append(dict(t=float(t), aim=(lambda tt, f=target, o=off: np.asarray(f(tt), float) + o), dist=float(dist), yaw=float(yaw),
                              pitch=float(pitch), fov=float(fov), bank=float(bank or 0.0), ease=ease, kind="T"))
        self._path = None
        return self

    def E(self, t, eye, aim, fov=40.0, bank=0.0, ease="smooth", unwrap_near=None):
        """an exact eye point. Between two E keys the EYE travels on a straight line (crane / dolly through a doorway,
        over a counter) while the aim slides; its orbit yaw is unwrapped next to the previous key's (no 300-degree
        spin the wrong way round when a K orbit has wound past 360)"""
        e, a = np.asarray(eye, float), np.asarray(aim, float)
        d = e - a
        dist = float(np.linalg.norm(d))
        yaw = float(np.degrees(np.arctan2(d[0], d[2])))
        if unwrap_near is not None:
            yaw += 360 * round((unwrap_near - yaw) / 360)
        pitch = float(np.degrees(np.arcsin(d[1] / max(dist, 1e-6))))
        self.K(t, a, dist, yaw, pitch, fov, bank, ease)
        self.keys[-1].update(kind="E", eye=e, aim0=a, auto=unwrap_near is None)
        return self

    def hold(self, t0, t1):
        self.holds.append((float(t0), float(t1)))
        return self

    # ---- path ----
    @staticmethod
    def eye_of(aim, dist, yaw, pitch):
        y, p = radians(yaw), radians(pitch)
        return aim + dist * np.array([sin(y) * cos(p), sin(p), cos(y) * cos(p)])

    def _sorted(self):
        ks = sorted(self.keys, key=lambda k: k["t"])
        for i in range(1, len(ks)):                       # E keys: yaw next to the previous key's (shortest way round)
            if ks[i]["kind"] == "E" and ks[i].get("auto"):
                ks[i]["yaw"] += 360 * round((ks[i - 1]["yaw"] - ks[i]["yaw"]) / 360)
                ks[i]["auto"] = False
        for a, b in zip(ks, ks[1:]):
            if b["t"] - a["t"] < 0.2:
                raise ValueError(f"onetake: keys at {a['t']:.3f} and {b['t']:.3f} s are closer than 0.2 s")
        return ks

    def _raw(self, t):
        ks = self._ks
        if t <= ks[0]["t"]:
            k = ks[0]
            return k["aim"](t), k["dist"], k["yaw"], k["pitch"], k["fov"], k["bank"]
        for a, b in zip(ks, ks[1:]):
            if t <= b["t"]:
                u = (t - a["t"]) / max(1e-6, b["t"] - a["t"])
                u = u if b["ease"] == "linear" else _smooth01(u) if b["ease"] == "smooth" else u * u if b["ease"] == "in" else 1 - (1 - u) ** 2
                if a["kind"] == "E" and b["kind"] == "E":
                    aim = a["aim0"] + (b["aim0"] - a["aim0"]) * u
                    eye = a["eye"] + (b["eye"] - a["eye"]) * u
                    d = eye - aim
                    dist = float(np.linalg.norm(d))
                    yaw = float(np.degrees(np.arctan2(d[0], d[2])))
                    ref = a["yaw"] + (b["yaw"] - a["yaw"]) * u
                    yaw += 360 * round((ref - yaw) / 360)
                    pitch = float(np.degrees(np.arcsin(d[1] / max(dist, 1e-6))))
                    return (aim, dist, yaw, pitch, a["fov"] + (b["fov"] - a["fov"]) * u, a["bank"] + (b["bank"] - a["bank"]) * u)
                aim = a["aim"](t) + (b["aim"](t) - a["aim"](t)) * u
                lin = [a[x] + (b[x] - a[x]) * u for x in ("dist", "yaw", "pitch", "fov", "bank")]
                return (aim, *lin)
        k = ks[-1]
        return k["aim"](t), k["dist"], k["yaw"], k["pitch"], k["fov"], k["bank"]

    def path(self):
        """per-frame smoothed [eye xyz, aim xyz, fov, bank] for frames -45 .. N+45"""
        if self._path is not None:
            return self._path
        N = int(round(self.length * FPS))
        self._ks = self._sorted()
        fr = np.arange(-45, N + 46)
        rows = []
        for f in fr:
            aim, dist, yaw, pitch, fov, bank = self._raw(f / FPS)
            rows.append([*aim, dist, yaw, pitch, fov, bank])
        R = np.array(rows, float)
        g = np.exp(-0.5 * (np.arange(-40, 41) / (self.sd * FPS)) ** 2)
        g /= g.sum()
        pad = np.pad(R, ((40, 40), (0, 0)), mode="edge")
        S = np.array([np.convolve(pad[:, j], g, "valid") for j in range(R.shape[1])]).T
        eye = np.array([self.eye_of(S[i, :3], S[i, 3], S[i, 4], S[i, 5]) for i in range(len(S))])
        aim = S[:, :3]
        # automatic bank: lateral acceleration of the view direction (screen-x), clamped, smoothed
        d = aim - eye
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        yaw_rate = np.gradient(np.unwrap(np.arctan2(d[:, 0], d[:, 2]))) * FPS          # rad/s
        speed = np.linalg.norm(np.gradient(eye, axis=0), axis=1) * FPS
        auto = np.clip(-self.bank_gain * yaw_rate * np.minimum(1.0, speed / 3.0) * 2.0, -self.max_bank, self.max_bank)
        g2 = np.exp(-0.5 * (np.arange(-30, 31) / (0.2 * FPS)) ** 2)
        g2 /= g2.sum()
        auto = np.convolve(np.pad(auto, 30, mode="edge"), g2, "valid")
        bank = S[:, 7] + auto
        self._path = dict(f0=-45, eye=eye, aim=aim, fov=S[:, 6], bank=bank, speed=speed, yaw_rate=yaw_rate)
        return self._path

    def at(self, t):
        P = self.path()
        i = int(round(t * FPS)) - P["f0"]
        i = max(0, min(len(P["eye"]) - 1, i))
        return P["eye"][i], P["aim"][i], float(P["fov"][i]), float(P["bank"][i])

    # ---- engine shots ----
    def windows(self, min_len=2.0):
        """window start times: t=0 plus the middle of every hold (at least min_len s apart)"""
        cuts = [0.0]
        for a, b in sorted(self.holds):
            m = round((a + b) / 2 * FPS) / FPS
            if m - cuts[-1] >= min_len and self.length - m >= min_len:
                cuts.append(m)
        return cuts

    def shots(self, Shot, light="noon", every=2, sd=0.04, fast=(), rush=(), rim=1, shadow=None):
        P = self.path()
        N = int(round(self.length * FPS))
        keys = []
        for f in range(-30, N + 31, every):
            e, a, fov, b = self.at(f / FPS)
            keys.append((f / FPS, tuple(float(x) for x in e), tuple(float(x) for x in a), float(fov), float(b)))
        out = []
        cuts = self.windows()
        for j, t0 in enumerate(cuts):
            kw = dict(light=light, sd=sd, fast=tuple(fast), rush=tuple(rush), rim=rim)
            if shadow is not None:
                kw["shadow"] = shadow
            out.append(Shot(f"w{j + 1}", t0, keys, **kw))
        return out

    # ---- subject check (house rule 2026-12-25) ----
    @staticmethod
    def _blocked(e, p, boxes, pad=0.05):
        """True when the segment eye -> point passes through one of the axis-aligned boxes (slab test); a box that holds
        the point itself (a head inside a furniture box) does not block it"""
        d = p - e
        for c, h in boxes:
            if np.all(np.abs(p - c) <= h + pad) or np.all(np.abs(e - c) <= h):
                continue
            with np.errstate(divide="ignore", invalid="ignore"):
                t0 = (c - h - e) / d
                t1 = (c + h - e) / d
            lo = np.where(np.abs(d) < 1e-9, np.where(np.abs(e - c) <= h, -np.inf, np.inf), np.minimum(t0, t1))
            hi = np.where(np.abs(d) < 1e-9, np.where(np.abs(e - c) <= h, np.inf, -np.inf), np.maximum(t0, t1))
            tn, tf = float(np.max(lo)), float(np.min(hi))
            if tn <= tf and tf > 0.02 and tn < 0.98:
                return True
        return False

    def framed(self, t, subjects, occluders=(), max_dist=None, edge=(0.9, 0.95)):
        """names of the subjects the lens frames at time t (in front, inside the frame by `edge` ndc, not hidden)"""
        e, a_, fv, _ = self.at(t)
        fw = a_ - e
        fw = fw / max(1e-9, np.linalg.norm(fw))
        rt = np.cross(fw, [0.0, 1.0, 0.0])
        rt = rt / max(1e-9, np.linalg.norm(rt))
        up_ = np.cross(rt, fw)
        ty = np.tan(np.radians(fv) / 2)
        tx = ty * 9 / 16
        boxes = [(np.asarray(c, float), np.asarray(s, float) / 2) for c, s in occluders]
        out = []
        for name, pt in subjects(t):
            pt = np.asarray(pt, float)
            d = pt - e
            z = float(d @ fw)
            if z <= 0.3 or (max_dist is not None and z > max_dist):
                continue
            if abs(float(d @ rt) / z / tx) > edge[0] or abs(float(d @ up_) / z / ty) > edge[1]:
                continue
            if boxes and self._blocked(e, pt, boxes):
                continue
            out.append(name)
        return out

    def subject_check(self, subjects, max_empty=None, exempt=(), occluders=(), max_dist=None):
        N = int(round(self.length * FPS))
        gaps, cur, start, per = [], 0, None, []
        for f in range(N):
            t = f / FPS
            seen = ["(exempt)"] if any(x0 <= t <= x1 for x0, x1 in exempt) else self.framed(t, subjects, occluders, max_dist)
            per.append(sorted(set(n.split(" ")[0] for n in seen)))
            if not seen:
                start = t if cur == 0 else start
                cur += 1
            elif cur:
                gaps.append((start, cur / FPS))
                cur = 0
        if cur:
            gaps.append((start, cur / FPS))
        gaps.sort(key=lambda g: -g[1])
        rep = dict(empty_frames_longest_s=round(gaps[0][1], 3) if gaps else 0.0,
                   empty_stretches=[dict(t=round(a, 2), s=round(b, 2)) for a, b in gaps[:8]],
                   subjects_every_frame=True, max_empty_s=None if max_empty is None else float(max_empty),
                   framed=[dict(t=round(f / FPS, 2), who=per[f]) for f in range(0, N, 5)],
                   subjects_passed=max_empty is None or not gaps or gaps[0][1] <= max_empty)
        return rep

    # ---- checks ----
    def check(self, solids=(), clear=0.25, out=None, movers=None, max_yaw_rate=None, subjects=None, max_empty=None,
              exempt=(), occluders=None, max_dist=None):
        """solids: [(center xyz, size xyz)] axis-aligned boxes the eye must stay out of (by `clear`); movers(t) ->
        [(name, centre, radius)] moving bodies (actors' heads / bodies) the eye must also stay clear of; max_yaw_rate (deg/s):
        the view may never turn faster (house rule 2026-12-24: 70; whips over empty walls read as a glitch);
        subjects(t) -> [(name, point)] (characters' heads / chests, a story prop) and max_empty (s): no stretch of the film
        longer than max_empty may frame none of them (|ndc| <= 0.9, in front of the lens, closer than max_dist, line of
        sight not blocked by an `occluders` box (default: `solids`)), sampled EVERY frame; `exempt` = [(t0, t1)]
        (house rule 2026-12-25: max_empty 0.25 s; the 1.5 s still grid missed 0.5-0.8 s pans over empty walls)"""
        if occluders is None:
            occluders = solids
        P = self.path()
        N = int(round(self.length * FPS))
        idx = np.arange(N) - P["f0"]
        eye, fov = P["eye"][idx], P["fov"][idx]
        bad = []
        for c, s in solids:
            c, h = np.asarray(c, float), np.asarray(s, float) / 2 + clear
            inside = np.all(np.abs(eye - c) < h, axis=1)
            if inside.any():
                f = int(np.argmax(inside))
                bad.append(dict(frame=f, t=round(f / FPS, 3), box=[list(map(float, c)), list(map(float, s))], eye=[round(float(x), 3) for x in eye[f]]))
        near = []
        if movers is not None:
            for f in range(N):
                for name, c, r in movers(f / FPS):
                    dd = float(np.linalg.norm(eye[f] - np.asarray(c, float)))
                    if dd < r + clear and (not near or near[-1]["who"] != name or f - near[-1]["frame"] > 15):
                        near.append(dict(frame=f, t=round(f / FPS, 3), who=name, dist=round(dd, 3), limit=round(r + clear, 3)))
        lens = []
        ks = sorted(self.keys, key=lambda k: k["t"])
        for a, b in zip(ks, ks[1:]):
            if abs(b["fov"] - a["fov"]) > 3.0:
                fa, fb = int(a["t"] * FPS) - P["f0"], int(b["t"] * FPS) - P["f0"]
                travel = float(np.linalg.norm(P["eye"][fb] - P["eye"][fa]))
                lens.append(dict(t0=a["t"], t1=b["t"], fov=[a["fov"], b["fov"]], travel=round(travel, 3), passed=travel >= 0.6))
        spd = P["speed"][idx]
        yr = np.abs(P["yaw_rate"][idx])
        f_fast = int(np.argmax(yr * np.minimum(1, spd / 2) + spd * 0.05))
        rep = dict(frames=N, windows=self.windows(), holds=self.holds, keys=len(self.keys),
                   fastest=dict(frame=f_fast, t=round(f_fast / FPS, 3), yaw_rate_deg_s=round(float(np.degrees(yr[f_fast])), 1),
                                eye_speed=round(float(spd[f_fast]), 2)),
                   max_bank_deg=round(float(np.max(np.abs(P["bank"][idx]))), 2), solids_hit=bad, movers_hit=near, lens_changes=lens,
                   samples=[dict(t=round(f / FPS, 2), eye=[round(float(x), 2) for x in eye[f]], aim=[round(float(x), 2) for x in P["aim"][idx][f]],
                                 fov=round(float(fov[f]), 1)) for f in range(0, N, 15)],
                   passed=not bad and not near and all(x["passed"] for x in lens))
        if subjects is not None:
            rep.update(self.subject_check(subjects, max_empty, exempt, occluders=occluders, max_dist=max_dist))
            rep["passed"] = rep["passed"] and rep["subjects_passed"]
        ymax = float(np.degrees(yr.max())) if len(yr) else 0.0
        rep["max_yaw_rate_deg_s"] = round(ymax, 1)
        rep["max_yaw_rate_t"] = round(float(np.argmax(yr)) / FPS, 3) if len(yr) else 0.0
        if max_yaw_rate is not None:
            rep["yaw_cap_deg_s"] = float(max_yaw_rate)
            fast = [round(f / FPS, 2) for f in range(N) if np.degrees(yr[f]) > max_yaw_rate]
            rep["too_fast"] = fast[:: max(1, len(fast) // 12)][:12]
            rep["passed"] = rep["passed"] and not fast
        if out:
            with open(out, "w") as fh:
                json.dump(rep, fh, indent=1)
        return rep
