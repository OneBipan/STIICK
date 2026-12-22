"""The spoon in the glass: a ~2 minute STIICK short on the nocodehack/animation-engine API (Apache-2.0), house style H.

Grandma Mei drops a metal spoon into her glass before pouring boiling tea; her grandson Leo mocks it; a 'You see'
science view shows why (glass conducts heat poorly: the inner wall heats and expands first, the outer wall stays cold,
the glass can snap; a metal spoon soaks up heat from the first splash, so the wall warms gradually and together);
Leo pours boiling tea into a cold glass without a spoon and it cracks and spills; with the spoon his second glass holds.
Sources: projects/spoon-glass/project.json "facts" (cyberphysics.co.uk, glasshelper.com, norwexmovement.com).

Every time is read from the narration's word times (stiick_actions.Script: words.json + lines.json, word lookups by
script line), every story action is a stiick_actions Walk / Stand / Grab / Point / Event measured by action_check.py,
effects are SOLID geometry only (stiick_fx: debris shards / drips / puddles / streams; no translucent powder, steam or
smoke), and every action sound is listed in scene.stiick_sfx at its action / contact time (score.py puts the sound's
attack on that frame and reports the offset).

Two areas: the kitchen (around the origin; island top at y = TOP) and the science view (around SCI = (0, 0, 80),
behind every kitchen camera; its backdrop hides the kitchen from the science cameras).
"""
import json
import sys
from math import atan2, cos, pi, sin, sqrt
from pathlib import Path

import numpy as np

from engine.camera import Shot
from engine.characters import _material
from engine.characters.presets import CharacterSpec
from engine.core import V, ease, lathe, lerp, roll, rot, tilt, unit, up
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stiick_actions as act  # noqa: E402
import stiick_fx as fx  # noqa: E402

S = act.Script(HERE)
WORDS = S.words
snap = act.snap


def LW(line, w=None, nth=1, end=False):
    return S.lw(line, w, nth, end)


def LS(n):
    return S.lw(n)


def LE(n):
    return S.lw(n, end=True)


END = round((float(WORDS[-1]["e"]) + 1.3) * 30) / 30
G = 18.0                      # gravity, units / s^2 (1 unit ~ 0.5 m)

# ------------------------------------------------------------------------------------------------ cast
MEI = CharacterSpec("Mei", "swept", skin="#f3cdb2", body="#8e5a9c", clothes="#f4d59c", hair="#dcd7e3", hat="#dcd7e3",
                    cheek="#ef8a8c", eyes="#2a1a2e", mouth="#5b2a35", ratio=1.06, band=(1.02, 1.10), expression="smile")
LEO = CharacterSpec("Leo", "curl", skin="#ffd8b0", body="#2f9a6c", clothes="#ffd25a", hair="#4a2b1f", hat="#2f9a6c",
                    cheek="#ff8d8b", eyes="#251533", mouth="#271425", ratio=1.08, band=(1.04, 1.12), expression="smile")

# ------------------------------------------------------------------------------------------------ kitchen layout
TOP = 1.72                        # island top surface
MEI_AT = V(-0.85, 0, -0.95)
LEO_AT = V(0.85, 0, -0.95)
G1_C = V(-1.0, TOP, 0.0)          # Grandma's glass
G3_C = V(1.15, TOP, 0.05)         # the fresh glass (second try)
G2_ON = V(0.62, TOP, 0.0)         # where Leo sets the cupboard glass down
SHELF_Y = 2.465
G2_SHELF = V(0.85, SHELF_Y, -2.85)
W1_STOP = V(0.85, 0, -1.95)       # Leo at the shelf (faces -z)
GH, GR0, GR1 = 0.46, 0.118, 0.142  # glass height, bottom and top outer radius
SP1_REST = V(-0.75, TOP + 0.016, 0.42)
SP2_REST = V(-0.3, TOP + 0.016, 0.5)
SPOON_L, SPOON_GRIP = 0.6, 0.5   # spoon length, grip point distance from the bowl along the handle
IN_GLASS_DIR = unit(V(0.22, 1.0, -0.30))
KG = V(-0.39, 0.24, 0.0)           # kettle: grip on the handle (local; spout along +x)
KTIP = V(0.42, 0.34, 0.0)          # kettle: spout tip (local)
REST_A = (-0.45, 0.15, pi)        # kettle base x, z, yaw (spout -x, handle +x)
REST_C = (0.35, 0.25, 0.0)        # after Leo's first pour (spout +x)
SCI = V(0.0, 0.0, 80.0)
PED = 0.6                         # science model: pedestal top
R_IN, R_MID, R_OUT, MH = 0.86, 1.03, 1.2, 3.0

# ------------------------------------------------------------------------------------------------ timeline (words)
T_SP1_GRAB = snap(LW(1, "Grandma") + 0.05)
T_SP1_UP = LW(1, "drops")
T_SP1_IN = snap(LW(1, "glass") + 0.05)          # spoon bowl touches the bottom of the glass: clink
T_K1_GRAB = snap(LW(4, "lifts") - 0.05)
T_K1_POUR0 = LW(4, "pours")
T_K1_POUR1 = LE(5) - 0.2
T_K1_DOWN = snap(LS(6) + 0.2)
T_LEO_SMIRK = LS(7)
T_PT_LEO0, T_PT_LEO1 = snap(LW(8, "spoon")), snap(LE(8) - 0.1)
T_LAUGH0 = LS(9) - 0.1
T_HOLD0, T_HOLD1 = snap(LW(9, "hold") + 0.05), snap(LE(9) - 0.1)   # lets go before the cut to the close-up
T_PT_MEI0, T_PT_MEI1 = snap(LW(10, "points")), snap(LE(10) - 0.05)
T_HITS = LW(12, "hits")
T_HEATS = LW(12, "heats")
T_EXPANDS = LW(12, "expands")
T_PUSH, T_HOLDS_ON, T_SNAP = LW(14, "pushes"), LW(14, "holds"), snap(LW(14, "snap"))
T_DROP_SCI = LW(16, "drop")
T_SPOON_SCI = snap(LE(16) - 0.05)
T_SPLASH = LW(17, "first")
T_SOAKS = LW(17, "soaks")
T_CARRIES = LW(17, "carries")
T_EVEN0, T_EVEN1 = LS(18) + 0.3, LW(19, "nothing")
T_DOUBT = LS(20)
T_W1S = snap(LS(21) - 0.05)                       # cut to the cupboard shot: he sets off
T_W1A = snap(T_W1S + 1.25)
T_SHELF = snap(max(LW(21, "grabs"), T_W1A + 0.55))
T_W2S = snap(max(LS(22) - 0.1, T_W1A + 1.5))       # cut back to the front: he walks back carrying it
T_W2A = snap(T_W2S + 1.1)
T_G2_DOWN = snap(max(LW(22, "counter"), T_W2A + 0.35))
T_K2_GRAB = snap(max(LW(23, "grabs"), T_W2A + 1.5))
T_K2_POUR0 = LW(23, "pours")
T_CRACK = snap(LS(24))
T_BREAK = snap(T_CRACK + 0.13)
T_K2_DOWN = snap(LS(27) + 0.6)                   # he only puts the kettle down once he unfreezes
T_DRIP0 = LW(26, "drips") - 0.35
T_FREEZE = LS(27)
T_SP2_GRAB = snap(LW(28, "hands") - 0.75)
T_HANDOFF = snap(LW(28, "spoon"))                 # Leo's hand closes on it
T_SP2_LET = snap(T_HANDOFF + 0.35)                # Grandma lets go
T_SP2_IN = snap(LW(29, "glass") - 0.1)            # spoon 2 rests in glass 3 (Leo lets go)
T_K3_GRAB = snap(LE(29) + 0.05)
T_K3_POUR0 = LW(30, "pours")
T_K3_POUR1 = LE(30) + 0.2
T_K3_DOWN = snap(LS(31) + 0.7)
T_HOT = LS(31)
T_SIP_GRAB = snap(LW(33, "takes") - 0.1)
T_SIP = LW(33, "sip")
T_TOAST_GRAB = snap(LW(33, "Grandma") - 0.2)
T_CLINK = snap(LW(33, "clinks") + 0.15)
T_FINAL_SIP = LS(34) + 0.6
T_GRIP_END = snap(END - 0.4)


# ------------------------------------------------------------------------------------------------ helpers
def ramp(a, b, t):
    return ease(a, b, t)


def keyed(keys, t):
    """piecewise smoothstep through (time, value) keys (values: arrays or floats); keys are sorted by time"""
    keys = sorted(keys, key=lambda k: k[0])
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return lerp(v0, v1, ease(t0, t1, t))
    return keys[-1][1]


def glass_r(y):
    return GR0 + (GR1 - GR0) * max(0.0, min(1.0, y / GH))


def head_est(t, spec, at, yaw):
    return act.head_point(t, spec, at, yaw)


# ------------------------------------------------------------------------------------------------ body yaw (feet planted)
MEI_YAW = [(0.0, 0.15), (T_K1_GRAB - 0.6, 0.15), (T_K1_GRAB - 0.1, 0.45), (T_K1_DOWN + 0.2, 0.45), (T_K1_DOWN + 0.9, 0.2),
           (T_PT_MEI0 - 0.5, 0.2), (T_PT_MEI0, -0.05), (T_PT_MEI1 + 0.2, -0.05), (T_PT_MEI1 + 1.0, 0.2),
           (T_SP2_GRAB - 0.5, 0.2), (T_SP2_GRAB, 0.3), (T_HANDOFF - 0.1, 0.6), (T_SP2_LET + 0.2, 0.6), (T_SP2_LET + 1.0, 0.25),
           (T_TOAST_GRAB - 0.4, 0.15), (T_TOAST_GRAB, 0.0), (T_CLINK - 0.3, 0.35), (T_CLINK + 0.5, 0.35), (T_FINAL_SIP, 0.05)]
LEO_YAW = [(0.0, -0.2), (T_PT_LEO0 - 0.5, -0.2), (T_PT_LEO0 - 0.05, -0.85), (T_PT_LEO1, -0.85), (T_HOLD0 - 0.2, -0.05),
           (T_K2_GRAB - 0.6, 0.0), (T_K2_GRAB - 0.05, -0.6), (T_K2_POUR0, -0.15), (T_K2_DOWN - 0.6, -0.15), (T_K2_DOWN - 0.05, -0.6),
           (T_K2_DOWN + 0.6, -0.15), (T_HANDOFF - 0.5, -0.15), (T_HANDOFF - 0.05, -0.6), (T_SP2_LET + 0.3, -0.45),
           (T_SP2_IN - 0.4, 0.05), (T_SP2_IN + 0.2, 0.05), (T_K3_GRAB - 0.5, 0.05), (T_K3_GRAB - 0.05, -0.6), (T_K3_POUR0 + 0.3, -0.1),
           (T_K3_DOWN - 0.6, -0.1), (T_K3_DOWN - 0.05, -0.6), (T_K3_DOWN + 0.7, 0.0), (T_SIP_GRAB - 0.3, 0.1), (T_CLINK - 0.3, -0.35),
           (T_CLINK + 0.5, -0.35), (T_FINAL_SIP, -0.05)]


def mei_yaw(t):
    return keyed(MEI_YAW, t)


def leo_yaw2(t):
    return keyed(LEO_YAW, t)


MEI_ST = act.Stand("mei", MEI, MEI_AT, 0.15, who="mei", yaw_fn=mei_yaw)
LEO_ST1 = act.Stand("leo-stand", LEO, LEO_AT, -0.2, who="leo", yaw_fn=leo_yaw2)
WALK_OUT = act.Walk("leo-walk-out", LEO, LEO_AT, W1_STOP, T_W1S, T_W1A, stride=0.8, brake=0.5, settle=0.3, who="leo")
WALK_BACK = act.Walk("leo-walk-back", LEO, W1_STOP, LEO_AT, T_W2S, T_W2A, stride=0.8, brake=0.5, settle=0.3, who="leo")
LEO_ST2 = act.Stand("leo-stand2", LEO, LEO_AT, 0.0, who="leo", yaw_fn=lambda t: leo_yaw2(t) if t > T_W2A + 2.0 else 0.0)
T_LEO_ST2 = T_W2A + 1.55                     # walk-back rows cover its standing check window (arrival + 0.4 .. + 1.4)


def leo_actor(t):
    if t < T_W1S:
        return LEO_ST1
    if t < T_W2S:
        return WALK_OUT
    if t < T_LEO_ST2:
        return WALK_BACK
    return LEO_ST2


# ------------------------------------------------------------------------------------------------ spoons
def spoon1(t):
    """(bowl point, handle direction) of spoon 1"""
    lying = (SP1_REST, unit(V(1.0, 0.04, 0.12)))
    above = (G1_C + V(0.04, 0.6, -0.02), IN_GLASS_DIR)
    inside = (G1_C + V(0.02, 0.05, -0.03), IN_GLASS_DIR)
    if t < T_SP1_GRAB:
        return lying
    if t < T_SP1_UP:
        u = ease(T_SP1_GRAB, T_SP1_GRAB + 0.9, t)
        mid = lerp(lying[0], above[0], u) + up * 0.25 * sin(pi * u)
        return mid, unit(lerp(lying[1], above[1], u))
    if t < T_SP1_IN:
        u = ease(T_SP1_UP, T_SP1_IN, t)
        return lerp(above[0], inside[0], u * u), above[1]
    c = glass1_center(t)
    return c + V(0.02, 0.05, -0.03), IN_GLASS_DIR


def spoon_grip(state):
    b, d = state
    return b + d * SPOON_GRIP + up * 0.07 * (1 - abs(float(d[1])))   # a lying spoon is held from above


def spoon2(t):
    lying = (SP2_REST, unit(V(1.0, 0.04, -0.1)))
    held = (V(-0.15, 2.35, -0.15), unit(V(0.857, 0.514, 0.0)))  # held out between them (above the kettle), handle towards Leo
    above = (G3_C + V(0.02, 0.8, -0.02), IN_GLASS_DIR)
    if t < T_SP2_GRAB:
        return lying
    if t < T_HANDOFF:
        u = ease(T_SP2_GRAB, T_HANDOFF - 0.1, t)
        return lerp(lying[0], held[0], u) + up * 0.15 * sin(pi * u), unit(lerp(lying[1], held[1], u))
    if t < T_SP2_LET + 0.2:
        return held
    if t < T_SP2_IN:
        u = ease(T_SP2_LET + 0.2, T_SP2_IN - 0.5, t)
        if t < T_SP2_IN - 0.5:
            return lerp(held[0], above[0], u) + up * 0.1 * sin(pi * u), unit(lerp(held[1], above[1], u))
        v = ease(T_SP2_IN - 0.5, T_SP2_IN, t)
        return lerp(above[0], glass3_center(t) + V(0.02, 0.05, -0.03), v * v), IN_GLASS_DIR
    return glass3_center(t) + V(0.02, 0.05, -0.03), IN_GLASS_DIR


def grip_mei_spoon2(t):
    b, d = spoon2(t)
    return b + d * 0.12          # Grandma holds it by the bowl end and offers the handle


def grip_leo_spoon2(t):
    b, d = spoon2(t)
    return b + d * 0.52          # Leo takes the handle (above the rim once it stands in the glass)


def draw_spoon(m, state, glow=0.0):
    b, d = state
    R = act_align(d)
    m.ball(b + d * 0.02, V(0.05, 0.04, 0.032), 48, 0, R)
    n = 6
    for j in range(n):
        a = b + d * (0.06 + (SPOON_L - 0.06) * j / n)
        c = b + d * (0.06 + (SPOON_L - 0.06) * (j + 1) / n)
        k = 46 if glow > (j + 0.5) / n else 48
        m.rod(a, c, 0.014, k, 0, 8)
    m.ball(b + d * SPOON_L, V(0.022, 0.03, 0.016), 46 if glow > 0.95 else 48, 0, R)


def act_align(d):
    from engine.core import align
    return align(d)


# ------------------------------------------------------------------------------------------------ glasses
def glass1_center(t):
    if t < T_TOAST_GRAB:
        return G1_C
    toast = V(-0.07, 2.25, 0.02)
    mouth = head_est(t, MEI, MEI_AT, mei_yaw(t)) + V(0.05, -0.62, 0.62)
    return keyed([(T_TOAST_GRAB, G1_C), (T_TOAST_GRAB + 0.5, G1_C + V(0, 0.12, 0)), (T_CLINK, toast), (T_CLINK + 0.45, toast),
                  (T_FINAL_SIP, mouth)], t)


def glass3_center(t):
    if t < T_SIP_GRAB:
        return G3_C
    mouth = head_est(t, LEO, LEO_AT, leo_yaw2(t)) + V(-0.05, -0.62, 0.62)
    toast = V(0.24, 2.25, 0.02)
    return keyed([(T_SIP_GRAB, G3_C), (T_SIP_GRAB + 0.4, G3_C + V(0, 0.15, 0)), (T_SIP + 0.2, mouth), (T_SIP + 0.9, mouth),
                  (T_CLINK, toast), (T_CLINK + 0.45, toast), (T_FINAL_SIP, mouth)], t)


def glass2_center(t):
    if t < T_SHELF:
        return G2_SHELF
    if t < T_W2S:
        A = WALK_OUT
        o, _, _, _ = A.state(t)
        carry = o + rot(A.yaw) @ V(0.22, 2.0, 0.55)      # in his right hand, in front of him
        return keyed([(T_SHELF, G2_SHELF), (T_SHELF + 0.5, G2_SHELF + V(0, 0.08, 0.15)), (T_W2S - 0.05, carry)], t)
    if t < T_G2_DOWN:
        o, _, _, _ = WALK_BACK.state(t)
        carry = o + V(0.22, 2.0, 0.55)
        if t < T_W2A:
            return carry
        o2, _, _, _ = WALK_BACK.state(T_W2A)
        return keyed([(T_W2A, o2 + V(0.22, 2.0, 0.55)), (T_G2_DOWN - 0.1, G2_ON + V(0, 0.06, 0)), (T_G2_DOWN, G2_ON)], t)
    return G2_ON


def grip_g2(t):
    c = glass2_center(t)
    if t < T_W2S:
        return c + rot(pi) @ V(0.0, 0.2, -0.2) + V(0, 0, 0)     # facing the shelf: the side towards him (+z)
    return c + V(0.19, 0.2, 0.06)                               # walking back / setting down: the front-right side (seen)


def grip_g1(t):
    return glass1_center(t) + V(-0.12, 0.2, 0.17)


def grip_g3(t):
    return glass3_center(t) + V(0.12, 0.2, 0.17)


def draw_glass(m, c, level, warm=0.0, crack=0.0, broken=False, cam_dir=V(0, 0, 1), tea_drop=0.0):
    """a tea glass: lower part to `level` tea-coloured (tea seen through the glass), upper part pale glass, a rim, the
    tea surface; warm 0..1 tints it warm band by band from the bottom; crack 0..1 grows dark crack lines on the side
    facing cam_dir; broken: only the back half stands (front gone in shards)"""
    n = 26
    ang = 2 * pi
    R = np.eye(3)
    if broken:
        ang = pi
        phi = atan2(cam_dir[0], cam_dir[2])          # the camera-facing half is gone: keep the opposite half
        R = rot(phi + pi / 2)
    lvl = max(0.0, level - tea_drop)

    def section(y0, y1, k, cvar=0.0):
        if y1 - y0 < 1e-3:
            return
        ys = [y0, y1]
        q = lathe([glass_r(y) for y in ys], ys, n, ang)
        m.add(q @ R.T + c, k, cvar, closed=not broken)

    bands = 4
    y = 0.0
    if lvl > 0.005:
        section(0.0, lvl, 58, 0.0)
        y = lvl
    top = GH
    for j in range(bands):
        a, b = max(y, top * j / bands), top * (j + 1) / bands
        if b <= a:
            continue
        hot = warm > (j + 0.5) / bands
        section(a, b, 47 if hot else 69, 0.95 if hot else 0.0)
    rim = lathe([GR1 + 0.006, GR1 + 0.006], [GH - 0.022, GH], n, ang)
    m.add(rim @ R.T + c, 73, 0, closed=not broken)
    base = lathe([0.001, GR0 + 0.004, GR0 + 0.004], [0.0, 0.0, 0.03], n, ang)
    m.add(base @ R.T + c, 69, 0, closed=not broken)
    if lvl > 0.01 and not broken:
        disc = lathe([0.001, glass_r(lvl) - 0.006], [lvl, lvl + 0.001], n)
        m.add(disc + c, 58, 0)
    if crack > 0:
        phi = atan2(cam_dir[0], cam_dir[2])
        rng = np.random.default_rng(5)
        for line, (a0, y0f, frac) in enumerate([(0.0, 0.99, 1.0), (0.05, 0.62, 0.45), (-0.02, 0.35, 0.4)]):
            pts = []
            steps = 9 if line == 0 else 4
            y0 = (GH - 0.025) * y0f
            aa = phi + a0
            for s in range(steps + 1):
                yy = y0 - (GH - 0.06) * frac * s / steps
                aa += rng.uniform(0.05, 0.13) * (1 if (s + line) % 2 else -1) + (0.07 if line == 1 else -0.06 if line == 2 else 0.0)
                rr = glass_r(yy) + 0.006
                pts.append(c + V(rr * sin(aa), yy, rr * cos(aa)))
            shown = crack * len(pts)
            for s in range(len(pts) - 1):
                if s + 1 > shown:
                    break
                m.rod(pts[s], pts[s + 1], 0.0085, 35, 0, 6)
                m.ball(pts[s + 1], 0.0085, 35, 0, n=6, m=5)


# ------------------------------------------------------------------------------------------------ kettle
def rest_pose(r):
    x, z, yaw = r
    return V(x, TOP, z) + rot(yaw) @ KG, yaw, 0.0


def kettle_R(yaw, tilt_):
    return roll(-tilt_ * cos(yaw)) @ rot(yaw)


def pour_pose(target_tip, yaw, tilt_):
    R = kettle_R(yaw, tilt_)
    return target_tip - R @ (KTIP - KG), yaw, tilt_


PA = rest_pose(REST_A)
PC = rest_pose(REST_C)
POUR1 = pour_pose(G1_C + V(0.07, GH + 0.17, 0.0), pi, 0.45)
POUR1b = pour_pose(G1_C + V(0.07, GH + 0.14, 0.0), pi, 0.55)
POUR2 = pour_pose(G2_ON + V(-0.02, GH + 0.2, 0.0), 0.0, 0.6)
POUR3 = pour_pose(G3_C + V(-0.04, GH + 0.16, 0.05), 0.0, 0.42)
POUR3b = pour_pose(G3_C + V(-0.04, GH + 0.14, 0.05), 0.0, 0.5)


def mid_pose(a, b, lift=0.35):
    return (a[0] + b[0]) / 2 + up * lift, (a[1] + b[1]) / 2, 0.0


JERK = (POUR2[0] + V(-0.1, 0.3, -0.2), 0.0, 0.0)
KETTLE_KEYS = [
    (T_K1_GRAB, PA), (T_K1_GRAB + 0.5, (PA[0] + up * 0.3, pi, 0.0)), (T_K1_POUR0, POUR1), (T_K1_POUR1, POUR1b),
    (T_K1_POUR1 + 0.6, (PA[0] + up * 0.3, pi, 0.0)), (T_K1_DOWN, PA),
    (T_K2_GRAB, PA), (T_K2_GRAB + 0.45, (PA[0] + up * 0.35, pi, 0.0)), (T_K2_POUR0 - 0.1, mid_pose(PA, POUR2, 0.4)),
    (T_K2_POUR0 + 0.25, POUR2), (T_CRACK, POUR2), (T_CRACK + 0.3, JERK), (T_K2_DOWN - 0.6, (PC[0] + up * 0.3, 0.0, 0.0)), (T_K2_DOWN, PC),
    (T_K3_GRAB, PC), (T_K3_GRAB + 0.45, (PC[0] + up * 0.3, 0.0, 0.0)), (T_K3_POUR0 + 0.2, POUR3), (T_K3_POUR1, POUR3b),
    (T_K3_POUR1 + 0.5, (PC[0] + up * 0.3, 0.0, 0.0)), (T_K3_DOWN, PC)]


def kettle_state(t):
    ks = KETTLE_KEYS
    if t <= ks[0][0]:
        return ks[0][1]
    for (t0, a), (t1, b) in zip(ks, ks[1:]):
        if t <= t1:
            u = ease(t0, t1, t)
            ya = a[1] + (((b[1] - a[1]) + pi) % (2 * pi) - pi) * u if abs(b[1] - a[1]) < 1e-9 or True else b[1]
            return lerp(a[0], b[0], u), ya, lerp(a[2], b[2], u)
    return ks[-1][1]


def kettle_grip(t):
    return kettle_state(t)[0]


def kettle_tip(t):
    P, yaw, tl = kettle_state(t)
    return P + kettle_R(yaw, tl) @ (KTIP - KG)


def draw_kettle(m, t):
    P, yaw, tl = kettle_state(t)
    R = kettle_R(yaw, tl)
    O = P - R @ KG

    def w(p):
        return O + R @ np.asarray(p, float)
    m.ball(w((0, 0.22, 0)), V(0.25, 0.22, 0.25), 32, 0, R)
    m.ball(w((0, 0.42, 0)), V(0.13, 0.05, 0.13), 32, 0, R)
    m.ball(w((0, 0.48, 0)), 0.045, 35)
    m.rod(w((0.19, 0.17, 0)), w(KTIP), 0.036, 32, 0, 10)
    m.ball(w(KTIP), 0.036, 32, n=8, m=6)
    hp_ = [(-0.2, 0.37, 0), (-0.37, 0.35, 0), (-0.41, 0.24, 0), (-0.38, 0.12, 0), (-0.21, 0.09, 0)]
    for a, b in zip(hp_, hp_[1:]):
        m.rod(w(a), w(b), 0.026, 35, 0, 8)
        m.ball(w(b), 0.026, 35, n=8, m=6)


def pouring(t, a, b):
    """stream factors (top cut, bottom reach) for a pour between a and b"""
    if t < a or t > b + 0.25:
        return None
    s1 = min(1.0, (t - a) / 0.1)
    s0 = max(0.0, (t - b) / 0.25)
    return s0, s1


# ------------------------------------------------------------------------------------------------ tea levels
def level1(t):
    return 0.36 * ease(T_K1_POUR0 + 0.15, T_K1_POUR1, t)


def level2(t):
    return 0.30 * ease(T_K2_POUR0 + 0.2, T_CRACK, t)


def level3(t):
    return 0.36 * ease(T_K3_POUR0 + 0.3, T_K3_POUR1, t)


# ------------------------------------------------------------------------------------------------ the spill
PUD_C = V(0.66, TOP + 0.004, 0.24)
EDGE_Z = 0.655
DRIP_X = [0.58, 0.72, 0.64, 0.79, 0.55, 0.69, 0.75, 0.61, 0.7, 0.66]
DRIP_DT = 0.2
T_FALL = sqrt(2 * (TOP - 0.03) / G)
FLOOR_C = V(0.67, 0.004, 0.86)
SHARDS = dict(n=6, size=0.075, speed=(0.35, 0.8), up_speed=1.1, toward=(0.5, 0, 1.0), spread=1.0, floor=TOP, seed=3)
SHARD_AT = G2_ON + V(0.0, 0.24, 0.08)


def spill(m, t):
    if t < T_BREAK:
        return
    u = ease(T_BREAK, T_BREAK + 1.6, t)
    u = 1 - (1 - u) ** 2
    m.ball(PUD_C, V(0.55 * u + 0.05, 0.012, 0.42 * u + 0.04), 58, 0)
    m.ball(PUD_C + V(-0.18 * u, 0, 0.12 * u), V(0.3 * u + 0.02, 0.011, 0.25 * u + 0.02), 58, 0)
    m.ball(PUD_C + V(0.2 * u, 0, -0.08 * u), V(0.28 * u + 0.02, 0.011, 0.2 * u + 0.02), 58, 0)
    act.event(m, "spill", PUD_C + V(0, 0.01, 0.42 * u))
    if t > T_DRIP0 - 0.2:
        w = ease(T_DRIP0 - 0.2, T_DRIP0 + 0.3, t)          # a lip of tea running over the front edge
        m.ball(V(0.66, TOP - 0.03, EDGE_Z + 0.012), V(0.16 * w + 0.01, 0.05 * w + 0.005, 0.02), 58, 0)
    for i, x in enumerate(DRIP_X):
        t0 = T_DRIP0 + i * DRIP_DT
        age = t - t0
        if age < 0:
            continue
        if age < T_FALL:
            y = TOP - 0.03 - 0.5 * G * age * age
            v = G * age
            m.ball(V(x, y, EDGE_Z + 0.03), V(0.028, 0.028 * (1 + min(1.2, 0.08 * v)), 0.028), 58, 0)
            act.event(m, "drip", V(x, y, EDGE_Z + 0.03))
    if t > T_DRIP0 + T_FALL:
        f = ease(T_DRIP0 + T_FALL, T_DRIP0 + T_FALL + DRIP_DT * len(DRIP_X), t)
        m.ball(FLOOR_C, V(0.1 + 0.32 * f, 0.008, 0.08 + 0.22 * f), 58, 0)
        act.event(m, "floor_puddle", FLOOR_C + V(0, 0.01, 0))


# ------------------------------------------------------------------------------------------------ science model
SCI_T0 = LS(11) - 0.2
SCI_T1 = LS(20) - 0.2
SCI_RESET = LS(16) - 0.2


def sci_state(t):
    """what the model shows at t"""
    if t < SCI_RESET:
        return dict(spoon=False, tea=MH * 0.62 * ease(T_HITS, T_HITS + 1.6, t), stream=(T_HITS, T_HITS + 1.6),
                    inner_hot=ease(T_HEATS - 0.1, T_HEATS + 0.3, t), expand=ease(T_EXPANDS - 0.1, T_EXPANDS + 0.6, t),
                    push=t > T_PUSH - 0.1, hold=t > T_HOLDS_ON - 0.1, crack=t >= T_SNAP - 0.5 / 30, even=0.0, beads=0.0, glow=0.0)
    return dict(spoon=True, tea=MH * 0.62 * ease(T_SPLASH, T_SPLASH + 1.8, t), stream=(T_SPLASH, T_SPLASH + 1.8), inner_hot=0.0,
                expand=0.0, push=False, hold=False, crack=False, even=ease(T_EVEN0, T_EVEN1, t),
                beads=ease(T_SOAKS - 0.2, T_SOAKS + 0.3, t), glow=ease(T_SOAKS, T_CARRIES + 1.2, t))


def sci_spoon(t):
    d = unit(V(0.32, 1.0, -0.28))
    b0 = SCI + V(-0.05, PED + 0.22, -0.3)
    top = b0 + up * 4.0
    u = ease(T_DROP_SCI - 0.1, T_SPOON_SCI, t)
    return lerp(top, b0, u * u), d


def arrow(m, a, b, r, k):
    d = b - a
    L = float(np.linalg.norm(d))
    dn = d / L
    m.rod(a, a + dn * (L - 0.16), r, k, 0, 10)
    q = lathe([r * 2.6, 0.001], [0.0, 0.18], 14)
    from engine.core import align
    m.add(q @ align(dn).T + a + dn * (L - 0.17), k, 0)


def sci_world(m):
    m.box(SCI + V(0, -0.05, 0), V(40, 0.1, 40), 44, 0.15)
    m.box(SCI + V(0, 8, -3.2), V(40, 16, 0.3), 35, 0)
    m.box(SCI + V(0, PED / 2, -0.4), V(3.4, PED, 1.6), 44, 0.8)


def sci_animate(m, t):
    st = sci_state(t)
    C = SCI + V(0, PED, 0)
    n = 30
    # back half of the wall (concave inner face we look into) + the cut faces showing the two layers
    hot_inner = st["inner_hot"] > 0.5
    k_in = 46 if hot_inner else 69
    exp_w = 0.13 * st["expand"]
    bands = 6
    for j in range(bands):
        y0, y1 = MH * j / bands, MH * (j + 1) / bands
        warm = st["even"] > (j + 0.5) / bands
        kin = 47 if warm else k_in
        kout = 47 if warm else 69
        cin = 0.35 if warm else 0.0
        q = lathe([R_IN, R_IN], [y0, y1], n, pi)
        m.add(q @ rot(pi / 2).T + C, kin, cin, closed=False)
        q = lathe([R_OUT, R_OUT], [y0, y1], n, pi)
        m.add(q @ rot(pi / 2).T + C, kout, cin, closed=False)
        for sx in (-1, 1):
            w_in = (R_MID - R_IN) + exp_w
            m.box(C + V(sx * (R_IN + w_in / 2), (y0 + y1) / 2, 0.03), V(w_in, y1 - y0, 0.06), kin, cin)
            cracked = st["crack"] and sx == 1
            if cracked:
                gap = 0.05
                m.box(C + V(sx * (R_MID + (R_OUT - R_MID) / 2) + 0.03, (y0 + y1) / 2, 0.0), V(R_OUT - R_MID, y1 - y0, 0.05), kout, cin,
                      roll(0.04 if j % 2 else -0.04))
            else:
                m.box(C + V(sx * (R_MID + (R_OUT - R_MID) / 2), (y0 + y1) / 2, 0.0), V(R_OUT - R_MID, y1 - y0, 0.05), kout, cin)
    q = lathe([0.001, R_OUT, R_OUT], [0.0, 0.0, 0.18], n, pi)
    m.add(q @ rot(pi / 2).T + C, 69, 0, closed=False)
    m.box(C + V(0, 0.09, 0.0), V(2 * R_OUT, 0.18, 0.05), 69, 0)
    # tea inside (a cut column) and the stream
    if st["tea"] > 0.02:
        q = lathe([R_IN - 0.02, R_IN - 0.02], [0.18, 0.18 + st["tea"]], n, pi)
        m.add(q @ rot(pi / 2).T + C, 58, 0, closed=False)
        m.box(C + V(0, 0.18 + st["tea"] / 2, 0.02), V(2 * (R_IN - 0.02), st["tea"], 0.04), 58, 0)
        m.box(C + V(0, 0.18 + st["tea"], -0.4), V(2 * (R_IN - 0.02), 0.012, 0.8), 58, 0)
    a, b = st["stream"]
    if a <= t <= b + 0.3:
        s0 = max(0.0, (t - b) / 0.3)
        top = C + V(0.25, 6.5, -0.25)
        bot = C + V(0.25, 0.18 + st["tea"], -0.25) if not st["spoon"] else sci_spoon(t)[0] + sci_spoon(t)[1] * 0.9
        fx.stream(m, lerp(top, bot, s0), bot, r=0.11, k=58, n=4)
    # labels for the shock view
    if t < SCI_RESET:
        m.box(C + V(0, MH + 1.05, -0.6), V(2.3, 0.42, 0.06), 50, 0)
        m.box(C + V(0, MH + 0.55, -0.6), V(2.3, 0.42, 0.06), 51, 0)
    if hot_inner:
        act.event(m, "inner", C + V(R_IN + 0.08 + exp_w / 2, MH * 0.5, 0.06))
    if st["push"]:
        for y in (0.7, 1.5, 2.3):
            for sx in (-1, 1):
                arrow(m, C + V(sx * (R_IN + 0.02), y, 0.12), C + V(sx * (R_IN + 0.5), y, 0.12), 0.035, 32)
    if st["hold"]:
        for y in (1.1, 1.9):
            for sx in (-1, 1):
                arrow(m, C + V(sx * (R_OUT + 0.62), y, 0.1), C + V(sx * (R_OUT + 0.04), y, 0.1), 0.035, 35)
    if st["crack"]:
        pts = [C + V(R_MID + 0.02 + 0.08 * (i % 2), MH - 0.2 - i * 0.42, 0.04) for i in range(7)]
        for p, q in zip(pts, pts[1:]):
            m.rod(p, q, 0.02, 35, 0, 6)
        act.event(m, "sci_crack", C + V(R_MID + 0.08, MH * 0.5, 0.05))
        fx.debris(m, t, T_SNAP, C + V(R_OUT + 0.02, MH * 0.55, 0.05), n=5, kind="shard", size=0.12, speed=(0.5, 1.1), up_speed=0.8,
                  toward=(1, 0, 0.4), floor=PED, life=6.0, seed=11)
    if st["spoon"]:
        b0, d = sci_spoon(t)
        R = act_align(d)
        m.ball(b0 + d * 0.15, V(0.32, 0.22, 0.18), 48, 0, R)
        L = 4.0
        n2 = 10
        for j in range(n2):
            pa, pb = b0 + d * (0.3 + (L - 0.3) * j / n2), b0 + d * (0.3 + (L - 0.3) * (j + 1) / n2)
            m.rod(pa, pb, 0.075, 46 if st["glow"] > (j + 0.5) / n2 else 48, 0, 12)
        if st["beads"] > 0:
            for i in range(8):
                ph = ((t - T_SOAKS) * 0.55 + i / 8) % 1.0
                if ph < 0.25:
                    p = lerp(C + V(-0.4 + 0.1 * i, 0.4 + st["tea"] * 0.5, -0.2), b0 + d * 0.15, ph / 0.25)
                else:
                    p = b0 + d * (0.15 + (L - 0.3) * (ph - 0.25) / 0.75)
                m.ball(p + V(0, 0, 0.1), 0.085 * st["beads"], 46)
            act.event(m, "sci_heat", b0 + d * 2.6 + unit(V(-1.1, 1.4, 7.2)) * 0.09)
    if st["even"] > 0:
        act.event(m, "sci_even", C + V(R_MID, MH * 0.25, 0.05))


# ------------------------------------------------------------------------------------------------ kitchen world
def kitchen_world(m):
    m.box(V(0, -0.05, -2), V(30, 0.1, 30), 44, 0.35)
    m.box(V(-2.5, 3.6, -3.3), V(23, 7.2, 0.2), 47, 0.88)        # back wall (x -14 .. 9)
    m.box(V(-14, 3.6, 4), V(0.2, 7.2, 15), 47, 0.84)              # far left wall (its shadow stays in the far corner)
    m.box(V(9, 3.6, 4), V(0.2, 7.2, 15), 47, 0.84)                # right wall
    # back counter, shelf, window, cabinet, clock, fridge, plant, stove
    m.box(V(-1.5, 0.85, -2.75), V(11, 1.7, 0.7), 58, 1)
    m.box(V(-1.5, 1.75, -2.73), V(11.1, 0.1, 0.78), 31, 0)
    m.box(V(-1.5, 2.3, -3.18), V(11, 1.0, 0.03), 53, 0)
    for x in np.arange(-6.5, 4.0, 0.9):
        m.box(V(x + 0.45, 0.85, -2.39), V(0.04, 1.4, 0.02), 44, 0.2)
        m.ball(V(x + 0.3, 1.45, -2.38), 0.04, 48)
    m.box(V(0.9, SHELF_Y - 0.025, -2.92), V(1.5, 0.05, 0.42), 44, 0.6)
    for x in (0.3, 1.5):
        m.box(V(x, SHELF_Y - 0.12, -3.08), V(0.05, 0.2, 0.1), 44, 0.6)
    q = lathe([0.001, GR0, GR0, GR1, GR1 - 0.01, 0.001], [0, 0, 0.03, GH, GH, GH - 0.01], 20)
    m.add(q + V(1.3, SHELF_Y, -2.92), 69, 0)
    for j in range(4):
        m.ball(V(0.42, SHELF_Y + 0.03 + 0.035 * j, -2.9), V(0.17, 0.016, 0.17), 31, 0)
    m.box(V(-2.1, 3.6, -3.17), V(1.9, 2.1, 0.06), 44, 0.6)
    m.box(V(-2.1, 3.6, -3.13), V(1.66, 1.86, 0.03), 71, 0)
    m.box(V(-2.1, 3.6, -3.1), V(0.06, 1.86, 0.03), 44, 0.6)
    m.box(V(-2.1, 3.6, -3.1), V(1.66, 0.06, 0.03), 44, 0.6)
    m.box(V(-2.1, 2.5, -3.0), V(2.1, 0.08, 0.3), 44, 0.6)
    m.box(V(-4.6, 4.0, -2.98), V(1.8, 1.6, 0.6), 58, 1)
    m.ball(V(-3.85, 3.5, -2.66), 0.05, 48)
    m.ball(V(0.0, 4.5, -3.17), V(0.42, 0.42, 0.03), 31, 0)
    m.rod(V(0.0, 4.5, -3.14), V(0.0, 4.78, -3.14), 0.018, 35)
    m.rod(V(0.0, 4.5, -3.14), V(0.18, 4.45, -3.14), 0.018, 35)
    m.box(V(4.6, 2.7, -2.75), V(1.3, 5.4, 0.8), 31, 0)
    m.box(V(4.05, 3.2, -2.33), V(0.05, 0.9, 0.05), 48, 0)
    m.shape(V(-3.4, 1.8, -2.8), [0.001, 0.2, 0.24, 0.24, 0.001], [0, 0, 0.3, 0.4, 0.4], 38)
    for j, (dx, dy, dz, s) in enumerate([(0, 0.65, 0, 0.26), (-0.18, 0.55, 0.05, 0.2), (0.17, 0.6, -0.03, 0.21), (0.05, 0.85, 0.0, 0.18)]):
        m.ball(V(-3.4 + dx, 1.8 + dy, -2.8 + dz), V(s, s * 1.2, s), 23, j * 0.2)
    m.box(V(2.6, 1.82, -2.75), V(1.0, 0.05, 0.6), 35, 0)
    for x in (2.35, 2.85):
        m.shape(V(x, 1.85, -2.75), [0.001, 0.15, 0.15, 0.001], [0, 0, 0.02, 0.02], 45)
    # the island
    m.box(V(0, 0.81, 0.1), V(3.6, 1.62, 1.0), 58, 1)
    m.box(V(0, TOP - 0.05, 0.1), V(3.8, 0.1, 1.12), 44, 0.75)
    for x in (-1.2, -0.4, 0.4, 1.2):
        m.box(V(x, 0.85, 0.605), V(0.7, 1.3, 0.02), 58, 1)
        m.ball(V(x + 0.25, 1.3, 0.63), 0.04, 48)
    # pendant lamp over the island
    m.rod(V(0, 7.2, 0.1), V(0, 5.65, 0.1), 0.015, 35)
    m.shape(V(0, 5.3, 0.1), [0.001, 0.42, 0.36, 0.12, 0.001], [0, 0, 0.2, 0.36, 0.38], 36, 0)
    m.ball(V(0, 5.32, 0.1), 0.12, 46)
    sci_world(m)


def kitchen_animate(m, t):
    # Grandma
    mei_face = "blink" if any(a < t < a + 0.13 for a in (2.9, 9.4, 17.8, 31.2, 98.0, 112.0)) else "smile"
    mei_act = [GRAB_SP1, GRAB_K1, POINT_MEI, GRAB_SP2_MEI, GRAB_TOAST]
    if t < SCI_T0 or t >= SCI_T1:
        look = 0.0
        if T_LEO_SMIRK < t < T_PT_MEI0:
            look = 0.35
        if T_FREEZE < t < T_SP2_GRAB:
            look = 0.4
        h, Hm = MEI_ST.pose(m, t, act=mei_act, turn=look, nod=0.04 * sin(1.7 * t) - 0.1 * ramp(T_K1_POUR0 - 0.3, T_K1_POUR0, t)
                            * (1 - ramp(T_K1_POUR1, T_K1_POUR1 + 0.4, t)), expression=mei_face)
        who, slot = _material(m, MEI, mei_face)
        m.ball(h + Hm @ V(0, 0.27, -0.4), V(0.19, 0.17, 0.17), 17, slot)       # her grey bun
    # Leo
    A = leo_actor(t)
    laugh = ramp(T_LAUGH0 - 0.2, T_LAUGH0 + 0.1, t) * (1 - ramp(LE(9) - 0.1, LE(9) + 0.3, t)) + \
        0.6 * ramp(LS(8) - 0.1, LS(8) + 0.2, t) * (1 - ramp(LE(8) - 0.2, LE(8) + 0.1, t))
    if t < T_LEO_SMIRK:
        face = "smile"
    elif t < LS(8) - 0.1:
        face = "squint"
    elif t < LE(9) + 0.3:
        face = "squint"
    elif T_DOUBT - 0.1 < t < T_W1S:
        face = "squint"
    elif t < T_CRACK:
        face = "determined"
    elif t < T_CRACK + 1.6:
        face = "surprised"
    elif t < T_SP2_GRAB:
        face = "sad"
    elif t < T_K3_DOWN + 1.0:
        face = "determined"
    else:
        face = "smile" if not (T_SIP + 0.1 < t < T_SIP + 0.25) else "blink"
    shake = 0.3 * sin(10 * t) * ramp(T_DOUBT, T_DOUBT + 0.2, t) * (1 - ramp(T_W1S - 0.4, T_W1S - 0.1, t))
    look_l = 0.0
    if t < T_W1S:
        look_l = -0.35 if t > T_LEO_SMIRK else 0.0
    if T_CRACK < t < T_FREEZE + 2.5:
        look_l = 0.0
    nod = 0.06 * sin(19 * t) * laugh - (0.18 if T_CRACK + 0.2 < t < T_SP2_GRAB else 0.0)
    if A is WALK_OUT and t > T_W1A:
        nod += 0.12 * ramp(T_W1A, T_SHELF, t)
    if A in (WALK_BACK, LEO_ST2) and T_W2S < t < T_G2_DOWN + 0.3:
        nod -= 0.12
    if T_K2_POUR0 - 0.3 < t < T_CRACK or T_K3_POUR0 - 0.3 < t < T_K3_POUR1:
        nod -= 0.12
    if T_CRACK + 0.2 < t < T_SP2_GRAB:
        nod -= 0.1
    leo_act = [POINT_LEO, GRAB_EDGE, GRAB_G2, GRAB_K2, GRAB_SP2_LEO, GRAB_K3, GRAB_SIP]
    if t < SCI_T0 or t >= SCI_T1:
        h, Hl = A.pose(m, t, act=leo_act, turn=look_l + shake, nod=nod, expression=face,
                       bob_add=0.035 * abs(sin(14 * t)) * laugh + (0.06 * ramp(T_CRACK, T_CRACK + 0.12, t) * (1 - ramp(T_CRACK + 0.3, T_CRACK + 0.7, t))))
    # props
    if t < SCI_T0 or t >= SCI_T1:
        s1 = spoon1(t)
        draw_spoon(m, s1, glow=ease(T_K1_POUR0 + 0.3, T_K1_POUR1 + 0.8, t) * (1 - ease(LS(7), LS(8), t)))
        act.event(m, "spoon1_top", s1[0] + s1[1] * SPOON_L)
        draw_glass(m, glass1_center(t), level1(t))
        pt = pouring(t, T_K1_POUR0, T_K1_POUR1)
        if pt:
            tip = kettle_tip(t)
            bot = s1[0] + s1[1] * 0.22
            fx.stream(m, lerp(tip, bot, pt[0]), lerp(tip, bot, pt[1]), r=0.022, k=58, sag=0.02)
            act.event(m, "pour1", lerp(tip, bot, 0.5))
        # Leo's cupboard glass
        c2 = glass2_center(t)
        cam_dir = unit(V(1.25, 2.75, 2.7) - (G2_ON + V(0, 0.2, 0)))
        broken = t >= T_BREAK
        draw_glass(m, c2, level2(t), crack=ease(T_CRACK - 2 / 30, T_CRACK, t) if t >= T_CRACK - 2 / 30 else 0.0, broken=broken,
                   cam_dir=cam_dir, tea_drop=0.30 * ease(T_BREAK, T_BREAK + 0.35, t))
        if t >= T_CRACK - 2 / 30:
            act.event(m, "crack", c2 + V(glass_r(0.3) * cam_dir[0], 0.3, glass_r(0.3) * cam_dir[2]))
        pts = fx.debris(m, t, T_BREAK, SHARD_AT, kind="shard", life=60, **SHARDS)
        if pts:
            act.event(m, "shard", pts[0])
        pt = pouring(t, T_K2_POUR0, T_CRACK + 0.05)
        if pt:
            tip = kettle_tip(t)
            bot = c2 + up * (level2(t) + 0.01)
            fx.stream(m, lerp(tip, bot, pt[0]), lerp(tip, bot, pt[1]), r=0.028, k=58, sag=0.01)
        spill(m, t)
        # the fresh glass + spoon 2
        c3 = glass3_center(t)
        draw_glass(m, c3, level3(t), warm=ease(T_HOT + 0.6, T_HOT + 2.2, t))
        s2 = spoon2(t)
        draw_spoon(m, s2, glow=ease(T_K3_POUR0 + 0.4, T_HOT + 0.6, t))
        act.event(m, "glass3", c3 + V(0, 0.25, GR1))
        pt = pouring(t, T_K3_POUR0, T_K3_POUR1)
        if pt:
            tip = kettle_tip(t)
            bot = s2[0] + s2[1] * 0.22
            fx.stream(m, lerp(tip, bot, pt[0]), lerp(tip, bot, pt[1]), r=0.02, k=58, sag=0.02)
        draw_kettle(m, t)
        if T_CLINK - 0.2 < t < T_CLINK + 0.6:
            act.event(m, "clink", (glass1_center(t) + glass3_center(t)) / 2 + up * 0.3)
    else:
        sci_animate(m, t)


def world(m):
    kitchen_world(m)


def animate(m, t):
    kitchen_animate(m, t)


# ------------------------------------------------------------------------------------------------ actions
GRAB_SP1 = act.Grab("mei-spoon", MEI_ST, lambda t: spoon_grip(spoon1(t)), T_SP1_GRAB, snap(T_SP1_IN + 0.1), side=1, reach=0.4)
GRAB_K1 = act.Grab("mei-kettle", MEI_ST, kettle_grip, T_K1_GRAB, T_K1_DOWN, side=1, reach=0.45)
POINT_MEI = act.Point("mei-point", MEI_ST, lambda t: spoon1(t)[0] + spoon1(t)[1] * SPOON_L, T_PT_MEI0, T_PT_MEI1, side=-1, reach=0.75)
GRAB_SP2_MEI = act.Grab("mei-spoon2", MEI_ST, grip_mei_spoon2, T_SP2_GRAB, T_SP2_LET, side=1, reach=0.45)
GRAB_TOAST = act.Grab("mei-toast", MEI_ST, grip_g1, T_TOAST_GRAB, T_GRIP_END, side=-1, reach=0.4)
POINT_LEO = act.Point("leo-point", LEO_ST1, lambda t: spoon1(t)[0] + spoon1(t)[1] * SPOON_L, T_PT_LEO0, T_PT_LEO1, side=-1, reach=0.8)
EDGE_P = V(1.02, TOP + 0.07, -0.42)
GRAB_EDGE = act.Grab("leo-counter", LEO_ST1, EDGE_P, T_HOLD0, T_HOLD1, side=1, reach=0.3)
GRAB_G2 = act.Grab("leo-shelf", None, grip_g2, T_SHELF, T_G2_DOWN, side=1, reach=0.4)
GRAB_K2 = act.Grab("leo-kettle", None, kettle_grip, T_K2_GRAB, T_K2_DOWN, side=-1, reach=0.45)
GRAB_SP2_LEO = act.Grab("leo-spoon2", None, grip_leo_spoon2, T_HANDOFF, T_SP2_IN, side=-1, reach=0.4)
GRAB_K3 = act.Grab("leo-kettle2", None, kettle_grip, T_K3_GRAB, T_K3_DOWN, side=-1, reach=0.45)
GRAB_SIP = act.Grab("leo-sip", None, grip_g3, T_SIP_GRAB, T_GRIP_END, side=1, reach=0.4)
# Leo's grabs belong to whichever of his segments is drawing (stand / walk out / walk back / stand): they match by name
for g in (GRAB_G2, GRAB_K2, GRAB_SP2_LEO, GRAB_K3, GRAB_SIP, POINT_LEO, GRAB_EDGE):
    g.who_name = "leo"


def _hand_by_name(self, t, actor, o, _orig=act.Grab.hand):
    if getattr(self, "who_name", None) and getattr(actor, "who", None) == self.who_name:
        real = self.actor
        self.actor = actor
        try:
            return _orig(self, t, actor, o)
        finally:
            self.actor = real
    return _orig(self, t, actor, o)


def _point_by_name(self, t, actor, o, _orig=act.Point.hand):
    if getattr(self, "who_name", None) and getattr(actor, "who", None) == self.who_name:
        real = self.actor
        self.actor = actor
        try:
            return _orig(self, t, actor, o)
        finally:
            self.actor = real
    return _orig(self, t, actor, o)


act.Grab.hand = _hand_by_name
act.Point.hand = _point_by_name


class _LeoRef:
    """stands in for Leo in the action specs (who = 'leo'); his body is a sequence of Stand / Walk segments"""
    who = "leo"


for g in (GRAB_G2, GRAB_K2, GRAB_SP2_LEO, GRAB_K3, GRAB_SIP):
    g.actor = _LeoRef()

# ------------------------------------------------------------------------------------------------ shots
def K(t, eye, aim, fov, bank=0):
    return (t, eye, aim, fov, bank)


def static(name, t0, eye, aim, fov, light="noon", center=(0, 0, -0.5), ext=8.0):
    return Shot(name, t0, [K(t0, eye, aim, fov), K(t0 + 40.0, eye, aim, fov)], light=light, shadow=(center, ext), sd=0.2)


CUTS = dict(
    hook=0.0, spoon=LS(2) - 0.2, pour=LS(4) - 0.2, leo=LS(7) - 0.2, mock=LS(8) - 0.2, smile=LS(10) - 0.2,
    sci_shock=SCI_T0, sci_snap=LS(14) - 0.2, sci_spoon=SCI_RESET, sci_even=LS(18) - 0.2, doubt=SCI_T1, cupboard=T_W1S,
    setdown=T_W2S, pour2=LS(23) - 0.2, crack=T_CRACK - 0.5, spill=LS(26) - 0.2, freeze=LS(27) - 0.2, hand=LS(28) - 0.2,
    retry=LS(29) - 0.2, holds=LW(31, "glass") - 0.2, payoff=LS(33) - 0.2)
SC = (0.0, 0.0, 80.0)
shots = [
    static("hook", CUTS["hook"], (-0.35, 3.15, 5.4), (-0.7, 2.25, -0.3), 44),
    static("spoon", CUTS["spoon"], (-0.45, 2.85, 2.9), (-0.95, 2.4, -0.3), 44),
    static("pour", CUTS["pour"], (0.85, 2.95, 3.3), (-0.62, 2.35, -0.3), 44),
    static("leo", CUTS["leo"], (-0.15, 2.9, 3.9), (0.8, 2.5, -0.8), 42),
    static("mock", CUTS["mock"], (0.0, 3.2, 6.7), (0.0, 2.3, -0.5), 44),
    static("smile", CUTS["smile"], (-0.35, 2.9, 3.0), (-0.9, 2.55, -0.8), 40),
    static("sci_shock", CUTS["sci_shock"], (0.0, 2.6, 87.6), (0.0, 2.15, 80.0), 46, center=SC, ext=6.0),
    static("sci_snap", CUTS["sci_snap"], (2.4, 2.9, 87.0), (0.5, 2.3, 80.0), 44, center=SC, ext=6.0),
    static("sci_spoon", CUTS["sci_spoon"], (-1.1, 3.6, 87.2), (0.0, 2.2, 80.0), 46, center=SC, ext=6.0),
    static("sci_even", CUTS["sci_even"], (1.6, 2.5, 86.6), (0.2, 2.0, 80.0), 44, center=SC, ext=6.0),
    static("doubt", CUTS["doubt"], (1.45, 2.9, 3.7), (0.85, 2.55, -0.9), 40),
    Shot("cupboard", CUTS["cupboard"], [K(T_W1S, (7.4, 3.4, -0.3), (0.9, 2.2, -1.5), 50), K(T_W1A + 0.2, (7.4, 3.4, -0.3), (0.9, 2.3, -2.1), 50),
                                         K(T_W2S + 40, (7.4, 3.4, -0.3), (0.9, 2.3, -2.1), 50)], light="noon", shadow=((0, 0, -1.5), 8.0), sd=0.25),
    Shot("setdown", CUTS["setdown"], [K(T_W2S, (0.65, 3.0, 4.5), (0.8, 2.35, -1.6), 44), K(T_W2A, (0.65, 3.0, 4.5), (0.75, 2.35, -0.9), 44),
                                       K(T_W2A + 40, (0.65, 3.0, 4.5), (0.75, 2.35, -0.9), 44)], light="noon", shadow=((0, 0, -0.5), 8.0), sd=0.25),
    static("pour2", CUTS["pour2"], (1.35, 2.95, 3.4), (0.42, 2.4, -0.3), 44),
    static("crack", CUTS["crack"], (1.25, 2.75, 2.7), (0.62, 2.25, 0.0), 44),
    static("spill", CUTS["spill"], (2.25, 2.0, 3.1), (0.68, 1.0, 0.65), 46),   # edit: aimed higher + tighter so the puddle on the counter and the drips read larger
    static("freeze", CUTS["freeze"], (0.55, 2.95, 3.6), (0.45, 2.45, -0.6), 44),
    static("hand", CUTS["hand"], (0.0, 3.05, 5.3), (0.0, 2.4, -0.4), 44),
    static("retry", CUTS["retry"], (1.0, 3.0, 4.2), (0.55, 2.35, -0.2), 44),
    static("holds", CUTS["holds"], (1.6, 2.5, 2.05), (1.15, 2.05, 0.05), 42),
    static("payoff", CUTS["payoff"], (0.0, 3.15, 6.1), (0.0, 2.45, -0.4), 48),
]

# ------------------------------------------------------------------------------------------------ sounds at action times
SFX = []


def sfx(t, kind, level, action, dur=None, pan=0.0):
    t = snap(t)
    SFX.append(dict(t=t, at=t, kind=kind, level=level, action=action, **({"dur": round(dur, 3)} if dur else {}), pan=pan))


sfx(T_SP1_GRAB, "spoon_set", -18, "mei-spoon pickup", pan=-0.3)
sfx(T_SP1_IN, "clink_glass", -9, "spoon-in-glass", pan=-0.3)
sfx(T_K1_GRAB + 0.1, "kettle_lift", -16, "mei-kettle lift", pan=-0.2)
sfx(T_K1_POUR0, "pour", -15, "mei-pour", dur=T_K1_POUR1 - T_K1_POUR0 + 0.2, pan=-0.3)
sfx(T_K1_POUR0, "hiss", -24, "mei-pour steam", dur=2.0, pan=-0.3)
sfx(T_K1_DOWN, "kettle_set", -14, "mei-kettle set down", pan=-0.2)
sfx(LS(8) - 0.05, "laugh", -14, "leo-point laugh", pan=0.3)
sfx(T_LAUGH0, "laugh", -12, "leo laughs", pan=0.3)
sfx(T_LAUGH0 + 0.9, "laugh", -13, "leo laughs", pan=0.3)
sfx(T_HOLD0, "glass_set", -20, "leo-counter grab", pan=0.3)
sfx(T_HITS, "pour", -14, "sci pour", dur=1.7)
sfx(T_SNAP, "glass_crack", -8, "sci-crack")
sfx(T_SPOON_SCI, "clink_glass", -10, "sci spoon lands")
sfx(T_SPLASH, "pour", -14, "sci pour 2", dur=1.9)
for k, ts in enumerate(WALK_OUT.step_times()):
    sfx(ts, "kitchen_step", -15, f"leo-walk-out step {k + 1}", pan=0.4)
sfx(T_SHELF, "cupboard", -16, "leo-shelf grab", pan=0.4)
for k, ts in enumerate(WALK_BACK.step_times()):
    sfx(ts, "kitchen_step", -15, f"leo-walk-back step {k + 1}", pan=0.3)
sfx(T_G2_DOWN, "glass_set", -12, "leo-shelf set down", pan=0.3)
sfx(T_K2_GRAB + 0.1, "kettle_lift", -15, "leo-kettle lift", pan=0.2)
sfx(T_K2_POUR0 + 0.1, "pour", -12, "leo pours", dur=T_CRACK - T_K2_POUR0, pan=0.2)
sfx(T_K2_POUR0 + 0.1, "hiss", -20, "leo pour steam", dur=1.5, pan=0.2)
sfx(T_CRACK, "glass_crack", 1, "g2-crack", pan=0.2)
for k, tl in enumerate(fx.landings(T_BREAK, SHARD_AT, **SHARDS)):
    sfx(tl, "shard", -14, f"g2 shard {k + 1} lands", pan=0.2)
sfx(T_BREAK + 0.05, "spill", -5, "g2-spill", dur=1.6, pan=0.2)
sfx(T_CRACK + 0.15, "gasp", -12, "leo gasps", pan=0.2)
for i in range(len(DRIP_X)):
    sfx(T_DRIP0 + i * DRIP_DT + T_FALL, "drip", -15, f"drip {i + 1} hits the floor", pan=0.2)
sfx(T_K2_DOWN, "kettle_set", -14, "leo-kettle set down", pan=0.1)
sfx(T_SP2_GRAB, "spoon_set", -18, "mei-spoon2 pickup", pan=-0.2)
sfx(T_SP2_IN, "clink_glass", -9, "spoon 2 into glass 3", pan=0.3)
sfx(T_K3_GRAB + 0.1, "kettle_lift", -16, "leo-kettle2 lift", pan=0.1)
sfx(T_K3_POUR0 + 0.2, "pour", -16, "leo pours slowly", dur=T_K3_POUR1 - T_K3_POUR0, pan=0.3)
sfx(T_K3_POUR0 + 0.2, "hiss", -24, "slow pour steam", dur=2.0, pan=0.3)
sfx(T_K3_DOWN, "kettle_set", -14, "leo-kettle2 set down", pan=0.1)
sfx(T_CLINK, "clink_glass", -7, "clink")

# ------------------------------------------------------------------------------------------------ scene
scene = Scene(length=END, shots=shots, world=world, animate=animate, cast=(MEI, LEO), cues=(),
              signs=("", "HOT INSIDE", "COLD OUTSIDE"))
scene.stiick_sfx = SFX
EV = lambda id, t, r, name: act.Event(id, t, radius=r, name=name)  # noqa: E731
scene.stiick_actions = [
    GRAB_SP1, EV("spoon-in-glass", T_SP1_IN + 0.3, 0.06, "spoon1_top"), GRAB_K1, EV("mei-pour", LW(4, "spoon"), 0.06, "pour1"),
    POINT_LEO, GRAB_EDGE, POINT_MEI,
    EV("sci-inner-hot", T_EXPANDS + 0.4, 0.2, "inner"), EV("sci-crack", T_SNAP + 0.1, 0.2, "sci_crack"),
    EV("sci-spoon-heat", T_CARRIES + 0.2, 0.3, "sci_heat"), EV("sci-even", T_EVEN1, 0.2, "sci_even"),
    WALK_OUT, GRAB_G2, WALK_BACK, GRAB_K2,
    EV("g2-crack", T_CRACK, 0.05, "crack"), EV("g2-shards", T_CRACK + 0.3, 0.1, "shard"), EV("g2-spill", LW(26, "counter"), 0.08, "spill"),
    EV("drip-floor", T_DRIP0 + T_FALL + 0.6, 0.12, "floor_puddle"),
    GRAB_SP2_MEI, GRAB_SP2_LEO, GRAB_K3, EV("g3-holds", LW(31, "holds"), 0.08, "glass3"), GRAB_SIP, GRAB_TOAST,
    EV("clink", T_CLINK, 0.12, "clink")]
