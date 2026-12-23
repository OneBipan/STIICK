"""The egg that spins back: a ~2 minute STIICK one-take short on the STIICK acting kit (stiick_acting) and the
nocodehack/animation-engine API (Apache-2.0), house style H, dynamic-camera branch.

Arjun sprints home with a box of eggs (six boiled, six raw, mixed up). Papa's guess (shake them) fails, Priya's (crack
one) makes a mess. Nani spins them: a boiled egg stops dead under a finger; a raw one, stopped and released, starts
spinning again by itself, because the liquid inside keeps swirling and drags the shell back (inertia). Cutaways show
both insides. Papa tries it, Arjun sorts the rest, hands Nani the last boiled egg and walks back down the path.
Sources: project.json "facts" (Exploratorium, IOPSpark, Science World).

One continuous camera (stiick_onetake), outside -> through the front door -> the kitchen -> back out and up to the
opening view. Every time comes from the narration (stiick_actions.Script); the storyboard (storyboard.json) sets each
beat's emotions; action_check measures walks, gestures, both hand-offs, events and the faces.
Units: 1 ~ 0.5 m; the table top is y = TOP; the house is x -8..8, z -9..4 (front door at z = 4, x 0..2.4).
"""
import sys
from math import atan2, cos, pi, sin, sqrt
from pathlib import Path

import numpy as np

from engine.camera import Shot
from engine.core import V, ease, lathe, lerp, roll, rot, tilt, unit, up
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stiick_actions as act  # noqa: E402
import stiick_acting as A  # noqa: E402
import stiick_onetake as OT  # noqa: E402
import stiick_storyboard as SB  # noqa: E402

S = act.Script(HERE)
WORDS = S.words
snap = act.snap


def LW(line, w=None, nth=1, end=False):
    return S.lw(line, w, nth, end)


def LS(n):
    return S.lw(n)


def LE(n):
    return S.lw(n, end=True)


END = round((float(WORDS[-1]["e"]) + 1.6) * 30) / 30
BEATS = SB.beats(HERE, S, END)
C = A.color

# ------------------------------------------------------------------------------------------------ palette (set + props)
for n, h, *e in (("grass", "#86b35e"), ("grass_sh", "#62893f"), ("path", "#cfc6b6"), ("path_sh", "#a8a091"), ("stone", "#b9b0a1"),
                 ("plaster", "#ece3d3"), ("plaster_dk", "#d8ccb8"), ("trim", "#fbfaf7"), ("roof", "#b4553d"), ("roof_dk", "#8e3f2d"),
                 ("chimney", "#a98f7a"), ("wall_in", "#f1ede5"), ("wall_in2", "#e3ece9"), ("ceiling", "#f8f7f3"), ("floor", "#c99d6e"),
                 ("floor_sh", "#a88158"), ("base", "#d9d2c6"), ("counter", "#e9e6df"), ("worktop", "#7f8d99"), ("cab", "#9fb7b0"),
                 ("fridge", "#e4e8ec"), ("stove", "#50545c"), ("steel", "#b8bec6"), ("table", "#b47c4e"), ("table_dk", "#8f5f39"),
                 ("chair", "#c58f5d"), ("door", "#8a5835"), ("handle", "#d6b25a"), ("glass", "#cfe4f2", True), ("lamp", "#f0d98a"),
                 ("lamp_in", "#fff6d8", True), ("pot", "#c46a4b"), ("leaf", "#5f9b4f"), ("leaf2", "#7cb35f"), ("bark", "#7a5a3e"),
                 ("fence", "#e9e2d4"), ("mailbox", "#4f7fb4"), ("picture", "#7a9cc4"), ("frame_w", "#6b4a33"), ("rug", "#7d93b5"),
                 ("egg", "#f6ecdb"), ("egg_mark", "#9b6b48"), ("yolk", "#f4b534"), ("white", "#fbf8ee"), ("carton", "#cdb994"),
                 ("carton_dk", "#b29d76"), ("bowl", "#6e9fc7"), ("bowl_in", "#e8f0f6"), ("plate", "#fbfbf9"), ("paper", "#ecebe5"),
                 ("paper_ink", "#80858c"), ("arrow", "#e4573f"), ("goo", "#f7e3a0"), ("jar", "#d8c08a"),
                 ("shell_rim", "#c99a6a"), ("shell_in", "#f1e4cf"), ("yolk_set", "#f2cc55"), ("white_raw", "#f3efdc"), ("yolk_ring", "#a9ad7c")):
    C(n, h, bool(e and e[0]))
K = A.K

# ------------------------------------------------------------------------------------------------ cast
ARJ = A.Look("Arjun", skin="#c98d62", top="#f08a2c", bottom="#3d5a8a", hair="#22160f", shoes="#e9e9ec", scale=0.8, head=1.12,
             hair_style="curly", outfit="tshirt", trim="#ffffff", seed=1)
PRI = A.Look("Priya", skin="#c48a60", top="#2f9a94", bottom="#e9e2d2", hair="#1c120d", shoes="#9b4f67", scale=0.95, head=1.02,
             hair_style="braid", outfit="kurta", trim="#f2c14e", scarf="#f3b2b8", lashes=True, earrings=True, ratio=0.96, lips="#b2475a", seed=2)
PAPA = A.Look("Papa", skin="#b57c55", top="#4f79b5", bottom="#3b3f4a", hair="#1d1612", shoes="#3a2e2a", scale=1.05, hair_style="short",
              outfit="shirt", trim="#e9eef5", mustache=True, ratio=1.04, w=0.38, seed=3)
NANI = A.Look("Nani", skin="#bd8762", top="#e7c46a", bottom="#8e2a3c", hair="#d3d0ca", shoes="#7a5c4a", scale=0.92, hunch=0.11,
              hair_style="bun", outfit="sari", trim="#e2b440", glasses=True, lashes=True, bindi=True, earrings=True, wrinkles=True,
              brow_color="#d6d6d6", ratio=0.98, lips="#94404f", seed=4)
CAST = (ARJ, PRI, PAPA, NANI)


def ground_shadow(o):
    x, z = float(o[0]), float(o[2])
    if -8 < x < 8 and -9 < z < 4:
        return K("floor_sh")
    if -13.4 < x <= -8 and -1.5 < z < 2.0:
        return K("floor_sh")
    if abs(x - 1.2) < 1.3 and z >= 4:
        return K("path_sh")
    return K("grass_sh")


for L_ in CAST:
    L_.shadow_fn = ground_shadow

# ------------------------------------------------------------------------------------------------ layout
TOP = 1.75
TABLE = dict(x0=-2.0, x1=2.0, z0=-4.1, z1=-0.5)
A0 = V(0.9, 0, 0.0)            # Arjun at the table front (faces -z)
P0 = V(2.55, 0, -0.85)         # Papa at the right side (faces -x)
PR0 = V(0.2, 0, -4.85)         # Priya at the far end (faces +z)
N0 = V(-0.9, 0, 0.25)          # Nani after she comes in (faces +x, then -z)
EGG_L, EGG_R = 0.2, 0.07
EY = TOP + EGG_R               # a lying egg's centre height
BOX = V(0.15, TOP, -0.9)       # the egg carton on the table (its base centre)
BOX_SZ = V(0.72, 0.12, 0.32)
BOWL = V(1.3, TOP, -0.8)
PLATE = V(0.74, TOP, -0.82)
E1 = V(-0.85, EY, -0.72)
E2 = V(-0.33, EY, -0.64)
E3 = V(-1.3, EY, -0.78)
EP = V(1.8, EY, -0.72)
MID = V(0.0, 2.12, 0.15)       # where the two hand-offs happen (between Arjun and Nani)

# ------------------------------------------------------------------------------------------------ times
T_ARR = LW(4, "Papa") + 0.15
YAW_N = atan2(N0[0] - A0[0], N0[2] - A0[2]) % (2 * pi)          # Arjun facing Nani
T_SET0 = T_ARR + 0.45
T_LIFT = LS(9) + 0.25
T_H = LW(10, "takes") + 0.1
T_NTURN = LW(11, "Just") - 0.25
T_PUT = T_NTURN + 1.0
T_LAY1, T_SPIN1, T_STOP1 = LW(12, "side"), LW(12, "spin"), LW(14, "touches") + 0.15
T_LAY2, T_SPIN2, T_STOP2, T_REL2, T_RE2 = LS(15) + 0.35, LW(15, "spins"), LW(16, "stops"), LW(16, "lets"), LW(17, "starts")
T_CRACK = LW(8, "cracks") + 0.12
T_EH = LW(28, "Nani") - 0.05
T_OUT_PICK = LS(30) + 0.15

# ------------------------------------------------------------------------------------------------ actors
RUN = act.Walk("arjun-run", ARJ, V(0.9, 0, 36.0), A0, -1.2, T_ARR, stride=1.3, brake=0.7, settle=0.3, lift=0.16, who="arjun")
ARJ_T1 = act.Turn("arjun-turn1", ARJ, A0, pi, YAW_N, T_LIFT - 0.1, T_LIFT + 0.75, who="arjun")
ARJ_T2 = act.Turn("arjun-turn2", ARJ, A0, YAW_N, pi, LE(11) - 0.2, LE(11) + 0.5, who="arjun")
ARJ_T3 = act.Turn("arjun-turn3", ARJ, A0, pi, YAW_N, LS(28) + 0.05, LS(28) + 0.7, who="arjun")
ARJ_T4 = act.Turn("arjun-turn4", ARJ, A0, YAW_N, pi, LS(29) + 0.2, LS(29) + 0.8, who="arjun")
T_OUT_TURN = T_OUT_PICK + 0.55
ARJ_T5 = act.Turn("arjun-turn5", ARJ, A0, pi, 2 * pi, T_OUT_TURN, T_OUT_TURN + 1.0, who="arjun")
OUT = act.Walk("arjun-out", ARJ, A0, V(0.9, 0, 30.0), T_OUT_TURN + 1.1, T_OUT_TURN + 1.1 + 22.0, stride=0.62, who="arjun")
ARJUN = act.Seq("arjun", ARJ, [(-1e9, RUN), (ARJ_T1.t0, ARJ_T1), (ARJ_T2.t0, ARJ_T2), (ARJ_T3.t0, ARJ_T3), (ARJ_T4.t0, ARJ_T4),
                               (ARJ_T5.t0, ARJ_T5), (OUT.t_start, OUT)])

# she comes through the side door ON "Then Nani walks in" (the camera whips to the door then): starts just inside the
# hallway 1.3 s before the line, a brisk walk (~1.1 m/s), so she is in the doorway when the camera gets there
N_IN = act.Walk("nani-in", NANI, V(-9.4, 0, 0.25), N0, LS(10) - 1.3, T_H - 0.25, stride=0.95, brake=0.6, settle=0.35, lift=0.07, who="nani")
N_T1 = act.Turn("nani-turn1", NANI, N0, pi / 2, pi, T_NTURN, T_NTURN + 0.8, who="nani")
YAW_NA = atan2(A0[0] - N0[0], A0[2] - N0[2])
N_T2 = act.Turn("nani-turn2", NANI, N0, pi, YAW_NA, LS(28) + 0.05, LS(28) + 0.7, who="nani")
N_T3 = act.Turn("nani-turn3", NANI, N0, YAW_NA, pi, T_EH + 0.35, T_EH + 1.0, who="nani")
NANI_A = act.Seq("nani", NANI, [(-1e9, N_IN), (N_T1.t0, N_T1), (N_T2.t0, N_T2), (N_T3.t0, N_T3)])

PAPA_A = act.Seq("papa", PAPA, [(-1e9, act.Stand("papa-stand", PAPA, P0, -pi / 2, who="papa"))])
PRIYA_A = act.Seq("priya", PRI, [(-1e9, act.Stand("priya-stand", PRI, PR0, 0.0, who="priya"))])


def frame_pt(actor, t, x, y, z):
    """a point in the actor's body frame (scaled), for props carried against the body"""
    o, feet, g, p = actor.state(t)
    hip, Aa, B = actor.spec.frame(t, o, actor.body_yaw(t), actor.stand_lean)
    return hip + B @ (V(x, y, z) * actor.spec.scale)


# ------------------------------------------------------------------------------------------------ gestures
G = A.Gesture
ear_p = lambda actor, g: (lambda t: g.point(t, actor, actor.state(t)[0]))  # noqa: E731
GEST = [
    G("papa-palm", PAPA_A, "palm_up", LW(5, "Easy") - 0.1, LE(5) + 0.15, side=1, ramp=0.3),
    G("arjun-ear", ARJUN, "ear", LW(6, "shakes"), LW(6, "Nothing", end=True), side=-1, ramp=0.25),
    G("arjun-ear2", ARJUN, "ear", LW(6, "shakes", 2), LW(6, "nothing", 2, end=True), side=-1, ramp=0.25),
    G("priya-hips", PRIYA_A, "hips", LS(7) + 0.05, LE(7) + 0.7, side=1, ramp=0.35),
    G("priya-hips-l", PRIYA_A, "hips", LS(7) + 0.05, LE(7) + 0.7, side=-1, ramp=0.35),
    G("nani-glasses", NANI_A, "glasses_push", LW(10, "pushes") - 0.1, LW(10, "glasses", end=True) + 0.1, side=1, ramp=0.25),
    G("nani-waveoff", NANI_A, "wave_off", LW(11, "No"), LW(11, "cracking", end=True), side=1, ramp=0.22),
    G("nani-stop1", NANI_A, "finger_tap", T_STOP1, LE(14) + 0.1, side=1, ramp=0.2, target=lambda t: E1 + up * (EGG_R + 0.06), amp=0.0),
    G("nani-stop2", NANI_A, "finger_tap", T_STOP2, T_REL2, side=1, ramp=0.2, target=lambda t: E2 + up * (EGG_R + 0.06), amp=0.0),
    G("priya-clutch", PRIYA_A, "clutch_head", LW(18, "Wait") - 0.1, LE(18) + 0.5, side=1, ramp=0.25),
    G("priya-clutch-l", PRIYA_A, "clutch_head", LW(18, "Wait") - 0.1, LE(18) + 0.5, side=-1, ramp=0.25),
    G("nani-explain", NANI_A, "palm_up", LW(19, "Here") - 0.1, LW(19, "trick", end=True) + 0.35, side=-1, ramp=0.3),
    G("nani-stop1b", NANI_A, "finger_tap", LW(20, "Stop"), LE(20) + 0.1, side=1, ramp=0.2, target=lambda t: E1 + up * (EGG_R + 0.06), amp=0.0),
    G("nani-hold", NANI_A, "finger_tap", LW(22, "stops"), LW(23, "Let"), side=1, ramp=0.2, target=lambda t: E2 + V(-0.16, EGG_R * 1.25, 0.09), amp=0.0),    # hand above-behind the far tip, off the cut face
    G("nani-explain2", NANI_A, "palm_up", LS(24), LE(24), side=-1, ramp=0.3),
    G("papa-stop", PAPA_A, "finger_tap", LW(25, "stop"), LW(25, "let"), side=-1, ramp=0.18, target=lambda t: EP + up * (EGG_R + 0.06), amp=0.0),
    G("papa-thumbs", PAPA_A, "thumbs_up", LW(26, "thumbs") - 0.25, LW(26, "thumbs") + 1.5, side=1, ramp=0.3),
]
GID = {g.id: g for g in GEST}
# spins: a quick flick of the fingers past the egg's side
for nm, who, side, t, egg in (("nani-flick1", NANI_A, 1, T_SPIN1, E1), ("nani-flick2", NANI_A, 1, T_SPIN2, E2), ("nani-flick1b", NANI_A, 1, LW(19, "boiled"), E1),
                              ("nani-flick2b", NANI_A, 1, LW(21, "Spin"), E2), ("papa-flick", PAPA_A, -1, LW(25, "Spin"), EP), ("nani-flick3", NANI_A, 1, LW(29, "spins"), E3)):
    GEST.append(G(nm, who, "finger_tap", t - 0.12, t + 0.08, side=side, ramp=0.18, target=(lambda tt, e=egg, t0=t: e + V(0.12 * ease(t0 - 0.12, t0 + 0.08, tt) - 0.06, 0.02, 0.09)), amp=0.0))


# ------------------------------------------------------------------------------------------------ props
P_ = A.Prop
held = lambda actor, side: (actor, side)  # noqa: E731
arj_carry = lambda t: frame_pt(ARJUN, t, 0.0, 0.66, 0.46)  # noqa: E731
nani_carry = lambda t: frame_pt(NANI_A, t, 0.0, 0.72, 0.5)  # noqa: E731
BOX_AT = BOX + up * 0.0
BOX_P = P_("box", [(-5, arj_carry, held(ARJUN, 1)), (T_SET0 - 0.5, arj_carry, held(ARJUN, 1)), (T_SET0, BOX_AT, None),
                   (T_LIFT, BOX_AT, held(ARJUN, 1)), (T_LIFT + 0.9, MID + V(0.1, 0, 0), held(ARJUN, 1)), (T_H, MID, held(NANI_A, -1)),
                   (T_H + 0.8, nani_carry, held(NANI_A, -1)), (T_NTURN + 0.6, nani_carry, held(NANI_A, -1)), (T_PUT, BOX_AT, None),
                   (T_OUT_PICK, BOX_AT, held(ARJUN, 1)), (T_OUT_PICK + 0.5, arj_carry, held(ARJUN, 1)), (END + 30, arj_carry, held(ARJUN, 1))],
           size=0.72)
SLOT = [V(-0.275 + 0.11 * (i % 6), 0.1, -0.075 + 0.15 * (i // 6)) for i in range(12)]


def slot(i):
    return lambda t: BOX_P.pos(t) + rot(box_yaw(t)) @ SLOT[i]


ear1 = ear_p(ARJUN, GID["arjun-ear"])
ear2 = ear_p(ARJUN, GID["arjun-ear2"])
T_E0 = LW(6, "shakes") - 0.45
T_EP_SET = LW(6, "another") - 0.05
T_E1 = LW(6, "another") + 0.1
EGGS = {
    "egg_p": P_("egg_p", [(T_E0, slot(0), held(ARJUN, -1)), (LW(6, "shakes"), ear1, held(ARJUN, -1)), (LW(6, "Nothing", end=True), ear1, held(ARJUN, -1)),
                          (T_EP_SET, EP, None)], size=EGG_L),
    "egg_c": P_("egg_c", [(T_E1, slot(1), held(ARJUN, -1)), (LW(6, "shakes", 2), ear2, held(ARJUN, -1)), (LW(6, "nothing", 2, end=True), ear2, held(ARJUN, -1)),
                          (T_CRACK - 0.45, V(1.45, 2.42, -0.55), held(ARJUN, -1)), (T_CRACK, BOWL + V(0.0, 0.2, 0.2), held(ARJUN, -1))], size=EGG_L),
    "egg_1": P_("egg_1", [(T_LAY1 - 0.7, slot(2), held(NANI_A, 1)), (T_LAY1, E1, None)], size=EGG_L),
    "egg_2": P_("egg_2", [(T_LAY2 - 0.7, slot(3), held(NANI_A, 1)), (T_LAY2, E2, None)], size=EGG_L),
    "egg_s1": P_("egg_s1", [(LS(27) + 0.3, slot(4), held(ARJUN, 1)), (LS(27) + 0.9, PLATE + up * 0.09, None)], size=EGG_L),
    "egg_s2": P_("egg_s2", [(LS(27) + 1.2, slot(5), held(ARJUN, 1)), (LS(27) + 1.8, BOWL + V(0.02, 0.1, 0.0), None)], size=EGG_L),
    "egg_l": P_("egg_l", [(LS(28) - 0.3, slot(6), held(ARJUN, -1)), (T_EH - 0.25, MID + V(0.12, 0.05, 0), held(ARJUN, -1)), (T_EH, MID + V(0.0, 0.05, 0), held(NANI_A, 1)),
                          (T_EH + 0.3, MID + V(-0.3, 0.0, 0), held(NANI_A, 1)), (N_T3.t1 + 0.25, E3, None)], size=EGG_L),
}
CRACKED = EGGS["egg_c"]
PAPER = P_("paper", [(-5, lambda t: frame_pt(PAPA_A, t, 0.0, 0.78, 0.48), held(PAPA_A, -1)),
                     (LW(25, "tries") - 0.3, lambda t: frame_pt(PAPA_A, t, 0.0, 0.78, 0.48), held(PAPA_A, -1)), (LW(25, "tries") + 0.4, V(2.1, TOP + 0.01, -1.75), None)],
           size=0.6)
PROPS = [BOX_P, PAPER, *EGGS.values()]


def grabs_for(prop, prefix, second=None):
    """the holder's hand on the prop (+ an optional second hand at an offset in the holder's lateral direction)"""
    out = []
    for j, (actor, side, t0, t1) in enumerate(prop.spans()):
        out.append(act.Grab(f"{prefix}-{actor.who}-{j + 1}", actor, prop.pos, t0, t1, side=side, reach=0.3, ret=0.35))
        if second is not None:
            off = second

            def g2(t, actor=actor, off=off, side=side):
                yaw = actor.body_yaw(t)
                return prop.pos(t) + rot(yaw) @ V(-side * off, 0, 0)

            out.append(act.Grab(f"{prefix}-{actor.who}-{j + 1}b", actor, g2, t0, t1, side=-side, reach=0.3, ret=0.35))
    return out


C_N = (YAW_N - pi) - pi / 2          # Nani's box yaw offset: continuous with Arjun's at the hand-off


def box_yaw(t):
    y1 = ARJUN.body_yaw(t) - pi
    if t < T_H:
        return y1
    y2 = NANI_A.body_yaw(min(t, T_PUT)) + C_N
    if t < T_OUT_PICK:
        return y2
    return lerp(y2, y1 + pi, ease(T_OUT_PICK, T_OUT_PICK + 0.5, t))


def box_grip(actor, d):
    sign, toward = (-1, 0.1) if actor is ARJUN else (1, -0.1)
    return lambda t: BOX_P.pos(t) + rot(box_yaw(t)) @ V(0.3 * sign * d, 0.05, toward)


WAVE = (LW(11, "No") - 0.3, LW(11, "cracking", end=True) + 0.3)
GRABS = []
for j, (actor, side, t0, t1) in enumerate(BOX_P.spans()):
    for d in (1, -1):
        if actor is NANI_A and d == 1:      # her right hand lets go to wave the bad ideas off
            GRABS.append(act.Grab(f"box-{actor.who}-{j + 1}{'r' if d == 1 else 'l'}", actor, box_grip(actor, d), t0, WAVE[0], side=d, reach=0.3, ret=0.3))
            GRABS.append(act.Grab(f"box-{actor.who}-{j + 1}r2", actor, box_grip(actor, d), WAVE[1], t1, side=d, reach=0.3, ret=0.35))
        else:
            GRABS.append(act.Grab(f"box-{actor.who}-{j + 1}{'r' if d == 1 else 'l'}", actor, box_grip(actor, d), t0, t1, side=d, reach=0.3, ret=0.35))
GRABS += [g for g in grabs_for(PAPER, "paper", second=0.36)]
for nm, e in EGGS.items():
    gs = grabs_for(e, nm)
    if nm == "egg_l":
        # giver and receiver hold opposite ends of the egg along the Arjun -> Nani line (Arjun's hand a little lower)
        _d = unit(V(N0[0] - A0[0], 0.0, N0[2] - A0[2]))
        for g in gs:
            if g.actor is NANI_A:
                g.grip = (lambda t, e=e: e.pos(t) + _d * 0.095 + V(0, 0.025, 0))
            elif g.actor is ARJUN and g.t1 >= T_EH - 0.05:
                g.grip = (lambda t, e=e: e.pos(t) - _d * 0.095 + V(0, -0.02, 0))
    GRABS += gs
# Papa's second paper hand lets go while that hand gestures / spins
_free = [(GID["papa-palm"].t0 - 0.35, GID["papa-palm"].t1 + 0.35)]
for g in list(GRABS):
    if g.id.startswith("paper-papa") and g.id.endswith("b"):
        g.t1 = min(g.t1, _free[0][0])
        GRABS.append(act.Grab(g.id + "2", g.actor, g.grip, _free[0][1], LW(25, "tries") - 0.3, side=g.side, reach=0.3, ret=0.35))
HANDOFFS = [A.Handoff("box-handoff", BOX_P, T_H, ARJUN, NANI_A), A.Handoff("egg-handoff", EGGS["egg_l"], T_EH, ARJUN, NANI_A)]


# ------------------------------------------------------------------------------------------------ egg spin physics
class Spin:
    """shell + liquid angular speeds (rad/s) on a dense clock. Raw: the liquid couples to the shell by viscosity
    (c1 shell <- liquid, c2 liquid <- shell); boiled: one rigid body. Events: ("spin", t, w), ("hold", t0, t1)."""

    def __init__(self, raw, events, fs=0.35, c1=2.6, c2=1.3):
        self.raw = raw
        dt = 1 / 240
        n = int((END + 2) / dt)
        ws = wl = 0.0
        a_s = a_l = 0.0
        self.t = np.arange(n) * dt
        self.As, self.Al, self.Ws, self.Wl = (np.zeros(n) for _ in range(4))
        spins = sorted([e for e in events if e[0] == "spin"], key=lambda e: e[1])
        holds = [e for e in events if e[0] == "hold"]
        k = 0
        for i in range(n):
            t = i * dt
            while k < len(spins) and t >= spins[k][1]:
                ws += spins[k][2]
                if not raw:
                    wl = ws
                k += 1
            held = any(h[1] <= t < h[2] for h in holds)
            if raw:
                dws = -fs * ws + c1 * (wl - ws)
                dwl = c2 * (ws - wl)
                ws += dws * dt
                wl += dwl * dt
                if held:
                    ws = 0.0
            else:
                ws += -fs * ws * dt
                if held:
                    ws = 0.0
                wl = ws
            a_s += ws * dt
            a_l += wl * dt
            self.As[i], self.Al[i], self.Ws[i], self.Wl[i] = a_s, a_l, ws, wl

    def at(self, t):
        i = int(max(0, min(len(self.t) - 1, t * 240)))
        return self.As[i], self.Al[i], self.Ws[i], self.Wl[i]


SPIN = {
    "egg_1": Spin(False, [("spin", T_SPIN1, 15.0), ("hold", T_STOP1, LE(14) + 0.2), ("spin", LW(19, "boiled"), 12.0), ("hold", LW(20, "Stop"), LE(20) + 0.3)]),
    "egg_2": Spin(True, [("spin", T_SPIN2, 9.0), ("hold", T_STOP2, T_REL2), ("spin", LW(21, "Spin"), 9.0), ("hold", LW(22, "stops"), LW(23, "Let"))]),
    "egg_p": Spin(True, [("spin", LW(25, "Spin"), 9.0), ("hold", LW(25, "stop"), LW(25, "let"))]),
    "egg_l": Spin(False, [("spin", LW(29, "spins"), 15.0)]),
}
CUT = {"egg_1": (LS(19) + 0.25, LS(21) + 0.1), "egg_2": (LS(21) + 0.15, LS(24) + 0.5)}


def egg_shape(n=19, m=13):
    y = np.linspace(-EGG_L / 2, EGG_L / 2, m)
    r = EGG_R * np.sqrt(np.clip(1 - (2 * y / EGG_L) ** 2, 0, 1)) * (1 + 0.1 * (2 * y / EGG_L))
    r[0] = r[-1] = 0.001
    return r, y, n


def draw_egg(m, c, R, cut=0.0, liquid=None, raw=False, crack=0.0):
    """an egg at centre c with rotation R (its long axis = R's y column); cut 0..1 opens a cutaway facing the camera"""
    r, y, n = egg_shape()
    if cut <= 0.01:
        A.inked(m, lathe(r, y, n) @ R.T + c, K("egg"), 0.012)
        A.ball(m, c + R @ V(EGG_R * 0.98, 0.02, 0.0), V(0.018, 0.018, 0.006), K("egg_mark"), A.frame_of(R @ V(1, 0, 0), R @ V(0, 1, 0)), w=0, n=7, mm=5)
        return
    # cutaway (a diagram): the egg's long axis is laid across the screen whatever its spin angle, the half shell away
    # from the camera, the cut face towards it. A brown shell rim around the white so it reads as a halved egg (not a
    # fried one); boiled = firm pale yolk + marks that move WITH the shell; raw = runny yolk that slides with the
    # liquid's own angle + swirl arrows while the liquid moves.
    view = unit(m.eye - c)
    ax = np.cross(up, view)
    ax = unit(ax) if np.linalg.norm(ax) > 1e-6 else R @ V(0, 1, 0)
    nrm = unit(view - ax * (view @ ax))
    side = unit(np.cross(ax, nrm))
    Rc = np.column_stack((side, ax, nrm))
    q = lathe(r, y, 13, pi)                           # half lathe: x>=0 .. back; rotate so the open half faces the camera
    Rb = Rc @ rot(pi / 2)
    A.inked(m, q @ Rb.T + c, K("shell_in"), 0.012, closed=False)
    m.add(q[:, ::-1] @ Rb.T + c, K("shell_in"), 0, closed=False)
    fr = A.frame_of(nrm, ax)
    A.ball(m, c + nrm * 0.001, V(EGG_R * 1.0, EGG_L / 2 * 1.0, 0.004), K("shell_rim"), fr, w=0.008)
    al, wl, a_s = liquid if liquid is not None else (0.0, 0.0, 0.0)
    if raw:
        A.ball(m, c + nrm * 0.004, V(EGG_R * 0.86, EGG_L / 2 * 0.88, 0.004), K("white_raw"), fr, w=0.0)
        A.ball(m, c + nrm * 0.008 + ax * (0.03 * sin(al)), V(0.032, 0.03, 0.004), K("yolk"), fr, w=0.005)
        for j in range(3):
            ph = al + j * 2 * pi / 3
            p = c + nrm * 0.01 + ax * (EGG_L * 0.34 * sin(ph)) + side * (EGG_R * 0.55 * cos(ph))
            A.ball(m, p, V(0.011, 0.011, 0.003), K("arrow"), fr, w=0, n=7, mm=5)
        if abs(wl) > 0.6:
            pts = [c + nrm * 0.012 + ax * (EGG_L * 0.4 * cos(a)) + side * (EGG_R * 0.7 * sin(a)) for a in np.linspace(0.3, 2.6, 8)]
            for a_, b_ in zip(pts[:-1], pts[1:]):
                A.rod(m, a_, b_, 0.005, K("arrow"))
    else:
        A.ball(m, c + nrm * 0.004, V(EGG_R * 0.84, EGG_L / 2 * 0.87, 0.004), K("white"), fr, w=0.004)
        A.ball(m, c + nrm * 0.006, V(0.043, 0.049, 0.004), K("yolk_ring"), fr, w=0.0)      # the grey-green ring of a hard-boiled yolk
        A.ball(m, c + nrm * 0.008, V(0.036, 0.042, 0.004), K("yolk_set"), fr, w=0.004)
        for j in range(3):      # rigid: marks fixed in the solid, sliding with the SHELL's angle
            ph = a_s + j * 2 * pi / 3
            p = c + nrm * 0.011 + ax * (EGG_L * 0.33 * sin(ph)) + side * (EGG_R * 0.5 * cos(ph))
            A.ball(m, p, V(0.011, 0.011, 0.003), K("egg_mark"), fr, w=0, n=7, mm=5)


def egg_R(name, t, lying=True):
    """an egg's rotation: lying on its side (long axis horizontal) turning about the vertical by the shell angle"""
    sp = SPIN.get(name)
    a_s, a_l, ws, wl = sp.at(t) if sp else (0.0, 0.0, 0.0, 0.0)
    wob = 0.0
    if sp is not None and sp.raw:
        wob = min(0.22, 0.06 * abs(ws) + 0.08 * abs(ws - wl)) * sin(2 * a_s)
    return rot(a_s) @ roll(pi / 2 + wob), (a_l, wl, a_s)


# ------------------------------------------------------------------------------------------------ faces, gaze, weight
def face_keys(who, extra=()):
    ks = [(0.0, "neutral", 0.01)]
    for b in BEATS:
        e = (b.get("emotion") or {}).get(who)
        if e:
            ks.append((b["t0"] + 0.05, e, 0.3))
    return sorted(ks + list(extra))


FACES = {
    "arjun": A.Face(ARJ, face_keys("arjun", [(LW(4, "Papa") - 0.2, "worried", 0.25), (LW(6, "Nothing"), "worried", 0.3), (T_CRACK, "shocked", 0.15),
                                            (LS(9) + 0.2, "sad", 0.4), (LW(10, "takes") + 0.3, "curious", 0.3), (T_RE2, "shocked", 0.2),
                                            (LS(13) + 0.3, "curious", 0.3), (LW(27, "Six"), "laughing", 0.3)]), seed=1),
    "priya": A.Face(PRI, face_keys("priya", [(LS(3), "neutral", 0.3), (LS(8) + 0.2, "teasing", 0.3), (T_CRACK + 0.3, "laughing", 0.2),
                                            (LS(10), "curious", 0.4), (LS(15), "curious", 0.4), (T_RE2, "shocked", 0.15), (LS(25), "curious", 0.4),
                                            (LS(26), "laughing", 0.3)]), seed=2),
    "papa": A.Face(PAPA, face_keys("papa", [(LS(6), "neutral", 0.4), (T_CRACK + 0.3, "worried", 0.3), (LS(10), "neutral", 0.4), (T_RE2, "shocked", 0.2),
                                           (LS(25), "curious", 0.3), (LW(25, "spins"), "shocked", 0.15), (LW(25, "Raw"), "relieved", 0.4)]), seed=3),
    "nani": A.Face(NANI, face_keys("nani", [(LS(9), "neutral", 0.3), (LW(16, "lets"), "smug", 0.3), (LS(18), "teasing", 0.3), (LS(19), "confident", 0.3),
                                           (LS(27), "relieved", 0.4)]), seed=4),
}
egg = lambda name: (lambda t: EGGS[name].pos(t))  # noqa: E731
GAZE = {
    "arjun": A.Gaze([(0, None), (LS(4), PAPA_A), (LS(6), lambda t: EGGS["egg_p"].pos(t)), (LS(7), PRIYA_A), (T_CRACK - 0.6, BOWL),
                     (LS(9) + 0.3, lambda t: ARJUN.state(t)[0] + V(0.4, 1.6, -0.5)), (LW(10, "Nani") - 0.3, NANI_A), (LS(12), E1),
                     (LS(15), E2), (LS(18), PRIYA_A), (LS(19), E1), (LS(21), E2), (LS(25), EP), (LS(26), PAPA_A), (LS(27), PLATE),
                     (LS(28), NANI_A), (LS(29), E3), (T_OUT_TURN, None)]),
    "priya": A.Gaze([(0, ARJUN), (LS(5), PAPA_A), (LS(6), ARJUN), (LS(7), V(0.2, 6.5, -3.0), 0.25), (LW(7, "Just"), ARJUN), (LS(10), NANI_A),
                     (LS(12), E1), (LS(15), E2), (LS(18), NANI_A), (LS(19), E1), (LS(21), E2), (LS(25), PAPA_A), (LS(27), ARJUN),
                     (LS(28), NANI_A), (LS(30), ARJUN)]),
    "papa": A.Gaze([(0, lambda t: PAPER.pos(t) + V(0, 0.15, 0)), (T_CRACK - 0.3, ARJUN), (LS(10), NANI_A), (LS(12), E1), (LS(15), E2),
                    (LS(19), NANI_A), (LW(25, "tries"), EP), (LW(26, "thumbs") - 0.4, NANI_A), (LS(27), ARJUN), (LS(30), ARJUN)]),
    "nani": A.Gaze([(0, None), (LS(10) - 0.5, ARJUN), (LW(10, "takes") - 0.4, lambda t: BOX_P.pos(t)), (LS(11), ARJUN), (LS(12) - 0.3, E1),
                    (LS(15), E2), (LS(18), PRIYA_A), (LS(19) + 0.4, E1), (LS(21), E2), (LS(24), PRIYA_A), (LS(25), PAPA_A), (LS(27), ARJUN),
                    (LS(28), ARJUN), (T_EH + 0.2, E3), (LS(30), ARJUN)]),
}
SHIFT = {
    "priya": A.Shift([(LS(7), 0.8, 0.5), (LE(7) + 0.6, 0.0, 0.6), (LS(13), -0.5, 0.8), (LS(17), 0.0, 0.6), (LS(26), 0.6, 0.6)]),
    "papa": A.Shift([(LS(5), 0.5, 0.8), (LE(5) + 0.4, 0.0, 0.8), (LS(25), -0.4, 0.6)]),
    "arjun": A.Shift([(LS(9) + 0.2, -0.6, 0.6), (T_LIFT, 0.0, 0.4)]),
    "nani": A.Shift(),
}
ACTORS = {"arjun": ARJUN, "priya": PRIYA_A, "papa": PAPA_A, "nani": NANI_A}
ACTS = {k: [g for g in GEST if g.actor is a] + [g for g in GRABS if g.actor is a] for k, a in ACTORS.items()}


# ------------------------------------------------------------------------------------------------ world
WALLS = []        # (centre, size) solid boxes, also the camera's no-go list


def wbox(m, c, s, k):
    m.box(V(*c), V(*s), k)
    WALLS.append((tuple(c), tuple(s)))


def house(m):
    H, T = 7.0, 0.3
    zf = 4.0
    # front wall with the door (x 0..2.4, up to 5) and two windows
    cols = [(-8.15, -5.6, None), (-5.6, -3.2, (2.2, 4.6)), (-3.2, 0.0, None), (0.0, 2.4, (0.0, 5.0)), (2.4, 4.0, None), (4.0, 6.4, (2.2, 4.6)), (6.4, 8.15, None)]
    for x0, x1, hole in cols:
        cx, w = (x0 + x1) / 2, x1 - x0
        if hole is None:
            wbox(m, (cx, H / 2, zf + T / 2), (w, H, T), K("plaster"))
        else:
            a, b = hole
            if a > 0:
                wbox(m, (cx, a / 2, zf + T / 2), (w, a, T), K("plaster"))
            wbox(m, (cx, (b + H) / 2, zf + T / 2), (w, H - b, T), K("plaster"))
            if a > 0:
                m.box(V(cx, (a + b) / 2, zf + T / 2), V(w, b - a, 0.04), K("glass"))
                for xx in (x0 + 0.05, cx, x1 - 0.05):
                    m.box(V(xx, (a + b) / 2, zf + T / 2), V(0.1, b - a, T + 0.08), K("trim"))
                for yy in (a, (a + b) / 2, b):
                    m.box(V(cx, yy, zf + T / 2), V(w, 0.1, T + 0.08), K("trim"))
                m.box(V(cx, a - 0.06, zf + T + 0.12), V(w + 0.3, 0.12, 0.3), K("trim"))
    # door frame
    for xx in (-0.06, 2.46):
        m.box(V(xx, 2.55, zf + T / 2), V(0.14, 5.1, T + 0.12), K("trim"))
    m.box(V(1.2, 5.05, zf + T / 2), V(2.66, 0.14, T + 0.12), K("trim"))
    m.box(V(1.2, 0.04, zf + 1.0), V(3.2, 0.08, 1.6), K("stone"))       # door step
    # inside faces of the front wall (a different paint so the room reads as a room)
    for x0, x1, hole in cols:
        cx, w = (x0 + x1) / 2, x1 - x0
        if hole is None:
            m.box(V(cx, H / 2, zf - 0.005), V(w, H, 0.01), K("wall_in"))
        else:
            a, b = hole
            if a > 0:
                m.box(V(cx, a / 2, zf - 0.005), V(w, a, 0.01), K("wall_in"))
            m.box(V(cx, (b + H) / 2, zf - 0.005), V(w, H - b, 0.01), K("wall_in"))
    # back wall (window over the counter)
    zb = -9.0
    for x0, x1, hole in [(-8.15, -1.5, None), (-1.5, 1.5, (3.2, 5.2)), (1.5, 8.15, None)]:
        cx, w = (x0 + x1) / 2, x1 - x0
        if hole is None:
            wbox(m, (cx, H / 2, zb - T / 2), (w, H, T), K("wall_in"))
        else:
            a, b = hole
            wbox(m, (cx, a / 2, zb - T / 2), (w, a, T), K("wall_in"))
            wbox(m, (cx, (b + H) / 2, zb - T / 2), (w, H - b, T), K("wall_in"))
            m.box(V(cx, (a + b) / 2, zb - T / 2), V(w, b - a, 0.04), K("glass"))
            for xx in (x0 + 0.05, x1 - 0.05):
                m.box(V(xx, (a + b) / 2, zb - T / 2), V(0.1, b - a, T + 0.08), K("trim"))
            for yy in (a, b):
                m.box(V(cx, yy, zb - T / 2), V(w, 0.1, T + 0.08), K("trim"))
    m.box(V(0, H / 2, zb - T - 0.005), V(16.3, H, 0.01), K("plaster"))
    # left wall with the side door (z -0.95..1.45, up to 5) to the hallway
    xl = -8.0
    for z0, z1, hole in [(-9.15, -0.95, None), (-0.95, 1.45, (0.0, 5.0)), (1.45, 4.15, None)]:
        cz, w = (z0 + z1) / 2, z1 - z0
        if hole is None:
            wbox(m, (xl - T / 2, H / 2, cz), (T, H, w), K("wall_in2"))
        else:
            wbox(m, (xl - T / 2, (5.0 + H) / 2, cz), (T, H - 5.0, w), K("wall_in2"))
    for zz in (-1.01, 1.51):
        m.box(V(xl - T / 2, 2.55, zz), V(T + 0.12, 5.1, 0.14), K("trim"))
    m.box(V(xl - T / 2, 5.05, 0.25), V(T + 0.12, 0.14, 2.66), K("trim"))
    # right wall with a window (z -5..-2)
    xr = 8.0
    for z0, z1, hole in [(-9.15, -5.0, None), (-5.0, -2.0, (2.4, 4.6)), (-2.0, 4.15, None)]:
        cz, w = (z0 + z1) / 2, z1 - z0
        if hole is None:
            wbox(m, (xr + T / 2, H / 2, cz), (T, H, w), K("wall_in2"))
        else:
            a, b = hole
            wbox(m, (xr + T / 2, a / 2, cz), (T, a, w), K("wall_in2"))
            wbox(m, (xr + T / 2, (b + H) / 2, cz), (T, H - b, w), K("wall_in2"))
            m.box(V(xr + T / 2, (a + b) / 2, cz), V(0.04, b - a, w), K("glass"))
    # outer paint on the right side wall (around its window); the left wall's outside is the hallway
    for z0, z1, y0, y1 in ((-9.15, -5.0, 0, H), (-2.0, 4.15, 0, H), (-5.0, -2.0, 0, 2.4), (-5.0, -2.0, 4.6, H)):
        m.box(V(xr + T + 0.005, (y0 + y1) / 2, (z0 + z1) / 2), V(0.01, y1 - y0, z1 - z0), K("plaster_dk"))
    for z0, z1, y0, y1 in ((-9.15, -1.6, 0, H), (2.1, 4.15, 0, H)):
        m.box(V(xl - T - 0.005, (y0 + y1) / 2, (z0 + z1) / 2), V(0.01, y1 - y0, z1 - z0), K("plaster_dk"))
    # floor, skirting, ceiling
    m.box(V(0, -0.03, -2.5), V(16.0, 0.06, 13.0), K("floor"))
    m.box(V(-3.0, 0.004, -2.3), V(5.0, 0.008, 3.4), K("rug"))
    for c, s in [((0, 0.12, zf - 0.02), (16, 0.24, 0.04)), ((0, 0.12, zb + 0.02), (16, 0.24, 0.04)), ((xl + 0.02, 0.12, -2.5), (0.04, 0.24, 13)),
                 ((xr - 0.02, 0.12, -2.5), (0.04, 0.24, 13))]:
        m.box(V(*c), V(*s), K("base"))
    wbox(m, (0, H + 0.12, -2.5), (16.6, 0.24, 13.6), K("ceiling"))
    # roof: two slabs to a ridge along x, gable ends, a chimney
    eave_f, eave_b, ridge_y, base_y = 5.0, -10.0, 11.2, H + 0.2
    zr = (eave_f + eave_b) / 2
    for ze in (eave_f, eave_b):
        d = V(0, ridge_y - base_y, zr - ze)
        L = float(np.linalg.norm(d))
        a = atan2(d[1], d[2])
        Rr = tilt(a)                     # local z along the slope, eave -> ridge
        nrm = Rr @ V(0, 1, 0)
        nrm = nrm if nrm[1] > 0 else -nrm
        c = V(0, base_y, ze) + d / 2
        m.box(c, V(17.6, 0.32, L + 0.2), K("roof"), R=Rr)
        for j in range(1, 6):     # tile courses
            p = V(0, base_y, ze) + d * (j / 6) + nrm * 0.17
            m.box(p, V(17.6, 0.05, 0.12), K("roof_dk"), R=Rr)
    for sx in (-1, 1):
        x = sx * 8.16
        tri = np.array([[[x, base_y - 0.2, 4.15], [x, base_y - 0.2, -9.15]], [[x, ridge_y - 0.1, zr], [x, ridge_y - 0.1, zr]]])
        A.inked(m, tri, K("plaster"), 0.0, closed=False)
        m.add(tri[:, ::-1], K("plaster"), 0, closed=False)
    m.box(V(4.8, ridge_y - 0.4, -5.0), V(1.2, 3.6, 1.2), K("chimney"))
    m.box(V(4.8, ridge_y + 1.45, -5.0), V(1.45, 0.2, 1.45), K("trim"))


def hallway(m):
    x0, x1, zl, zr, H = -13.6, -8.3, -1.6, 2.1, 7.0
    m.box(V((x0 + x1) / 2, -0.03, (zl + zr) / 2), V(x1 - x0, 0.06, zr - zl), K("floor"))
    for z in (zl, zr):
        m.box(V((x0 + x1) / 2, H / 2, z), V(x1 - x0, H, 0.2), K("wall_in"))
    m.box(V(x0, H / 2, (zl + zr) / 2), V(0.2, H, zr - zl), K("wall_in"))
    m.box(V((x0 + x1) / 2, H + 0.1, (zl + zr) / 2), V(x1 - x0, 0.2, zr - zl), K("ceiling"))
    m.box(V(-11.0, 3.6, zl + 0.12), V(1.6, 1.2, 0.05), K("frame_w"))
    m.box(V(-11.0, 3.6, zl + 0.15), V(1.4, 1.0, 0.03), K("picture"))


def kitchen(m):
    # counter run along the back wall, upper cabinets, stove, sink, fridge, shelf, window plant
    wbox(m, (-1.5, 0.92, -8.35), (9.0, 1.84, 1.3), K("cab"))
    m.box(V(-1.5, 1.9, -8.33), V(9.2, 0.12, 1.42), K("worktop"))
    for x in np.linspace(-5.4, 2.4, 7):
        m.box(V(x, 0.92, -7.69), V(0.04, 1.6, 0.02), K("base"))
        m.ball(V(x + 0.35, 1.5, -7.67), V(0.05, 0.05, 0.03), K("handle"))
    m.box(V(-4.2, 2.02, -8.4), V(1.6, 0.14, 1.0), K("stove"))
    for dx in (-0.4, 0.4):
        m.ball(V(-4.2 + dx, 2.1, -8.4), V(0.25, 0.02, 0.25), K("steel"))
    m.box(V(0.0, 1.97, -8.35), V(1.4, 0.04, 0.9), K("steel"))
    A.rod(m, V(0.0, 1.95, -8.75), V(0.0, 2.6, -8.75), 0.04, K("steel"))
    A.rod(m, V(0.0, 2.6, -8.75), V(0.0, 2.6, -8.45), 0.04, K("steel"))
    for x in (-4.4, 3.6):
        m.box(V(x, 5.0, -8.6), V(3.0, 1.6, 0.8), K("cab"))
    wbox(m, (6.3, 2.75, -8.25), (1.8, 5.5, 1.4), K("fridge"))
    m.box(V(5.55, 3.4, -7.53), V(0.06, 1.4, 0.05), K("steel"))
    m.box(V(7.6, 3.8, -4.0), V(0.6, 0.08, 2.4), K("table_dk"))
    for j, z in enumerate(np.linspace(-4.9, -3.1, 5)):
        m.shape(V(7.6, 3.84, z), [0.13, 0.13, 0.11, 0.02], [0, 0.32 + 0.06 * (j % 2), 0.36 + 0.06 * (j % 2), 0.4 + 0.06 * (j % 2)], K("jar"), 0, n=13)
    m.shape(V(-1.0, 1.96, -8.5), [0.18, 0.2, 0.17, 0.01], [0, 0.18, 0.3, 0.31], K("pot"), 0, n=15)
    for j in range(5):
        A.ball(m, V(-1.0 + 0.12 * cos(j * 1.3), 2.42 + 0.05 * j, -8.5 + 0.1 * sin(j * 1.3)), V(0.14, 0.07, 0.2), K("leaf"), roll(0.5 * j), w=0.01)
    # table + legs, two chairs
    t = TABLE
    cx, cz = (t["x0"] + t["x1"]) / 2, (t["z0"] + t["z1"]) / 2
    wbox(m, (cx, TOP - 0.06, cz), (t["x1"] - t["x0"], 0.12, t["z1"] - t["z0"]), K("table"))
    m.box(V(cx, TOP - 0.16, cz), V(t["x1"] - t["x0"] - 0.2, 0.1, t["z1"] - t["z0"] - 0.2), K("table_dk"))
    for x in (t["x0"] + 0.2, t["x1"] - 0.2):
        for z in (t["z0"] + 0.2, t["z1"] - 0.2):
            m.box(V(x, (TOP - 0.12) / 2, z), V(0.16, TOP - 0.12, 0.16), K("table_dk"))
    for x, z, yaw in ((-3.0, -3.1, pi / 2), (3.2, -3.0, -pi / 2)):
        R = rot(yaw)
        m.box(V(x, 1.05, z), V(1.0, 0.1, 1.0), K("chair"), R=R)
        m.box(V(x, 0.5, z) + R @ V(0, 0, -0.45), V(1.0, 1.0, 0.08), K("chair"), R=R)
        m.box(V(x, 1.75, z) + R @ V(0, 0, -0.45), V(1.0, 1.3, 0.08), K("chair"), R=R)
    # hanging lamp over the table (a foreground layer for the high cameras)
    A.rod(m, V(0.2, 7.0, -2.4), V(0.2, 5.9, -2.4), 0.02, K("frame"))
    m.shape(V(0.2, 5.35, -2.4), [0.75, 0.7, 0.4, 0.08, 0.06], [0, 0.12, 0.45, 0.58, 0.6], K("lamp"), 0, n=25)
    m.ball(V(0.2, 5.42, -2.4), V(0.22, 0.12, 0.22), K("lamp_in"))
    WALLS.append(((0.2, 5.65, -2.4), (1.6, 0.7, 1.6)))
    # front corner plant + coat stand by the door (foreground for the entry move)
    m.shape(V(-6.8, 0, 3.0), [0.42, 0.48, 0.5, 0.01], [0, 0.6, 0.9, 0.92], K("pot"), 0, n=17)
    for j in range(9):
        a = j * 0.7
        A.ball(m, V(-6.8 + 0.3 * cos(a), 1.3 + 0.18 * j, 3.0 + 0.3 * sin(a)), V(0.32, 0.12, 0.5), K("leaf2" if j % 2 else "leaf"), rot(a) @ tilt(0.5), w=0.012)
    A.rod(m, V(3.4, 0, 3.4), V(3.4, 5.0, 3.4), 0.06, K("frame_w"))
    for a in (0.0, 2.1, 4.2):
        A.rod(m, V(3.4, 4.8, 3.4), V(3.4 + 0.4 * cos(a), 5.1, 3.4 + 0.4 * sin(a)), 0.035, K("frame_w"))
    WALLS.append(((-6.8, 1.5, 3.0), (1.4, 3.0, 1.4)))
    WALLS.append(((3.4, 2.5, 3.4), (0.4, 5.0, 0.4)))


def outside(m):
    m.box(V(0, -0.07, 10), V(160, 0.1, 160), K("grass"))
    m.box(V(1.2, -0.005, 22.2), V(2.4, 0.03, 36.0), K("path"))
    rng = np.random.default_rng(5)
    for j in range(26):
        z = 4.8 + j * 1.38
        for side in (-1, 1):
            m.box(V(1.2 + side * 1.32, 0.03, z + rng.uniform(-0.2, 0.2)), V(0.32, 0.07, 0.9), K("stone"))
    for x, z, s in ((-10.5, 14.0, 1.0), (13.5, 20.0, 1.25), (-15.0, 30.0, 1.1), (16.0, 3.0, 1.15), (-17.0, -4.0, 1.2)):
        A.rod(m, V(x, 0, z), V(x, 5.2 * s, z), 0.35 * s, K("bark"))
        for j, (dx, dy, dz, r) in enumerate(((0, 6.4, 0, 2.6), (1.3, 5.6, 0.6, 1.9), (-1.2, 5.8, -0.5, 2.0), (0.2, 7.6, 0.2, 1.7))):
            A.ball(m, V(x + dx * s, dy * s, z + dz * s), V(r, r * 0.85, r) * s, K("leaf" if j % 2 else "leaf2"), w=0.03)
    for x in (-6.6, -4.2, 4.6, 7.0):
        A.ball(m, V(x, 0.7, 5.2), V(1.1, 0.85, 0.75), K("leaf2"), w=0.025)
    for x in np.arange(-20, 22, 1.4):
        if abs(x - 1.2) > 1.6:
            m.box(V(x, 1.0, 40.5), V(0.18, 2.0, 0.12), K("fence"))
    for y in (0.6, 1.6):
        m.box(V(-9.4, y, 40.5), V(21.2, 0.12, 0.1), K("fence"))
        m.box(V(11.8, y, 40.5), V(20.4, 0.12, 0.1), K("fence"))
    A.rod(m, V(3.4, 0, 15.0), V(3.4, 2.6, 15.0), 0.07, K("frame_w"))
    m.box(V(3.4, 2.85, 15.0), V(0.5, 0.45, 0.8), K("mailbox"))


def world(m):
    WALLS.clear()
    outside(m)
    house(m)
    hallway(m)
    kitchen(m)


# ------------------------------------------------------------------------------------------------ animation
DOOR_T = None
for f in range(0, int(T_ARR * 30)):
    if RUN.state(f / 30)[0][2] <= 6.2:
        DOOR_T = f / 30
        break
DOOR_T = DOOR_T or LS(4)


def door(m, t):
    """the front door (hinged at x = 2.4) swings in when Arjun reaches it, stays open"""
    a = -1.75 * ease(DOOR_T, DOOR_T + 0.35, t) + 0.12 * sin(min(1.0, max(0.0, (t - DOOR_T - 0.35) / 0.6)) * pi) * (t > DOOR_T + 0.35)
    R = rot(a)
    hinge = V(2.36, 0, 3.98)
    m.box(hinge + R @ V(-1.16, 2.47, -0.06), V(2.28, 4.9, 0.12), K("door"), R=R)
    m.ball(hinge + R @ V(-2.05, 2.4, -0.16), V(0.07, 0.07, 0.07), K("handle"))
    m.ball(hinge + R @ V(-2.05, 2.4, 0.04), V(0.07, 0.07, 0.07), K("handle"))


def box_prop(m, t):
    c = BOX_P.pos(t)
    sx, sy, sz = BOX_SZ
    R = rot(box_yaw(t))
    m.box(c + V(0, sy / 2, 0), V(sx, sy, sz), K("carton"), R=R)
    m.box(c + R @ V(0, sy + 0.005, -sz / 2), V(sx, 0.01, 0.02), K("carton_dk"), R=R)
    out = {nm for nm, e in EGGS.items() if t >= e.keys[0][0]}
    taken = {int(i) for i, nm in enumerate(("egg_p", "egg_c", "egg_1", "egg_2", "egg_s1", "egg_s2", "egg_l")) if nm in out}
    for i in range(12):
        if i in taken:
            continue
        p = c + R @ SLOT[i]
        r, y, n = egg_shape(13, 9)
        A.inked(m, lathe(r, y, n) + p, K("egg"), 0.01)


def bowl(m, t):
    q = lathe([0.0, 0.14, 0.2, 0.24, 0.245], [0.0, 0.0, 0.05, 0.13, 0.15], 21)
    A.inked(m, q + BOWL, K("bowl"), 0.012, closed=True)
    m.shape(BOWL + V(0, 0.012, 0), [0.0, 0.13, 0.19, 0.225], [0.0, 0.0, 0.05, 0.13], K("bowl_in"), 0, n=21)
    m.ball(PLATE + V(0, 0.012, 0), V(0.2, 0.012, 0.2), K("plate"))
    if t >= T_CRACK:   # the yolk drops into the bowl and stays
        u = min(1.0, (t - T_CRACK) / 0.25)
        y = lerp(TOP + 0.2, TOP + 0.04, u * u)
        A.ball(m, BOWL + V(0.0, y - TOP, 0.08 * (1 - u)), V(0.06, 0.035, 0.06), K("yolk"), w=0.008)
        A.ball(m, BOWL + V(0.03, max(0.03, y - TOP - 0.01), 0.05 * (1 - u)), V(0.11, 0.018, 0.1), K("white"), w=0)
        act.event(m, "crack", BOWL + V(0, 0.2, 0.2) if t < T_CRACK + 0.2 else BOWL + V(0, 0.06, 0))


def hand_of(m, who, side):
    rows = [r for r in getattr(m, "stiick_log", []) if r.get("kind") == "pose" and r.get("actor") == who]
    return np.array(rows[-1]["hands"][(side + 1) // 2]) if rows else None


def eggs(m, t):
    for nm, e in EGGS.items():
        if t < e.keys[0][0]:
            continue
        p = e.pos(t)
        if nm == "egg_c" and t >= T_CRACK:
            h = hand_of(m, "arjun", -1)
            if h is not None and t < T_CRACK + 0.7:     # two shell halves in his fingers, then dropped in the bowl
                for d in (-1, 1):
                    A.ball(m, h + V(0.05 * d, -0.02, 0.04), V(0.06, 0.045, 0.06), K("egg"), w=0.01)
            elif t >= T_CRACK + 0.7:
                for d in (-1, 1):
                    A.ball(m, BOWL + V(0.06 * d, 0.06, -0.03), V(0.055, 0.03, 0.05), K("egg"), roll(0.6 * d), w=0.008)
            if h is not None:                            # goo stays on his hand
                A.ball(m, h + V(0.02, -0.05, 0.03), V(0.05, 0.028, 0.05), K("goo"), w=0.006)
                A.ball(m, h + V(-0.03, -0.09, 0.0), V(0.02, 0.04, 0.02), K("goo"), w=0.004)
            continue
        holder = e.holder(t)
        if holder is not None:
            R = rot(0.3) @ roll(0.2)
            draw_egg(m, p, R)
            continue
        R, liq = egg_R(nm, t)
        cut = 0.0
        if nm in CUT:
            a, b = CUT[nm]
            cut = ease(a, a + 0.3, t) * (1 - ease(b, b + 0.3, t))
        draw_egg(m, p, R, cut=cut, liquid=liq, raw=SPIN.get(nm) is not None and SPIN[nm].raw)
        if nm == "egg_1":
            act.event(m, "egg1", p)
        if nm == "egg_2":
            act.event(m, "egg2", p)
            if cut > 0.5:
                act.event(m, "swirl", p)


def paper(m, t):
    c = PAPER.pos(t)
    h = PAPER.holder(t)
    if h is not None:
        yaw = PAPA_A.body_yaw(t)
        R = rot(yaw) @ tilt(-0.35)
        m.box(c, V(0.78, 0.55, 0.02), K("paper"), R=R)
        for j in range(4):
            m.box(c + R @ V(-0.18, 0.18 - 0.11 * j, 0.012), V(0.32, 0.03, 0.004), K("paper_ink"), R=R)
        m.box(c + R @ V(0.2, 0.05, 0.012), V(0.26, 0.3, 0.004), K("picture"), R=R)
    else:
        m.box(c, V(0.78, 0.02, 0.55), K("paper"), R=rot(0.3))


def animate(m, t):
    for who, a in ACTORS.items():
        kw = dict(face=FACES[who], gaze=GAZE[who], shift=SHIFT[who], id=who)
        if who == "papa" and GID["papa-thumbs"].weight(t) > 0.5:
            kw["thumbs"] = (1,)
        lean = None
        if who == "arjun" and t < T_ARR + 0.3:
            lean = 0.17 * RUN.speed(t)
        a.pose(m, t, act=ACTS[who], lean=lean, **kw)
    door(m, t)
    box_prop(m, t)
    bowl(m, t)
    eggs(m, t)
    paper(m, t)
    for p in PROPS:
        p.log(m, t)


# ------------------------------------------------------------------------------------------------ camera (one take)
cam = OT.OneTake(END, sd=0.14)
_last = [None]


def key(t, eye, aim, fov, hold=None, spin=0):
    """spin=+1 / -1 forces the orbit to turn with increasing / decreasing yaw from the previous key (picks the side
    of the room the eye swings through, e.g. away from a character)"""
    e, a = V(*eye), V(*aim)
    y = np.degrees(atan2(*(e - a)[[0, 2]]))
    if _last[0] is not None:
        y += 360 * round((_last[0] - y) / 360)
        if spin:
            while (y - _last[0]) * spin < 0:
                y += 360 * spin
    d = e - a
    dist = float(np.linalg.norm(d))
    pitch = float(np.degrees(np.arcsin(d[1] / dist)))
    cam.K(t, a, dist, y, pitch, fov)
    _last[0] = y
    if hold is not None and hold > t + 0.05:
        cam.K(hold, a, dist, y, pitch, fov)
        cam.hold(t, hold)


arj_head = lambda t: ARJUN.head_at(t)  # noqa: E731
OPEN_EYE, OPEN_AIM, OPEN_FOV = (5.0, 10.5, 50.5), (1.0, 2.6, 20.5), 46      # house, roof and path, Arjun already in at the bottom
key(0.0, OPEN_EYE, OPEN_AIM, OPEN_FOV)
cam.T(LS(2), arj_head, V(0, -0.5, -0.8), 8.0, 32, 13, 40)
cam.T(LE(3) - 0.35, arj_head, V(0, -0.4, -1.2), 6.4, 14, 9, 42)
_last[0] = 14.0
key(LW(4, "bursts") + 0.35, (1.25, 3.4, 6.4), (1.0, 2.6, -1.5), 44)
key(T_ARR + 0.15, (1.1, 3.6, 2.6), (1.0, 2.5, -3.0), 44, hold=LS(5) - 0.4)
key(LS(5) + 0.45, (-1.0, 3.8, -2.75), (2.45, 2.65, -0.85), 44, hold=LE(5) - 0.4)
key(LS(6) + 0.35, (0.85, 3.35, -3.2), (0.95, 2.35, 0.0), 46, hold=LE(6) - 0.3)
key((LE(6) - 0.3 + LS(7) + 0.4) / 2, (-3.4, 4.2, -1.4), (0.45, 2.35, -2.4), 46, spin=1)    # mid-swing over the table, away from Papa
key(LS(7) + 0.4, (0.6, 3.5, -1.3), (0.2, 2.45, -4.85), 40, hold=LE(7) - 0.1, spin=1)   # swing through the open -x side, not past Papa
key(T_CRACK - 0.55, (2.0, 3.4, 1.4), (1.3, 1.95, -0.8), 34, hold=T_CRACK + 0.5)
key(T_CRACK + 1.2, (1.6, 4.8, -1.0), (1.05, 2.3, -0.2), 46)                   # over his head, not through Papa
key(LS(9) + 0.9, (1.3, 3.1, -2.4), (0.95, 2.35, 0.0), 38, hold=LS(10) - 0.45)
key(LS(10) + 0.3, (-2.6, 3.7, -2.4), (-6.5, 2.7, 0.3), 40)                  # the whip to the side door (fastest move)
key(LW(10, "pushes") + 0.15, (-0.9, 3.5, -2.4), (-2.8, 2.6, 0.25), 44)                # on her face as she pushes up her glasses mid-stride
key(LW(10, "takes") - 0.45, (1.4, 3.5, -2.2), (-0.6, 2.5, 0.2), 44)                    # 3/4 front on Nani (her face, not her bun)
key(LS(11) + 0.3, (1.5, 3.4, -2.0), (-0.7, 2.55, 0.25), 44, hold=LE(11) - 0.2)
key(LS(12) + 0.3, (-0.75, 2.75, -2.75), (-0.82, 2.3, -0.3), 46, hold=LS(13) - 0.1)
key(LW(13, "top", end=True), (0.1, 2.65, -2.65), (-0.82, 2.28, -0.4), 46, hold=LE(14) - 0.15)   # slow arc round the spinning egg
key(LS(15) + 0.3, (-0.35, 2.75, -2.75), (-0.45, 2.3, -0.4), 46, hold=T_RE2 + 0.1)   # same lens as the last key (no zoom)
key(T_RE2 + 0.8, (0.4, 3.5, -3.3), (0.4, 2.55, -0.4), 46, hold=LE(17))
key(LS(18) + 0.25, (0.1, 3.6, -1.6), (0.2, 2.6, -4.85), 40, hold=LE(18))
key(LS(19) + 0.1, (-1.6, 3.5, -2.9), (-0.9, 2.45, -0.2), 40, hold=LW(19, "A") - 0.05)
key(LW(19, "A") + 0.6, (-0.85, 2.22, -1.85), (-0.85, 1.86, -0.72), 30, hold=LE(20) - 0.1)
key(LS(21) + 0.45, (-0.33, 2.2, -1.78), (-0.33, 1.86, -0.64), 30, hold=LE(23) + 0.1)
key(LS(24) + 0.7, (-2.4, 4.0, -3.4), (-0.4, 2.6, -0.3), 42, hold=LE(24))
key(LS(25) + 0.45, (1.3, 3.2, -2.6), (2.1, 2.4, -0.75), 36, hold=LE(25))
key(LS(26) + 0.4, (-0.2, 3.7, -2.9), (2.4, 2.75, -0.85), 42, hold=LE(26))
key(LS(27) + 0.35, (1.0, 3.45, -2.9), (0.85, 2.25, -0.35), 46, hold=LE(27))
key(LS(28) + 0.4, (0.0, 3.5, -2.8), (0.0, 2.4, 0.1), 40, hold=LE(28))
key(LS(29) + 0.35, (-1.2, 3.1, -2.7), (-1.15, 2.35, -0.25), 44, hold=LE(29) - 0.3)
key(LS(30) + 0.25, (0.0, 4.45, -0.6), (0.9, 2.4, 0.4), 44)
key(T_OUT_TURN + 0.9, (0.9, 3.6, 2.7), (0.9, 2.4, -0.2), 42)
key(LW(30, "garden") + 0.6, (0.9, 3.6, 7.8), (0.9, 2.3, 2.6), 42)
key(LS(31) + 0.3, (1.6, 4.6, 11.5), (1.0, 2.6, 4.5), 42)
key(END, OPEN_EYE, OPEN_AIM, OPEN_FOV)

_wm = type("WM", (), {})()
for _f in ("box", "add", "ball", "shape", "rod", "leg"):
    setattr(_wm, _f, lambda *a, **k: None)
_wm.box = lambda c, s, k, v=0, R=None: None
world(_wm)                                   # fills WALLS (camera no-go boxes)
SOLIDS = [w for w in WALLS]
def movers(t):
    out = []
    for who, a in ACTORS.items():
        sc = a.spec.scale
        out.append((who, a.head_at(t), 0.6 * sc * a.spec.head_scale))
        o = a.state(t)[0]
        out.append((who + "-body", o + up * 1.9 * sc, 0.5 * sc))
    return out


CAM_REPORT = cam.check(SOLIDS, clear=0.2, out=str(HERE / "camera.json"), movers=movers)
shots = cam.shots(Shot, light="noon", every=2, sd=0.04, rush=((LS(10) - 0.2, LS(10) + 0.45),))

# ------------------------------------------------------------------------------------------------ sound (recorded CC0 foley, onsets on the action frames)
SFX = []


def sfx(t, kind, level, action, pan=0.0, dur=None):
    e = dict(t=snap(t), kind=kind, level=level, action=action, pan=pan)
    if dur:
        e["dur"] = dur
    SFX.append(e)


for j, ts in enumerate(RUN.step_times()):
    if 0.05 <= ts <= T_ARR + 0.4:
        inside = RUN.state(ts)[0][2] < 4.0
        sfx(ts, "step" if inside else "run_step", -9 if inside else -11, f"arjun-step-{j}", pan=0.1)
for j, t in enumerate((0.25, LS(2) + 0.4, LS(3) + 0.3)):
    sfx(t, "box_rattle", -15, f"box-rattle-{j}")
sfx(DOOR_T + 0.02, "door_open", -5, "door")
sfx(T_SET0, "box_set", -7, "box-set")
sfx(LS(5) + 0.15, "paper", -12, "paper-turn")
sfx(LW(6, "shakes"), "cloth", -14, "shake-1")
sfx(T_EP_SET, "egg_set", -8, "egg-p-set")
sfx(LW(6, "shakes", 2), "cloth", -14, "shake-2")
sfx(LS(7) + 0.1, "cloth", -13, "priya-hips")
sfx(T_CRACK, "egg_crack", -3, "egg-crack")
sfx(T_CRACK + 0.25, "splat", -8, "yolk-in-bowl")
for j, ts in enumerate(N_IN.step_times()):
    if LS(10) - 1.0 <= ts <= T_H + 0.5:
        sfx(ts, "soft_step", -13, f"nani-step-{j}", pan=-0.2)
sfx(T_H, "handoff", -7, "box-handoff")
sfx(T_PUT, "box_set", -7, "box-put")
sfx(T_LAY1, "egg_set", -8, "egg1-lay")
sfx(T_SPIN1, "egg_spin", -6, "egg1-spin")
sfx(T_STOP1, "egg_stop", -6, "egg1-stop")
sfx(T_LAY2, "egg_set", -8, "egg2-lay")
sfx(T_SPIN2, "egg_wobble", -6, "egg2-spin")
sfx(T_STOP2, "egg_stop", -6, "egg2-stop")
sfx(T_RE2, "egg_wobble", -9, "egg2-restart")
sfx(LW(18, "Wait"), "cloth", -13, "priya-clutch")
sfx(LW(19, "boiled"), "egg_spin", -8, "cut1-spin")
sfx(LW(20, "Stop"), "egg_stop", -7, "cut1-stop")
sfx(LW(21, "Spin"), "egg_wobble", -8, "cut2-spin")
sfx(LW(22, "stops"), "egg_stop", -7, "cut2-stop")
sfx(LW(23, "drags"), "egg_wobble", -10, "cut2-restart")
sfx(LW(25, "tries") + 0.4, "paper", -11, "paper-down")
sfx(LW(25, "Spin"), "egg_wobble", -7, "papa-spin")
sfx(LW(25, "stop"), "egg_stop", -7, "papa-stop")
sfx(LW(25, "spins"), "egg_wobble", -9, "papa-restart")
sfx(LW(26, "thumbs") - 0.25, "cloth", -14, "papa-thumbs")
sfx(LS(27) + 0.9, "egg_set", -8, "sort-plate")
sfx(LS(27) + 1.8, "egg_set", -8, "sort-bowl")
sfx(T_EH, "handoff", -10, "egg-handoff")
sfx(N_T3.t1 + 0.25, "egg_set", -8, "egg-last-lay")
sfx(LW(29, "spins"), "egg_spin", -6, "egg-last-spin")
sfx(T_OUT_PICK, "box_set", -10, "box-pick")
for j, ts in enumerate(OUT.step_times()):
    if ts <= END - 0.2:
        sfx(ts, "step", -10 if ts < LS(31) else -14, f"arjun-out-step-{j}")

# ------------------------------------------------------------------------------------------------ scene
scene = Scene(length=END, shots=shots, world=world, animate=animate, cast=(), cues=(), shader=A.shader())
scene.stiick_sfx = SFX
scene.stiick_camera = "one_take"
scene.stiick_camera_report = CAM_REPORT
scene.stiick_beats = BEATS
scene.stiick_sheets = dict(cast=list(CAST), views=[
    ("outside", 1.0, (13.0, 12.5, 47.0), (2.5, 4.8, 14.0), 40.0),
    ("outside-door", DOOR_T + 1.2, (7.0, 4.2, 15.0), (1.2, 3.0, 4.0), 42.0),
    ("inside-wide", LS(12) + 0.5, (6.6, 5.6, 3.3), (-1.0, 2.4, -4.2), 56.0),
    ("inside-ceiling", LS(16), (-5.6, 2.6, 2.6), (1.5, 5.8, -6.0), 62.0),
    ("hallway", LS(9) + 2.0, (-3.0, 3.4, -1.4), (-11.0, 2.8, 0.3), 46.0),
])
EV = lambda id, t, r, name: act.Event(id, t, radius=r, name=name)  # noqa: E731
scene.stiick_actions = [
    RUN, N_IN, *HANDOFFS,
    *[GID[k] for k in ("papa-palm", "arjun-ear", "priya-hips", "nani-glasses", "nani-waveoff", "nani-stop1", "nani-stop2", "priya-clutch",
                       "nani-explain", "nani-hold", "papa-thumbs")],
    EV("egg1-spin", LW(13, "whirls"), 0.1, "egg1"), EV("egg-crack", T_CRACK + 0.05, 0.12, "crack"),
    EV("egg2-restart", T_RE2 + 0.3, 0.1, "egg2"), EV("cut-swirl", LW(22, "swirling"), 0.1, "swirl"),
]
