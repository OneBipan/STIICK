"""us-test: a ~20 s TEST of the dynamic-camera branch on the Dec 22 look (nocodehack/animation-engine, Apache-2.0,
patched by engines/moderngl/tools/patch_engine.py).

One continuous camera (stiick_onetake): street -> lawn -> follows Max up the path -> through the open front door ->
pans to Dad (shrug) -> orbits 275 deg around Grandma at the kitchen island -> pushes into her phone screen (insert,
no cut) -> whips back to Max's face (jaw drop) -> cranes over the island to the three-shot (thumbs up, Dad in the
background). American suburban house with a shingled gable roof, siding, shutters, porch, lawn, picket fence,
mailbox, trees (Kenney CC0 nature kit) and a furnished interior with a ceiling (Kenney CC0 furniture pack, the
engine's own textured wood floor and painted walls). Characters are the engine's own rigs (Dec 22) with the toon kit:
TOI face layer + 12 expressions, cel ramp, thicker outline, big gloves with poses, female extras for Grandma.

All times come from the narration (stiick_actions.Script: words.json + fit.json line starts).
"""
import sys
from math import atan2, cos, pi, sin
from pathlib import Path

import numpy as np

from engine.camera import Shot
from engine.characters.presets import CharacterSpec
from engine.core import V, ease, lerp, rot, tilt, unit, up
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stiick_actions as act  # noqa: E402
import stiick_onetake as ot  # noqa: E402
import stiick_sets as sets  # noqa: E402
import stiick_storyboard as sb  # noqa: E402
import stiick_toon as toon  # noqa: E402

toon.setup(toon=0.8, outline=1.35, hand=1.3)
S = act.Script(HERE)
WORDS = S.words
snap = act.snap


def LS(n):
    return S.lw(n)


def LE(n):
    return S.lw(n, end=True)


def LW(n, w, nth=1, end=False):
    return S.lw(n, w, nth, end)


END = round((float(WORDS[-1]["e"]) + 1.4) * 30) / 30

# ------------------------------------------------------------------------------------------------ cast (American family)
MAX = toon.look(CharacterSpec("Max", "curl", skin="#ffe0c6", body="#2f6fe0", clothes="#ffffff", hair="#5a3420", hat="#2f6fe0",
                              cheek="#ff9a92", eyes="#3b2b72", mouth="#2a1426", ratio=1.08, band=(1.04, 1.12), expression="smile",
                              scale=0.84), hood=True, hair=True)
GRAN = toon.look(CharacterSpec("Grandma", "swept", skin="#f7dfcc", body="#8a4fb6", clothes="#f7ead0", hair="#dcd9e4", hat="#dcd9e4",
                               cheek="#f39cab", eyes="#3b2b72", mouth="#c8436c", ratio=1.06, band=(1.02, 1.10), expression="smile",
                               female=True, scale=0.93), bun=True, glasses=True, earrings=True, skirt=True, necklace=True)
DAD = toon.look(CharacterSpec("Dad", "plain", skin="#f0c8a4", body="#2f8f5b", clothes="#f1ecdc", hair="#3b2a20", hat="#3b2a20",
                              cheek="#f0968a", eyes="#3b2b72", mouth="#2a1426", ratio=1.05, band=(1.01, 1.09), expression="smile",
                              scale=1.04), hair=True)
NEIGHBOR = toon.look(CharacterSpec("Neighbor", "swept", skin="#e9b48f", body="#e8a33d", clothes="#fff4dc", hair="#7a3b22", hat="#7a3b22",
                                   cheek="#f08a8a", eyes="#3b2b72", mouth="#b8405e", ratio=1.06, band=(1.02, 1.10), expression="smile",
                                   female=True, scale=0.95), skirt=True, earrings=True)
MAIL = toon.look(CharacterSpec("Mailman", "plain", skin="#c98d66", body="#3a5f9e", clothes="#eef2f7", hair="#2a1d18", hat="#2a1d18",
                               cheek="#e98577", eyes="#3b2b72", mouth="#2a1426", ratio=1.05, band=(1.01, 1.09), expression="smile",
                               scale=1.0), cap="#2c4a7c")

# ------------------------------------------------------------------------------------------------ palette + props
P = sets.Palette()
for name, hexv, pat in [
        ("siding", "#a9cbe6", "siding"), ("trim_white", "#f8f6f0", "trim"), ("shingles", "#59606e", "shingles"),
        ("door_red", "#c33b33", "plain"), ("shutter", "#2d4a6e", "plain"), ("window_glass", "#8fbfe0", "plain"),
        ("window_in", "#e6f2fb", "screen"), ("grass", "#6cbc47", "grass"), ("concrete", "#d8d3ca", "concrete"),
        ("asphalt", "#5a5e65", "asphalt"), ("curb", "#cbc6bd", "plain"), ("ceiling", "#f6f3ec", "plain"),
        ("wall_kitchen", "#d9e8df", "plaster"), ("wall_living", "#ece5d6", "plaster"), ("backsplash", "#eef3f4", "tile"), ("counter", "#ece8e0", "plain"),
        ("mailbox", "#2b3f66", "plain"), ("flag", "#d8342c", "plain"), ("frame_dark", "#3b2c26", "plain"),
        ("art_blue", "#4f8fd6", "plain"), ("art_sun", "#f4b93d", "plain"), ("art_green", "#6db36a", "plain"),
        ("siding_y", "#f0d98c", "siding"), ("siding_g", "#b5cfa8", "siding"), ("roof_brown", "#6b5148", "shingles"),
        ("screen_bg", "#1d1446", "screen"), ("screen_bar", "#3ee38a", "screen"), ("screen_gold", "#ffcf3a", "screen"),
        ("screen_pink", "#ff5fa2", "screen"), ("phone_body", "#2a2d36", "plain"), ("porch", "#cfc7ba", "concrete"),
        ("leaves", "#5cba4a", "plain"), ("leaves_dark", "#3f9c3f", "plain"), ("clock_face", "#fbf8f1", "plain")]:
    P.color(name, hexv, pat)
P.game_ui(bg50="#6b3df2", tx50="#ffffff", bg51="#ffc21a", tx51="#2b1a4a")
LIB = sets.Library(HERE / "stiick_assets.npz", P)
K = P.K
FUR = 0.4             # Kenney furniture: 1 unit = 0.2 m; the world: 1 unit = 0.5 m
NAT = 7.0             # Kenney nature kit: 1 unit = 1 tile

# ------------------------------------------------------------------------------------------------ layout (units ~0.5 m)
HX0, HX1, HZ0, HZ1 = -9.0, 9.0, -12.0, 2.0      # house footprint (front wall outer face at z = 2)
WALL_H, RIDGE = 6.4, 11.0
WT = 0.3                                        # wall thickness (front wall z 1.7 .. 2.0)
DOOR_W, DOOR_H = 2.9, 4.6
HINGE = V(-DOOR_W / 2 + 0.05, 0, HZ1 - 0.15)
INDOOR = ((HX0 + WT - 0.02, -1.0, HZ0 + WT - 0.02), (HX1 - WT + 0.02, WALL_H + 0.01, HZ1 - WT + 0.12))
M0 = V(0.0, 0, 10.5)          # Max on the lawn
M1 = V(0.8, 0, 2.75)          # at the front door
M3 = V(2.0, 0, -3.6)          # inside, facing Grandma
D_AT = V(5.7, 0, -0.6)        # Dad
G_AT = V(3.8, 0, -5.35)       # Grandma at the island (faces -z, her back to the hall)
N_AT = V(-3.4, 0, 12.6)       # the neighbour chatting over the lawn
MAIL_AT = V(0.6, 0, 22.6)     # the mail carrier on the sidewalk
ISL = V(4.4, 0, -6.45)        # island centre (2 Kenney bars)

# ------------------------------------------------------------------------------------------------ timeline (words)
T_PEACE0, T_PEACE1 = snap(LS(1) + 0.1), snap(LE(1) + 0.25)
T_CHIN0, T_CHIN1 = snap(LW(2, "found")), snap(LE(2) - 0.05)
T_TURN0 = snap(LS(3) - 0.05)
T_TURN1 = snap(T_TURN0 + 0.45)
T_W1S = T_TURN1
T_W1A = snap(max(T_W1S + 2.1, LE(3) - 0.2))
T_KNOB0 = snap(T_W1A + 0.12)
T_KNOB1 = snap(T_KNOB0 + 0.27)
T_W2S = snap(max(T_W1A + 1.5, LW(4, "sneaks") - 0.1))
T_W2A = snap(T_W2S + 1.8)
T_DOOR0, T_DOOR1 = T_KNOB0 + 0.1, T_KNOB0 + 1.0
T_DADCAM = max(LS(5) + 0.15, T_W2A + 1.1)                     # the camera arrives on Dad
T_SHRUG0 = snap(max(LW(5, "shrugs") - 0.1, T_DADCAM - 0.25))
T_SHRUG1 = snap(max(LE(5) + 0.1, T_SHRUG0 + 1.3))
T_THERE = LS(6)
T_PHONE_CHK0, T_PHONE_CHK1 = snap(LS(7)), snap(LE(7))
T_INSERT = LS(7)
T_GTURN0 = snap(LS(8) - 0.15)
T_GTURN1 = snap(T_GTURN0 + 0.6)
T_JAW = LS(8)
T_THUMB0, T_THUMB1 = snap(LW(9, "thumbs") - 0.15), snap(END - 0.2)
T_HANDS0, T_HANDS1 = snap(LS(8) + 0.05), snap(LE(8) + 0.5)

# ------------------------------------------------------------------------------------------------ actors
GRAN_YAW0 = pi
GRAN_YAW1 = atan2(M3[0] - G_AT[0], M3[2] - G_AT[2]) + 2 * pi   # turned towards Max (via her right side)
MAX_YAW_END = atan2(G_AT[0] - M3[0], G_AT[2] - M3[2])

MAX_STAND0 = act.Stand("max-stand0", MAX, M0, 0.0, who="Max")
YAW_W1 = atan2(M1[0] - M0[0], M1[2] - M0[2])
MAX_TURN = act.Turn("max-turn", MAX, M0, 0.0, YAW_W1, T_TURN0, T_TURN1, who="Max")
MAX_WALK1 = act.Walk("max-walk-porch", MAX, M0, M1, T_W1S, T_W1A, stride=0.86, brake=0.5, settle=0.3, who="Max")
MAX_WALK2 = act.Walk("max-walk-in", MAX, M1, M3, T_W2S, T_W2A, stride=0.8, brake=0.5, settle=0.3, who="Max")
MAX_WALK2.yaw_fn = lambda t: lerp(MAX_WALK2.yaw, MAX_YAW_END, ease(T_W2A + 0.5, T_W2A + 1.1, t))
MAXS = act.Seq("Max", MAX, [(0.0, MAX_STAND0), (T_TURN0, MAX_TURN), (T_W1S, MAX_WALK1), (T_W2S, MAX_WALK2)])

DAD_YAW = atan2(M3[0] - D_AT[0], M3[2] - D_AT[2])
DADS = act.Stand("dad", DAD, D_AT, DAD_YAW, who="Dad")
GRAN_STAND = act.Stand("gran-stand", GRAN, G_AT, GRAN_YAW0, who="Grandma")
GRAN_TURN = act.Turn("gran-turn", GRAN, G_AT, GRAN_YAW0, GRAN_YAW1, T_GTURN0, T_GTURN1, who="Grandma")
GRANS = act.Seq("Grandma", GRAN, [(0.0, GRAN_STAND), (T_GTURN0, GRAN_TURN)])
NEIGHS = act.Stand("neighbor", NEIGHBOR, N_AT, 0.55, who="Neighbor")
MAILS = act.Stand("mail", MAIL, MAIL_AT, 0.35, who="Mailman")


# ------------------------------------------------------------------------------------------------ props: door, phone
def door_angle(t):
    """inward swing (rad) of the front door leaf about its hinge"""
    u = ease(T_DOOR0, T_DOOR1, t)
    return 1.72 * (u * u * (3 - 2 * u)) ** 0.8 if t > T_DOOR0 else 0.0


def door_R(t):
    return rot(door_angle(t))


def knob(t):
    """the outer door knob (the leaf turns about +y at the hinge, inward = towards -z)"""
    return HINGE + door_R(t) @ V(DOOR_W - 0.42, 1.92, 0.15)


def phone_frame(t):
    """phone centre + its axes (x across the screen, y up the screen, z = screen normal) held by Grandma"""
    A = GRANS.body_yaw(t)
    o = G_AT
    s = GRAN.scale
    one = ease(T_THUMB0 - 0.2, T_THUMB0 + 0.05, t)                 # the left hand alone once the thumb goes up
    ins = ease(LS(7) - 0.5, LS(7) + 0.1, t) * (1 - ease(T_GTURN0 + 0.05, T_GTURN0 + 0.45, t))   # she tips it to the camera
    loc = lerp(V(0.0, 2.28, 0.66), V(-0.36, 2.12, 0.56), one) + V(0.16, -0.04, 0.1) * ins
    c = o + (rot(A) @ loc) * s
    R = rot(A + pi + 0.35 * one + 0.95 * ins) @ tilt(-0.62 - 0.1 * ins)       # screen tipped towards her face
    return c, R


def phone_grip(side):
    def f(t):
        c, R = phone_frame(t)
        return c + R @ V(-0.235 * side, -0.25, -0.02)                # her hands low on the long edges (screen text stays clear)
    return f


def draw_door(m, t):
    R = door_R(t)
    c = HINGE + R @ V(DOOR_W / 2 - 0.05, DOOR_H / 2, 0.0)
    m.box(c, V(DOOR_W - 0.12, DOOR_H - 0.08, 0.12), K("door_red"), 0, R)
    for j in (0, 1):                                                 # raised panels
        m.box(HINGE + R @ V(DOOR_W / 2 - 0.05, 1.2 + j * 2.15, 0.075), V(DOOR_W - 0.7, 1.5, 0.04), K("door_red"), 0, R)
        m.box(HINGE + R @ V(DOOR_W / 2 - 0.05, 1.2 + j * 2.15, -0.075), V(DOOR_W - 0.7, 1.5, 0.04), K("door_red"), 0, R)
    m.ball(knob(t), 0.075, 48)
    m.ball(HINGE + R @ V(DOOR_W - 0.42, 1.92, -0.15), 0.075, 48)
    act.event(m, "door_edge", HINGE + R @ V(DOOR_W - 0.2, 2.4, 0.0))


def draw_phone(m, t):
    c, R = phone_frame(t)
    m.box(c, V(0.46, 0.84, 0.05), K("phone_body"), 0, R)
    n = R[:, 2]
    def at(x, y):
        return c + R @ V(x, y, 0.027)
    m.box(at(0, 0), V(0.4, 0.76, 0.006), K("screen_bg"), 0, R)
    m.box(at(0, 0.22), V(0.36, 0.088, 0.008), 50, 0, R)        # LEVEL 99 (sign 2, recoloured as game UI by the palette)
    m.box(at(0, 0.075), V(0.36, 0.088, 0.008), 51, 0, R)       # #1 IN THE WORLD (sign 3)
    m.box(at(0, -0.05), V(0.32, 0.03, 0.006), K("screen_pink"), 0, R)
    m.box(at(-0.16 + 0.15 * 0.98, -0.05), V(0.30 * 0.98, 0.022, 0.008), K("screen_bar"), 0, R)
    for j, x in enumerate((-0.1, 0.0, 0.1)):                                              # three gold stars
        m.ball(at(x, -0.16), V(0.035, 0.035, 0.008), K("screen_gold"), 0, R)
    m.ball(at(0, -0.29), V(0.06, 0.05, 0.008), K("screen_gold"), 0, R)                       # trophy cup
    m.box(at(0, -0.335), V(0.05, 0.03, 0.008), K("screen_gold"), 0, R)
    act.event(m, "screen", at(0, 0.1) + n * 0.01)


# ------------------------------------------------------------------------------------------------ world
SOLIDS = []      # (centre, size) boxes the camera may never enter


def box(m, c, s, k, cv=0.0, R=None, solid=True):
    c, s = V(*c), V(*s)
    if R is None:
        m.box(c, s, k, cv)
    else:
        m.box(c, s, k, cv, R)
    if solid:
        SOLIDS.append((c, s))


def place(m, model, at, face=0.0, scale=FUR, colors=None, front=-1, solid=True):
    c, s = LIB.place(m, model, V(*at), face=face, scale=scale, colors=colors, front=front)
    if solid:
        SOLIDS.append((c, s))
    return c, s


def house_shell(m):
    zf, zb = HZ1, HZ0
    # floor (the engine's own textured wood, Dec 22) + ceiling
    box(m, (0, -0.05, (zf + zb) / 2), (HX1 - HX0, 0.1, zf - zb), 44, 0.55, solid=False)
    box(m, (0, WALL_H + 0.1, (zf + zb) / 2), (HX1 - HX0, 0.2, zf - zb), K("ceiling"))
    # attic volume above the ceiling (inside the roof) is solid for the camera
    SOLIDS.append((V(0, (WALL_H + RIDGE) / 2, (zf + zb) / 2), V(HX1 - HX0, RIDGE - WALL_H, zf - zb)))
    # walls: outer siding skin + inner painted wall (the engine's painted plaster 47, Dec 22)
    dl, dr = -DOOR_W / 2, DOOR_W / 2
    for x0, x1 in ((HX0, dl), (dr, HX1)):
        box(m, ((x0 + x1) / 2, WALL_H / 2, zf - 0.06), (x1 - x0, WALL_H, 0.12), K("siding"))
        box(m, ((x0 + x1) / 2, WALL_H / 2, zf - 0.21), (x1 - x0, WALL_H, 0.18), K("wall_living"))
    box(m, (0, (DOOR_H + WALL_H) / 2, zf - 0.06), (DOOR_W, WALL_H - DOOR_H, 0.12), K("siding"))
    box(m, (0, (DOOR_H + WALL_H) / 2, zf - 0.21), (DOOR_W, WALL_H - DOOR_H, 0.18), K("wall_living"))
    for x in (HX0 + 0.15, HX1 - 0.15):                               # side walls
        box(m, (x + (-0.09 if x < 0 else 0.09), WALL_H / 2, (zf + zb) / 2), (0.12, WALL_H, zf - zb), K("siding"))
        box(m, (x + (0.06 if x < 0 else -0.06), WALL_H / 2, (zf + zb) / 2), (0.18, WALL_H, zf - zb), K("wall_living" if x < 0 else "wall_kitchen"))
    box(m, (0, WALL_H / 2, zb + 0.06), (HX1 - HX0, WALL_H, 0.12), K("siding"))
    box(m, (0, WALL_H / 2, zb + 0.21), (HX1 - HX0, WALL_H, 0.18), K("wall_kitchen"))
    # door frame trim (outside + inside) + a small porch canopy
    for s in (-1, 1):
        box(m, (s * (DOOR_W / 2 + 0.11), DOOR_H / 2, zf + 0.02), (0.22, DOOR_H + 0.1, 0.1), K("trim_white"), solid=False)
        box(m, (s * (DOOR_W / 2 + 0.11), DOOR_H / 2, zf - 0.33), (0.22, DOOR_H + 0.1, 0.06), K("trim_white"), solid=False)
    box(m, (0, DOOR_H + 0.11, zf + 0.02), (DOOR_W + 0.44, 0.22, 0.1), K("trim_white"), solid=False)
    box(m, (0, DOOR_H + 0.9, zf + 0.9), (DOOR_W + 1.6, 0.16, 1.8), K("trim_white"))
    for s in (-1, 1):
        box(m, (s * (DOOR_W / 2 + 0.6), DOOR_H / 2 + 0.4, zf + 1.6), (0.18, DOOR_H + 0.8, 0.18), K("trim_white"))
    # windows: front (outside + inside), kitchen (back wall, over the sink), living room (left wall)
    for x in (-5.2, 5.2):
        sets.window(m, P, (x, 3.4, zf), 2.6, 2.4, (0, 1), shutters="shutter")
        sets.window(m, P, (x, 3.4, zf - 0.32), 2.6, 2.4, (0, -1), glass="window_in")
    sets.window(m, P, (2.4, 4.05, zb + 0.3), 2.4, 1.6, (0, 1), glass="window_in")
    sets.window(m, P, (HX0 + 0.3, 3.4, -5.0), 2.8, 2.4, (1, 0), glass="window_in")
    sets.window(m, P, (HX0, 3.4, -5.0), 2.8, 2.4, (-1, 0), shutters="shutter")
    # corner boards + eaves trim
    for x in (HX0, HX1):
        box(m, (x, WALL_H / 2, zf + 0.02), (0.3, WALL_H, 0.14), K("trim_white"), solid=False)
    box(m, (0, WALL_H + 0.05, zf + 0.05), (HX1 - HX0 + 0.3, 0.3, 0.2), K("trim_white"), solid=False)
    # gable roof (shingles) + gable ends (siding)
    for c, s in sets.roof(m, HX0, HX1, zf, zb, WALL_H + 0.1, RIDGE, K("shingles"), over=0.9):
        SOLIDS.append((c, s))
    sets.gable(m, HX0, HX1, zf, zb, WALL_H + 0.1, RIDGE, K("siding"))
    box(m, (0, RIDGE + 0.12, (zf + zb) / 2), (HX1 - HX0 + 1.9, 0.22, 0.3), K("shingles"), solid=False)


def interior(m):
    # entry: coat rack, side table + lamp, rug
    place(m, "kenney-furniture/coatRackStanding", (-2.3, 0, 0.9), front=0)
    place(m, "kenney-furniture/sideTable", (2.6, 0, 1.15), face=pi)
    place(m, "kenney-furniture/lampRoundTable", (2.9, 0.0 + 3.84 * FUR, 1.15), face=pi, solid=False)
    place(m, "kenney-furniture/rugRectangle", (-4.6, 0.0, -3.6), face=pi / 2, solid=False,
          colors={"carpet": "art_blue", "carpetDarker": "shutter"})
    # living room (left): sofa against the left wall, coffee table, TV, bookcase, plant, floor lamp, pictures
    place(m, "kenney-furniture/loungeSofa", (-7.75, 0, -3.6), face=pi / 2, colors={"carpet": "door_red"})
    place(m, "kenney-furniture/tableCoffee", (-4.9, 0, -3.6), face=pi / 2)
    place(m, "kenney-furniture/cabinetTelevision", (-1.7, 0, -3.6), face=-pi / 2)
    place(m, "kenney-furniture/televisionModern", (-1.75, 0.0 + 2.0 * FUR + 0.33, -3.6), face=-pi / 2, front=1, solid=False)
    place(m, "kenney-furniture/bookcaseOpen", (-6.2, 0, -11.2), face=0.0)
    for j, x in enumerate((-6.9, -6.4, -5.8)):
        place(m, "kenney-furniture/books", (x, 1.08 + 0.7 * (j % 2), -11.25), face=0.0, solid=False)
    place(m, "kenney-furniture/pottedPlant", (-8.2, 0, 0.9), face=0.0, colors={"plant": "leaves"})
    place(m, "kenney-furniture/lampRoundFloor", (-8.1, 0, -6.4), face=pi / 2)
    place(m, "kenney-furniture/radio", (2.6, 1.54 + 0.02, 1.15), face=pi, solid=False)
    for (x, y, z, w, h, art) in ((-8.72, 3.6, -1.4, 1.4, 1.1, "art_blue"), (-8.72, 3.9, -8.4, 1.0, 1.3, "art_sun"),
                                 (8.72, 3.7, -1.3, 1.2, 1.5, "art_green")):
        sgn = 1 if x < 0 else -1
        box(m, (x + 0.05 * sgn, y, z), (0.06, h + 0.16, w + 0.16), K("frame_dark"), solid=False)
        box(m, (x + 0.09 * sgn, y, z), (0.04, h, w), K(art), solid=False)
    # kitchen (back right): base cabinets + sink + stove along the back wall, fridge, uppers, island, stools, lamps
    zc = HZ0 + WT + 0.9
    cab = {"wood": ("engine", 58, 1.0), "woodDark": ("wood", 0.32), "metal": "counter"}
    for x, model in ((0.9, "kitchenCabinet"), (2.62, "kitchenSink"), (4.34, "kitchenCabinet"), (6.06, "kitchenStove")):
        place(m, f"kenney-furniture/{model}", (x, 0, zc), face=0.0, colors=dict(cab, carpetWhite="counter"))
    place(m, "kenney-furniture/kitchenFridge", (7.85, 0, HZ0 + WT + 0.6), face=0.0, colors={"metalDark": "trim_white", "metalLight": "trim_white"})
    for x in (0.9, 4.34, 6.06):
        place(m, "kenney-furniture/kitchenCabinetUpper", (x, 3.85, HZ0 + WT + 0.42), face=0.0, colors=cab)
    box(m, (3.5, 2.7, HZ0 + WT + 0.03), (7.4, 1.9, 0.05), K("backsplash"), solid=False)
    place(m, "kenney-furniture/kitchenMicrowave", (0.6, 1.8, zc - 0.1), face=0.0, solid=False)
    place(m, "kenney-furniture/kitchenCoffeeMachine", (4.0, 1.8, zc - 0.2), face=0.0, solid=False)
    place(m, "kenney-furniture/kitchenBlender", (4.7, 1.8, zc - 0.2), face=0.0, solid=False)
    for x in (ISL[0] - 0.86, ISL[0] + 0.86):
        place(m, "kenney-furniture/kitchenBar", (x, 0, ISL[2]), face=pi, colors=dict(cab, metal="counter"))
    for x in (ISL[0] - 0.9, ISL[0] + 0.9):
        place(m, "kenney-furniture/stoolBar", (x, 0, ISL[2] - 1.1), face=0.0, colors={"carpet": "door_red"})
    for x in (ISL[0] - 0.9, ISL[0] + 0.9):
        place(m, "kenney-furniture/lampSquareCeiling", (x, WALL_H - 2.3 * FUR, ISL[2]), face=0.0)
    place(m, "kenney-furniture/plantSmall1", (7.2, 1.8, zc - 0.2), face=0.0, solid=False)
    # a wall clock in the kitchen (Dec 22 detail)
    m.ball(V(8.7, 4.6, -7.4), V(0.03, 0.42, 0.42), K("clock_face"))
    m.rod(V(8.66, 4.6, -7.4), V(8.66, 4.88, -7.4), 0.02, 35)
    m.rod(V(8.66, 4.6, -7.4), V(8.66, 4.55, -7.22), 0.02, 35)


def exterior(m):
    # ground: lawn, path, porch, sidewalk, curb, street
    box(m, (0, -0.07, 0), (220, 0.1, 220), K("grass"), solid=False)
    box(m, (0.0, -0.015, 11.25), (2.6, 0.03, 18.5), K("concrete"), solid=False)
    box(m, (0.0, -0.01, 2.9), (5.2, 0.04, 1.9), K("porch"), solid=False)
    box(m, (0, -0.012, 22.0), (220, 0.03, 3.2), K("concrete"), solid=False)
    box(m, (0, 0.05, 23.7), (220, 0.22, 0.25), K("curb"), solid=False)
    box(m, (0, -0.03, 28.0), (220, 0.03, 8.4), K("asphalt"), solid=False)
    box(m, (0, -0.012, 34.0), (220, 0.03, 3.2), K("concrete"), solid=False)
    box(m, (12.6, -0.014, 11.0), (4.6, 0.03, 18.0), K("concrete"), solid=False)        # driveway
    # picket fence along the front with a gap for the path (Kenney fence, painted white)
    for x in np.arange(-15.5, 16.0, NAT * 0.5):
        if abs(x) < 3.0 or 9.6 < x < 15.6:
            continue
        place(m, "kenney-nature/fence_simple", (x, 0, 20.2), face=0.0, scale=NAT * 0.5, front=0,
              colors={"wood": "trim_white", "woodDark": "trim_white"})
    # mailbox at the curb
    box(m, (1.9, 1.05, 20.6), (0.14, 2.1, 0.14), K("trim_white"))
    box(m, (1.9, 2.25, 20.6), (0.5, 0.45, 0.9), K("mailbox"))
    box(m, (2.17, 2.45, 20.5), (0.04, 0.35, 0.08), K("flag"), solid=False)
    # bushes + flowers along the front wall, trees, a pot by the door
    for x in (-7.6, -6.0, -3.4, 3.4, 6.0, 7.6):
        place(m, "kenney-nature/plant_bushLarge", (x, 0, 2.9), face=x, scale=NAT * 0.95, front=0, colors={"grass": "leaves_dark"})
    for j, x in enumerate(np.arange(-8.6, 8.8, 0.9)):
        if abs(x) < 2.0:
            continue
        place(m, "kenney-nature/" + ("flower_redA", "flower_yellowA", "flower_purpleA")[j % 3], (x, 0, 4.0 + 0.25 * (j % 2)),
              face=j * 1.7, scale=NAT * 0.55, front=0, solid=False)
    place(m, "kenney-nature/pot_large", (2.1, 0, 2.7), scale=NAT * 0.45, front=0, solid=False)
    place(m, "kenney-nature/plant_bush", (2.1, 1.4, 2.7), scale=NAT * 0.5, front=0, solid=False, colors={"grass": "leaves"})
    for (x, z, model, s, f) in ((-13.5, 12.0, "tree_oak", 1.25, 0.3), (14.5, 3.5, "tree_default", 1.15, 1.1), (-15.0, -6.0, "tree_detailed", 1.2, 2.0),
                                (17.5, 26.0, "tree_oak", 1.1, 0.7), (-11.0, 29.5, "tree_default", 1.0, 2.4)):
        place(m, f"kenney-nature/{model}", (x, 0, z), face=f, scale=NAT * s, front=0, colors={"leafsGreen": "leaves"})
    for j, (x, z) in enumerate(((-6.0, 12.5), (5.5, 15.0), (-9.0, 16.0), (8.2, 9.0))):
        place(m, "kenney-nature/grass_large", (x, 0, z), face=j, scale=NAT * 0.6, front=0, solid=False, colors={"grass": "leaves"})
    place(m, "kenney-nature/rock_smallA", (-2.6, 0, 15.0), scale=NAT * 0.7, front=0, solid=False)
    # the neighbours' houses: left and right of ours, and across the street
    for (x, z, w, d, sid, roofk, yaw) in ((-30.0, -4.0, 16, 13, "siding_y", "roof_brown", 0.0), (31.0, -3.0, 15, 12, "siding_g", "shingles", 0.0),
                                         (-10.0, 50.0, 16, 12, "siding_g", "roof_brown", pi), (14.0, 51.0, 17, 12, "siding_y", "shingles", pi)):
        small_house(m, x, z, w, d, sid, roofk, yaw)


def small_house(m, x, z, w, d, sid, roofk, yaw):
    """a neighbour's house (exterior only): siding box, gable roof, door, two windows with shutters"""
    front = 1 if yaw == 0.0 else -1
    zf = z + front * d / 2
    box(m, (x, 3.0, z), (w, 6.0, d), K(sid))
    zb = z - front * d / 2
    for c, s in sets.roof(m, x - w / 2, x + w / 2, max(zf, zb), min(zf, zb), 6.0, 9.8, K(roofk), over=0.8):
        SOLIDS.append((c, s))
    sets.gable(m, x - w / 2, x + w / 2, max(zf, zb), min(zf, zb), 6.0, 9.8, K(sid))
    box(m, (x, 2.2, zf + front * 0.07), (1.9, 4.4, 0.1), K("door_red"), solid=False)
    for s in (-1, 1):
        sets.window(m, P, (x + s * w * 0.28, 3.3, zf), 2.4, 2.2, (0, front), shutters="shutter")


def world(m):
    SOLIDS.clear()
    house_shell(m)
    interior(m)
    exterior(m)


# ------------------------------------------------------------------------------------------------ acting
FACE_MAX = toon.Face([(0.0, "happy"), (LS(2), "squint"), (LW(2, "secret"), "smug"), (T_TURN0, "determined"), (LS(4), "smug"),
                      (T_W2S + 0.6, "determined"), (LS(5), "worried"), (LE(5) - 0.2, "neutral"), (T_JAW - 0.05, "surprised"),
                      (LS(9) + 0.6, "surprised")], seed=1)
FACE_GRAN = toon.Face([(0.0, "smug"), (LW(7, "Number") - 0.1, "happy"), (T_GTURN0, "smug"), (T_THUMB0 + 0.05, "smug"), (END - 0.9, "laughing")], seed=2)
FACE_DAD = toon.Face([(0.0, "smile"), (T_SHRUG0 - 0.05, "smug"), (LW(5, "buddy") - 0.05, "happy"), (T_JAW, "laughing")], seed=3)
FACE_NEIGH = toon.Face([(0.0, "happy")], seed=4)
FACE_MAIL = toon.Face([(0.0, "smile")], seed=5)


def gran_phone_l(t):
    return phone_grip(-1)(t)


def gran_phone_r(t):
    return phone_grip(1)(t)


G_PHONE_L = toon.Gesture("gran-phone", GRANS, "phone", T_PHONE_CHK0, T_PHONE_CHK1, side=-1, at=gran_phone_l, pose="phone")
G_PHONE_R = toon.Gesture("gran-phone-r", GRANS, "phone", T_PHONE_CHK0, T_PHONE_CHK1, side=1, at=gran_phone_r, pose="phone")
G_PHONE_L0 = toon.Gesture("gran-phone-l0", GRANS, "phone", -1.0, T_PHONE_CHK0, side=-1, at=gran_phone_l, pose="phone", snap=0.01)
G_PHONE_R0 = toon.Gesture("gran-phone-r0", GRANS, "phone", -1.0, T_PHONE_CHK0, side=1, at=gran_phone_r, pose="phone", snap=0.01)
G_PHONE_R1 = toon.Gesture("gran-phone-r1", GRANS, "phone", T_PHONE_CHK1, T_THUMB0 - 0.15, side=1, at=gran_phone_r, pose="phone", snap=0.01)
G_PHONE_L1 = toon.Gesture("gran-phone-l1", GRANS, "phone", T_PHONE_CHK1, END + 1, side=-1, at=gran_phone_l, pose="phone", snap=0.01)
G_THUMB = toon.Gesture("gran-thumbs", GRANS, "thumbs_up", T_THUMB0, T_THUMB1, side=1)
G_PEACE = toon.Gesture("max-peace", MAXS, "peace", T_PEACE0, T_PEACE1, side=1)
G_CHIN = toon.Gesture("max-chin", MAXS, "chin", T_CHIN0, T_CHIN1, side=-1)
G_HANDS_L = toon.Gesture("max-hands-up", MAXS, "hands_up", T_HANDS0, T_HANDS1, side=-1, snap=0.1)
G_HANDS_R = toon.Gesture("max-hands-up-r", MAXS, "hands_up", T_HANDS0, T_HANDS1, side=1, snap=0.1)
G_SHRUG_L = toon.Gesture("dad-shrug-l", DADS, "palm_up", T_SHRUG0, T_SHRUG1, side=-1)
G_SHRUG_R = toon.Gesture("dad-shrug-r", DADS, "palm_up", T_SHRUG0, T_SHRUG1, side=1)
G_WAVE = toon.Gesture("neighbor-wave", NEIGHS, "wave", LS(1) + 0.2, LE(2), side=1)
G_MAILWAVE = toon.Gesture("mail-wave", MAILS, "wave", LS(2) + 0.3, LE(3), side=-1)
GRAB_KNOB = act.Grab("max-knob", MAXS, knob, T_KNOB0, T_KNOB1, side=-1, reach=0.3, ret=0.35)
GRAB_KNOB.hand_pose = "hold"


def head_turn(t, keys):
    return float(np.interp(t, [k[0] for k in keys], [k[1] for k in keys]))


MAX_LOOK = [(0, 0.0), (LS(2) + 0.2, 0.0), (LS(2) + 0.45, 0.5), (LE(2), 0.5), (T_TURN0, 0.0), (LS(5) - 0.1, 0.0), (LS(5) + 0.15, 0.75),
            (LE(5), 0.75), (LE(5) + 0.3, 0.0)]
GRAN_NOD = [(0, -0.22), (T_GTURN0, -0.22), (T_GTURN1, 0.05)]
DAD_LOOK = [(0, 0.0), (T_SHRUG0, 0.0), (T_SHRUG0 + 0.15, -0.12), (T_SHRUG1, -0.12), (T_JAW, 0.25)]


def log_face(m, who, e):
    act.log(m, kind="face", actor=who, expr=e)


def animate(m, t):
    toon.uniforms(m, indoor=INDOOR)
    # Max
    e = FACE_MAX.at(t)
    log_face(m, "Max", FACE_MAX.base(t))
    shrug_shoulders = 0.0
    MAXS.pose(m, t, act=[G_PEACE, G_CHIN, GRAB_KNOB, G_HANDS_L, G_HANDS_R], turn=head_turn(t, MAX_LOOK),
              nod=-0.06 if T_JAW - 0.1 < t < LE(8) + 0.4 else 0.0, expression=e,
              bob_add=0.05 * ease(T_JAW - 0.05, T_JAW + 0.08, t) * (1 - ease(T_JAW + 0.3, T_JAW + 0.6, t)))
    # Grandma
    e = FACE_GRAN.at(t)
    log_face(m, "Grandma", FACE_GRAN.base(t))
    GRANS.pose(m, t, act=[G_PHONE_L0, G_PHONE_R0, G_PHONE_L, G_PHONE_R, G_PHONE_R1, G_PHONE_L1, G_THUMB],
               nod=head_turn(t, GRAN_NOD), expression=e)
    draw_phone(m, t)
    # Dad
    e = FACE_DAD.at(t)
    log_face(m, "Dad", FACE_DAD.base(t))
    DADS.pose(m, t, act=[G_SHRUG_L, G_SHRUG_R], turn=head_turn(t, DAD_LOOK), expression=e,
              bob_add=0.06 * (ease(T_SHRUG0 - 0.1, T_SHRUG0 + 0.05, t) - ease(T_SHRUG1 - 0.1, T_SHRUG1 + 0.1, t)) + shrug_shoulders,
              nod=0.04 * sin(17 * t) * ease(T_JAW, T_JAW + 0.2, t))
    # background extras (same rigs, recoloured, other hair / clothes)
    NEIGHS.pose(m, t, act=[G_WAVE], turn=0.3, expression=FACE_NEIGH.at(t))
    MAILS.pose(m, t, act=[G_MAILWAVE], turn=-0.4, expression=FACE_MAIL.at(t))
    draw_door(m, t)


# ------------------------------------------------------------------------------------------------ the one-take camera
def max_head(t):
    return MAXS.head_at(t)


cam = ot.OneTake(END, sd=0.16, max_bank=3.0)
HEAD_G = V(G_AT[0], 2.62, G_AT[2] - 0.08)
_mg = unit(V(G_AT[0] - M3[0], 0, G_AT[2] - M3[2]))                 # from Max towards Grandma
_pp = V(-_mg[2], 0, _mg[0])                                         # perpendicular (towards the front door side)
if _pp[2] < 0:
    _pp = -_pp
JAW_EYE = V(M3[0], 0, M3[2]) + _mg * 5.6 + _pp * 1.7 + V(0, 4.35, 0)
TWO_AIM = (V(M3[0], 0, M3[2]) + V(G_AT[0], 0, G_AT[2])) / 2 + V(0, 2.35, 0)
HEAD_GT = V(G_AT[0], 2.62, G_AT[2]) + _mg * -0.08                # Grandma's head once she has turned to Max
REV_EYE = V(M3[0], 0, M3[2]) - _mg * 2.5 + _pp * 1.05 + V(0, 3.15, 0)   # over Max's shoulder, towards Grandma
PHONE0 = phone_frame(LS(7) + 0.4)[0]
INS_D, INS_YAW, INS_PITCH = 1.5, -273.0, 32.0          # tuned: the line of sight clears her head + bun, the screen faces the lens
_LAST = [-1e9]


def kt(t, gap=0.45):
    """key times strictly in order (narration pace can squeeze two story moments together)"""
    t = max(float(t), _LAST[0] + gap)
    _LAST[0] = t
    return t


def orbit_eye(aim, dist, yaw, pitch):
    return ot.OneTake.eye_of(np.asarray(aim, float), dist, yaw, pitch)


cam.E(kt(0.0), (4.4, 4.6, 34.0), (0.0, 5.2, 9.0), 46)                                # street, wide: house, roof, lawn, Max
cam.E(kt(LE(1) - 0.1), (3.2, 4.0, 26.0), (0.0, 3.8, 9.5), 44)                        # starts pushing in
t1 = kt(LS(2) + 0.35)
cam.K(t1, max_head(t1) - V(0, 0.35, 0), 7.2, 14, 7, 40)                              # medium on Max
t2 = kt(LE(2) - 0.1)
cam.K(t2, max_head(t2) - V(0, 0.4, 0), 5.6, -12, 5, 40)                              # slow orbit while he thinks
cam.T(kt(T_W1S + 0.35), max_head, V(0, 0.5, 0), 6.8, 8, 13, 44)                      # behind him as he walks to the house
cam.T(kt(T_W1A - 0.2), max_head, V(0, 0.9, 0), 6.6, 14, 19, 46)                      # crane up: the house + roof over him
cam.T(kt(T_KNOB0 + 0.1), max_head, V(0, 0.1, 0), 4.0, 22, 16, 44)                    # on his hand at the knob
cam.E(kt(T_W2S + 0.25), (0.55, 3.6, 6.4), (0.9, 2.2, -0.5), 44)                      # door open: push through after him
cam.E(kt(T_W2S + 1.05), (0.45, 4.05, 3.3), (1.4, 1.8, -2.8), 44)                     # through the doorway
cam.E(kt(T_W2A + 0.2), (0.7, 3.75, 0.9), (2.6, 2.2, -4.4), 44)                       # inside: the living room + kitchen open up
cam.K(kt(T_DADCAM, 0.9), V(D_AT[0], 2.95, D_AT[2]), 4.7, -84, 8, 40)                 # pan right onto Dad
cam.K(kt(max(LE(5) - 0.05, T_SHRUG1 - 0.1), 0.9), V(D_AT[0], 2.85, D_AT[2]), 4.2, -78, 6, 40)
cam.K(kt(T_THERE + 0.25, 0.8), HEAD_G, 3.9, -62, 12, 42)                             # past Dad: Grandma from behind
cam.K(kt(LW(6, "phone") - 0.1, 0.9), HEAD_G, 3.2, -104, 10, 40)                      # orbit round her left side ...
cam.K(kt(LE(6) - 0.05, 0.9), HEAD_G, 2.8, -166, 9, 38)                               # ... to her front: the smug face
ti = kt(T_INSERT + 0.25, 0.6)
cam.K(ti, lerp(HEAD_G, PHONE0, 0.6), 2.2, -255, 22, 36)                              # whip round her right side ...
tp = kt(T_INSERT + 0.8, 0.5)
cam.E(tp, orbit_eye(PHONE0, INS_D, INS_YAW, INS_PITCH), PHONE0, 32)                    # ... over her shoulder, into the phone
cam.hold(tp, max(tp + 0.5, LE(7) - 0.1))
tp2 = kt(LE(7) - 0.05, 0.5)
cam.E(tp2, orbit_eye(PHONE0, INS_D - 0.05, INS_YAW - 2, INS_PITCH), PHONE0, 32)
tj = kt(T_JAW + 0.35, 0.5)
cam.E(tj, JAW_EYE, max_head(tj) - V(0, 0.15, 0), 36, unwrap_near=INS_YAW)             # whip back onto Max's face (jaw drop)
tj2 = kt(LE(8) + 0.2, 0.6)
cam.E(tj2, JAW_EYE + V(0.05, 0.05, -0.1), max_head(tj2) - V(0, 0.2, 0), 35, unwrap_near=INS_YAW)
_ja = JAW_EYE - TWO_AIM
_yj = float(np.degrees(np.arctan2(_ja[0], _ja[2])))
_yj += 360 * round((INS_YAW - _yj) / 360)                           # the yaw winding the camera really has here
_ys = float(np.degrees(np.arctan2(_pp[0], _pp[2])))
_ys += 360 * round((_yj - _ys) / 360)
_yr = _ys + (_ys - _yj)                                              # mirror of the jaw-drop side: behind Max
t_arc = kt(LS(9) + 0.1, 0.7)
cam.K(t_arc, TWO_AIM, 3.7, _ys, 16, 42)                             # arc round the pair on the open (hall) side ...
t_rev = kt(LW(9, "thumbs") + 0.05, 0.6)
cam.E(t_rev, REV_EYE, HEAD_GT - V(0, 0.35, 0), 38, unwrap_near=_yr)  # ... to behind Max: Grandma's thumbs up + smug face
cam.E(kt(END, 0.6), REV_EYE + (HEAD_GT - REV_EYE) * 0.22, HEAD_GT - V(0, 0.3, 0), 36, unwrap_near=_yr)   # slow push in


def movers(t):
    out = []
    for who, A in (("Max", MAXS), ("Grandma", GRANS), ("Dad", DADS), ("Neighbor", NEIGHS), ("Mailman", MAILS)):
        h = A.head_at(t)
        s = float(getattr(A.spec, "scale", 1.0))
        out.append((who + " head", h, 0.56 * s))
        o = A.state(t)[0]
        out.append((who + " body", np.asarray(o, float) + V(0, 1.9 * s, 0), 0.5 * s))
    out.append(("door", HINGE + door_R(t) @ V(DOOR_W / 2, DOOR_H / 2, 0.0), 0.3))
    return out


_m = __import__("engine.core", fromlist=["Mesh"]).Mesh()
world(_m)
del _m
CAMERA_REPORT = cam.check(solids=list(SOLIDS), clear=0.25, out=str(HERE / "camera.json"), movers=movers)
shots = cam.shots(Shot, light="noon", shadow=((0.0, 0.0, 6.0), 26.0), rim=0.5)   # softer cream rim (TOI has none)

# ------------------------------------------------------------------------------------------------ sounds at action frames
SFX = []


def sfx(t, kind, level, action, dur=None, pan=0.0):
    t = snap(t)
    SFX.append(dict(t=t, at=t, kind=kind, level=level, action=action, **({"dur": round(dur, 3)} if dur else {}), pan=pan))


for k, ts in enumerate(MAX_WALK1.step_times()):
    sfx(ts, "step", -16, f"max-walk-porch step {k + 1}", pan=0.0)
sfx(T_KNOB0, "click", -12, "max-knob")
sfx(T_DOOR0, "door_open", -9, "door-opens")
for k, ts in enumerate(MAX_WALK2.step_times()):
    sfx(ts, "soft_step", -15, f"max-walk-in step {k + 1}", pan=0.0)
sfx(T_SHRUG0 + 0.02, "cloth", -14, "dad-shrug")
sfx(T_INSERT + 0.2, "whoosh", -16, "camera whip into the phone", dur=0.5)
sfx(LS(7) + 0.75, "click", -10, "phone tap")
sfx(T_JAW - 0.02, "whoosh", -18, "camera whip back", dur=0.4)
sfx(T_GTURN0 + 0.05, "cloth", -15, "gran turns")
sfx(T_THUMB0 + 0.1, "cloth", -12, "gran-thumbs")
sfx(T_HANDS0, "cloth", -13, "max-hands-up")
sfx(T_PEACE0, "cloth", -14, "max-peace")
sfx(T_CHIN0, "cloth", -15, "max-chin")
sfx(T_PHONE_CHK0 - 0.3, "click", -14, "phone tap 1")

# ------------------------------------------------------------------------------------------------ scene
scene = Scene(length=END, shots=shots, world=world, animate=animate, cast=(MAX, GRAN, DAD, NEIGHBOR, MAIL), cues=(),
              signs=("MAPLE ST", "LEVEL 99", "#1 IN THE WORLD"), shader=P.shader())
scene.stiick_sfx = SFX
scene.stiick_camera = "one_take"
scene.stiick_camera_report = CAMERA_REPORT
scene.stiick_beats = sb.beats(HERE, S, END)
EV = lambda id, t, r, name: act.Event(id, t, radius=r, name=name)  # noqa: E731
scene.stiick_actions = [MAX_WALK1, GRAB_KNOB, MAX_WALK2, G_PEACE, G_SHRUG_L, G_SHRUG_R, G_PHONE_L, G_THUMB, G_HANDS_L,
                        EV("door-opens", T_DOOR0 + 0.45, 0.2, "door_edge"), EV("phone-screen", LS(7) + 1.2, 0.1, "screen")]
scene.stiick_sheets = dict(
    cast=[MAX, GRAN, DAD],
    views=[("street", 0.2, (4.4, 4.6, 34.0), (0.0, 5.2, 9.0), 46), ("porch", T_KNOB0, (3.2, 4.4, 9.0), (0.2, 3.2, 1.5), 44),
           ("living", T_W2A + 0.5, (0.4, 3.8, 1.2), (-5.0, 2.2, -5.0), 46), ("kitchen", T_THERE + 0.5, (1.0, 3.9, 0.6), (4.6, 2.2, -8.0), 44),
           ("phone", LS(7) + 1.0, *([tuple(x) for x in (cam.at(LS(7) + 1.0)[0], cam.at(LS(7) + 1.0)[1])]), 32)],
    indoor=INDOOR)
