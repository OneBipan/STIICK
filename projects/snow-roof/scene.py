"""The warm roof. Beats 1-3 of a nocodehack-style 8-beat short, written for STIICK on the nocodehack/animation-engine
API (Apache-2.0): engine primitives only (terrain, pine, bank, house, characters Ren and Pip, walk, pose, gesture,
Air snow / breath / smoke; solid snow clumps from stiick_fx, the house rule bans translucent powder). Every time is keyed to the narration's word times in words.json next to this file,
so the picture follows the locked voice.

Pip's march, stance and knock come from the STIICK action library (stiick_actions.py = engines/moderngl/tools/
actions.py): the story's actions are scripted in project.json "actions" (copied here as actions.json), their times are
read from words.json, and engines/moderngl/tools/action_check.py measures them on the real frames before any render
(the fist touches the wall on every hit, the hand is on screen and not hidden, Pip faces the wall and stands planted).

Fact (checked): fresh snow is mostly air (new snowfall is about 4-10 % water) and snow is a good insulator, "similar to
the insulation in the ceiling of a house"; snow slides off steep surfaces. Source: NSIDC, Science of Snow,
https://nsidc.org/learn/parts-cryosphere/snow/science-snow . Ren, Pip and the falling roof load are invented.
"""

import json
import re
from math import pi, sin
from pathlib import Path

import numpy as np

from engine.animation import gesture
from engine.camera import Shot
from engine.characters import pose
from engine.characters.presets import pip, ren
from engine.core import V, ease, lerp, roll
from engine.environments import bank, house, pine, terrain
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
import sys  # noqa: E402
sys.path.insert(0, str(HERE))
import stiick_actions as act  # noqa: E402
from stiick_props import house as plain_house  # noqa: E402
import stiick_fx as fx  # noqa: E402  (solid debris: the house effects rule bans air.powder)
WORDS = json.loads((HERE / "words.json").read_text(encoding="utf-8-sig"))
SCRIPT = re.findall(r"\S+", (HERE / "script.txt").read_text(encoding="utf-8-sig")) if (HERE / "script.txt").exists() else []


def _n(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def word(w, nth=1, end=False):
    """start (or end) time of the nth spoken `w`; if the recogniser heard it differently, the word at the same
    position in the script is used instead"""
    k = 0
    for x in WORDS:
        if _n(x["w"]) == _n(w):
            k += 1
            if k == nth:
                return float(x["e" if end else "s"])
    hits = [i for i, x in enumerate(SCRIPT) if _n(x) == _n(w)]
    i = hits[nth - 1] if len(hits) >= nth else len(WORDS) // 2
    x = WORDS[min(len(WORDS) - 1, round(i * len(WORDS) / max(1, len(SCRIPT))))]
    return float(x["e" if end else "s"])


END = float(WORDS[-1]["e"]) + 1.3
T_YOU = word("you") - 0.12           # line 2: "You see, fresh snow is mostly trapped air..."
T_BLANKET = word("blanket")
T_NEIGHBOR = word("neighbor") - 0.35  # line 3: "His neighbor Pip thought that was ridiculous."
ACTS = act.Script(HERE)              # project.json "actions" with times on words.json
T_MARCH = ACTS.time(ACTS.get("march"), "start")    # he sets off while the line calls him silly (C's timing)
T_ARRIVE = ACTS.time(ACTS.get("march"), "arrive")  # and is at his wall, feet closing into a stance, before the knock
HITS = ACTS.hits("bang")           # fist on the wall: first on "banged", then every 0.3 s
T_BANG = word("banged")
T_ALL = word("all") - 0.3            # line 5: "It all came down at once."
T_HIT = word("down") + 0.04          # the roof load lands on Pip
T_SLIDE = T_HIT - 1.15               # it starts to slide 1.15 s before
T_DROP = T_HIT - 0.5                 # and leaves the eave 0.5 s before

REN_HOUSE, PIP_HOUSE, W, H = V(-7, 0, -10), V(8, 0, -10), 7.0, 6.0
D = 0.86 * W
REN_AT = V(-5.1, 0, -5.4)
WEST_WALL = PIP_HOUSE[0] - W / 2   # x of Pip's own side wall (the engine house's main box face, x = 4.5)
PIP_STOP = V(WEST_WALL - 0.55, 0, -10.0)   # mid-wall, 0.55 m off the wall; that wall's window panes and transom bars
                                           # are left out (stiick_props.house plain=("west",)) so nothing sits behind
                                           # his face while he knocks
PIP_FROM = V(-1.868, 0, -10.0)       # style C's march start (26b2fa6), so the shot opens with Ren's house on the left
WALL = act.Surface("pip_house.west_wall", point=(WEST_WALL, 0, PIP_HOUSE[2]), normal=(-1, 0, 0), size=(D, H))
MARCH = act.Walk("march", pip, PIP_FROM, PIP_STOP, T_MARCH, T_ARRIVE, stride=0.85, brake=0.6, settle=0.3, stand_lean=-0.05)
BANG = act.Knock("bang", MARCH, WALL, HITS, side=-1)   # his left hand: the one nearer the camera
SLOPE = 0.48
DOWNHILL = V(-np.cos(SLOPE), -np.sin(SLOPE), 0)
SLIDE = 1.6
LOAD0 = PIP_HOUSE + V(-2.9, H + 0.119 * W + 0.51 - 0.9 * np.tan(SLOPE) + 0.55, PIP_STOP[2] - PIP_HOUSE[2])
EAVE = LOAD0 + DOWNHILL * SLIDE


def ground(x, z):
    return np.maximum(-z - 15, 0) * (0.22 + 0.08 * np.sin(x * 0.37 + z * 0.21)) + 0.04 * np.sin(x * 0.9) * np.sin(z * 0.7)


def world(m):
    terrain(m, np.linspace(-60, 60, 110), np.linspace(-70, 30, 100), ground)
    # Ren's east wall keeps its lit windows but not their transom bars: at the start of shot 3 the far one sits right
    # beside Pip's head (0.02 frame heights off it when projected)
    plain_house(m, REN_HOUSE, W, H, 0.42, no_transom=("east",))
    plain_house(m, PIP_HOUSE, W, H, 0.62, plain=("west",))
    rng = np.random.default_rng(11)
    for i in range(80):
        x, z = rng.uniform(-30, 30), rng.uniform(-40, -16)
        pine(m, V(x, float(ground(x, z)) - 0.1, z), rng.uniform(5, 13), i)
    for i, (x, z, h) in enumerate([(-13, -6, 7), (-15, -11, 9), (14, -5, 7), (16, -12, 9), (0.5, -14, 8), (-1.5, -12.5, 6)]):
        pine(m, V(x, 0, z), h, i)
        bank(m, V(x, 0.05, z), (1.7, 0.6, 1.4))
    for x, z, s in [(-10.5, -3.5, 1.2), (-2.5, -4.2, 0.9), (11.5, -4.0, 1.1), (1.8, -12.6, 1.0), (-3.0, 1.5, 1.3), (5.5, 1.0, 1.0)]:
        bank(m, V(x, 0.03, z), (1.4 * s, 0.45 * s, 1.1 * s))


# House style framing: mostly wide so the whole place reads (houses, roofs, the street of snow), one medium opening
# on Ren's smile; no constant creep (the house style punches in gently only on the marked words, then eases back).

# shot 1: medium on Ren, who smiles; the camera rises and pulls back over his house so the whole snowy roof shows on "roof"
night = Shot(
    "refused",
    0,
    [
        (-0.4, (-4.4, 2.5, 0.6), (-5.2, 2.55, -5.4), 46),
        (word("refused") + 0.3, (-4.2, 2.7, 1.2), (-5.25, 2.75, -5.5), 47),
        (word("roof") + 0.15, (-2.4, 8.6, 5.8), (-7.0, 4.6, -10), 52, -2),
        (T_YOU + 0.5, (-2.3, 8.7, 6.1), (-7.0, 4.6, -10), 52, -2),
    ],
    light="dusk",
    shadow=((0, 0, -8), 24),
    sd=0.3,
)

# shot 2: over the roof's snow, one glide back that lands on the whole warm house exactly on "blanket"
blanket = Shot(
    "blanket",
    T_YOU,
    [
        (T_YOU, (-4.4, 10.4, -1.6), (-7.2, 8.0, -9.6), 46),
        (T_YOU + 0.8, (-4.3, 10.3, -1.2), (-7.2, 7.9, -9.6), 47),
        (T_BLANKET, (-1.2, 4.8, 8.2), (-6.6, 4.9, -9.5), 52, 1.5),
        (T_NEIGHBOR + 0.4, (-1.0, 4.8, 8.5), (-6.6, 4.9, -9.5), 52, 1.5),
    ],
    light="dusk",
    shadow=((0, 0, -8), 24),
    sd=0.3,
)

# shot 3 (style C's keys, commit 26b2fa6): Pip by his own house; he marches to the side wall under the eave and bangs
# on it. The lens leads him on his right (+x) side so his face reads; at the wall it stays left of the wall plane so
# nothing on the wall hides him (the wall's own window panes and bars are left out, see world()). No creep (house).
neighbor = Shot(
    "neighbor",
    T_NEIGHBOR,
    [
        (T_NEIGHBOR, (PIP_FROM[0] + 1.6, 2.35, -3.6), (PIP_FROM[0] + 0.2, 2.4, PIP_STOP[2]), 46),
        (T_NEIGHBOR + 0.75, (PIP_FROM[0] + 1.8, 2.35, -3.5), (PIP_FROM[0] + 0.4, 2.4, PIP_STOP[2]), 47),
        (T_BANG, (PIP_STOP[0] - 0.3, 2.6, -2.7), (PIP_STOP[0] - 0.2, 2.6, PIP_STOP[2]), 49),
        (T_ALL + 0.4, (PIP_STOP[0] - 0.3, 2.65, -2.6), (PIP_STOP[0] - 0.2, 2.65, PIP_STOP[2]), 49),
    ],
    light="dusk",
    shadow=((2, 0, -8), 20),
    sd=0.3,
)

# shot 4: wide and a little high from the open side: the roof load, the eave and Pip in one frame; the load slides,
# falls and lands on him on "down" (the house style's gentle punch-in), then the lens eases down to Pip half buried
down = Shot(
    "down",
    T_ALL,
    [
        (T_ALL, (2.6, 4.6, -1.5), (PIP_STOP[0] + 0.4, 3.9, PIP_STOP[2]), 52),
        (T_HIT, (2.6, 4.6, -1.55), (PIP_STOP[0] + 0.4, 3.8, PIP_STOP[2]), 52),
        (T_HIT + 1.2, (2.6, 4.4, -1.6), (PIP_STOP[0] + 0.2, 2.9, PIP_STOP[2]), 52),
        (END + 0.5, (2.6, 4.4, -1.6), (PIP_STOP[0] + 0.2, 2.9, PIP_STOP[2]), 52),
    ],
    light="dusk",
    shadow=((2, 0, -8), 20),
    sd=0.3,
)


# the roof load as snow, not a slab: a soft cluster of rounded lumps with a curled lip at its downhill edge (local x is
# down the slope, y off the roof, z along the ridge); it breaks into pieces as it falls
LUMPS = [((-0.1, 0.0, -0.85), (1.2, 0.36, 0.45), 0.2), ((0.05, 0.02, -0.3), (1.25, 0.4, 0.42), 0.7),
         ((-0.05, 0.0, 0.3), (1.2, 0.38, 0.44), 0.4), ((0.1, 0.01, 0.85), (1.15, 0.35, 0.42), 0.9),
         ((0.3, 0.3, -0.5), (0.7, 0.3, 0.55), 0.1), ((-0.2, 0.3, 0.4), (0.75, 0.32, 0.6), 0.6),
         ((0.55, 0.22, 0.65), (0.5, 0.25, 0.4), 0.3), ((0.2, 0.42, 0.0), (0.45, 0.2, 0.4), 0.8),
         ((-1.15, 0.06, -0.7), (0.38, 0.32, 0.46), 0.5), ((-1.2, 0.08, 0.0), (0.4, 0.34, 0.5), 0.2),
         ((-1.15, 0.05, 0.7), (0.36, 0.3, 0.45), 0.7)]


def snow_load(m, c, R, split=0.0, drop=0.0, shrink=1.0):
    for j, (off, r, v) in enumerate(LUMPS):
        o = V(*off) * (1 + split)
        sag = V(0, -drop * (0.4 + 0.6 * ((j * 0.618) % 1)), 0)
        m.ball(c + R @ o + sag, V(*r) * shrink, 24, v, R)


def animate(m, t):
    # Ren in front of his house, pleased with himself
    ren_face = "blink" if 1.9 < t < 2.03 or 7.4 < t < 7.53 else "smile"
    h, Hr = pose(m, t, ren, REN_AT, 0.28, turn=0.12 * sin(0.7 * t), nod=0.04 * sin(2.1 * t), expression=ren_face)
    m.air.breath(h, Hr, t)
    # chimney smoke over Ren's warm house
    m.air.smoke(REN_HOUSE + V(0.23 * W, H + 0.4 * W + 0.34, 0), t, 1.2)

    # Pip: scoffs (feet together), marches to the wall, settles into a planted stance, knocks on it with his fist
    # (stiick_actions Walk + Knock), looks up, gets buried
    look_up = ease(T_SLIDE - 0.2, T_SLIDE + 0.25, t) * (1 - ease(T_HIT, T_HIT + 0.3, t))
    if t < T_MARCH:
        face = "squint"
    elif t < T_SLIDE:
        face = "determined"
    elif t < T_HIT:
        face = "surprised"
    else:
        face = "blink" if t < T_HIT + 0.18 else "surprised" if t < T_HIT + 1.6 else "sad"
    scoff = 0.3 * gesture(t, T_NEIGHBOR + 0.15, T_MARCH + 0.2) * sin(9 * t)
    p, Hp = MARCH.pose(
        m,
        t,
        act=[BANG],
        turn=-0.6 + 0.3 * ease(T_MARCH, T_MARCH + 0.5, t) - 0.6 * ease(T_BANG - 0.3, T_BANG + 0.1, t)
        + 0.3 * ease(T_SLIDE - 0.2, T_SLIDE + 0.3, t) + scoff,
        nod=0.05 * sin(6 * t) - 0.42 * look_up,
        expression=face,
    )
    m.air.breath(p, Hp, t)
    # each knock shows: solid snow flecks at the fist and a sprinkle of snow shaken off the eave right above him
    BANG.puff(m, t)
    for k, h in enumerate(HITS):   # a few solid snow clumps shaken off the eave right above him on each knock
        fx.debris(m, t, h + 0.05, V(WEST_WALL - 0.3, 5.9, PIP_STOP[2] + 0.2 - 0.35 * k), n=3, kind="clump", k=24, size=0.09, speed=(0.1, 0.4), up_speed=0.0, floor=0.0, life=1.2, seed=20 + k)
    cap = p + Hp @ V(0, 0.46, 0)

    # the extra load of snow on Pip's roof (his left roof half): sits, slides down the slope, falls from the eave
    # breaking up, lands on him and throws solid clumps of snow
    if t < T_DROP:
        u = max(0.0, t - T_SLIDE) / (T_DROP - T_SLIDE)
        c = LOAD0 + DOWNHILL * SLIDE * u * u
        snow_load(m, c, roll(SLOPE), split=0.08 * u)
        act.event(m, "roof_load", c)
        if t >= T_SLIDE:
            pass
    elif t < T_HIT:
        u = (t - T_DROP) / (T_HIT - T_DROP)
        c = lerp(EAVE, cap + V(0, 0.6, 0), u * u)
        R = roll(SLOPE * (1 - u) - 0.5 * u)
        snow_load(m, c, R, split=0.08 + 0.45 * u, drop=0.5 * u * u, shrink=1 - 0.25 * u)
        act.event(m, "roof_load", c)
        fx.debris(m, t, T_DROP, EAVE, n=6, kind="clump", k=24, size=0.18, speed=(0.3, 0.8), up_speed=0.2, floor=0.0, life=2.0, seed=7)
    else:
        age = t - T_HIT
        grow = ease(0, 0.12, age)
        m.ball(cap + V(0, 0.08, 0), V(0.62, 0.36, 0.6) * (0.6 + 0.4 * grow), 24, 0.6)
        act.event(m, "roof_load", cap + V(0, 0.08, 0))
        m.ball(cap + V(0.28, 0.2, 0.1), V(0.3, 0.22, 0.28) * grow, 24, 0.2)
        m.ball(cap + V(-0.25, 0.18, -0.12), V(0.26, 0.2, 0.25) * grow, 24, 0.9)
        m.ball(V(PIP_STOP[0], 0.0, PIP_STOP[2]), V(1.3, 1.9, 1.25) * grow, 24, 0.4)
        for k, (dx, dz) in enumerate([(-0.9, 0.6), (0.7, 0.8), (0.2, -1.0), (-1.3, -0.5), (1.1, -0.2)]):
            m.ball(V(PIP_STOP[0] + dx, 0.0, PIP_STOP[2] + dz), V(0.7, 0.5, 0.7) * (1 - 0.25 * (k > 2)) * grow, 24, 0.2 * k)
        fx.debris(m, t, T_HIT, cap, n=9, kind="clump", k=24, size=0.16, speed=(1.0, 2.2), up_speed=1.4, floor=0.0, life=3.0, seed=9)
    m.air.snow(m.eye, t)


steps = MARCH.step_times()
scene = Scene(
    length=round(END * 30) / 30,
    shots=[night, blanket, neighbor, down],
    world=world,
    cast=(ren, pip),
    animate=animate,
    cues=[(t, "step") for t in steps]
    + [(h, "click") for h in HITS] + [(T_SLIDE, "crack"), (T_DROP, "pass"), (T_HIT, "thump"), (T_HIT + 1.5, "chime")],
)
# the scripted actions, measured by engines/moderngl/tools/action_check.py before any frame is rendered
# (event radius = the object's half-size: the roof load is a lump cluster ~1.3 m from its centre to its near edge)
scene.stiick_actions = [MARCH, BANG, act.Event("load-leaves-eave", T_DROP, radius=1.4, name="roof_load"),
                        act.Event("load-lands", T_HIT, radius=0.7, name="roof_load")]
