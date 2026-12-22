"""STIICK solid effects for the ModernGL engine (copied into every story folder as stiick_fx.py by ae.py prepare).

HOUSE RULE (user, 2026-12-22): no soft translucent particle clouds in front of characters or walls. The engine's
m.air.powder() (90 half-transparent sprites at alpha 0.55) reads as milky ghost patches, so it is banned in every
project scene (engines/moderngl/tools/lint.py fails the plan job; a project may opt in with "allow_powder": true).
Use these instead: a few SOLID opaque pieces (shards, clumps, droplets) drawn as real geometry that fly out, fall with
gravity, land on a floor height and stay there or shrink away (never fade through alpha), or leave the frame.

    import stiick_fx as fx
    fx.debris(m, t, t0=T_CRACK, at=glass_point, n=5, kind="shard", seed=3, speed=(0.8, 1.6), up=0.7,
              toward=(0.3, 0, 1), floor=TOP, size=0.07, life=3.0)              # glass shards land on the counter
    fx.debris(m, t, t0=T_HIT, at=cap, n=7, kind="clump", k=24, size=0.16, floor=0.0)  # snow clumps
    fx.debris(m, t, t0=T_SPILL, at=edge, n=6, kind="drop", k=58, size=0.035, floor=0.0, every=0.12)  # drips
    fx.puddle(m, t, t0, t1, center, radius, k=58, c=0)                           # a flat solid spill that spreads
    fx.stream(m, a, b, r, k=58, c=0, sag=0.05)                                    # a solid pouring stream a -> b

Every helper is a pure function of t with fixed seeds (frames are rendered on many machines) and returns the world
points it drew (for act.event checks). Units are the engine's (a head is ~1 unit, ~0.5 m): gravity 18 units/s^2.
"""
from math import cos, pi, sin

import numpy as np

from engine.core import V, align, ease, roll, rot, tilt, unit, up
from engine.effects import chunks, slab

GRAVITY = 18.0


def _rng(seed):
    return np.random.default_rng(1009 + 7919 * int(seed))


def debris(m, t, t0, at, n=6, kind="clump", k=24, c=0.0, size=0.12, speed=(0.6, 1.4), up_speed=0.8, toward=None,
           spread=1.0, floor=0.0, life=2.5, rest=None, every=0.0, seed=0, gravity=GRAVITY, spin=6.0, bounce=0.0):
    """n solid pieces leave `at` at t0 (piece i at t0 + i * every) with a random speed in `speed` (units/s) around the
    direction `toward` (or all round, flattened, when None) plus `up_speed`, fall with gravity, land on y = floor
    (flattened a little, they stay put) and shrink to nothing over the last 0.2 s of `life` (no alpha fade).
    kind: "shard" (fractured glass/ice piece, the engine's slab chunks, material 43), "clump" (rounded lumps, material k),
    "drop" (droplets stretched along their speed, material k), "chip" (small boxes, material k).
    Returns the list of piece centres drawn this frame."""
    out = []
    if t < t0:
        return out
    r = _rng(seed)
    dirs = r.normal(size=(n, 3))
    dirs[:, 1] = np.abs(dirs[:, 1]) * 0.3
    if toward is not None:
        tw = unit(np.asarray(toward, float))
        dirs = unit(tw[None, :] + spread * 0.6 * unit(dirs))
    else:
        dirs = unit(dirs)
    sp = r.uniform(speed[0], speed[1], n)
    ups = up_speed * r.uniform(0.6, 1.2, n)
    sizes = size * r.uniform(0.7, 1.25, n)
    axes = unit(r.normal(size=(n, 3)))
    phases = r.uniform(0, 2 * pi, n)
    ids = r.integers(0, len(chunks()), n)
    life_end = life if rest is None else rest
    at = np.asarray(at, float)
    for i in range(n):
        ti = t0 + i * every
        age = t - ti
        if age < 0 or age > life_end:
            continue
        v0 = dirs[i] * sp[i] + up * ups[i]
        p = at + v0 * age - up * 0.5 * gravity * age * age
        landed = p[1] <= floor + sizes[i] * 0.35
        if landed:
            # time of landing (solve y(t) = floor + s*0.35), then the piece stays where it hit, flattened
            a, b, cc = -0.5 * gravity, v0[1], at[1] - floor - sizes[i] * 0.35
            disc = max(0.0, b * b - 4 * a * cc)
            tl = (-b - disc ** 0.5) / (2 * a)
            tl = min(max(tl, 0.0), age)
            q = at + v0 * tl - up * 0.5 * gravity * tl * tl
            q[0] += v0[0] * min(age - tl, 0.08) * bounce
            q[2] += v0[2] * min(age - tl, 0.08) * bounce
            q[1] = floor + sizes[i] * 0.3
            p = q
            vel = V(0, 0, 0)
            ang = phases[i] + spin * tl
        else:
            vel = v0 - up * gravity * age
            ang = phases[i] + spin * age
        shrink = 1.0 - ease(life_end - 0.2, life_end, age)
        s = sizes[i] * shrink
        if s <= 1e-4:
            continue
        R = rot(ang) @ tilt(0.7 * sin(ang + i)) @ roll(0.5 * cos(ang * 0.7 + i))
        if kind == "shard":
            flat = 0.28 if not landed else 0.18
            slab(m, int(ids[i]), p, V(s, s * flat, s * 0.8), R)
        elif kind == "drop":
            if landed:
                m.ball(p, V(s * 1.5, s * 0.35, s * 1.5), k, c)
            else:
                spd = float(np.linalg.norm(vel))
                m.ball(p, V(s, s * (1.0 + min(1.4, 0.25 * spd)), s), k, c, align(vel) if spd > 1e-3 else np.eye(3))
        elif kind == "chip":
            m.box(p, V(s, s * 0.6, s * 0.8), k, c, R)
        else:
            sq = 0.6 if landed else 1.0
            m.ball(p, V(s, s * 0.8 * sq, s * 0.9), k, c, R)
        out.append(p)
    return out


def landings(t0, at, n=6, size=0.12, speed=(0.6, 1.4), up_speed=0.8, toward=None, spread=1.0, floor=0.0, every=0.0,
             seed=0, gravity=GRAVITY):
    """the times debris() pieces (same arguments) touch down on y = floor, for their landing sounds"""
    r = _rng(seed)
    dirs = r.normal(size=(n, 3))
    dirs[:, 1] = np.abs(dirs[:, 1]) * 0.3
    if toward is not None:
        tw = unit(np.asarray(toward, float))
        dirs = unit(tw[None, :] + spread * 0.6 * unit(dirs))
    else:
        dirs = unit(dirs)
    sp = r.uniform(speed[0], speed[1], n)
    ups = up_speed * r.uniform(0.6, 1.2, n)
    sizes = size * r.uniform(0.7, 1.25, n)
    out = []
    for i in range(n):
        b = dirs[i][1] * sp[i] + ups[i]
        a, cc = -0.5 * gravity, float(at[1]) - floor - sizes[i] * 0.35
        disc = max(0.0, b * b - 4 * a * cc)
        out.append(t0 + i * every + (-b - disc ** 0.5) / (2 * a))
    return out


def puddle(m, t, t0, t1, center, radius, k=58, c=0.0, height=0.012, stretch=(1.0, 0.7), toward=(0, 0, 1), lobes=4, seed=0):
    """a flat solid spill on a surface (y of center) that spreads from nothing at t0 to `radius` at t1 (ease out) and
    then stays; drawn as a few overlapping flattened discs (solid, opaque). Returns its leading edge point."""
    if t < t0:
        return None
    u = ease(t0, t1, t)
    u = 1 - (1 - u) ** 2
    center = np.asarray(center, float)
    tw = unit(np.asarray(toward, float) * V(1, 0, 1) + V(0, 0, 1e-6))
    side = np.cross(up, tw)
    r = _rng(seed)
    R = radius * max(0.02, u)
    m.ball(center + up * height * 0.5, V(R * stretch[1], height, R * stretch[1]), k, c)
    lead = center
    for j in range(lobes):
        a = r.uniform(-0.9, 0.9)
        d = r.uniform(0.35, 0.75)
        rr_ = r.uniform(0.35, 0.6) * R
        p = center + (tw * cos(a) + side * sin(a)) * d * R * stretch[0]
        m.ball(p + up * height * 0.5, V(rr_, height * 0.9, rr_), k, c)
        if np.dot(p - center, tw) + rr_ > np.dot(lead - center, tw):
            lead = p + tw * rr_
    return lead


def stream(m, a, b, r=0.025, k=58, c=0.0, sag=0.0, n=6):
    """a solid pouring stream from a to b (a slight arc of `sag`), as a chain of short rods (opaque)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    prev = a
    pts = [a]
    for j in range(1, n + 1):
        s = j / n
        p = a + (b - a) * s + V(0, 0, 0)
        p = p - up * sag * 4 * s * (1 - s)
        rad = r * (1.0 - 0.25 * s)
        m.rod(prev, p, rad, k, c, 10)
        m.ball(p, rad, k, c, n=8, m=6)
        prev = p
        pts.append(p)
    return pts


def flecks(m, t, t0, at, normal, n=5, k=24, c=0.0, size=0.045, seed=0, life=0.6, floor=0.0):
    """a small burst of solid flecks off a surface where something hits it (replaces the knock's powder puff):
    already a little open on the impact frame, then they fall"""
    return debris(m, t + 0.03, t0, at, n=n, kind="clump", k=k, c=c, size=size, speed=(0.8, 1.6), up_speed=0.6,
                  toward=normal, spread=1.2, floor=floor, life=life, seed=seed)
