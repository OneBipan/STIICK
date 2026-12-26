"""STIICK toon kit on the pinned ModernGL engine's OWN characters (the Dec 22 spoon-glass look: engine CharacterSpec
rigs, painted materials, engine lighting), with the TOI-study upgrades switched on (engines/moderngl/tools/
patch_engine.py adds the engine side). Copied into each story folder as stiick_toon.py by ae.py prepare.

  setup(toon=0.8, outline=1.35)     call once in the scene: no always-on sway, thicker ink outline, big gloves on
                                    every character, the extras hook (bun / glasses / skirt / cap ...)
  uniforms(m, indoor=(a, b))        call in animate(): cel ramp + the indoor box (no static sun shadow inside)
  look(spec, bun=..., glasses=..., earrings=..., skirt=..., necklace=..., cap=..., hood=..., beard=..., cardigan=...)
                                    per-character design extras drawn on top of the engine rig
  Face([(t, expression), ...], blinks=True)   snappy expression track (pose-to-pose: a swap, then a hold)
  Gesture(id, actor, name, t0, t1, side)     a body-relative hand pose from GESTURES (snaps in over `snap` s, holds,
                                    snaps out); an act item for stiick_actions Walk / Stand / Seq .pose(act=[...])
  HAND_POSES: relax, point, fist, hold, thumbs_up, peace, open, palm_up, hip, wave, phone
  EXPRESSIONS: the engine's 7 + happy, smug, angry, worried, laughing (12)

Hands: TOI-style big white cartoon gloves (palm, three fingers, thumb, cuff) with an ink outline shell, posed per
hand: Grab -> hold, Point -> point, Knock -> fist, Push -> open, Gesture -> its pose, else relaxed.
"""
from math import cos, pi, sin

import numpy as np

import engine.characters as EC
import engine.core as ECORE
from engine.characters import _material
from engine.core import V, lathe, normals, roundmesh, rot, roll, tilt, unit, up

EXPRESSIONS = ("neutral", "smile", "surprised", "squint", "determined", "blink", "sad", "happy", "smug", "angry",
               "worried", "laughing")
GLOVE_K = 13          # patched model.frag: near-white glove with the toon ramp
INK = 3               # the engine's ink outline shell kind (back faces only)
HAND = 1.3            # glove size factor (TOI hands are about a third of the head)
TOON = [0.8]
TOI = [False]         # toi-v2: TOI look (unlit flat characters, sphere heads, wrapped faces, tube limbs, solid hair)
BALL_RES = [1.0]      # tessellation factor for ink balls / tubes (glove() raises it: round fingers in close-ups)
LOOKS = {}

# --------------------------------------------------------------------------------------------- outline helpers


def _shell(m, p, n, w):
    if w > 0:
        m.add(p + w * n, INK, n=n, uv=p)      # toi-v2: the base point rides in uv (screen-clamped outline width)


def ink_ball(m, pos, size, k, R=None, c=0, w=0.016, nn=12, mm=9):
    nn, mm = int(nn * BALL_RES[0]), int(mm * BALL_RES[0])
    q = roundmesh(nn, mm)
    R = np.eye(3) if R is None else R
    size = np.asarray(size, float) * np.ones(3)
    n = unit(q / size) @ R.T
    p = (q * size) @ R.T + pos
    m.add(p, k, c, n, q)
    _shell(m, p, n, w)


def ink_tube(m, a, b, r0, r1, k, c=0, w=0.014, seg=10):
    seg = int(seg * BALL_RES[0])
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = b - a
    L = float(np.linalg.norm(ax))
    if L < 1e-6:
        return
    ax /= L
    x = unit(np.cross(ax, [0.0, 0.0, 1.0] if abs(ax[2]) < 0.95 else [1.0, 0.0, 0.0]))
    z = np.cross(x, ax)
    t = np.linspace(0, 1, 3)[:, None, None]
    ang = np.linspace(0, 2 * pi, seg + 1)[None, :, None]
    nrm = (x[None, None, :] * np.sin(ang) + z[None, None, :] * np.cos(ang)) * np.ones((3, 1, 1))
    rr = r0 + (r1 - r0) * t
    p = a + t * (b - a) + rr * nrm
    m.add(p, k, c, nrm, p)
    _shell(m, p, nrm, w)


def ring(m, centre, normal, radius, r, k, c=0, seg=28):
    """a torus (glasses rims)"""
    nz = unit(np.asarray(normal, float))
    x = unit(np.cross(nz, [0.0, 1.0, 0.0]))
    y = np.cross(nz, x)
    a = np.linspace(0, 2 * pi, seg + 1)[:, None, None]
    b = np.linspace(0, 2 * pi, 9)[None, :, None]
    dirc = x * np.cos(a) + y * np.sin(a)
    n = dirc * np.cos(b) + nz * np.sin(b)
    p = centre + dirc * radius + n * r
    m.add(p, k, c, n, p)


# --------------------------------------------------------------------------------------------- glove
#  pose: (finger direction, palm normal, curls of index / middle / ring (0 straight .. 1 fist), thumb mode, spread)
#  directions: "arm" (shoulder -> hand), or body-local vectors (x = the hand's own side, y = up, z = forward)
HAND_POSES = {
    "relax": ("down", "in", (0.35, 0.4, 0.45), "side", 0.05),
    "point": ("arm", "down", (0.0, 1.0, 1.0), "tuck", 0.0),
    "fist": ("arm", "down", (1.0, 1.0, 1.0), "tuck", 0.0),
    "hold": ("arm", "in", (0.62, 0.66, 0.7), "wrap", 0.0),
    "thumbs_up": ((-0.75, 0.0, 0.66), "in", (1.0, 1.0, 1.0), "up", 0.0),
    "peace": ((0.15, 1.0, 0.1), "fwd", (0.0, 0.0, 1.0), "tuck", 0.32),
    "open": ((0.25, 1.0, 0.15), "fwd", (0.05, 0.0, 0.05), "out", 0.22),
    "wave": ((0.35, 1.0, 0.0), "fwd", (0.0, 0.0, 0.05), "out", 0.25),
    "palm_up": ((0.3, 0.05, 1.0), "up", (0.1, 0.12, 0.15), "out", 0.18),
    "hip": ((-0.55, -0.8, -0.1), "in", (0.85, 0.9, 0.9), "tuck", 0.0),
    "phone": ((-0.2, 1.0, 0.3), "back", (0.55, 0.6, 0.65), "wrap", 0.0),
}


def _dir(name, a, B, d):
    if isinstance(name, tuple):
        return unit(B @ V(name[0] * d, name[1], name[2]))
    return {"arm": a, "down": unit(-B[:, 1] + 0.15 * B[:, 2]), "in": unit(-d * B[:, 0]), "fwd": B[:, 2],
            "up": B[:, 1], "back": -B[:, 2]}[name]


def glove(m, hand, sh, d, B, spec, id):
    """drawn instead of the engine's mitten ball: a big white cartoon glove in the pose set for this hand this frame"""
    s = HAND
    name = getattr(EC, "HAND_POSES_NOW", {}).get((spec.name, d), "relax")
    fd_n, pn_n, curls, thumb, spread = HAND_POSES.get(name, HAND_POSES["relax"])
    a = unit(np.asarray(hand, float) - sh)
    fd = _dir(fd_n, a, B, d)
    pn = _dir(pn_n, a, B, d)
    pn = pn - fd * float(np.dot(pn, fd))
    if np.linalg.norm(pn) < 1e-3:
        pn = unit(np.cross(fd, B[:, 0]))
    pn = unit(pn)
    w = unit(np.cross(fd, pn))                  # (w, fd, pn) right-handed: a mirrored frame turns the ink shell inside out
    ts = -w * d                                 # the thumb's side of the palm
    c = np.asarray(hand, float) + fd * 0.03 * s
    BALL_RES[0] = 2.5                            # v3: smooth, round cartoon glove (the phone insert showed faceted fingers)
    # cuff, palm
    ink_tube(m, c - a * 0.11 * s, c - a * 0.055 * s, 0.062 * s, 0.07 * s, GLOVE_K, w=0.014)
    cx = unit(np.cross(a, [0.0, 1.0, 0.0])) if abs(a[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
    ink_ball(m, c - a * 0.11 * s, (0.064 * s, 0.064 * s, 0.022 * s), GLOVE_K, np.column_stack((cx, np.cross(a, cx), a)), w=0.0)   # closed cuff end
    R = np.column_stack((w, fd, pn))
    ink_ball(m, c, (0.085 * s, 0.078 * s, 0.05 * s), GLOVE_K, R, w=0.016)
    # three fingers (index on the thumb side)
    for j, off in enumerate((0.05, 0.0, -0.05)):
        cu = curls[j]
        th = cu * 1.45
        sp = spread * (1 - j) * 0.9
        f0 = unit(fd + ts * sp * 0.6)
        base = c + f0 * 0.065 * s + ts * off * s - pn * 0.005
        d1 = unit(cos(th) * f0 - sin(th) * pn)
        d2 = unit(cos(2 * th) * f0 - sin(2 * th) * pn)
        k1 = base + d1 * 0.06 * s
        k2 = k1 + d2 * 0.052 * s
        ink_tube(m, base, k1, 0.031 * s, 0.03 * s, GLOVE_K)
        ink_ball(m, k1, 0.03 * s, GLOVE_K, w=0.012, nn=9, mm=7)
        ink_tube(m, k1, k2, 0.03 * s, 0.028 * s, GLOVE_K)
        ink_ball(m, k2, 0.029 * s, GLOVE_K, w=0.012, nn=9, mm=7)
    # thumb
    tb = c + ts * 0.07 * s - fd * 0.01 * s
    if thumb == "up":
        td = B[:, 1]
    elif thumb == "tuck":
        td = unit(fd * 0.6 - pn * 0.75 - ts * 0.25)
    elif thumb == "wrap":
        td = unit(fd * 0.55 - pn * 0.6 + ts * 0.1)
    elif thumb == "out":
        td = unit(ts * 0.85 + fd * 0.45)
    else:
        td = unit(fd * 0.75 + ts * 0.4 - pn * 0.25)
    L = 0.085 if thumb in ("up", "out") else 0.06
    tt = tb + td * L * s
    ink_tube(m, tb, tt, 0.034 * s, 0.03 * s, GLOVE_K)
    ink_ball(m, tt, 0.03 * s, GLOVE_K, w=0.012, nn=9, mm=7)
    BALL_RES[0] = 1.0


# --------------------------------------------------------------------------------------------- design extras
def look(spec, **feat):
    """register design extras for a cast member: bun, glasses, earrings, skirt, necklace, cap (hex colour), hood,
    beard (hex). Female specs (spec.female) also get lashes + lips from the patched face shader."""
    LOOKS[spec.name] = feat
    return spec


_SAFE_UV = np.array([0.6, 0.6, -1.0])          # a clothes uv that hits no painted trim / sash / badge in beanClothes


def _flat_uv(p):
    return np.broadcast_to(_SAFE_UV, p.shape).copy()


def extras(m, t, spec, o, yaw, head, H, lean=0.0, bank=0.0, bob=0.0, expression=None):
    if TOI[0]:
        face_state(m, t, spec, expression)
    f = LOOKS.get(spec.name)
    if not f:
        return
    s = float(getattr(spec, "scale", 1.0) or 1.0)
    o = np.asarray(o, float)
    who, slot = _material(m, spec, expression)
    A = rot(yaw)
    B = A @ roll(bank) @ tilt(lean)

    def hp(x, y, z):                         # head local -> world (head returned by pose is already scaled)
        return head + (H @ V(x, y, z)) * s

    hip = o + (A @ V(0, 1.36 + bob, 0)) * s
    if f.get("bun") and not f.get("granny"):
        ink_ball(m, hp(0.0, 0.5, -0.12), V(0.2, 0.17, 0.19) * s, 17, H, c=slot, w=0.02)
        ink_tube(m, hp(0.0, 0.4, -0.1), hp(0.0, 0.47, -0.12), 0.11 * s, 0.13 * s, 17, c=slot, w=0.0)
    if f.get("granny"):
        granny_hair(m, hp, H, s, slot, int(f["granny"]))
    if f.get("glasses"):
        fz = H @ V(0, 0, 1)
        th = 0.55 if TOI[0] else 1.0            # toi-v2: thinner wire frames
        for d in (-1, 1):
            ring(m, hp(0.148 * d, -0.012, 0.505), H @ V(0.16 * d, 0.0, 1.0), (0.094 if TOI[0] else 0.098) * s, 0.014 * th * s, 45)
        ink_tube(m, hp(-0.058, 0.0, 0.53), hp(0.058, 0.0, 0.53), 0.011 * th * s, 0.011 * th * s, 45, w=0.0)
        for d in (-1, 1):
            ink_tube(m, hp(0.24 * d, 0.0, 0.47), hp(0.42 * d, 0.03, 0.2), 0.01 * th * s, 0.01 * th * s, 45, w=0.0)
        del fz
    if f.get("earrings"):
        for d in (-1, 1):
            m.ball(hp(0.49 * d, -0.2, 0.02), 0.038 * s, 48)
    if f.get("necklace"):
        for j in range(11):
            u = (j - 5) / 5.0
            m.ball(hip + (B @ V(0.21 * u, 1.13 - 0.07 * (1 - u * u), 0.27 + 0.04 * (1 - u * u))) * s, 0.028 * s, 57)
    if f.get("skirt"):
        r = [0.36, 0.38, 0.45, 0.53, 0.56, 0.001]
        h = [0.12, 0.0, -0.3, -0.58, -0.62, -0.62]
        q = lathe(r, h, 33)
        p = (q * s) @ B.T + hip
        n = normals(p)
        uv = _flat_uv(p)
        if f.get("cardigan"):
            uv[..., 1] = -0.5                  # patched beanClothes: a female "plain" spec's skirt is her dress colour (hat)
        m.add(p, 5, slot, n, uv)
        _shell(m, p, n, 0.028 * s)
    if f.get("hood"):
        p0 = hip + (B @ V(0, 1.1, -0.3)) * s
        n0 = len(m.v)
        ink_ball(m, p0, V(0.36, 0.14, 0.17) * s, 5, B @ tilt(-0.35), c=slot, w=0.02)
        m.v[n0][:, 6:9] = _SAFE_UV          # toi-v2: the hood mesh itself (kind 5 adds its own shell right after it)
    if f.get("hair") and TOI[0]:
        hair_cap(m, hp, H, s, slot, f["hair"] if isinstance(f["hair"], str) else "short")   # toi-v2 solid hair shape
    elif f.get("hair"):
        n0 = len(m.v)
        EC._hair(m, head, H, 15, slot)                     # the engine's own swept hairline (styles swept / curl)
        for ar in m.v[n0:]:
            ar[:, :3] = head + (ar[:, :3] - head) * s
    if f.get("cap"):
        ink_ball(m, hp(0.0, 0.2, 0.0), V(0.53, 0.42, 0.53) * s, 35, H, w=0.02)
        m.v[-2][:, 1] = np.maximum(m.v[-2][:, 1], (hp(0, 0.2, 0))[1])   # flat bottom: only the dome shows
        ink_ball(m, hp(0.0, 0.25, 0.52), V(0.36, 0.035, 0.26) * s, 35, H, w=0.016)


def granny_hair(m, hp, H, s, slot, strand_k):
    """v3 (2026-12-25): unmistakable old-lady hair on top of the engine's swept hairline (which alone read as a white
    cap): a soft wavy fringe, puffy set curls over the temples / ears and round the nape (they break the head's smooth
    silhouette), a big bun with a wrapped coil and a hairpin, and darker strand lines combed back from the hairline to
    the bun. strand_k = a scene palette kind (a darker grey) for the strand lines / coil."""
    BALL_RES[0] = 1.6
    # bun: a big round bun set a little back on the crown, a coil wrapped round its base, a hairpin through it
    bun = hp(0.0, 0.6, -0.16)
    ink_ball(m, bun, V(0.23, 0.2, 0.22) * s, 17, H, c=slot, w=0.02)
    ink_ball(m, hp(0.0, 0.47, -0.13), V(0.2, 0.09, 0.2) * s, 17, H, c=slot, w=0.0)
    for j in range(0 if TOI[0] else 3):                  # the coil: three tilted rings round the bun (not in toi)
        a0 = j * 2.1
        nrm = H @ unit(V(0.25 * cos(a0), 1.0, 0.25 * sin(a0)))
        ring(m, hp(0.0, 0.56 + 0.05 * j, -0.16), nrm, (0.215 - 0.04 * j) * s, 0.012 * s, strand_k, seg=40)
    if not TOI[0]:
        ink_tube(m, hp(-0.3, 0.71, -0.06), hp(0.3, 0.6, -0.27), 0.012 * s, 0.012 * s, 45, w=0.0)   # hairpin
    # volume (round 3): soft puffs that widen her silhouette behind the ears and at the back (a permed old-lady
    # shape, TOI's grandma), each a smooth ellipsoid hugging the head with a few small curls breaking its edge.
    # Round 1's 0.13 balls read as cotton balls, round 2's separate 0.09 balls as bubbles.
    for side in (-1, 1):
        ink_ball(m, hp(side * 0.37, 0.1, -0.16), V(0.2, 0.25, 0.3) * s, 17, H @ roll(side * 0.25), c=slot, w=0.016)
        for (y, z) in ((-0.1, -0.32), (0.06, -0.4)):
            ink_ball(m, hp(side * 0.49, y, z), V(0.07, 0.065, 0.07) * s, 17, H, c=slot, w=0.012)
        for z0 in (-0.3, -0.17, -0.04):                   # combed strand lines over the puff (hair texture)
            pts = []
            for y in np.linspace(-0.08, 0.3, 6):
                q = 1.0 - ((y - 0.1) / 0.25) ** 2 - ((z0 + 0.16) / 0.3) ** 2
                pts.append(hp(side * (0.37 + 0.2 * max(q, 0.0) ** 0.5 + 0.008), y, z0 - 0.04 * (y - 0.1)))
            for p0, p1 in zip(pts, pts[1:]):
                ink_tube(m, p0, p1, 0.009 * s, 0.009 * s, strand_k, w=0.0, seg=6)
    ink_ball(m, hp(0.0, 0.12, -0.33), V(0.36, 0.3, 0.2) * s, 17, H, c=slot, w=0.016)
    for x in (-0.22, 0.0, 0.22):
        ink_ball(m, hp(x, -0.12, -0.42), V(0.085, 0.075, 0.08) * s, 17, H, c=slot, w=0.012)
    # fringe: soft waves along the front hairline, above the brows (head-local y 0.31 = the engine hairline)
    for j, x in enumerate(() if TOI[0] else (-0.27, -0.14, 0.0, 0.14, 0.27)):
        y = 0.43 - 0.05 * abs(x) / 0.27                  # bottom edge >= 0.36: clear of the brows (face layer y ~0.30-0.35)
        z = (0.53 ** 2 - x * x - y * y) ** 0.5 + 0.005
        ink_ball(m, hp(x, y, z - 0.035), V(0.09, 0.06, 0.055) * s, 17, H, c=slot, w=0.012)
    # strand lines combed back over the crown to the bun (thin darker grey arcs; toi: the solid cap carries the shape)
    for x0 in (() if TOI[0] else (-0.26, -0.13, 0.0, 0.13, 0.26)):
        pts = []
        for u in np.linspace(0.0, 1.0, 7):
            th = 0.5 + 1.0 * u                          # from the front hairline up over the crown
            x = x0 * (1 - 0.65 * u)
            y = 0.555 * sin(th) * 0.98
            z = 0.555 * cos(th) - 0.02 * u
            r = (x * x + y * y + z * z) ** 0.5
            k = 0.552 / max(r, 1e-6)
            pts.append(hp(x * k, y * k, z * k))
        for p0, p1 in zip(pts, pts[1:]):
            ink_tube(m, p0, p1, 0.011 * s, 0.011 * s, strand_k, w=0.0, seg=6)
    BALL_RES[0] = 1.0


# --------------------------------------------------------------------------------------------- faces
class Face:
    """an expression track: [(t, expression)], each a snappy swap held until the next (TOI pose-to-pose), plus quick
    blinks every few seconds on calm faces (not during laughing / surprised / blink keys)."""

    def __init__(self, keys, blinks=True, seed=0, every=3.3):
        self.keys = sorted((float(t), e) for t, e in keys)
        for _, e in self.keys:
            if e not in EXPRESSIONS:
                raise ValueError(f"unknown expression {e!r}; known: {', '.join(EXPRESSIONS)}")
        self.blinks = blinks
        self.bt = [1.1 + seed * 0.37 + k * every + 0.6 * sin(k * 2.3 + seed) for k in range(200)]

    def base(self, t):
        e = self.keys[0][1]
        for tt, ee in self.keys:
            if t >= tt:
                e = ee
        return e

    def at(self, t):
        e = self.base(t)
        if self.blinks and e in ("neutral", "smile", "smug", "determined", "worried", "sad", "happy", "angry"):
            if any(b <= t < b + 0.1 for b in self.bt):
                return Expr("blink", e)            # toi-v2: a blink keeps the brows / mouth of its base expression
        return e


# --------------------------------------------------------------------------------------------- gestures
#  body-local hand point (x along the hand's own side, y up from the ground, z forward), hand pose
GESTURES = {
    "thumbs_up": ((0.42, 2.3, 0.56), "thumbs_up"),
    "peace": ((0.6, 3.02, 0.34), "peace"),
    "hip": ((0.47, 1.44, 0.0), "hip"),
    "palm_up": ((0.66, 1.98, 0.42), "palm_up"),
    "fist_up": ((0.52, 3.15, 0.25), "fist"),
    "wave": ((0.66, 3.2, 0.18), "wave"),
    "chin": ((0.13, 2.43, 0.46), "fist"),
    "cover_mouth": ((0.07, 2.62, 0.52), "open"),
    "hands_up": ((0.62, 3.05, 0.32), "open"),
    "open_palm": ((0.46, 2.35, 0.66), "open"),
    "phone": ((0.17, 2.3, 0.62), "phone"),
    "point_fwd": ((0.32, 2.45, 0.85), "point"),
}


class Gesture:
    """one hand gesture from GESTURES between t0 and t1: snaps in over `snap` s (TOI's pose-to-pose: fast move, long
    hold), holds dead still, snaps out. `at` overrides the hand point with a world point / callable(t)."""

    kind = "gesture"

    def __init__(self, id, actor, name, t0, t1, side=1, snap=0.14, at=None, pose=None):
        if name not in GESTURES and at is None:
            raise ValueError(f"unknown gesture {name!r}; known: {', '.join(GESTURES)}")
        import stiick_actions as act
        self.id, self.actor, self.name, self.side = id, actor, name, side
        self.t0, self.t1, self.snap = act.snap(t0), act.snap(t1), float(snap)
        self.at = at if (at is None or callable(at)) else (lambda t, p=np.asarray(at, float): p)
        self.hand_pose = pose or (GESTURES[name][1] if name in GESTURES else "open")
        self.hits = [self.t0, act.snap((self.t0 + self.t1) / 2), self.t1]

    def weight(self, t):
        if t < self.t0 - self.snap or t > self.t1 + self.snap:
            return 0.0
        u = min(1.0, max(0.0, (t - (self.t0 - self.snap)) / self.snap))
        v = min(1.0, max(0.0, (self.t1 + self.snap - t) / self.snap))
        e = lambda x: x * x * (3 - 2 * x)  # noqa: E731
        return e(min(u, v))

    def point(self, t, actor, o):
        if self.at is not None:
            return np.asarray(self.at(t), float)
        x, y, z = GESTURES[self.name][0]
        s = float(getattr(actor.spec, "scale", 1.0) or 1.0)
        yaw = actor.body_yaw(t)
        return np.asarray(o, float) + (rot(yaw) @ V(x * self.side, y, z)) * s

    def hand(self, t, actor, o):
        if actor is not self.actor:
            return self.side, None, 0.0
        w = self.weight(t)
        if w <= 0:
            return self.side, None, 0.0
        return self.side, self.point(t, actor, o), w

    def spec_dict(self):
        return dict(id=self.id, do="gesture", who=self.actor.who, name=self.name, side=self.side, times=self.hits)


# --------------------------------------------------------------------------------------------- switches
def setup(toon=0.8, outline=1.35, hand=1.3, supersample=1.5, toi=False):
    """the STIICK look switches on the patched engine (call once, at scene import). toi=True (toi-v2, blueprint steps
    1 + 2): unlit flat characters, white sphere heads with the wrapped TOI face, cloth-tube sleeves / trousers with
    ribbed cuffs, solid hair caps, indigo screen-clamped outline, and the toi finish (ACES world, DOF, bloom, vignette)"""
    global HAND
    if not hasattr(EC, "HAND_HOOK"):
        raise RuntimeError("the engine is not patched (engines/moderngl/tools/patch_engine.py did not run)")
    EC.SWAY = 0.0
    ECORE.OUTLINE = float(outline)
    TOI[0] = bool(toi)
    if toi:
        if not hasattr(EC, "SPHERE_HEAD"):
            raise RuntimeError("the engine lacks the toi-v2 patches (patch_toi.py); fetch.sh re-patches it")
        EC.SPHERE_HEAD = True
        EC.LIMB_HOOK = limb
        ECORE.OUTLINE = 0.9          # world shell ~0.03 units: ~1.3 % of the short side on a medium shot, ~0.35 % wide
    EC.HAND_HOOK = glove
    EC.EXTRAS_HOOK = extras
    if not hasattr(EC, "HAND_POSES_NOW"):
        EC.HAND_POSES_NOW = {}
    TOON[0] = float(toon)
    HAND = float(hand)
    # look-5: render 1080-wide frames from a 1.5x supersampled image (crisp edges and textures after the INTER_AREA
    # downscale; the engine ships 1.25x). Import lazily: the plan job's camera / action checks do not need GL.
    try:
        import engine.renderer as ER
        if hasattr(ER, "SUPERSAMPLE") and supersample:
            ER.SUPERSAMPLE[1080] = (int(round(1080 * supersample / 2)) * 2, int(round(1920 * supersample / 2)) * 2)
            ER.SUPERSAMPLE[540] = (int(round(540 * supersample / 2)) * 2, int(round(960 * supersample / 2)) * 2)
    except ImportError:
        pass


def uniforms(m, indoor=None):
    m.uniforms["toon"] = TOON[0]
    m.uniforms["toi"] = 1.0 if TOI[0] else 0.0
    if indoor is not None:
        m.uniforms["inA"] = tuple(float(x) for x in indoor[0])
        m.uniforms["inB"] = tuple(float(x) for x in indoor[1])


# ============================================================================================= toi-v2 characters
# Face state per character per frame -> engine uniforms faceA / faceB / limbCol (patch_toi.py _face_uniforms).
#   faceA = (mouth index, lid 0 open .. 1 shut, brow raise, brow tilt (+ = inner ends up: worried / sad))
#   faceB = (brow arch, eye mode 0 open / 1 shut line / 2 happy arc, gaze x, gaze y)
MOUTHS = ("X", "A", "B", "C", "D", "E", "F", "G", "H", "smile", "grin", "smirk", "frown", "wavy", "O")
RHUBARB = "ABCDEFGHX"          # Rhubarb Lip Sync shapes (A closed MBP .. H L-tongue, X idle)
EXPR_TOI = {
    "neutral": dict(lid=0.42, by=0.0, bt=0.0, bc=0.006, eye=0, mouth="X"),
    "smile": dict(lid=0.36, by=0.006, bt=0.0, bc=0.012, eye=0, mouth="smile"),
    "surprised": dict(lid=-0.05, by=0.05, bt=0.15, bc=0.02, eye=0, mouth="O"),
    "squint": dict(lid=0.68, by=-0.01, bt=-0.1, bc=0.004, eye=0, mouth="smile"),
    "determined": dict(lid=0.5, by=-0.012, bt=-0.55, bc=0.0, eye=0, mouth="A"),
    "blink": dict(lid=0.42, by=0.0, bt=0.0, bc=0.006, eye=1, mouth="X"),
    "sad": dict(lid=0.5, by=0.012, bt=0.6, bc=-0.004, eye=0, mouth="frown"),
    "happy": dict(lid=0.3, by=0.02, bt=0.05, bc=0.016, eye=2, mouth="grin"),
    "smug": dict(lid=0.56, by=0.0, bt=-0.15, bc=0.01, eye=0, mouth="smirk"),
    "angry": dict(lid=0.45, by=-0.022, bt=-0.85, bc=0.0, eye=0, mouth="frown"),
    "worried": dict(lid=0.42, by=0.02, bt=0.8, bc=-0.004, eye=0, mouth="wavy"),
    "laughing": dict(lid=0.3, by=0.03, bt=0.1, bc=0.016, eye=2, mouth="grin"),
}
MOUTH_TRACKS = {}     # character name -> [(t, shape)] sorted; a shape holds until the next key; "X" = the expression's own mouth
BROW_TRACKS = {}      # character name -> [(t0, t1, raise)] brow pulses on stressed words (snap in / out over 2 frames)
GAZE_TRACKS = {}      # character name -> [(t, (gx, gy))] pupil offsets (-1..1), snapped (no tween)


class Expr(str):
    """an expression name that also carries its base expression (a blink keeps the base's brows and mouth)"""

    def __new__(cls, value, base=None):
        o = super().__new__(cls, value)
        o.base = base or value
        return o


def set_mouth_track(name, cues):
    """the per-frame mouth-shape API for lip sync (step 3 fills it from Rhubarb / TTS timings):
    cues = [(t seconds, shape)] with shape in A B C D E F G H X (Rhubarb) or an expression mouth (smile grin smirk frown
    wavy O). Shapes swap on their key (drawn mouths, no tweening) and hold until the next key."""
    out = []
    for t, sh in cues:
        if sh not in MOUTHS:
            raise ValueError(f"unknown mouth shape {sh!r}; known: {' '.join(MOUTHS)}")
        out.append((float(t), str(sh)))
    MOUTH_TRACKS[name] = sorted(out)
    return MOUTH_TRACKS[name]


def mouth_track(name):
    return list(MOUTH_TRACKS.get(name, []))


def mouth_at(name, t):
    keys = MOUTH_TRACKS.get(name)
    if not keys:
        return None
    sh = None
    for tt, s in keys:
        if t + 1e-6 >= tt:
            sh = s
        else:
            break
    return sh


def set_brow_track(name, pulses):
    BROW_TRACKS[name] = sorted((float(a), float(b), float(dy)) for a, b, dy in pulses)


def _brow_add(name, t):
    out = 0.0
    for a, b, dy in BROW_TRACKS.get(name, []):
        if a - 0.07 <= t <= b + 0.07:
            u = min(1.0, max(0.0, (t - (a - 0.067)) / 0.067), max(0.0, (b + 0.067 - t) / 0.067))
            out += dy * u
    return out


def _gaze(name, t):
    g = (0.0, 0.0)
    for tt, v in GAZE_TRACKS.get(name, []):
        if t >= tt:
            g = v
    return g


def _hex(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def face_state(m, t, spec, expression):
    """the face of `spec` at t (expression + mouth / brow / gaze tracks) stored for the engine's face uniforms"""
    e = expression or spec.expression
    base = getattr(e, "base", e)
    P = dict(EXPR_TOI.get(str(base), EXPR_TOI["neutral"]))
    eye = 1 if str(e) == "blink" else P["eye"]
    mouth = P["mouth"]
    track = mouth_at(spec.name, t)
    if track is not None and track != "X":
        mouth = track
    gx, gy = _gaze(spec.name, t)
    f = LOOKS.get(spec.name, {})
    pants = f.get("pants")
    pc = _hex(pants) if pants else [c * 0.55 for c in _hex(spec.body)]
    A = (float(MOUTHS.index(mouth)), P["lid"], P["by"] + _brow_add(spec.name, t), P["bt"])
    B = (P["bc"], float(eye), float(gx), float(gy))
    if not hasattr(m, "face_state") or m.face_state is None:
        m.face_state = {}
    m.face_state[(spec.name, str(e))] = (A, B, pc)


# --------------------------------------------------------------------------------------------- solid hair caps
#   front: hairline polar angle from the crown at the front (rad), sides / back the same at the ears / nape,
#   tufts: jagged fringe depth, sweep: side-swept fringe, vol: crown volume
HAIR_STYLES = {
    "boy": dict(front=0.96, side=1.42, back=1.78, tufts=0.11, n_tufts=5, sweep=0.10, vol=0.07, part=0.0),
    "dad": dict(front=0.86, side=1.36, back=1.66, tufts=0.035, n_tufts=7, sweep=0.16, vol=0.04, part=0.35),
    "short": dict(front=0.9, side=1.38, back=1.7, tufts=0.05, n_tufts=6, sweep=0.08, vol=0.05, part=0.0),
    "granny": dict(front=0.84, side=1.46, back=1.62, tufts=0.03, n_tufts=9, sweep=0.0, vol=0.09, part=0.0),
    "bob": dict(front=0.92, side=1.75, back=1.85, tufts=0.04, n_tufts=9, sweep=0.0, vol=0.06, part=0.0),
}


def hair_cap(m, hp, H, s, slot, style="short"):
    """one closed, solid hair shape hugging the sphere head: a cap from the crown down to a hairline that sits high at
    the front (jagged / swept fringe), at the ears on the sides and at the nape behind, with crown volume; its lower
    lip tucks back onto the head so the hair reads as a thick solid piece (no gap, no bubbles, no loops)"""
    st = HAIR_STYLES.get(style, HAIR_STYLES["short"])
    nc, nr = 73, 18
    ph = np.linspace(0, 2 * pi, nc)                    # 0 = the face (+z)
    a = (1 - np.cos(ph)) / 2                            # 0 front .. 1 back
    fw = np.clip(np.cos(ph), 0, None) ** 1.5            # front weight
    tooth = np.abs(((ph / (2 * pi) * st["n_tufts"] * 2 * 2) % 2) - 1)   # triangle wave 0..1
    th_max = (st["front"] + (st["side"] - st["front"]) * np.clip(a / 0.5, 0, 1) ** 0.8
              + (st["back"] - st["side"]) * np.clip((a - 0.5) / 0.5, 0, 1) ** 1.2)
    th_max = th_max + fw * (st["tufts"] * tooth + st["sweep"] * np.sin(ph))
    if st["part"]:
        th_max = th_max - 0.06 * np.exp(-((ph - st["part"]) / 0.08) ** 2) * fw
    u = np.linspace(1.0, 0.0, nr)[:, None]              # rows: hairline (bottom) -> crown (top), like the engine's lathe
    th = u * th_max[None, :]
    R = np.array([0.528, 0.508, 0.515])
    vol = 1 + st["vol"] * np.exp(-((th - 0.45) / 0.5) ** 2) + 0.025 * fw * np.exp(-((th - 0.75) / 0.25) ** 2)
    dirs = np.stack((np.sin(th) * np.sin(ph), np.cos(th), np.sin(th) * np.cos(ph)), 2)
    q = dirs * R * vol[:, :, None]
    # the tucked lower lip: one more ring on the head surface just inside the hairline
    lip = np.stack((np.sin(th_max) * np.sin(ph), np.cos(th_max), np.sin(th_max) * np.cos(ph)), 1) * np.array([0.47, 0.455, 0.46])
    q = np.concatenate((lip[None], q), 0)
    nrm = unit(q / (R * R))
    nrm[0] = -unit(q[0] / (R * R)) * 0.2 + nrm[1] * 0.8
    nrm = unit(nrm)
    p = hp(0.0, 0.0, 0.0) + (q @ H.T) * s
    n = unit(nrm @ H.T)
    m.add(p, 17, slot, n, q)
    _shell(m, p[1:], n[1:], 0.02 * s)


# --------------------------------------------------------------------------------------------- cloth-tube limbs
LIMB = dict(arm=(0.088, 0.074), leg=(0.097, 0.086), cuff=0.13, cuff_r=1.07, rings=15, sides=16)


def _tube(m, a, mid, b, r0, r1, k, slot, cuff_at_end=True, ref=None, w=0.018):
    """a fat cloth tube along the quadratic path a -> mid -> b (radius r0 -> r1), a ribbed cuff over its last
    LIMB['cuff'] of length, closed at both ends; ink shell outline"""
    nR, nS = LIMB["rings"], LIMB["sides"]
    a, mid, b = (np.asarray(x, float) for x in (a, mid, b))
    t = np.linspace(0, 1, nR)[:, None]
    bend = mid - (a + b) * 0.5
    path = a + t * (b - a) + 4 * t * (1 - t) * bend
    axis = unit(b - a + 4 * (1 - 2 * t) * bend)
    if ref is None:
        ref = np.cross(b - a, bend)
        if np.linalg.norm(ref) < 1e-6:
            ref = np.cross(b - a, [0.0, 1.0, 0.0] if abs(unit(b - a)[1]) < 0.9 else [1.0, 0.0, 0.0])
    ref = unit(np.asarray(ref, float))
    x = unit(np.cross(axis, ref))
    z = np.cross(x, axis)
    ang = np.linspace(0, 2 * pi, nS + 1)[None, :, None]
    nrm = x[:, None, :] * np.sin(ang) + z[:, None, :] * np.cos(ang)
    s = t[:, 0]
    rad = r0 + (r1 - r0) * s
    cz = s > (1 - LIMB["cuff"]) if cuff_at_end else s < LIMB["cuff"]
    rad = np.where(cz, rad * LIMB["cuff_r"], rad)
    p = path[:, None, :] + rad[:, None, None] * nrm
    uv = np.empty(p.shape, float)
    uv[..., 0] = s[:, None]
    uv[..., 1] = np.linspace(0, 1, nS + 1)[None, :]
    uv[..., 2] = cz[:, None].astype(float)
    # end caps (a ring collapsed onto the axis), normals along the axis
    c0 = np.repeat(path[:1, None, :], nS + 1, 1)
    c1 = np.repeat(path[-1:, None, :], nS + 1, 1)
    p = np.concatenate((c0, p, c1), 0)
    nrm = np.concatenate((np.repeat(-axis[:1, None, :], nS + 1, 1), nrm, np.repeat(axis[-1:, None, :], nS + 1, 1)), 0)
    uv = np.concatenate((uv[:1], uv, uv[-1:]), 0)
    m.add(p, k, slot, nrm, uv)
    _shell(m, p[1:-1], nrm[1:-1], w)


def limb(m, part, *args):
    """engine LIMB_HOOK (patch_toi.py): arm = sleeve in the body colour (kind 18) ending under the glove cuff,
    leg = trouser tube (kind 19, limbCol) from the hip to the ankle, shoe = a rounded shoe with an ink outline"""
    if part == "arm":
        sh, mid, hand, d, spec, slot, B = args
        hand = np.asarray(hand, float)
        e = hand - unit(hand - np.asarray(mid, float)) * 0.13 * HAND / 1.3
        _tube(m, sh, mid, e, LIMB["arm"][0], LIMB["arm"][1], 18, slot, ref=None)
    elif part == "leg":
        thigh, knee, ankle, d, spec, slot, B = args
        _tube(m, thigh, knee, ankle, LIMB["leg"][0], LIMB["leg"][1], 19, slot)
    elif part == "shoe":
        ankle, foot, toe, d, spec, slot, footA = args
        R = np.asarray(footA, float) @ rot(d * 0.12)
        c = (np.asarray(foot, float) + np.asarray(toe, float)) / 2 + up * 0.065 + R @ V(0, 0, 0.02)
        ink_ball(m, c, (0.105, 0.072, 0.175), 8, R, c=0, w=0.016)
