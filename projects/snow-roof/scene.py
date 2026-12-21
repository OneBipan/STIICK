"""The warm roof. Beats 1-3 of a nocodehack-style 8-beat short, written for STIICK on the nocodehack/animation-engine
API (Apache-2.0): engine primitives only (terrain, pine, bank, house, characters Ren and Pip, walk, pose, gesture,
Air snow / breath / smoke / powder). Every time is keyed to the narration's word times in words.json next to this file,
so the picture follows the locked voice.

Fact (checked): fresh snow is mostly air (new snowfall is about 4-10 % water) and snow is a good insulator, "similar to
the insulation in the ceiling of a house"; snow slides off steep surfaces. Source: NSIDC, Science of Snow,
https://nsidc.org/learn/parts-cryosphere/snow/science-snow . Ren, Pip and the falling roof load are invented.
"""

import json
import re
from math import pi, sin
from pathlib import Path

import numpy as np

from engine.animation import gesture, turn, walk
from engine.camera import Shot
from engine.characters import pose
from engine.characters.presets import pip, ren
from engine.core import V, ease, lerp, roll
from engine.environments import bank, house, pine, terrain
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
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
T_MARCH = T_NEIGHBOR + 0.75        # he is already marching while the line calls him silly
T_BANG = word("banged")
T_ALL = word("all") - 0.3            # line 5: "It all came down at once."
T_HIT = word("down") + 0.04          # the roof load lands on Pip
T_SLIDE = T_HIT - 1.15               # it starts to slide 1.15 s before
T_DROP = T_HIT - 0.5                 # and leaves the eave 0.5 s before

REN_HOUSE, PIP_HOUSE, W, H = V(-7, 0, -10), V(8, 0, -10), 7.0, 6.0
D = 0.86 * W
REN_AT = V(-5.1, 0, -5.4)
PIP_STOP = V(3.72, 0, -10.0)   # mid-wall, between the side windows, 0.8 m from the wall
CAD, STRIDE = 2.2, 0.81
SPEED = CAD * STRIDE
BRAKE = 0.6
WALK = max(0.3, (T_BANG - 0.1 - T_MARCH) - BRAKE)
PIP_FROM = PIP_STOP - V(SPEED * (WALK + BRAKE / 2), 0, 0)
SLOPE = 0.48
DOWNHILL = V(-np.cos(SLOPE), -np.sin(SLOPE), 0)
SLIDE = 1.6
LOAD0 = PIP_HOUSE + V(-2.9, H + 0.119 * W + 0.51 - 0.9 * np.tan(SLOPE) + 0.55, PIP_STOP[2] - PIP_HOUSE[2])
EAVE = LOAD0 + DOWNHILL * SLIDE


def ground(x, z):
    return np.maximum(-z - 15, 0) * (0.22 + 0.08 * np.sin(x * 0.37 + z * 0.21)) + 0.04 * np.sin(x * 0.9) * np.sin(z * 0.7)


def world(m):
    terrain(m, np.linspace(-60, 60, 110), np.linspace(-70, 30, 100), ground)
    house(m, REN_HOUSE, W, H, 0.42)
    house(m, PIP_HOUSE, W, H, 0.62)
    rng = np.random.default_rng(11)
    for i in range(80):
        x, z = rng.uniform(-30, 30), rng.uniform(-40, -16)
        pine(m, V(x, float(ground(x, z)) - 0.1, z), rng.uniform(5, 13), i)
    for i, (x, z, h) in enumerate([(-13, -6, 7), (-15, -11, 9), (14, -5, 7), (16, -12, 9), (0.5, -14, 8), (-1.5, -12.5, 6)]):
        pine(m, V(x, 0, z), h, i)
        bank(m, V(x, 0.05, z), (1.7, 0.6, 1.4))
    for x, z, s in [(-10.5, -3.5, 1.2), (-2.5, -4.2, 0.9), (11.5, -4.0, 1.1), (1.8, -12.6, 1.0), (-3.0, 1.5, 1.3), (5.5, 1.0, 1.0)]:
        bank(m, V(x, 0.03, z), (1.4 * s, 0.45 * s, 1.1 * s))


# shot 1: close on Ren, who smiles; the camera rises over his house so the snowy roof fills the frame on "roof"
night = Shot(
    "refused",
    0,
    [
        (-0.4, (-4.35, 2.6, -1.75), (-5.15, 2.65, -5.4), 44),
        (word("refused") + 0.3, (-4.15, 2.75, -1.35), (-5.2, 2.8, -5.5), 45),
        (word("roof") + 0.15, (-2.6, 5.9, 4.6), (-7.0, 6.4, -10), 50, -2),
        (T_YOU + 0.5, (-2.45, 6.1, 4.9), (-7.0, 6.5, -10), 50, -2),
    ],
    light="dusk",
    shadow=((0, 0, -8), 24),
    sd=0.3,
)

# shot 2: close on the roof's snow, one glide back that lands on the whole warm house exactly on "blanket"
blanket = Shot(
    "blanket",
    T_YOU,
    [
        (T_YOU, (-5.2, 9.7, -3.4), (-7.4, 8.2, -9.6), 40),
        (T_YOU + 0.8, (-5.0, 9.6, -2.9), (-7.4, 8.1, -9.6), 41),
        (T_BLANKET, (-1.6, 4.6, 6.4), (-6.6, 5.0, -9.5), 52, 1.5),
        (T_NEIGHBOR + 0.4, (-1.3, 4.5, 6.8), (-6.6, 5.0, -9.5), 52, 1.5),
    ],
    light="dusk",
    shadow=((0, 0, -8), 24),
    sd=0.3,
)

# shot 3: Pip by his own house; he marches to the side wall under the eave and bangs on it. The lens leads him on his
# right (+x) side so his face reads; at the wall it stays left of the wall plane so nothing on the wall hides him.
neighbor = Shot(
    "neighbor",
    T_NEIGHBOR,
    [
        (T_NEIGHBOR, (PIP_FROM[0] + 1.6, 2.35, -3.6), (PIP_FROM[0] + 0.2, 2.4, PIP_STOP[2]), 46),
        (T_MARCH, (PIP_FROM[0] + 1.8, 2.35, -3.5), (PIP_FROM[0] + 0.4, 2.4, PIP_STOP[2]), 47),
        (T_BANG, (PIP_STOP[0] - 0.3, 2.6, -2.7), (PIP_STOP[0] - 0.2, 2.6, PIP_STOP[2]), 49),
        (T_ALL + 0.4, (PIP_STOP[0] - 0.3, 2.65, -2.6), (PIP_STOP[0] - 0.2, 2.65, PIP_STOP[2]), 49),
    ],
    light="dusk",
    shadow=((2, 0, -8), 20),
    sd=0.3,
)

# shot 4: low, in front of the house corner, looking up past Pip to the eave; the load slides, falls and lands on
# him on "down", then the lens eases back to Pip half buried
down = Shot(
    "down",
    T_ALL,
    [
        (T_ALL, (PIP_STOP[0] - 0.3, 1.6, -4.6), (PIP_STOP[0] - 0.15, 4.3, PIP_STOP[2] - 0.1), 54),
        (T_HIT, (PIP_STOP[0] - 0.3, 1.65, -4.65), (PIP_STOP[0] - 0.15, 3.9, PIP_STOP[2] - 0.1), 54),
        (T_HIT + 1.2, (PIP_STOP[0] - 0.35, 2.3, -3.4), (PIP_STOP[0] - 0.1, 2.5, PIP_STOP[2]), 50),
        (END + 0.5, (PIP_STOP[0] - 0.35, 2.35, -3.3), (PIP_STOP[0] - 0.1, 2.5, PIP_STOP[2]), 49),
    ],
    light="dusk",
    shadow=((2, 0, -8), 20),
    sd=0.3,
)


def pip_clock(t):
    u = t - T_MARCH
    if u <= 0:
        return 0.0
    b = min(BRAKE, max(0.0, u - WALK))
    return min(u, WALK) + b - b * b / (2 * BRAKE)


def animate(m, t):
    # Ren in front of his house, pleased with himself
    ren_face = "blink" if 1.9 < t < 2.03 or 7.4 < t < 7.53 else "smile"
    h, Hr = pose(m, t, ren, REN_AT, 0.28, turn=0.12 * sin(0.7 * t), nod=0.04 * sin(2.1 * t), expression=ren_face)
    m.air.breath(h, Hr, t)
    # chimney smoke over Ren's warm house
    m.air.smoke(REN_HOUSE + V(0.23 * W, H + 0.4 * W + 0.34, 0), t, 1.2)

    # Pip: scoffs, marches to the wall, bangs on it, looks up, gets buried
    look_up = ease(T_SLIDE - 0.2, T_SLIDE + 0.25, t) * (1 - ease(T_HIT, T_HIT + 0.3, t))
    bang = gesture(t, T_BANG - 0.05, T_BANG + 1.1)
    if t < T_MARCH:
        face = "squint"
    elif t < T_SLIDE:
        face = "determined"
    elif t < T_HIT:
        face = "surprised"
    else:
        face = "blink" if t < T_HIT + 0.18 else "surprised" if t < T_HIT + 1.6 else "sad"
    scoff = 0.3 * gesture(t, T_NEIGHBOR + 0.15, T_MARCH + 0.2) * sin(9 * t)
    p, Hp = walk(
        m,
        pip_clock(t),
        pip,
        PIP_FROM,
        pi / 2,
        stride=STRIDE,
        cadence=CAD,
        turn=-0.6 + 0.3 * ease(T_MARCH, T_MARCH + 0.5, t) - 0.6 * ease(T_BANG - 0.3, T_BANG + 0.1, t)
        + 0.3 * ease(T_SLIDE - 0.2, T_SLIDE + 0.3, t) + scoff,
        nod=0.05 * sin(6 * t) - 0.42 * look_up,
        wave=bang,
        expression=face,
    )
    m.air.breath(p, Hp, t)
    cap = p + Hp @ V(0, 0.46, 0)

    # the extra load of snow on Pip's roof (his left roof half): sits, slides down the slope, falls from the eave
    if t < T_DROP:
        u = max(0.0, t - T_SLIDE) / (T_DROP - T_SLIDE)
        c = LOAD0 + DOWNHILL * SLIDE * u * u
        m.box(c, V(2.4, 0.8, 2.3), 24, 0, roll(SLOPE))
        m.ball(c + V(0.3, 0.35, 0.2), V(0.9, 0.42, 0.8), 24, 0, roll(SLOPE))
        if t >= T_SLIDE:
            m.air.powder(c + V(-1.0, 0.1, 0), (t - T_SLIDE) * 1.1, 1.2)
    elif t < T_HIT:
        u = (t - T_DROP) / (T_HIT - T_DROP)
        c = lerp(EAVE, cap + V(0, 0.6, 0), u * u)
        R = roll(SLOPE * (1 - u) - 0.5 * u)
        m.box(c, V(2.4, 0.8, 2.3) * (1 - 0.3 * u), 24, 0, R)
        m.ball(c + V(0.3, 0.35, 0.2), V(0.9, 0.42, 0.8), 24, 0, R)
        m.air.powder(c, u * 0.8, 1.0)
    else:
        age = t - T_HIT
        grow = ease(0, 0.12, age)
        m.ball(cap + V(0, 0.08, 0), V(0.62, 0.36, 0.6) * (0.6 + 0.4 * grow), 24)
        m.ball(V(PIP_STOP[0], 0.0, PIP_STOP[2]), V(1.3, 1.9, 1.25) * grow, 24)
        for dx, dz in [(-0.9, 0.6), (0.7, 0.8), (0.2, -1.0)]:
            m.ball(V(PIP_STOP[0] + dx, 0.0, PIP_STOP[2] + dz), V(0.7, 0.5, 0.7) * grow, 24)
        m.air.powder(cap, age * 1.4, 1.5)
        m.air.powder(V(PIP_STOP[0], 0.4, PIP_STOP[2]), age * 1.1, 2.0)
    m.air.snow(m.eye, t)


steps = [T_MARCH + j / CAD for j in range(int((WALK + BRAKE / 2) * CAD) + 1)]
scene = Scene(
    length=round(END * 30) / 30,
    shots=[night, blanket, neighbor, down],
    world=world,
    cast=(ren, pip),
    animate=animate,
    cues=[(t, "step") for t in steps]
    + [(T_BANG + 0.05, "click"), (T_BANG + 0.32, "click"), (T_BANG + 0.6, "click"), (T_SLIDE, "crack"), (T_DROP, "pass"), (T_HIT, "thump"),
       (T_HIT + 1.5, "chime")],
)
