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
T_MARCH = word("marched") - 0.9     # he scoffs in place through "ridiculous", then marches (a short walk keeps him
                                    # well clear of Ren's side wall at the start of the shot)
T_BANG = word("banged")
T_ALL = word("all") - 0.3            # line 5: "It all came down at once."
T_HIT = word("down") + 0.04          # the roof load lands on Pip
T_SLIDE = T_HIT - 1.15               # it starts to slide 1.15 s before
T_DROP = T_HIT - 0.5                 # and leaves the eave 0.5 s before

REN_HOUSE, PIP_HOUSE, W, H = V(-7, 0, -10), V(8, 0, -10), 7.0, 6.0
D = 0.86 * W
REN_AT = V(-5.1, 0, -5.4)
PIP_STOP = V(2.9, 0, -10.0)    # mid-wall, between the side windows, 1.6 m off the wall (1.35 m off its sills)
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

# shot 3: wide on Pip's side of the street; he scoffs, marches to his own side wall and bangs on it. The lens stays on
# the open side (x below Pip's, away from the wall), slightly high and close to Pip's own line, and Pip stops 1.6 m off
# the wall: seen this way the wall's windows, transom bars and far edge sit >= 0.1 frame-heights clear of his face and
# nose (checked 2026-12-21 by projecting the house() fixtures on screen for every key of shots 3 and 4).
neighbor = Shot(
    "neighbor",
    T_NEIGHBOR,
    [
        (T_NEIGHBOR, (PIP_FROM[0] + 1.2, 3.4, -1.8), (PIP_FROM[0] + 0.6, 2.8, PIP_STOP[2]), 50),
        (T_MARCH, (PIP_FROM[0] + 1.3, 3.5, -1.9), (PIP_FROM[0] + 0.8, 2.85, PIP_STOP[2]), 50),
        (T_BANG, (2.6, 4.4, -2.5), (PIP_STOP[0] + 0.6, 3.3, PIP_STOP[2]), 50),
        (T_ALL + 0.4, (2.6, 4.4, -2.4), (PIP_STOP[0] + 0.6, 3.35, PIP_STOP[2]), 50),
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
    # breaking up, lands on him in a burst of powder
    if t < T_DROP:
        u = max(0.0, t - T_SLIDE) / (T_DROP - T_SLIDE)
        c = LOAD0 + DOWNHILL * SLIDE * u * u
        snow_load(m, c, roll(SLOPE), split=0.08 * u)
        if t >= T_SLIDE:
            m.air.powder(c + V(-1.0, 0.1, 0), (t - T_SLIDE) * 1.1, 1.2)
            m.air.powder(c + V(0.9, 0.3, 0.4), (t - T_SLIDE) * 0.9, 0.8)
    elif t < T_HIT:
        u = (t - T_DROP) / (T_HIT - T_DROP)
        c = lerp(EAVE, cap + V(0, 0.6, 0), u * u)
        R = roll(SLOPE * (1 - u) - 0.5 * u)
        snow_load(m, c, R, split=0.08 + 0.45 * u, drop=0.5 * u * u, shrink=1 - 0.25 * u)
        m.air.powder(c, u * 0.8, 1.0)
        m.air.powder(c + V(0.6, 0.5, 0.3), u * 0.7, 1.4)
    else:
        age = t - T_HIT
        grow = ease(0, 0.12, age)
        m.ball(cap + V(0, 0.08, 0), V(0.62, 0.36, 0.6) * (0.6 + 0.4 * grow), 24, 0.6)
        m.ball(cap + V(0.28, 0.2, 0.1), V(0.3, 0.22, 0.28) * grow, 24, 0.2)
        m.ball(cap + V(-0.25, 0.18, -0.12), V(0.26, 0.2, 0.25) * grow, 24, 0.9)
        m.ball(V(PIP_STOP[0], 0.0, PIP_STOP[2]), V(1.3, 1.9, 1.25) * grow, 24, 0.4)
        for k, (dx, dz) in enumerate([(-0.9, 0.6), (0.7, 0.8), (0.2, -1.0), (-1.3, -0.5), (1.1, -0.2)]):
            m.ball(V(PIP_STOP[0] + dx, 0.0, PIP_STOP[2] + dz), V(0.7, 0.5, 0.7) * (1 - 0.25 * (k > 2)) * grow, 24, 0.2 * k)
        m.air.powder(cap, age * 1.4, 1.5)
        m.air.powder(V(PIP_STOP[0], 0.4, PIP_STOP[2]), age * 1.1, 2.0)
        m.air.powder(V(PIP_STOP[0] + 0.8, 0.2, PIP_STOP[2] + 0.6), age * 1.3, 1.4)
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
