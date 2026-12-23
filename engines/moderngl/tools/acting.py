"""STIICK acting kit on the pinned ModernGL engine (unmodified): a drawn cast with faces that act, hand gestures, weight
shifts, props that are tracked through every hand-off, and a neutral-daylight palette. Copied into each story folder
as stiick_acting.py by ae.py prepare.

Why: the engine's pose() sways the hips and head all the time (sin(4t) / sin(6t)) and its faces are 7 painted
shader moods. Here a character is our own mesh (so nothing sways unless the story asks: SWAY = 0), with a face made
of real parts (brows, eyes with lids and pupils, mouth, cheeks) driven by 11 named expressions that blend.

  Look(...)                 a character design: scale, hunch, hair, outfit (sari / kurta / tshirt / shirt), glasses,
                            lashes, bindi, mustache ... (female / elder read from the design, not from a label)
  Face(look, [(t, expr, ramp)])    expression track (blends over `ramp` s); automatic blinks
  Gaze([(t, target, ramp)])        gaze track: a world point, a callable(t) or an actor; eyes lead, head follows
  Gesture(id, actor, name, t0, t1, side, ramp)   one hand gesture (GESTURES); an act item for actions.Walk.pose
  Shift([(t, amount, ramp)])       weight shift onto one hip (feet stay planted), + a tiny occasional breath
  Prop(name, keys)                 a prop's path: [(t, point | callable(t), holder | None)]; holders grab it
  Handoff(id, prop, t, giver, receiver)  the hand-off contact; action_check measures the prop around it
  color(name, hex) / K(name)       palette entries drawn with neutral daylight by shader(); world kinds 80+
Every drawn face / gesture / prop logs what it drew (m.stiick_log) for action_check.py.
"""
from math import atan2, cos, pi, sin, sqrt

import numpy as np

from engine.core import V, ease, lathe, lerp, normals, roll, rot, roundmesh, tilt, unit, up

SWAY = 0.0          # house rule (user, 2026-12-22): no always-on sway; breath + weight shifts only when asked
BREATH = 0.004      # body rise of one slow breath (units), every ~4 s

# ----------------------------------------------------------------------------------------------- palette
_PAL, _EMIT, _FROZEN = {}, set(), [False]
BASE = 80


def color(name, hexv, emit=False):
    if name in _PAL:
        return BASE + list(_PAL).index(name)
    if _FROZEN[0]:
        raise RuntimeError(f"palette colour {name!r} added after shader() was built")
    _PAL[name] = hexv
    if emit:
        _EMIT.add(name)
    return BASE + len(_PAL) - 1


def K(name):
    if name not in _PAL:
        raise KeyError(f"palette has no colour {name!r}")
    return BASE + list(_PAL).index(name)


def _rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def shader():
    """GLSL for Scene(shader=...): every palette kind lit by one neutral daylight (no warm cast, soft cool shade)"""
    _FROZEN[0] = True
    n = len(_PAL)
    cols = ",".join("vec3(%.4f,%.4f,%.4f)" % tuple(_rgb(v)) for v in _PAL.values())
    emit = ",".join("1." if k in _EMIT else "0." for k in _PAL)
    return f"""
const vec3 STIICK_PAL[{n}]=vec3[{n}]({cols});
const float STIICK_E[{n}]=float[{n}]({emit});
void deform(inout vec3 p,inout vec3 n){{}}
void paint(inout vec3 col,int k,vec3 p,vec3 n,float nl,float a,float grit){{
    if(k>={BASE}&&k<{BASE + n}){{
        vec3 base=STIICK_PAL[k-{BASE}];
        float lit=smoothstep(-.35,.85,nl);
        vec3 c=base*mix(vec3(.82,.83,.855),vec3(1.05,1.045,1.035),lit)*(.95+.05*n.y)+.012*grit;
        col=STIICK_E[k-{BASE}]>.5?base:c;
    }}
}}
"""


for _n, _h in (("ink", "#1d1a24"), ("eyewhite", "#fbfbf8"), ("pupil", "#1b1622"), ("glint", "#ffffff"),
               ("mouth", "#3a1620"), ("tongue", "#d9606b"), ("teeth", "#fbfaf4"), ("blush", "#ee8f8c"),
               ("gold", "#d9a83a"), ("bindi", "#c4202e"), ("lens", "#dfe9f2"), ("frame", "#5a4636"),
               ("sheet_bg", "#c9ccd2"), ("sheet_floor", "#aeb2b9")):
    color(_n, _h)


# ----------------------------------------------------------------------------------------------- mesh helpers
def inked(m, p, k, w=0.022, n=None, uv=None, closed=True):
    """a surface with the engine's ink outline (a back-face shell, kind 3)"""
    if n is None:
        n = normals(p, closed)
    m.add(p, k, 0, n, uv, closed)
    if w:
        m.add(p + w * n, 3, n=n)


def ball(m, pos, size, k, R=None, w=0.018, n=13, mm=9):
    q = roundmesh(n, mm)
    R = np.eye(3) if R is None else R
    nn = unit(q / np.asarray(size, float)) @ R.T
    inked(m, (q * size) @ R.T + pos, k, w, nn, q)


def tube(m, a, joint, b, r, k, w=0.016, r1=None):
    """a bent limb from a through joint to b (the engine's leg curve), radius r (tapering to r1)"""
    t = np.linspace(0, 1, 13)[:, None]
    bend = joint - (a + b) * 0.5
    path = a + t * (b - a) + 4 * t * (1 - t) * bend
    axis = unit(b - a + 4 * (1 - 2 * t) * bend)
    x = unit(np.cross(axis, [0.0, 0.0, 1.0]) + 1e-6)
    z = np.cross(x, axis)
    ang = np.linspace(0, 2 * pi, 13)[None, :, None]
    nrm = x[:, None, :] * np.sin(ang) + z[:, None, :] * np.cos(ang)
    rr = (r + ((r if r1 is None else r1) - r) * t)[:, :, None]
    inked(m, path[:, None, :] + rr * nrm, k, w, nrm)


def rod(m, a, b, r, k, w=0.0):
    tube(m, np.asarray(a, float), (np.asarray(a, float) + b) / 2, np.asarray(b, float), r, k, w)


def ribbon(m, pts, width_dir, half, k, w=0.012):
    """a cloth band along pts (N x 3), half-width `half` along width_dir (N x 3), drawn both sides"""
    pts, wd = np.asarray(pts, float), np.asarray(width_dir, float)
    q = np.stack((pts - wd * half, pts + wd * half), 1)
    n = normals(q, False)
    inked(m, q, k, w, n, closed=False)
    m.add(q[:, ::-1], k, 0, normals(q[:, ::-1], False), closed=False)


def frame_of(nrm, upv):
    nrm = unit(np.asarray(nrm, float))
    x = unit(np.cross(upv, nrm) + 1e-9)
    y = np.cross(nrm, x)
    return np.column_stack((x, y, nrm))


def log(m, **row):
    if not hasattr(m, "stiick_log"):
        m.stiick_log = []
    m.stiick_log.append(row)


# ----------------------------------------------------------------------------------------------- expressions
# brow: raise of both brows; inner: raise of the inner ends (worry +, anger -); skew: left brow higher; lid: upper lid
# closing 0..1 (-0.1 = wide); bot: lower lid rising (smile squint); w: mouth half-width; curve: corners up (+) / down (-);
# open: jaw 0..1; mskew: lopsided smirk; cheek: blush + raise; pupil: pupil size; tilt: head roll; nod: chin down (+)
_P = ("brow", "inner", "skew", "lid", "bot", "w", "curve", "open", "mskew", "cheek", "pupil", "tilt", "nod", "gy")
EXPRESSIONS = {
    "neutral":   dict(brow=0.0, inner=0.0, skew=0.0, lid=0.18, bot=0.0, w=0.075, curve=0.15, open=0.0, mskew=0.0, cheek=0.3, pupil=1.0, tilt=0.0, nod=0.0, gy=0.0),
    "curious":   dict(brow=0.025, inner=0.02, skew=0.045, lid=0.02, bot=0.0, w=0.05, curve=0.05, open=0.32, mskew=0.0, cheek=0.3, pupil=1.1, tilt=0.13, nod=0.0, gy=0.0),
    "confident": dict(brow=-0.005, inner=-0.02, skew=0.0, lid=0.32, bot=0.15, w=0.12, curve=0.7, open=0.0, mskew=0.0, cheek=0.65, pupil=1.0, tilt=0.0, nod=-0.08, gy=0.0),
    "teasing":   dict(brow=0.01, inner=-0.01, skew=0.06, lid=0.4, bot=0.2, w=0.11, curve=0.55, open=0.0, mskew=0.55, cheek=0.55, pupil=1.0, tilt=0.12, nod=-0.03, gy=0.0),
    "worried":   dict(brow=0.025, inner=0.075, skew=0.0, lid=0.05, bot=0.0, w=0.07, curve=-0.55, open=0.12, mskew=0.0, cheek=0.1, pupil=0.95, tilt=-0.05, nod=0.05, gy=0.0),
    "shocked":   dict(brow=0.075, inner=0.025, skew=0.0, lid=-0.12, bot=0.0, w=0.055, curve=0.0, open=1.0, mskew=0.0, cheek=0.0, pupil=0.62, tilt=0.0, nod=-0.06, gy=0.0),
    "angry":     dict(brow=-0.03, inner=-0.085, skew=0.0, lid=0.32, bot=0.12, w=0.1, curve=-0.65, open=0.25, mskew=0.0, cheek=0.25, pupil=0.9, tilt=0.0, nod=0.09, gy=0.0),
    "sad":       dict(brow=-0.005, inner=0.08, skew=0.0, lid=0.48, bot=0.0, w=0.065, curve=-0.75, open=0.0, mskew=0.0, cheek=0.0, pupil=1.0, tilt=0.08, nod=0.14, gy=-0.5),
    "relieved":  dict(brow=0.01, inner=0.04, skew=0.0, lid=0.6, bot=0.1, w=0.1, curve=0.55, open=0.08, mskew=0.0, cheek=0.5, pupil=1.0, tilt=-0.06, nod=-0.04, gy=0.0),
    "laughing":  dict(brow=0.045, inner=0.02, skew=0.0, lid=1.0, bot=0.4, w=0.14, curve=0.95, open=0.85, mskew=0.0, cheek=1.0, pupil=1.0, tilt=0.1, nod=-0.14, gy=0.0),
    "smug":      dict(brow=-0.01, inner=-0.02, skew=0.045, lid=0.52, bot=0.2, w=0.1, curve=0.45, open=0.0, mskew=0.7, cheek=0.4, pupil=1.0, tilt=-0.1, nod=-0.1, gy=0.0),
}
GESTURES = ("point", "wave_off", "hips", "palm_up", "facepalm", "thumbs_up", "clutch_head", "glasses_push", "ear", "shrug",
            "reach", "finger_tap")


def _mix(a, b, u):
    return {k: a[k] + (b[k] - a[k]) * u for k in _P}


class Face:
    """expression track: [(t, name, ramp)] (each blends in from the previous one over ramp s); auto blinks"""

    def __init__(self, look, keys, blink_every=3.4, seed=0):
        self.look = look
        self.keys = sorted([(float(t), n, float(r)) for t, n, *rr in keys for r in [rr[0] if rr else 0.25]])
        for _, n, _ in self.keys:
            if n not in EXPRESSIONS:
                raise ValueError(f"{look.name}: unknown expression {n!r} (have {', '.join(EXPRESSIONS)})")
        self.blink_every, self.seed = blink_every, seed

    def at(self, t):
        """(params, dominant name, weight of dominant)"""
        if not self.keys:
            return dict(EXPRESSIONS["neutral"]), "neutral", 1.0
        prev = EXPRESSIONS[self.keys[0][1]]
        name, w = self.keys[0][1], 1.0
        cur = prev
        for i, (tk, n, r) in enumerate(self.keys):
            if t < tk:
                break
            u = ease(tk, tk + max(r, 1e-3), t)
            cur = _mix(prev, EXPRESSIONS[n], u)
            name, w = (n, u) if u >= 0.5 else (name, 1 - u)
            prev = cur
        return dict(cur), name, float(w)

    def blink(self, t):
        """0..1 extra lid closing of an automatic blink (0.16 s), skipped while the lids are already low"""
        P = self.blink_every
        k = int(t // P)
        off = (k * 7919 + self.seed * 104729) % 997 / 997.0 * (P - 0.6) + 0.2
        x = t - (k * P + off)
        return max(0.0, 1 - abs(x - 0.08) / 0.08) if 0 <= x <= 0.16 else 0.0


class Gaze:
    """gaze track [(t, target, ramp)]: target = world point | callable(t) | object with .head_at(t) | None (ahead)"""

    def __init__(self, keys):
        self.keys = sorted([(float(k[0]), k[1], float(k[2]) if len(k) > 2 else 0.3) for k in keys], key=lambda x: x[0])

    @staticmethod
    def _pt(target, t):
        if target is None:
            return None
        if hasattr(target, "head_at"):
            return target.head_at(t)
        if callable(target):
            return np.asarray(target(t), float)
        return np.asarray(target, float)

    def at(self, t, eye):
        """unit gaze direction (world) from the eye point, or None"""
        out, prev = None, None
        for tk, tg, r in self.keys:
            if t < tk:
                break
            p = self._pt(tg, t)
            d = None if p is None else unit(p - eye)
            u = ease(tk, tk + r, t)
            out = d if prev is None or d is None else unit(lerp(prev, d, u))
            prev = out
        return out


class Shift:
    """weight shifts [(t, amount -1..1, ramp)]: the hips slide over one foot (amount * 0.07 units) and bank a little"""

    def __init__(self, keys=()):
        self.keys = sorted(keys)

    def at(self, t):
        v, prev = 0.0, 0.0
        for tk, a, r in self.keys:
            if t < tk:
                break
            v = lerp(prev, a, ease(tk, tk + r, t))
            prev = v
        return v


# ----------------------------------------------------------------------------------------------- character design
class Look:
    """A character design. Proportions follow the engine's rig at scale 1 (hip 1.36, head centre 1.49 above the hip,
    1 unit ~ 0.5 m) so actions.py's Walk / Stand / Grab / Point drive it unchanged (actions.py dispatches to draw())."""

    def __init__(self, name, skin, top, bottom, hair, shoes="#3b3240", scale=1.0, head=1.0, hunch=0.0, hair_style="short",
                 outfit="shirt", trim="#d9a83a", glasses=False, lashes=False, bindi=False, mustache=False, earrings=False,
                 wrinkles=False, ratio=1.0, w=0.36, brow_color=None, lips="#9c3d4c", sleeve=None, scarf=None, seed=0):
        self.name, self.scale, self.head_scale, self.hunch = name, float(scale), float(head), float(hunch)
        self.hair_style, self.outfit, self.glasses, self.lashes, self.bindi = hair_style, outfit, glasses, lashes, bindi
        self.mustache, self.earrings, self.wrinkles, self.ratio, self.w, self.seed = mustache, earrings, wrinkles, ratio, w, seed
        p = name.lower()
        self.k = dict(skin=color(p + "_skin", skin), top=color(p + "_top", top), bottom=color(p + "_bottom", bottom),
                      hair=color(p + "_hair", hair), shoes=color(p + "_shoes", shoes), trim=color(p + "_trim", trim),
                      brow=color(p + "_brow", brow_color or hair), lips=color(p + "_lips", lips),
                      sleeve=color(p + "_sleeve", sleeve or top), scarf=color(p + "_scarf", scarf or trim),
                      shade=color(p + "_shade", "#%02x%02x%02x" % tuple(int(c * 255 * 0.86) for c in _rgb(skin))),
                      hair_dk=color(p + "_hair_dk", "#%02x%02x%02x" % tuple(int(c * 255 * 0.84) for c in _rgb(hair))))
        self.L = 1.36
        self.female = outfit in ("sari", "kurta", "dress") or lashes

    def __hash__(self):
        return hash(("Look", self.name))

    def __eq__(self, other):
        return isinstance(other, Look) and other.name == self.name

    # --- the rig (mirrors of what draw() builds; actions.py and action_check use these) ---
    def frame(self, t, o, yaw, lean=0.0, bank=0.0, bob=0.0, shift=0.0):
        A = rot(yaw)
        B = A @ roll(bank + 0.035 * shift) @ tilt(lean + self.hunch)
        s = self.scale
        br = BREATH * max(0.0, sin(2 * pi * t / 4.1 + self.seed)) ** 6
        hip = np.asarray(o, float) + A @ V(0.07 * shift * s, self.L * s + bob + br, 0)
        return hip, A, B

    def body(self, hip, B, x, y, z):
        return hip + B @ (V(x, y, z) * self.scale)

    def shoulder(self, t, o, yaw, d, lean=0.0, bank=0.0, bob=0.0, shift=0.0):
        hip, A, B = self.frame(t, o, yaw, lean, bank, bob, shift)
        return self.body(hip, B, min(0.39, self.w * 0.92) * d, 0.872, 0.034)

    def rest_hand(self, t, o, yaw, d, lean=0.0, bank=0.0, bob=0.0, shift=0.0):
        hip, A, B = self.frame(t, o, yaw, lean, bank, bob, shift)
        return self.body(hip, B, d * (self.w + 0.13 + (0.05 if self.outfit == "sari" else 0.0)), 0.06, 0.07)

    def head_point(self, t, o, yaw, lean=0.0, bank=0.0, bob=0.0, shift=0.0):
        hip, A, B = self.frame(t, o, yaw, lean, bank, bob, shift)
        return self.body(hip, B, 0, 1.49, 0.082 + 0.25 * self.hunch)

    # --- drawing ---
    def draw(self, m, t, o, yaw=0.0, turn=0.0, nod=0.0, lean=0.0, bank=0.0, feet=None, bob=0.0, hands=None, id=None,
             face=None, gaze=None, shift=None, expression=None, props_in_hand=(), thumbs=(), **_):
        s, k = self.scale, self.k
        sh = shift.at(t) if shift is not None else 0.0
        o = np.asarray(o, float)
        hip, A, B = self.frame(t, o, yaw, lean, bank, bob, sh)

        def body(x, y, z):
            return self.body(hip, B, x, y, z)

        # face state, gaze -> head turn
        if face is not None:
            P, name, wgt = face.at(t)
        else:
            P, name, wgt = dict(EXPRESSIONS[expression or "neutral"]), expression or "neutral", 1.0
        head0 = body(0, 1.49, 0.082 + 0.25 * self.hunch)
        gdir = gaze.at(t, head0) if gaze is not None else None
        gx = gy = 0.0
        if gdir is not None:
            loc = (A.T @ gdir)
            ang = atan2(loc[0], loc[2])
            ang = max(-1.9, min(1.9, ang))
            turn += 0.65 * max(-1.1, min(1.1, ang))
            el = atan2(loc[1], sqrt(loc[0] ** 2 + loc[2] ** 2))
            nod -= 0.5 * max(-0.6, min(0.6, el))
            rem = ang - 0.65 * max(-1.1, min(1.1, ang))
            gx, gy = max(-1, min(1, rem / 0.5)), max(-1, min(1, (el * 0.5) / 0.3))
        gy += P["gy"]
        H = A @ rot(turn) @ roll(bank * 1.1 + P["tilt"] * 0.6) @ tilt(nod + P["nod"] + self.hunch * 0.6)
        hs = s * self.head_scale
        head = head0

        # --- torso + outfit ---
        w = self.w
        if self.outfit == "sari":
            prof_r = [0.01, 0.30, 0.335, 0.33, 0.31, 0.33, 0.35, 0.33, 0.24, 0.01]
            prof_h = [0.0, 0.0, 0.08, 0.3, 0.52, 0.72, 0.86, 1.0, 1.08, 1.12]
            inked(m, lathe(np.array(prof_r) * s, np.array(prof_h) * s, 27) @ B.T + hip, k["top"], 0.024)
            # skirt to the ankles (pleated flare) + the pallu over the left shoulder with its gold border
            sk_h = np.array([-1.30, -1.0, -0.6, -0.2, 0.05, 0.2])
            sk_r = np.array([0.50, 0.47, 0.42, 0.38, 0.34, 0.31])
            q = lathe(sk_r * s, sk_h * s, 29)
            q[:, :, 0] += 0.012 * np.sin(np.linspace(0, 18 * pi, 29))[None, :] * (sk_h[:, None] < 0)
            q[:, :, 2] *= 0.86
            inked(m, q @ B.T + hip, k["bottom"], 0.024)
            border = lathe(sk_r[:2] * s * 1.004, np.array([-1.30, -1.21]) * s, 29)
            border[:, :, 2] *= 0.86
            m.add(border @ B.T + hip, k["trim"], 0)
            # pallu: a broad band laid ON the blouse (the path follows the torso's own front surface, so it is never
            # buried in the body), from the left shoulder diagonally across the chest to the right hip, gold border on
            # its lower edge, then over the shoulder and down the back
            u = np.linspace(0, 1, 14)
            ph_, pr_ = np.array(prof_h), np.array(prof_r)

            def on_front(x, y, lift=0.045):
                rr = float(np.interp(y, ph_, pr_))
                z = sqrt(max(rr * rr - x * x, 0.0025)) + lift
                return V(x, y, z)

            a0, a1 = V(0.22, 1.04, 0), V(-0.24, 0.16, 0)
            loc = [on_front(*(a0 + (a1 - a0) * x)[:2]) for x in u]
            dirs = [unit(loc[min(i + 1, len(loc) - 1)] - loc[max(i - 1, 0)]) for i in range(len(loc))]
            wds = [unit(np.cross(unit(V(lc[0], 0, lc[2])), d)) for lc, d in zip(loc, dirs)]
            wds = [w_ if w_[1] > 0 else -w_ for w_ in wds]          # width points up-and-across
            pts = [body(*lc) for lc in loc]
            wdw = [B @ w_ for w_ in wds]
            ribbon(m, pts, wdw, 0.15 * s, k["bottom"])
            ribbon(m, [p - w_ * 0.135 * s + B @ V(0, 0, 0.008) for p, w_ in zip(pts, wdw)], wdw, 0.028 * s, k["trim"], 0)
            over = [body(0.22, 1.1 + 0.04 * sin(pi * x), 0.2 - 0.56 * x) for x in np.linspace(0, 1, 6)]
            ribbon(m, over, [B @ V(1, 0, 0) for _ in over], 0.14 * s, k["bottom"])
            back = [body(*(lambda lc: V(lc[0], lc[1], -lc[2]))(on_front(0.2 - 0.12 * x, 1.06 - 0.9 * x, 0.03))) for x in u]   # lies on the back
            ribbon(m, back, [B @ V(1, 0, 0) for _ in back], 0.15 * s, k["bottom"])
        elif self.outfit == "kurta":
            prof_r = [0.01, 0.40, 0.40, 0.36, 0.31, 0.32, 0.35, 0.33, 0.24, 0.01]
            prof_h = [-0.72, -0.72, -0.4, -0.05, 0.4, 0.66, 0.86, 1.0, 1.08, 1.12]
            q = lathe(np.array(prof_r) * s, np.array(prof_h) * s, 29)
            q[:, :, 2] *= 0.84
            inked(m, q @ B.T + hip, k["top"], 0.024)
            hem = lathe(np.array([0.405, 0.405]) * s, np.array([-0.72, -0.66]) * s, 29)
            hem[:, :, 2] *= 0.84
            m.add(hem @ B.T + hip, k["trim"], 0)
            # dupatta: over both shoulders, ends hanging at the back
            for d in (-1, 1):
                pts = [body(d * (0.2 + 0.06 * x), 1.04 - 0.95 * x, -0.12 - 0.2 * x) for x in np.linspace(0, 1, 10)]
                ribbon(m, pts, [B @ V(1, 0, 0) * s for _ in pts], 0.07, k["scarf"])
            arc = [body(0.24 * cos(a), 1.0 - 0.1 * sin(a), 0.2 * sin(a) + 0.02) for a in np.linspace(0.15, pi - 0.15, 10)]
            ribbon(m, arc, [B @ V(0, 1, 0.3) * s for _ in arc], 0.05, k["scarf"])
        else:
            prof_r = np.array([0.009, 0.54, 0.78, 0.953, 1.056, 1.01, 0.934, 0.87, 0.61, 0.001]) * w
            prof_h = [0, 0.003, 0.026, 0.067, 0.25, 0.53, 0.9, 1.02, 1.1, 1.136]
            q = lathe(prof_r * s, np.array(prof_h) * s, 29)
            q[:, :, 2] *= 0.84
            inked(m, q @ B.T + hip, k["top"], 0.026)
            if self.outfit == "shirt":
                for j in range(4):
                    ball(m, body(0, 0.28 + 0.18 * j, 0.84 * w * 1.02), (0.018 * s,) * 3, k["trim"], w=0)
                ribbon(m, [body(0.07 * d, 1.08 - 0.05 * abs(d), 0.25) for d in np.linspace(-1, 1, 6)], [B @ V(0, 1, 0.4) * s] * 6, 0.035, k["trim"])
            else:  # tshirt: a chest stripe
                band = lathe(prof_r[4:6] * s * 1.01, np.array([0.45, 0.55]) * s, 29)
                band[:, :, 2] *= 0.84
                m.add(band @ B.T + hip, k["trim"], 0)
        # neck
        rod(m, body(0, 1.05, 0.02), body(0, 1.2, 0.05), 0.1 * s, k["skin"])

        # --- legs and feet ---
        L = self.L
        for i, d in enumerate((-1, 1)):
            if feet is None:
                foot, anchor, fA = o + A @ V(0.17 * d * s, 0, 0.05 * d * s), 0, A
            else:
                foot, anchor, *ang = feet[i]
                fA = ang[0] if ang else A
            toe = foot + fA @ V(0.08 * d * s, 0, 0.2 * s)
            ankle = foot + up * 0.041 * s
            thigh = body(d * 0.144, 0.06, 0)
            knee = (thigh + ankle) * 0.5 + A @ V(0.033 * d * s, 0, 0.081 * s + max(0.0, L * s - np.linalg.norm(thigh - ankle)) * 0.59)
            leg_k = k["skin"] if self.outfit in ("tshirt",) else k["bottom"]
            if self.outfit != "sari":
                tube(m, thigh, knee, ankle, 0.075 * s, leg_k, r1=0.055 * s)
                if self.outfit == "tshirt":   # shorts
                    tube(m, thigh, lerp(thigh, knee, 0.4), lerp(thigh, knee, 0.75), 0.105 * s, k["bottom"], r1=0.095 * s)
            else:
                tube(m, lerp(thigh, knee, 0.6), knee, ankle, 0.05 * s, k["skin"], w=0)
            ball(m, (foot + toe) / 2 + up * 0.05 * s, V(0.085, 0.06, 0.16) * s, k["shoes"], fA)
            m.soles.append((foot, toe))
            if anchor is not None:
                m.contacts.append((id or self.name, d, anchor, foot, toe))

        # contact shadow: a soft-edged flat ellipse in the ground's own shade colour (the palette kinds receive no
        # engine shadows); shadow_fn(ground point) -> palette kind or None
        sf = getattr(self, "shadow_fn", None)
        kk = sf(o) if sf is not None else None
        if kk is not None:
            c = V(hip[0], float(o[1]) + 0.008, hip[2])
            m.ball(c, V(0.62 * s, 0.004, 0.46 * s), kk, 0, A, 17, 5)

        # --- arms ---
        hands_out = []
        for i, d in enumerate((-1, 1)):
            shp = body(min(0.39, w * 0.92) * d, 0.872, 0.034)
            hand = hands[i] if hands is not None and hands[i] is not None else self.rest_hand(t, o, yaw, d, lean, bank, bob, sh)
            hand = np.asarray(hand, float)
            hipy = hip[1]
            bend = B @ (V(0.108 * d, -0.18 if hand[1] > hipy + 0.3 * s else -0.02, -0.127) * s)
            elbow = (shp + hand) / 2 + bend
            tube(m, shp, lerp(shp, elbow, 0.5), elbow, 0.07 * s, k["sleeve"], r1=0.06 * s)
            fore_k = k["sleeve"] if self.outfit in ("kurta", "shirt") else k["skin"]
            tube(m, elbow, lerp(elbow, hand, 0.5), hand - unit(hand - elbow) * 0.05 * s, 0.058 * s, fore_k, r1=0.05 * s)
            arm = unit(hand - elbow)
            ball(m, hand, (0.08 * s,) * 3, k["skin"])
            if i in thumbs:      # thumbs-up: the thumb stands up
                rod(m, hand + up * 0.04 * s, hand + up * 0.15 * s, 0.026 * s, k["skin"], 0.012)
                ball(m, hand + up * 0.15 * s, (0.028 * s,) * 3, k["skin"])
            else:
                ball(m, hand + B[:, 0] * (-0.06 * d * s) + B[:, 2] * 0.035 * s, (0.04 * s,) * 3, k["skin"], w=0.012)
            if self.earrings is False and self.outfit == "sari":
                ring = [hand - arm * 0.07 * s + (B @ V(cos(a), 0, sin(a))) * 0.07 * s for a in np.linspace(0, 2 * pi, 9)]
                for a, b in zip(ring[:-1], ring[1:]):
                    rod(m, a, b, 0.012 * s, k["trim"])
            hands_out.append(hand)

        # --- head ---
        self._head(m, t, head, H, hs, P, gx, gy, face)
        log(m, kind="face", actor=self.name.lower(), expr=name, weight=round(wgt, 3), head=[float(x) for x in head],
            params={kk: round(float(v), 3) for kk, v in P.items()})
        return head, H

    def _head(self, m, t, head, H, hs, P, gx, gy, face):
        k = self.k
        rx, ry, rz = 0.49 * self.ratio * hs, 0.47 * hs, 0.47 * hs

        def h(x, y, z):
            return head + H @ (V(x, y, z) * hs)

        def surf(x, y, lift=0.0):
            """a point on the face (head units) and its outward normal (world)"""
            X, Y = x * hs, y * hs
            zz = rz * sqrt(max(0.02, 1 - (X / rx) ** 2 - (Y / ry) ** 2))
            n = unit(V(X / rx ** 2, Y / ry ** 2, zz / rz ** 2))
            return head + H @ (V(X, Y, zz) + n * lift * hs), H @ n

        # skull (the engine's own head form, our skin kind), ears, nose
        from engine.characters import head_form
        q, uv, _ = head_form()
        p = q * V(0.962 * self.ratio, 0.935, 0.962) * hs
        inked(m, p @ H.T + head, k["skin"], 0.03, normals(p @ H.T, True), uv)
        for d in (-1, 1):
            ball(m, h(d * 0.47 * self.ratio, -0.02, -0.02), V(0.06, 0.1, 0.07) * hs, k["skin"])
        pn, nn = surf(0, -0.06, 0.01)
        ball(m, pn, V(0.05, 0.045, 0.05) * hs, k["shade"], frame_of(nn, H[:, 1]), w=0)
        self._hair(m, t, head, H, hs, h)

        # eyes: white, pupil (gaze), lids (expression + blink), lashes, brows
        lid = P["lid"] + (face.blink(t) if face is not None else 0.0) * (1 - max(0.0, P["lid"]))
        lid = min(1.0, lid)
        bot = P["bot"]
        for d in (-1, 1):
            ex, ey = 0.158 * d * self.ratio, 0.02
            e0, en = surf(ex, ey, 0.005)
            R = frame_of(en, H[:, 1])
            ew, eh = 0.078, 0.092 * (1.06 if lid < 0 else 1.0)
            if lid > 0.86:          # closed: a smiling arc
                arc = [surf(ex + 0.07 * c, ey - 0.012 + 0.035 * (1 - c * c) * (1 if P["curve"] > 0 else -0.6), 0.012)[0] for c in np.linspace(-1, 1, 6)]
                for a, b in zip(arc[:-1], arc[1:]):
                    rod(m, a, b, 0.014 * hs, K("ink"))
            else:
                top = 1 - max(0.0, lid)
                lo = bot * 0.55
                hh = eh * (top - lo) / 1.0 + eh * 0.12
                cy = ey + eh * (lo - (1 - top)) * 0.5
                ce, cn = surf(ex, cy, 0.006)
                ball(m, ce, V(ew, max(0.012, hh), 0.022) * hs, K("eyewhite"), frame_of(cn, H[:, 1]), w=0.012)
                pr = 0.044 * P["pupil"]
                py = max(-hh * 0.45, min(hh * 0.45, gy * 0.03 + (cy - ey)))
                pc, pnn = surf(ex + gx * 0.03, ey + py, 0.022)
                ball(m, pc, V(pr, min(pr * 1.15, max(0.012, hh * 0.85)), 0.012) * hs, K("pupil"), frame_of(pnn, H[:, 1]), w=0)
                gc, gn = surf(ex + gx * 0.03 - 0.014, ey + py + 0.016, 0.03)
                ball(m, gc, V(0.012, 0.012, 0.005) * hs, K("glint"), frame_of(gn, H[:, 1]), w=0, n=7, mm=5)
                if lid > 0.25:      # the upper lid line
                    ly = cy + hh * 0.98
                    lid_pts = [surf(ex + 0.08 * c, ly - 0.01 * c * c, 0.02)[0] for c in np.linspace(-1, 1, 5)]
                    for a, b in zip(lid_pts[:-1], lid_pts[1:]):
                        rod(m, a, b, 0.012 * hs, K("ink"))
            if self.lashes:
                for j, (dx, dy) in enumerate(((0.06, 0.07), (0.08, 0.055), (0.095, 0.035))):
                    a = surf(ex + d * dx * 0.95, ey + dy * (1 - 0.55 * max(0.0, lid)), 0.02)[0]
                    b = surf(ex + d * (dx + 0.04), ey + dy * (1 - 0.55 * max(0.0, lid)) + 0.03, 0.035)[0]
                    rod(m, a, b, 0.009 * hs, K("ink"))
            # brow: inner end (towards the nose) and outer end
            raise_ = P["brow"] + (P["skew"] if d == -1 else -P["skew"] * 0.4)
            bi = surf(ex - d * 0.07, ey + 0.135 + raise_ + P["inner"], 0.018)[0]
            bo = surf(ex + d * 0.075, ey + 0.125 + raise_ - P["inner"] * 0.4, 0.018)[0]
            rod(m, bi, bo, (0.016 if self.female else 0.024) * hs, k["brow"])
            if self.wrinkles:
                for j in (-1, 1):
                    a = surf(ex + d * 0.115, ey + 0.01 * j, 0.008)[0]
                    b = surf(ex + d * 0.15, ey + 0.03 * j, 0.008)[0]
                    rod(m, a, b, 0.006 * hs, k["shade"])
            if self.glasses:
                ring = [surf(ex + 0.1 * cos(a), ey + 0.088 * sin(a), 0.07)[0] for a in np.linspace(0, 2 * pi, 15)]
                for a, b in zip(ring[:-1], ring[1:]):
                    rod(m, a, b, 0.012 * hs, K("frame"))
                rod(m, surf(ex + d * 0.1, ey + 0.02, 0.07)[0], h(d * 0.47 * self.ratio, 0.03, -0.05), 0.01 * hs, K("frame"))
            # cheeks
            if P["cheek"] > 0.05:
                cc, cn = surf(0.27 * d * self.ratio, -0.12 + 0.025 * P["cheek"], 0.006)
                ball(m, cc, V(0.065, 0.04, 0.008) * hs * (0.6 + 0.5 * P["cheek"]), K("blush"), frame_of(cn, H[:, 1]), w=0, n=9, mm=6)
        if self.glasses:
            rod(m, surf(-0.06, 0.04, 0.07)[0], surf(0.06, 0.04, 0.07)[0], 0.011 * hs, K("frame"))
        if self.bindi:
            bc, bn = surf(0, 0.17, 0.01)
            ball(m, bc, V(0.022, 0.022, 0.008) * hs, K("bindi"), frame_of(bn, H[:, 1]), w=0, n=9, mm=6)
        if self.wrinkles:
            for d in (-1, 1):
                a = surf(d * 0.11, -0.12, 0.008)[0]
                b = surf(d * 0.15, -0.21, 0.008)[0]
                rod(m, a, b, 0.006 * hs, k["shade"])
        if self.mustache:
            for d in (-1, 1):
                mc, mn = surf(d * 0.055, -0.13, 0.02)
                ball(m, mc, V(0.07, 0.025, 0.02) * hs, k["hair"], frame_of(mn, H[:, 1]) @ roll(-0.25 * d), w=0.01)
        self._mouth(m, P, surf, hs, H)
        if self.earrings:
            for d in (-1, 1):
                ball(m, h(d * 0.48 * self.ratio, -0.14, 0.0), (0.03 * hs,) * 3, k["trim"], w=0.008)

    def _mouth(self, m, P, surf, hs, H):
        w, c, op, sk = P["w"], P["curve"], P["open"], P["mskew"]
        y0 = -0.205
        ink = K("mouth") if not self.female else self.k["lips"]

        def my(x):
            u = x / max(w, 1e-3)
            return y0 + c * 0.045 * u * u - c * 0.012 + sk * 0.03 * u

        if op < 0.08:
            pts = [surf(x, my(x), 0.012)[0] for x in np.linspace(-w, w, 7)]
            for a, b in zip(pts[:-1], pts[1:]):
                rod(m, a, b, 0.016 * hs, ink)
            return
        hgt = 0.02 + 0.075 * op
        cy = y0 - hgt * 0.5 + c * 0.012 + 0.012
        cc, cn = surf(sk * 0.02, cy, 0.008)
        R = frame_of(cn, H[:, 1])
        ww = w * (0.85 if c > 0.3 else 0.7 + 0.3 * (1 - op))
        ball(m, cc, V(ww, hgt * 0.5, 0.02) * hs, K("mouth"), R, w=0.01)
        if op > 0.3:
            tc, tn = surf(sk * 0.02, cy - hgt * 0.28, 0.016)
            ball(m, tc, V(ww * 0.6, hgt * 0.22, 0.01) * hs, K("tongue"), frame_of(tn, H[:, 1]), w=0)
        if op > 0.3 and c > 0.3:
            tc, tn = surf(sk * 0.02, cy + hgt * 0.36, 0.018)
            ball(m, tc, V(ww * 0.78, hgt * 0.14, 0.008) * hs, K("teeth"), frame_of(tn, H[:, 1]), w=0)

    def _hair(self, m, t, head, H, hs, h):
        k = self.k["hair"]
        st = self.hair_style
        # cap: the engine's swept hairline shape (a shell over the crown and nape), our hair kind
        a = np.linspace(0, 2 * pi, 49)
        line = 0.295 + 0.026 * np.cos(4 * a + 0.8) - 0.305 * (1 - np.cos(a)) - 0.12 * np.exp(-(((np.cos(a) - 0.34) / 0.14) ** 2))
        if st in ("bun", "braid"):
            line = 0.28 + 0.03 * np.cos(2 * a) - 0.33 * (1 - np.cos(a))   # centre parting, covers the ears' tops
        ang = np.linspace(0, 1, 12)[:, None] * np.arccos(np.clip(line / 0.53, -1, 1))
        rr = 0.555 if st != "curly" else 0.57
        q = np.stack((rr * np.sin(ang) * np.sin(a) * self.ratio, 0.545 * np.cos(ang), 0.535 * np.sin(ang) * np.cos(a)), 2)[::-1]
        q = np.concatenate((q[:1] * 0.86, q)) * hs
        inked(m, q @ H.T + head, k, 0.022, normals(q @ H.T, True))
        if st == "bun":
            # a round knot high on the back of the head (its top shows over the crown in a front view), wrapped
            # strands on it, combed-back strands over the cap from a centre parting, and a gold pin through the knot
            kd = self.k.get("hair_dk", k)
            bun_c = h(0, 0.5, -0.36)
            ball(m, bun_c, V(0.25, 0.22, 0.22) * hs, k, w=0.02)
            for j in range(3):
                aa = j * 1.05
                ring = [bun_c + H @ (V(0.255 * cos(b) * cos(aa * 0.3), 0.22 * sin(b) * 0.35 + 0.05 * (j - 1), -0.225 * sin(b)) * hs) for b in np.linspace(0.2, pi - 0.2, 8)]
                for p0, p1 in zip(ring[:-1], ring[1:]):
                    rod(m, p0, p1, 0.012 * hs, kd)
            rod(m, bun_c + H @ (V(-0.34, 0.05, 0.05) * hs), bun_c + H @ (V(0.34, 0.12, 0.0) * hs), 0.018 * hs, self.k["trim"])
            ball(m, bun_c + H @ (V(0.34, 0.12, 0.0) * hs), (0.035 * hs,) * 3, self.k["trim"])
            for xo in (-0.3, -0.14, 0.14, 0.3):
                d0 = unit(V(xo * 1.15, 0.36, 0.46))
                d1 = unit(V(xo * 0.4, 0.55, -0.42))
                pts = [unit(d0 + (d1 - d0) * u) for u in np.linspace(0, 1, 7)]
                pts = [h(*(V(p[0] * 0.575 * self.ratio, p[1] * 0.565, p[2] * 0.555))) for p in pts]
                for p0, p1 in zip(pts[:-1], pts[1:]):
                    rod(m, p0, p1, 0.006 * hs, kd)
            pp = [h(*(V(0, p[1] * 0.567, p[2] * 0.557))) for p in [unit(V(0, 0.4 + 0.2 * u, 0.5 - 0.95 * u)) for u in np.linspace(0, 1, 7)]]
            for p0, p1 in zip(pp[:-1], pp[1:]):
                rod(m, p0, p1, 0.007 * hs, self.k["shade"])
        elif st == "braid":
            prev = h(0, 0.1, -0.45)
            for j in range(9):
                p = h(0.02 * sin(j * 1.3), -0.05 - 0.17 * j, -0.5 - 0.035 * j + 0.01 * j * j)
                ball(m, p, V(0.085, 0.1, 0.075) * hs * (1 - 0.04 * j), k, w=0.014)
                prev = p
            ball(m, prev + H @ V(0, -0.1, 0) * hs, V(0.05, 0.035, 0.05) * hs, self.k["trim"])
            for d in (-1, 1):      # front strands framing the face
                ball(m, h(d * 0.43, 0.0, 0.18), V(0.07, 0.25, 0.08) * hs, k, w=0.012)
        elif st == "curly":
            for j in range(11):
                aa = j / 11 * 2 * pi
                ball(m, h(0.36 * sin(aa) * 0.95, 0.45 + 0.05 * cos(3 * aa), 0.36 * cos(aa) * 0.9 - 0.05), (0.13 * hs,) * 3, k, w=0.014)
            ball(m, h(0, 0.56, 0), V(0.25, 0.1, 0.25) * hs, k)
        else:  # short with a side part
            ball(m, h(0.12, 0.44, 0.22), V(0.3, 0.1, 0.18) * hs, k, roll(-0.3))


# ----------------------------------------------------------------------------------------------- gestures
class Gesture:
    """one hand gesture as an actions.py act item: hand(t, actor, o) -> (side, world point, weight)."""

    kind = "gesture"

    def __init__(self, id, actor, name, t0, t1, side=1, ramp=0.25, target=None, amp=1.0):
        if name not in GESTURES:
            raise ValueError(f"unknown gesture {name!r}")
        self.id, self.actor, self.name, self.side, self.ramp, self.target, self.amp = id, actor, name, side, ramp, target, amp
        self.t0, self.t1 = round(t0 * 30) / 30, round(t1 * 30) / 30
        self.hits = [self.t0, round((self.t0 + self.t1) / 2 * 30) / 30, self.t1]

    def weight(self, t):
        return ease(self.t0 - self.ramp, self.t0, t) * (1 - ease(self.t1, self.t1 + self.ramp, t))

    def hand(self, t, actor, o):
        if actor is not self.actor:
            return self.side, None, 0.0
        w = self.weight(t)
        if w <= 0:
            return self.side, None, 0.0
        return self.side, self.point(t, actor, o), w

    def point(self, t, actor, o):
        """where the gesture puts the hand at t (whatever its weight)"""
        look = actor.spec
        yaw = actor.body_yaw(t)
        hip, A, B = look.frame(t, o, yaw, actor.stand_lean)
        d, s = self.side, look.scale

        def body(x, y, z):
            return hip + B @ (V(x, y, z) * s)

        head = body(0, 1.49, 0.082 + 0.25 * look.hunch)
        u = t - self.t0
        n = self.name
        if n == "wave_off":
            p = body(d * (0.25 + 0.3 * (0.5 + 0.5 * sin(u * 11))), 0.95, 0.5)
        elif n == "hips":
            p = body(d * (look.w + 0.06), 0.3, -0.03)
        elif n == "palm_up":
            p = body(d * 0.34, 0.66 + 0.04 * sin(u * 3.0) * self.amp, 0.55)
        elif n == "facepalm":
            p = head + B @ (V(0.04 * d, 0.04, 0.62) * s)
        elif n == "thumbs_up":
            p = body(d * 0.4, 1.0, 0.5)
        elif n == "clutch_head":
            p = head + B @ (V(d * 0.55, 0.2, 0.02) * s)
        elif n == "glasses_push":
            p = head + B @ (V(0.0, 0.08, 0.64) * s)
        elif n == "ear":
            p = head + B @ (V(d * 0.62, 0.0, 0.08) * s) + up * 0.03 * sin(u * 26) * self.amp
        elif n == "shrug":
            p = body(d * 0.6, 0.62, 0.32)
        elif n in ("point", "reach", "finger_tap"):
            tg = self.target(t) if callable(self.target) else np.asarray(self.target, float)
            sh = look.shoulder(t, o, yaw, d, actor.stand_lean)
            v = tg - sh
            reach = 0.78 * s if n == "point" else min(np.linalg.norm(v), 1.05 * s)
            p = sh + unit(v) * reach
            if n == "finger_tap":
                p = tg + up * (0.06 * max(0.0, sin(u * 14)) * s * self.amp)
        else:
            p = None
        return p

    def spec_dict(self):
        return dict(id=self.id, do="gesture", who=self.actor.who, side=self.side, name=self.name, times=self.hits)


# ----------------------------------------------------------------------------------------------- props
class Prop:
    """a prop's whole path: keys [(t, point | callable(t), holder)] where holder = (actor, side) or None (resting /
    sliding). Between two keys the position is an eased blend of the two keys' positions (each evaluated at t), so a
    held prop that follows a hand and a resting prop on a table join without a jump. Holders' hands follow pos()."""

    def __init__(self, name, keys, size=0.1):
        self.name, self.size = name, size
        self.keys = sorted([(round(float(t) * 30) / 30, p, h) for t, p, h in keys], key=lambda x: x[0])

    @staticmethod
    def _ev(p, t):
        return np.asarray(p(t) if callable(p) else p, float)

    def pos(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return self._ev(ks[0][1], t)
        for (ta, pa, ha), (tb, pb, hb) in zip(ks, ks[1:]):
            if t <= tb:
                if ha is not None and hb is not None and ha[0] is hb[0] and ha[1] == hb[1]:
                    u = (t - ta) / max(1e-6, tb - ta)        # held throughout: no ease (carried path)
                    u = u * u * (3 - 2 * u)
                else:
                    u = ease(ta, tb, t)
                return lerp(self._ev(pa, t), self._ev(pb, t), u)
        return self._ev(ks[-1][1], t)

    def holder(self, t):
        h = None
        for tk, _, hk in self.keys:
            if t >= tk:
                h = hk
        return h

    def spans(self):
        """[(actor, side, t0, t1)] each continuous hold"""
        out, cur = [], None
        for tk, _, hk in self.keys:
            if cur and (hk is None or hk[0] is not cur[0] or hk[1] != cur[1]):
                out.append((cur[0], cur[1], cur[2], tk)); cur = None
            if hk is not None and cur is None:
                cur = [hk[0], hk[1], tk]
        if cur:
            out.append((cur[0], cur[1], cur[2], self.keys[-1][0]))
        return out

    def grabs(self, Grab, prefix=None):
        """actions.Grab items for every hold (the hand reaches the prop when the hold starts and lets go when it ends)"""
        out = []
        for j, (actor, side, t0, t1) in enumerate(self.spans()):
            g = Grab(f"{prefix or self.name}-hold{j + 1}", actor, self.pos, t0, t1, side=side, reach=0.3, ret=0.35)
            out.append(g)
        return out

    def log(self, m, t):
        h = self.holder(t)
        log(m, kind="prop", name=self.name, p=[float(x) for x in self.pos(t)], holder=None if h is None else [h[0].who, h[1]])


class Handoff:
    """the moment a prop passes from giver to receiver: both hands on it at t, no jump before / during / after"""

    def __init__(self, id, prop, t, giver, receiver):
        self.id, self.prop, self.t, self.giver, self.receiver = id, prop, round(t * 30) / 30, giver, receiver
        self.hits = [self.t]

    def spec_dict(self):
        return dict(id=self.id, do="handoff", prop=self.prop.name, times=self.hits, giver=self.giver.who, receiver=self.receiver.who,
                    keys=[k[0] for k in self.prop.keys], size=float(self.prop.size))
