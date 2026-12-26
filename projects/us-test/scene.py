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
from engine.core import V, ease, lerp, roll, rot, tilt, unit, up
from engine.scene import Scene

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stiick_actions as act  # noqa: E402
import stiick_onetake as ot  # noqa: E402
import stiick_sets as sets  # noqa: E402
import stiick_storyboard as sb  # noqa: E402
import stiick_toon as toon  # noqa: E402

toon.setup(toon=0.8, outline=1.35, hand=1.3, toi=True)   # toi-v2: TOI look pass + characters v2 (blueprint steps 1-2)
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
MAX = toon.look(CharacterSpec("Max", "plain", skin="#ffe0c6", body="#2f6fe0", clothes="#ffffff", hair="#5a3420", hat="#2f6fe0",
                              cheek="#ff9a92", eyes="#3b2b72", mouth="#2a1426", ratio=1.08, band=(1.04, 1.12), expression="smile",
                              scale=0.84), hood=True, hair="boy", pants="#34466e")
GRAN = toon.look(CharacterSpec("Grandma", "plain", skin="#f7dfcc", body="#c4587e", clothes="#fbf4e4", hair="#c4c3cf", hat="#5b7cc4",
                               cheek="#f39cab", eyes="#3b2b72", mouth="#c8436c", ratio=1.06, band=(1.02, 1.10), expression="smile",
                               female=True, scale=0.93), hair="granny", pants="#b9b3c4", bun=True, glasses=True, earrings=True, skirt=True, necklace=True,
                 cardigan=True)     # American grandma: rose cardigan over a cream blouse, periwinkle dress, pearls (no sash)
DAD = toon.look(CharacterSpec("Dad", "plain", skin="#f0c8a4", body="#2f8f5b", clothes="#f1ecdc", hair="#3b2a20", hat="#3b2a20",
                              cheek="#f0968a", eyes="#3b2b72", mouth="#2a1426", ratio=1.05, band=(1.01, 1.09), expression="smile",
                              scale=1.04), hair="dad", pants="#4b5163")
NEIGHBOR = toon.look(CharacterSpec("Neighbor", "swept", skin="#e9b48f", body="#e8a33d", clothes="#fff4dc", hair="#7a3b22", hat="#7a3b22",
                                   cheek="#f08a8a", eyes="#3b2b72", mouth="#b8405e", ratio=1.06, band=(1.02, 1.10), expression="smile",
                                   female=True, scale=0.95), skirt=True, earrings=True, pants="#3c4b78")
MAIL = toon.look(CharacterSpec("Mailman", "plain", skin="#c98d66", body="#3a5f9e", clothes="#eef2f7", hair="#2a1d18", hat="#2a1d18",
                               cheek="#e98577", eyes="#3b2b72", mouth="#2a1426", ratio=1.05, band=(1.01, 1.09), expression="smile",
                               scale=1.0), cap="#2c4a7c", pants="#2c3f66")

# ------------------------------------------------------------------------------------------------ palette + props
P = sets.Palette()
for name, hexv, pat in [
        ("siding", "#a9cbe6", "siding"), ("trim_white", "#f8f6f0", "trim"), ("shingles", "#59606e", "shingles"),
        ("door_red", "#d4473c", "plain"), ("shutter", "#2d4a6e", "plain"), ("window_glass", "#8fbfe0", "plain"),
        ("window_in", "#e6f2fb", "screen"), ("grass", "#6cbc47", "grass"), ("concrete", "#d8d3ca", "concrete"),
        ("asphalt", "#5a5e65", "asphalt"), ("curb", "#cbc6bd", "plain"), ("ceiling", "#f6f3ec", "plain"),
        ("wall_kitchen", "#d9e8df", "plaster"), ("wall_living", "#ece5d6", "plaster"), ("backsplash", "#eef3f4", "tile"), ("counter", "#e9e4da", "granite"),
        ("mailbox", "#2b3f66", "plain"), ("flag", "#d8342c", "plain"), ("frame_dark", "#3b2c26", "plain"),
        ("art_blue", "#4f8fd6", "plain"), ("art_sun", "#f4b93d", "plain"), ("art_green", "#6db36a", "plain"),
        ("siding_y", "#f0d98c", "siding"), ("siding_g", "#b5cfa8", "siding"), ("roof_brown", "#6b5148", "shingles"),
        ("screen_bg", "#1d1446", "screen"), ("screen_bar", "#3ee38a", "screen"), ("screen_gold", "#ffcf3a", "screen"),
        ("screen_pink", "#ff5fa2", "screen"), ("phone_body", "#2a2d36", "plain"), ("porch", "#cfc7ba", "concrete"),
        ("leaves", "#5cba4a", "plain"), ("leaves_dark", "#3f9c3f", "plain"), ("clock_face", "#fbf8f1", "plain"),
        # look-5 set dressing (lived-in, TOI): wallpaper, beadboard, curtains, brick, flag, art, clutter
        ("paper_living", "#cfe2f2", "wallpaper"), ("paper_kitchen", "#f6e7b4", "wallpaper"), ("beadboard", "#fbfaf4", "beadboard"),
        ("curtain_gold", "#e8a23a", "fabric"), ("curtain_red", "#d9524a", "fabric"), ("curtain_blue", "#4d86c9", "fabric"),
        ("rod", "#4a3a33", "plain"), ("vine", "#8a6446", "plain"), ("vine_light", "#a98060", "plain"), ("leaves_soft", "#8fcf6e", "plain"),
        ("bloom_lav", "#b9a0e6", "plain"), ("hair_strand", "#9c9aab", "plain"), ("sofa_red", "#c9473d", "weave"), ("cabinet_teal", "#3f9c97", "painted"), ("rug_blue", "#4f8fd6", "weave"),
        ("rug_navy", "#2d4a6e", "weave"), ("rug_red", "#d9524a", "weave"), ("pillow_gold", "#e8a23a", "weave"), ("brick", "#b4533f", "brick"), ("flag_stripes", "#d22f35", "stripes"), ("flag_blue", "#22377a", "plain"),
        ("sky_paint", "#7cc4f2", "plain"), ("hill_paint", "#5fb556", "plain"), ("hill_paint2", "#2f8a52", "plain"), ("sun_paint", "#ffd23e", "plain"),
        ("sea_paint", "#2f78c8", "plain"), ("photo_skin", "#f2c9a4", "plain"), ("photo_bg", "#f4d9a8", "plain"), ("photo_bg2", "#bfe0f0", "plain"),
        ("frame_gold", "#d6a542", "plain"), ("frame_white", "#f7f4ec", "plain"), ("paper", "#fffdf6", "plain"), ("cal_red", "#e04848", "plain"),
        ("magnet_r", "#ef4b4b", "plain"), ("magnet_y", "#ffcc33", "plain"), ("magnet_b", "#3d8ee0", "plain"), ("magnet_g", "#47b864", "plain"),
        ("crayon_scribble", "#ff7a2e", "plain"), ("apple", "#e0342e", "plain"), ("orange", "#ff9a1f", "plain"), ("banana", "#ffd84a", "plain"),
        ("bowl", "#f2efe6", "plain"), ("canister", "#f4f1ea", "plain"), ("canister_lid", "#c94f3f", "plain"), ("board_wood", "#c58a52", "plain"),
        ("knife_block", "#6e4a33", "plain"), ("towel", "#e05a4e", "stripes"), ("kettle", "#d84a3c", "plain"), ("mug", "#3d7fd6", "plain"),
        ("plate", "#fbfbf7", "plain"), ("jar_glass", "#cfe7ef", "plain"), ("jar_amber", "#e2a347", "plain"), ("doormat", "#8a5a3c", "plain"),
        ("lamp_glow", "#fff3c8", "screen"), ("bin_green", "#3c8a4d", "plain"), ("bin_blue", "#3463b5", "plain"), ("hoop_board", "#fbfbfb", "plain"),
        ("hoop_red", "#e0402e", "plain"), ("hoop_pole", "#4a4f5a", "plain"), ("planter", "#8a5a3c", "plain"), ("bloom_pink", "#ff6fa8", "plain"),
        ("bloom_white", "#fff7f2", "plain"), ("bloom_yellow", "#ffd23a", "plain"), ("hedge", "#4fae46", "leaves"), ("vase", "#4fb0c6", "plain"),
        ("lamp_shade", "#f6ead2", "plain"), ("book_r", "#c8423b", "plain"), ("book_b", "#3c6fb8", "plain"), ("book_g", "#4c9a5a", "plain"),
        ("book_y", "#e8b43a", "plain"), ("street_lamp", "#3b414c", "plain"), ("chimney_cap", "#59606e", "plain"),
        ("hair_photo", "#5a3420", "plain"), ("hair_photo2", "#e8c35a", "plain"), ("throw", "#e0a23c", "fabric"),
        ("tv_sky", "#5fb8f5", "screen"), ("tv_hill", "#58c25a", "screen"), ("brass", "#e0b44a", "plain")]:
    P.color(name, hexv, pat)
P.game_ui(bg50="#6b3df2", tx50="#ffffff", bg51="#ffc21a", tx51="#2b1a4a")
LIB = sets.Library(HERE / "stiick_assets.npz", P)
K = P.K
toon.LOOKS["Grandma"]["granny"] = K("hair_strand")     # v3: old-lady hair (curls, bun coil, strands)
FUR = 0.4             # Kenney furniture: 1 unit = 0.2 m; the world: 1 unit = 0.5 m
NAT = 7.0             # Kenney nature kit: 1 unit = 1 tile

# ------------------------------------------------------------------------------------------------ layout (units ~0.5 m)
HX0, HX1, HZ0, HZ1 = -9.0, 9.0, -12.0, 2.0      # house footprint (front wall outer face at z = 2)
WALL_H, RIDGE = 6.4, 11.0
WT = 0.3                                        # wall thickness (front wall z 1.7 .. 2.0)
DOOR_W, DOOR_H = 2.9, 4.6
HINGE = V(-DOOR_W / 2 + 0.05, 0, HZ1 - 0.15)
INDOOR = ((HX0 + WT - 0.02, -1.0, HZ0 + WT - 0.02), (HX1 - WT + 0.02, WALL_H + 0.01, HZ1 + 0.45))
# look-5: the box with no static sun shadow also covers the porch / front bed band (z up to 4): the porch canopy and
# eaves put the door and Max in deep shade at the knob (gate: luma 0.34); characters still cast their own shadows there
M0 = V(0.0, 0, 10.5)          # Max on the lawn
M1 = V(0.8, 0, 2.75)          # at the front door
M3 = V(3.3, 0, -4.6)          # inside, across the island from Grandma
D_AT = V(5.0, 0, -4.6)        # Dad (v3: at the kitchen entry right of Max's stop, Grandma just past him: Max, Dad and
                              # Grandma share one frame, so no camera move ever leaves all three)
G_AT = V(4.4, 0, -7.55)       # v3: Grandma BEHIND the island, facing the hall (Max) over her phone
N_AT = V(-2.6, 0, 13.2)       # the neighbour chatting over the lawn
MAIL_AT = V(3.3, 0, 17.6)     # the mail carrier on the lawn by the path (v3: well inside the opening frame, v2 touched its edge)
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
T_W2A = snap(T_W2S + 2.15)     # v3: a longer walk (to the island), same pace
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
GRAN_YAW1 = atan2(M3[0] - G_AT[0], M3[2] - G_AT[2])              # v3: square on to Max once she looks up
GRAN_YAW0 = GRAN_YAW1 + 0.3                                       # a little turned away over her phone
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


INS_TIP = 0.95          # the screen tips towards the lens at her right side (the insert)


def phone_frame(t):
    """phone centre + its axes (x across the screen, y up the screen, z = screen normal) held by Grandma"""
    A = GRANS.body_yaw(t)
    o = G_AT
    s = GRAN.scale
    one = ease(T_THUMB0 - 0.2, T_THUMB0 + 0.05, t)                 # the left hand alone once the thumb goes up
    ins = ease(LS(7) - 0.5, LS(7) + 0.1, t) * (1 - ease(T_GTURN0 + 0.05, T_GTURN0 + 0.45, t))   # she tips it to the camera
    loc = lerp(V(0.0, 2.28, 0.66), V(-0.36, 2.12, 0.56), one) + V(0.0, -0.02, 0.06) * ins
    c = o + (rot(A) @ loc) * s
    R = rot(A + pi + 0.35 * one + INS_TIP * ins) @ tilt(-0.62 - 0.12 * ins)       # screen tipped towards her face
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
    # door dressing: a brass kick plate and mail slot, and (v3) a neutral SPRING wreath: a grapevine ring with soft
    # leaves and pastel blooms, no red bow (v2's red / green / white wreath read as Christmas)
    m.box(HINGE + R @ V(DOOR_W / 2 - 0.05, 0.35, 0.09), V(DOOR_W - 0.5, 0.45, 0.02), K("brass"), 0, R)
    m.box(HINGE + R @ V(DOOR_W / 2 - 0.05, 2.55, 0.09), V(0.8, 0.14, 0.02), K("brass"), 0, R)
    wc = HINGE + R @ V(DOOR_W / 2 - 0.05, 3.55, 0.16)
    toon.ring(m, wc, R @ V(0, 0, 1), 0.4, 0.085, K("vine"))
    toon.ring(m, wc + R @ V(0, 0, 0.02), R @ V(0, 0, 1), 0.4, 0.06, K("vine_light"))
    for j in range(14):
        a_ = j * 2 * pi / 14 + 0.2
        m.ball(wc + R @ V(0.42 * cos(a_), 0.42 * sin(a_), 0.07), V(0.085, 0.05, 0.03), K("leaves_soft"), 0, R @ roll(a_ + 0.9))
    for j, (a_, k) in enumerate(((0.5, "bloom_white"), (0.95, "bloom_yellow"), (1.35, "bloom_lav"), (2.3, "bloom_pink"), (2.75, "bloom_white"),
                                 (3.6, "bloom_yellow"), (4.2, "bloom_lav"), (4.7, "bloom_white"), (5.3, "bloom_pink"), (5.8, "bloom_yellow"))):
        m.ball(wc + R @ V(0.41 * cos(a_), 0.41 * sin(a_), 0.11), V(0.075, 0.075, 0.035), K(k), 0, R)
        m.ball(wc + R @ V(0.41 * cos(a_), 0.41 * sin(a_), 0.135), V(0.025, 0.025, 0.012), K("bloom_yellow" if k != "bloom_yellow" else "brass"), 0, R)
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
    box(m, (0, DOOR_H + 0.9, zf + 0.9), (DOOR_W + 2.8, 0.16, 1.8), K("trim_white"))     # look-5: wider porch, posts clear of the knob view
    for s in (-1, 1):
        box(m, (s * (DOOR_W / 2 + 1.2), DOOR_H / 2 + 0.4, zf + 1.6), (0.18, DOOR_H + 0.8, 0.18), K("trim_white"))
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
          colors={"carpet": "rug_blue", "carpetDarker": "rug_navy"})
    # living room (left): sofa against the left wall, coffee table, TV, bookcase, plant, floor lamp, pictures
    # look-5: sofa faces the TV on the left wall (its upholstered back + pillows face the kitchen, not a grey TV back)
    place(m, "kenney-furniture/loungeSofa", (-2.4, 0, -3.6), face=-pi / 2, colors={"carpet": "sofa_red"})
    place(m, "kenney-furniture/tableCoffee", (-4.9, 0, -3.6), face=pi / 2)
    place(m, "kenney-furniture/cabinetTelevision", (-8.05, 0, -3.6), face=pi / 2)
    place(m, "kenney-furniture/televisionModern", (-8.0, 0.0 + 2.0 * FUR + 0.33, -3.6), face=pi / 2, front=1, solid=False)
    place(m, "kenney-furniture/bookcaseOpen", (-6.2, 0, -11.2), face=0.0)
    for j, x in enumerate((-6.9, -6.4, -5.8)):
        place(m, "kenney-furniture/books", (x, 1.08 + 0.7 * (j % 2), -11.25), face=0.0, solid=False)
    place(m, "kenney-furniture/pottedPlant", (-8.2, 0, 0.9), face=0.0, colors={"plant": "leaves"})
    place(m, "kenney-furniture/lampRoundFloor", (-8.1, 0, -6.4), face=pi / 2)
    place(m, "kenney-furniture/radio", (2.6, 1.54 + 0.02, 1.15), face=pi, solid=False)
    # (look-5: the flat colour frames are replaced by painted pictures + a photo gallery in dressing())
    # kitchen (back right): base cabinets + sink + stove along the back wall, fridge, uppers, island, stools, lamps
    zc = HZ0 + WT + 0.9
    cab = {"wood": "cabinet_teal", "woodDark": ("wood", 0.32), "metal": "counter"}   # v3: painted-wood cabinets (was flat kind 58)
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
    for x in (ISL[0] + 1.55,):                       # v3: one stool, at the far end (the near one filled the end shots)
        place(m, "kenney-furniture/stoolBar", (x, 0, ISL[2] - 1.1), face=0.0, colors={"carpet": "sofa_red"})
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
    dressing(m)
    yard(m)


# ------------------------------------------------------------------------------------------------ look-5 set dressing
_BLOBS_DONE = [False]


def blob(x, z, hx, hz, k=0.42):
    """soft contact shadow under furniture (registered once, before the shader is built)"""
    if not _BLOBS_DONE[0] and not P.frozen:
        P.contact(x, z, hx, hz, k)


IN_L, IN_R, IN_B, IN_F = HX0 + 0.3, HX1 - 0.3, HZ0 + 0.3, HZ1 - 0.3     # inner wall faces (x -8.7 / 8.7, z -11.7 / 1.7)


def wall_box(m, wall, a0, a1, y0, y1, depth, k, off=0.0):
    """a slab on an inner wall face between a0..a1 (along the wall) and heights y0..y1, `depth` thick, `off` proud"""
    d, yc, hh = depth, (y0 + y1) / 2, y1 - y0
    if wall == "L":
        m.box(V(IN_L + off + d / 2, yc, (a0 + a1) / 2), V(d, hh, abs(a1 - a0)), k)
    elif wall == "R":
        m.box(V(IN_R - off - d / 2, yc, (a0 + a1) / 2), V(d, hh, abs(a1 - a0)), k)
    elif wall == "B":
        m.box(V((a0 + a1) / 2, yc, IN_B + off + d / 2), V(abs(a1 - a0), hh, d), k)
    else:
        m.box(V((a0 + a1) / 2, yc, IN_F - off - d / 2), V(abs(a1 - a0), hh, d), k)


def wall_pt(wall, a, y, off):
    return {"L": V(IN_L + off, y, a), "R": V(IN_R - off, y, a), "B": V(a, y, IN_B + off), "F": V(a, y, IN_F - off)}[wall]


def wall_ball(m, wall, a, y, off, ra, ry, k):
    """a flat ellipse painted on a wall (ra along the wall, ry up, 0.012 deep)"""
    size = V(0.012, ry, ra) if wall in ("L", "R") else V(ra, ry, 0.012)
    m.ball(wall_pt(wall, a, y, off), size, K(k))


def picture(m, wall, a, y, w, h, kind="landscape", frame="frame_dark"):
    """a framed painting / photo on an inner wall: frame, mat and a simple painted scene (not a flat colour card)"""
    wall_box(m, wall, a - w / 2 - 0.1, a + w / 2 + 0.1, y - h / 2 - 0.1, y + h / 2 + 0.1, 0.07, K(frame))
    def layer(a0, a1, y0, y1, k, off):
        wall_box(m, wall, a0, a1, y0, y1, 0.02, K(k), off=off)
    x0, x1, y0, y1 = a - w / 2, a + w / 2, y - h / 2, y + h / 2
    if kind == "landscape":
        layer(x0, x1, y0, y1, "sky_paint", 0.07)
        layer(x0, x1, y0, y0 + h * 0.42, "hill_paint", 0.09)
        layer(x0 + w * 0.45, x1, y0, y0 + h * 0.3, "hill_paint2", 0.11)
        layer(x0 + w * 0.12, x0 + w * 0.3, y1 - h * 0.38, y1 - h * 0.14, "sun_paint", 0.09)
    elif kind == "sea":
        layer(x0, x1, y0, y1, "photo_bg2", 0.07)
        layer(x0, x1, y0, y0 + h * 0.45, "sea_paint", 0.09)
        layer(x0 + w * 0.6, x0 + w * 0.85, y1 - h * 0.4, y1 - h * 0.15, "sun_paint", 0.09)
    else:   # a family photo: a warm background and two smiling round-headed people (the cast's own look)
        layer(x0, x1, y0, y1, "photo_bg" if kind == "photo" else "photo_bg2", 0.07)
        for j, fx in enumerate((0.32, 0.68)):
            cx = x0 + w * fx
            wall_ball(m, wall, cx, y0 + h * 0.2, 0.1, w * 0.17, h * 0.2, ("magnet_b", "magnet_r")[j])
            wall_ball(m, wall, cx, y0 + h * 0.56, 0.1, w * 0.13, h * 0.17, "photo_skin")
            wall_ball(m, wall, cx, y0 + h * 0.66, 0.105, w * 0.135, h * 0.1, ("hair_photo", "hair_photo2")[j])
            for e in (-1, 1):
                wall_ball(m, wall, cx + e * w * 0.04, y0 + h * 0.56, 0.12, w * 0.018, h * 0.025, "frame_dark")


def curtains(m, wall, a, w, y_top, k, drop=3.3):
    """two gathered curtain panels and a rod around a window centred at `a` along the wall"""
    for s_ in (-1, 1):
        c = a + s_ * (w / 2 + 0.25)
        for i in range(4):                                       # gathered folds: four soft tubes per panel
            u = c - 0.33 + 0.22 * i
            m.rod(wall_pt(wall, u, y_top - drop, 0.2 + 0.03 * (i % 2)), wall_pt(wall, u, y_top, 0.2 + 0.03 * (i % 2)), 0.13, K(k))
    wall_box(m, wall, a - w / 2 - 0.9, a + w / 2 + 0.9, y_top + 0.02, y_top + 0.12, 0.08, K("rod"), off=0.3)


def dressing(m):
    trim = K("trim_white")
    # wallpaper over the plain painted walls (living: soft blue, kitchen: butter), white beadboard wainscot + chair rail,
    # baseboards and crown moulding on every inner wall
    door0, door1 = -DOOR_W / 2 - 0.25, DOOR_W / 2 + 0.25
    for wall, a0, a1, paper in (("L", IN_F, IN_B, "paper_living"), ("R", IN_F, IN_B, "paper_kitchen"),
                                ("B", IN_L, 0.0, "paper_living"), ("F", IN_L, door0, "paper_living"), ("F", door1, IN_R, "paper_kitchen")):
        wall_box(m, wall, a0, a1, 2.1, WALL_H, 0.012, K(paper), off=0.0)
        if not (wall == "B"):
            wall_box(m, wall, a0, a1, 0.0, 2.05, 0.04, K("beadboard"))
            wall_box(m, wall, a0, a1, 1.98, 2.16, 0.1, trim)                 # chair rail
        wall_box(m, wall, a0, a1, 0.0, 0.42, 0.07, trim)                    # baseboard
        wall_box(m, wall, a0, a1, WALL_H - 0.3, WALL_H, 0.14, trim)         # crown moulding
    wall_box(m, "B", 0.0, IN_R, WALL_H - 0.3, WALL_H, 0.14, trim)
    # living room (left): pictures, a gallery, curtains, floor lamp, ceiling fan, sofa pillows
    picture(m, "L", -3.6, 4.2, 2.6, 1.5, "landscape", "frame_gold")
    picture(m, "L", -8.9, 3.9, 1.2, 1.5, "sea", "frame_dark")
    for j, (a, y) in enumerate(((-10.2, 4.3), (-10.2, 3.0))):
        picture(m, "L", a, y, 0.8, 0.9, "photo", "frame_white")
    curtains(m, "L", -5.0, 2.8, 5.0, "curtain_gold")
    for x in (-5.2, 5.2):
        curtains(m, "F", x, 2.6, 5.0, "curtain_gold" if x < 0 else "curtain_red")
    picture(m, "B", -2.6, 4.0, 2.2, 1.6, "landscape", "frame_dark")
    place(m, "kenney-furniture/lampSquareFloor", (-7.4, 0, -8.9), face=pi / 2, solid=False)   # v3: out of the side two-shot
    place(m, "kenney-furniture/ceilingFan", (-4.6, WALL_H - 1.34 * FUR, -4.6), face=0.0, solid=False)
    for z in (-2.7, -4.5):
        place(m, "kenney-furniture/pillow", (-1.95, 0.8, z), face=-pi / 2, colors={"carpet": "pillow_gold", "carpetWhite": "pillow_gold"}, solid=False)
    place(m, "kenney-furniture/pottedPlant", (-8.1, 0, -10.6), face=0.3, colors={"plant": "leaves"})
    place(m, "kenney-furniture/plantSmall2", (-5.3, 2.3 * FUR, -3.4), face=0.0, solid=False)
    box(m, (-1.72, 1.55, -4.3), (0.34, 0.95, 1.5), K("throw"), solid=False)                 # knit throw over the sofa back
    box(m, (-8.0 + 0.275, 1.13 + 0.98, -3.6), (0.012, 1.15, 2.2), K("tv_sky"), solid=False)   # a cartoon on the TV
    box(m, (-8.0 + 0.28, 1.13 + 0.72, -3.6), (0.012, 0.62, 2.2), K("tv_hill"), solid=False)
    m.ball(V(-8.0 + 0.285, 1.13 + 1.3, -3.0), V(0.01, 0.2, 0.2), K("sun_paint"))
    blob(-2.4, -3.6, 0.85, 2.0); blob(-4.9, -3.6, 0.9, 1.35, 0.3); blob(-8.05, -3.6, 0.5, 1.6); blob(-6.2, -11.2, 0.85, 0.6)
    blob(-8.2, 0.9, 0.45, 0.45, 0.35); blob(-7.4, -8.9, 0.3, 0.3, 0.3); blob(-8.1, -10.6, 0.45, 0.45, 0.35); blob(-2.3, 0.9, 0.5, 0.5, 0.3)
    # right wall (behind Dad and Grandma's left side): console + lamp + photo gallery, a window with curtains, a shelf,
    # a calendar; the kitchen gets a runner rug, counter clutter, fridge magnets and a child's drawing
    c, sz = place(m, "kenney-furniture/sideTableDrawers", (IN_R - 0.48, 0, -0.9), face=-pi / 2, colors={"wood": ("wood", 0.5)})
    top = c[1] + sz[1] / 2
    place(m, "kenney-furniture/lampRoundTable", (IN_R - 0.45, top, -1.75), face=-pi / 2, solid=False, colors={"lamp": "lamp_shade"})
    m.ball(V(IN_R - 0.5, top + 0.12, -0.3), V(0.34, 0.13, 0.34), K("bowl"))
    for j, (dx, dz, k) in enumerate(((0.0, -0.4, "apple"), (0.08, -0.18, "orange"), (-0.06, -0.25, "apple"))):
        m.ball(V(IN_R - 0.5 + dx, top + 0.24, dz), 0.12, K(k))
    m.box(V(IN_R - 0.35, top + 0.35, -0.95), V(0.06, 0.55, 0.45), K("frame_white"))
    m.box(V(IN_R - 0.38, top + 0.35, -0.95), V(0.02, 0.43, 0.33), K("photo_bg2"))
    for (a, y, w, h, kind) in ((-0.45, 3.95, 1.3, 1.0, "photo"), (0.95, 4.25, 0.7, 0.9, "photo2"), (0.95, 3.05, 0.7, 0.55, "sea"),
                               (-1.45, 4.25, 0.45, 0.65, "photo2"), (-1.45, 3.2, 0.45, 0.6, "landscape")):
        picture(m, "R", a, y, w, h, kind, "frame_white" if kind.startswith("photo") else "frame_dark")
    blob(IN_R - 0.48, -0.9, 0.5, 1.15)
    sets.window(m, P, (HX1 - 0.3, 3.6, -3.6), 2.2, 2.2, (-1, 0), glass="window_in")
    sets.window(m, P, (HX1, 3.6, -3.6), 2.2, 2.2, (1, 0), shutters="shutter")
    curtains(m, "R", -3.6, 2.2, 5.05, "curtain_blue", drop=3.0)
    wall_box(m, "R", -6.75, -5.55, 3.75, 3.85, 0.45, K("frame_white"))      # floating shelf: jars and a plant
    for j, (dz, k, h) in enumerate(((-5.75, "jar_amber", 0.42), (-6.0, "jar_glass", 0.5), (-6.25, "jar_amber", 0.36))):
        m.ball(V(IN_R - 0.24, 3.85 + h / 2, dz), V(0.11, h / 2, 0.11), K(k))
    place(m, "kenney-furniture/plantSmall3", (IN_R - 0.25, 3.85, -6.55), face=0.0, solid=False)
    wall_box(m, "R", -6.6, -5.7, 2.1, 3.25, 0.03, K("paper"))               # calendar
    wall_box(m, "R", -6.6, -5.7, 2.98, 3.25, 0.035, K("cal_red"))
    for r in range(3):
        for cc in range(4):
            wall_box(m, "R", -6.5 + 0.2 * cc, -6.38 + 0.2 * cc, 2.25 + 0.22 * r, 2.37 + 0.22 * r, 0.04, K("magnet_b" if (r + cc) % 5 else "cal_red"))
    place(m, "kenney-furniture/rugRectangle", (3.0, 0.0, -9.6), face=0.0, solid=False, scale=0.22, colors={"carpet": "rug_red", "carpetDarker": "rod"})
    # counter clutter on the back counters (top at y 1.8): canisters, cutting board, knife block, kettle, towel, mugs
    zc = HZ0 + WT + 0.9
    for j, x in enumerate((0.35, 0.75, 1.15)):
        h = 0.55 - 0.1 * j
        m.ball(V(x, 1.8 + h / 2, zc - 0.25), V(0.17, h / 2, 0.17), K("canister"))
        m.box(V(x, 1.8 + h + 0.03, zc - 0.25), V(0.3, 0.06, 0.3), K("canister_lid"))
    m.box(V(3.55, 1.83, zc + 0.05), V(0.9, 0.06, 0.55), K("board_wood"))
    m.box(V(5.2, 2.05, zc - 0.3), V(0.3, 0.5, 0.35), K("knife_block"))
    m.ball(V(6.3, 2.05, zc + 0.1), V(0.32, 0.27, 0.32), K("kettle"))
    m.rod(V(6.55, 2.05, zc + 0.1), V(6.8, 2.25, zc + 0.15), 0.05, K("kettle"))
    m.box(V(6.06, 1.25, zc + 0.95), V(0.55, 0.7, 0.05), K("towel"))
    for x in (1.95, 2.2):
        m.ball(V(x, 1.95, zc + 0.35), V(0.11, 0.15, 0.11), K("mug"))
    for j, x in enumerate((1.9, 2.4, 2.9)):                                   # herbs on the window sill
        m.ball(V(x, 3.22, zc - 0.6), V(0.14, 0.14, 0.14), K("planter"))
        m.ball(V(x, 3.47, zc - 0.6), V(0.2, 0.2, 0.2), K("leaves"))
    wall_box(m, "B", 1.8, 3.4, 4.6, 5.05, 0.1, K("curtain_red"), off=0.12)     # cafe valance over the sink window
    # island: fruit bowl and a mug (Grandma's phone stays clear of them)
    isl_top = 4.2 * FUR
    m.ball(V(ISL[0] + 1.05, isl_top + 0.1, ISL[2] - 0.15), V(0.38, 0.14, 0.38), K("bowl"))
    for j, (dx, dz, k) in enumerate(((-0.1, -0.1, "apple"), (0.12, -0.2, "orange"), (0.0, 0.12, "banana"), (0.15, 0.05, "apple"))):
        m.ball(V(ISL[0] + 1.05 + dx, isl_top + 0.27, ISL[2] - 0.15 + dz), V(0.13, 0.12, 0.13 if k != "banana" else 0.24), K(k))
    blob(ISL[0], ISL[2], 1.75, 0.5, 0.5); blob(3.5, zc, 3.4, 0.95, 0.45)
    # fridge door: magnets, notes, a child's crayon drawing
    fz = HZ0 + WT + 0.6 + 2.92 * FUR / 2 + 0.6 * 0 + 0.0
    fc = V(7.85, 0, HZ0 + WT + 0.6)
    ff = fc[2] + 2.92 * FUR / 2 + 0.02
    for (x, y, w, h, k) in ((7.45, 2.6, 0.5, 0.62, "paper"), (8.2, 2.9, 0.45, 0.55, "paper"), (7.7, 1.9, 0.6, 0.45, "paper")):
        m.box(V(x, y, ff + 0.01), V(w, h, 0.01), K(k))
    for (x, y) in ((7.55, 2.45), (7.8, 2.3)):
        m.box(V(x, y, ff + 0.02), V(0.18, 0.05, 0.01), K("crayon_scribble"))
    m.ball(V(7.65, 2.75, ff + 0.02), V(0.07, 0.07, 0.01), K("sun_paint"))
    for (x, y, k) in ((7.45, 2.9, "magnet_r"), (8.2, 3.15, "magnet_y"), (7.7, 2.1, "magnet_b"), (8.0, 3.5, "magnet_g"), (7.4, 3.6, "magnet_y")):
        m.ball(V(x, y, ff + 0.04), V(0.06, 0.06, 0.03), K(k))
    blob(7.85, HZ0 + WT + 0.6, 0.9, 0.65); blob(8.1, 0.8, 0.4, 0.4, 0.3)
    place(m, "kenney-furniture/pottedPlant", (8.1, 0, 0.9), face=0.8, colors={"plant": "leaves"})
    _BLOBS_DONE[0] = True


def yard(m):
    """outside: brick foundation, chimney, flower boxes, porch steps / mat / light, US flag, basketball hoop, trash
    bins, street lamps, side fences, more trees and bushes, a row of houses further down the street"""
    zf = HZ1
    for x0, x1 in ((HX0 - 0.1, -DOOR_W / 2 - 0.3), (DOOR_W / 2 + 0.3, HX1 + 0.1)):
        box(m, ((x0 + x1) / 2, 0.3, zf + 0.1), (x1 - x0, 0.6, 0.2), K("brick"), solid=False)
    for x in (HX0 - 0.05, HX1 + 0.05):
        box(m, (x, 0.3, (HZ0 + HZ1) / 2), (0.2, 0.6, HZ1 - HZ0), K("brick"), solid=False)
    box(m, (5.4, RIDGE + 0.2, -7.0), (1.4, 4.0, 1.4), K("brick"))                              # chimney
    box(m, (5.4, RIDGE + 2.25, -7.0), (1.6, 0.18, 1.6), K("chimney_cap"), solid=False)
    for x in (-5.2, 5.2):                                                                        # flower boxes
        box(m, (x, 1.6, zf + 0.35), (2.8, 0.42, 0.45), K("planter"), solid=False)
        for j in range(7):
            m.ball(V(x - 1.2 + 0.4 * j, 1.92, zf + 0.35), V(0.2, 0.17, 0.17), K(("bloom_pink", "bloom_white", "bloom_yellow")[j % 3]))
            m.ball(V(x - 1.0 + 0.4 * j, 1.85, zf + 0.42), V(0.18, 0.12, 0.12), K("leaves"))
    box(m, (0.0, 0.035, 2.75), (1.9, 0.04, 1.0), K("doormat"), solid=False)
    box(m, (DOOR_W / 2 + 0.45, 3.7, zf + 0.1), (0.25, 0.45, 0.2), K("rod"), solid=False)          # porch light
    m.ball(V(DOOR_W / 2 + 0.45, 3.7, zf + 0.22), V(0.13, 0.17, 0.08), K("lamp_glow"))
    # US flag on the porch post, angled out
    pb = V(-(DOOR_W / 2 + 1.2), 3.6, zf + 1.75)
    pt = pb + V(-1.1, 1.3, 0.35)
    m.rod(pb, pt, 0.05, K("rod"))
    fc = pt + V(-0.75, -0.55, 0.15)
    m.box(fc, V(1.5, 0.95, 0.03), K("flag_stripes"), 0, rot(-0.25))
    for zs in (1, -1):
        m.box(fc + rot(-0.25) @ V(0.42, 0.24, 0.02 * zs), V(0.66, 0.51, 0.03), K("flag_blue"), 0, rot(-0.25))
        for i in range(3):
            for jj in range(2):
                m.ball(fc + rot(-0.25) @ V(0.22 + 0.2 * i, 0.12 + 0.22 * jj, 0.04 * zs), V(0.035, 0.035, 0.01), K("bloom_white"))
    # basketball hoop at the head of the driveway, trash bins at the curb, street lamps
    m.rod(V(14.6, 0, 4.0), V(14.6, 6.0, 4.0), 0.12, K("hoop_pole"))
    box(m, (14.6, 6.4, 4.4), (2.2, 1.5, 0.12), K("hoop_board"), solid=False)
    box(m, (14.6, 6.25, 4.47), (0.9, 0.65, 0.02), K("hoop_red"), solid=False)
    box(m, (14.6, 6.25, 4.49), (0.75, 0.5, 0.02), K("hoop_board"), solid=False)
    toon.ring(m, V(14.6, 5.85, 4.95), V(0, 1, 0), 0.4, 0.04, K("hoop_red"))
    for j, (x, k) in enumerate(((10.4, "bin_green"), (11.3, "bin_blue"))):
        box(m, (x, 0.95, 21.0), (0.8, 1.9, 0.85), K(k))
        box(m, (x, 1.95, 20.95), (0.86, 0.12, 0.95), K(k), solid=False)
    for x in (-12.0, 14.0, 40.0, -38.0):
        m.rod(V(x, 0, 21.7), V(x, 7.0, 21.7), 0.11, K("street_lamp"))
        m.rod(V(x, 7.0, 21.7), V(x, 7.0, 22.8), 0.08, K("street_lamp"))
        box(m, (x, 6.85, 22.9), (0.5, 0.3, 0.7), K("lamp_glow"), solid=False)
    # side fences between the yards and a hedge along the left side
    for z in np.arange(-10.0, 19.0, NAT * 0.5):
        for x in (-19.5, 20.5):
            place(m, "kenney-nature/fence_simpleHigh", (x, 0, z), face=pi / 2, scale=NAT * 0.5, front=0, solid=False,
                  colors={"wood": "trim_white", "woodDark": "trim_white"})
    for j, z in enumerate(np.arange(-8.0, 18.0, 2.6)):
        place(m, "kenney-nature/plant_bushDetailed", (-17.8, 0, z), face=j * 0.9, scale=NAT * 0.75, front=0, solid=False, colors={"grass": "hedge"})
    # more trees: behind the houses (the skyline over the roofs) and down the street
    for j, (x, z, mdl, sc_) in enumerate(((-8.0, -22.0, "tree_tall", 1.3), (6.0, -24.0, "tree_fat", 1.4), (18.0, -18.0, "tree_default", 1.3),
                                         (-22.0, -18.0, "tree_oak", 1.3), (0.0, -30.0, "tree_pineTallA_detailed", 1.5),
                                         (24.0, 14.0, "tree_simple", 1.2), (-24.0, 16.0, "tree_tall", 1.2), (30.0, 40.0, "tree_fat", 1.2),
                                         (-30.0, 41.0, "tree_default", 1.2), (2.0, 41.0, "tree_oak", 1.1))):
        place(m, f"kenney-nature/{mdl}", (x, 0, z), face=j * 1.3, scale=NAT * sc_, front=0, colors={"leafsGreen": "leaves"})
    for j, (x, z) in enumerate(((-11.0, 6.0), (16.5, 17.5), (-6.6, 19.0), (6.5, 19.2), (-14.5, 19.0))):
        place(m, "kenney-nature/plant_bushDetailed", (x, 0, z), face=j, scale=NAT * 0.8, front=0, solid=False, colors={"grass": "leaves_dark"})
    for j, x in enumerate(np.arange(-8.4, 8.6, 0.7)):
        if abs(x) < 1.9:
            continue
        place(m, "kenney-nature/" + ("flower_redB", "flower_yellowB", "flower_purpleB")[j % 3], (x, 0, 4.7 + 0.2 * (j % 2)),
              face=j * 2.1, scale=NAT * 0.5, front=0, solid=False)
    for (x, z, w, d, sid, roofk, yaw) in ((-56.0, -3.0, 16, 12, "siding", "roof_brown", 0.0), (56.0, -4.0, 15, 12, "siding_y", "shingles", 0.0),
                                         (-38.0, 51.0, 15, 12, "siding", "shingles", pi), (40.0, 50.0, 16, 12, "siding_g", "roof_brown", pi)):
        small_house(m, x, z, w, d, sid, roofk, yaw)


# ------------------------------------------------------------------------------------------------ acting
FACE_MAX = toon.Face([(0.0, "happy"), (LS(2), "squint"), (LW(2, "secret"), "smug"), (T_TURN0, "determined"), (LS(4), "smug"),
                      (T_W2S + 0.6, "determined"), (LS(5), "worried"), (LE(5) - 0.2, "neutral"), (T_JAW - 0.05, "surprised"),
                      (LS(9) + 0.6, "surprised")], seed=1)
FACE_GRAN = toon.Face([(0.0, "smug"), (LW(7, "Number") - 0.1, "happy"), (T_GTURN0, "smug"), (T_THUMB0 + 0.05, "smug"), (END - 0.9, "laughing")], seed=2)
FACE_DAD = toon.Face([(0.0, "smile"), (T_SHRUG0 - 0.05, "smug"), (LW(5, "buddy") - 0.05, "happy"), (LE(7) - 0.5, "laughing")], seed=3)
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
_mg = unit(V(G_AT[0] - M3[0], 0, G_AT[2] - M3[2]))                 # from Max towards Grandma (across the island)
_pp = V(-_mg[2], 0, _mg[0])                                         # perpendicular, towards the living room (-x) side:
if _pp[0] > 0:                                                      # Grandma's right / Max's left, away from Dad
    _pp = -_pp
HEAD_G = np.asarray(GRANS.head_at(T_THERE + 1.0), float)            # her head, bent over the phone
HEAD_GT = np.asarray(GRANS.head_at(T_GTURN1 + 0.2), float)          # once she looks up at Max
PHONE0 = phone_frame(LS(7) + 0.4)[0]
TWO_AIM = (V(M3[0], 0, M3[2]) + V(G_AT[0], 0, G_AT[2])) / 2 + V(0, 2.3, 0)
INS_D, INS_PITCH = 1.75, 36.0
CAM_A1 = V(3.2, 2.4, -3.9)          # the aim after the doorway: Max walking in, Dad and Grandma ahead of him
THREE_EYE = V(-0.4, 3.55, -1.2)      # v3: from the hall behind Max: Max, Dad and Grandma (facing us across the island)
THREE_AIM = V(4.68, 2.25, -5.7)
OTS_EYE = V(M3[0], 0, M3[2]) - _mg * 2.3 + _pp * 1.35 + V(0, 3.75, 0)  # over Max's left shoulder (high: his head small in the corner)
_LAST = [-1e9]


def kt(t, gap=0.45):
    """key times strictly in order (narration pace can squeeze two story moments together)"""
    t = max(float(t), _LAST[0] + gap)
    _LAST[0] = t
    return t


def orbit_eye(aim, dist, yaw, pitch):
    return ot.OneTake.eye_of(np.asarray(aim, float), dist, yaw, pitch)


def yaw_of(v, near=None):
    y = float(np.degrees(np.arctan2(v[0], v[2])))
    if near is not None:
        y += 360 * round((near - y) / 360)
    return y


Y_FRONT = yaw_of(-_mg)                        # from Grandma towards Max (her front)
Y_RIGHT = yaw_of(_pp, Y_FRONT)                # her right side
INS_YAW = Y_RIGHT + 4.0                       # round 2: from her right side (behind her shoulder the curls / bun hid the screen)

cam.E(kt(0.0), (4.4, 4.6, 34.0), (0.0, 5.2, 9.0), 46)                                # street, wide: house, roof, lawn, Max
cam.E(kt(LE(1) - 0.1), (3.2, 4.0, 26.0), (0.0, 3.8, 9.5), 44)                        # starts pushing in
t1 = kt(LS(2) + 0.35)
cam.K(t1, max_head(t1) - V(0, 0.35, 0), 7.2, 14, 7, 40)                              # medium on Max
t2 = kt(LE(2) - 0.1)
cam.K(t2, max_head(t2) - V(0, 0.4, 0), 5.6, -12, 5, 40)                              # slow orbit while he thinks
cam.T(kt(T_W1S + 0.35), max_head, V(0, 0.5, 0), 6.8, 8, 13, 44)                      # behind him as he walks to the house
cam.T(kt(T_W1A - 0.2), max_head, V(0, 0.9, 0), 6.6, 14, 19, 46)                      # crane up: the house + roof over him
cam.T(kt(T_KNOB0 + 0.1), max_head, V(0, 0.1, 0), 6.5, 24, 24, 46)                    # wider: Max, his hand at the knob, the porch
cam.E(kt(T_W2S + 0.25), (0.55, 3.6, 6.4), (0.9, 2.2, -0.5), 44)                      # door open: push through after him
cam.E(kt(T_W2S + 1.05), (0.45, 4.05, 3.3), (1.4, 1.8, -2.8), 44)                     # through the doorway
cam.E(kt(T_W2A - 0.6), (0.6, 3.75, 0.9), CAM_A1, 44)                                  # inside: Max walking past Dad
# v3: Max walks up to the island past Dad; the lens slides left to a three-shot (no pan away from Max ever)
cam.E(kt(max(T_DADCAM, T_W2A + 0.3), 0.9), THREE_EYE, THREE_AIM, 52)
cam.E(kt(max(LE(5) - 0.05, T_SHRUG1 - 0.1), 0.9), THREE_EYE + V(0.3, -0.05, -0.35), THREE_AIM + V(0.0, 0, -0.1), 51)
# "And there she is": push in over Max's left shoulder onto Grandma (facing us across the island, on her phone),
# then ONE steady orbit round her right side to behind her right shoulder, into the phone screen
t_g0 = kt(T_THERE + 0.35, 0.8)
t_g3 = kt(max(T_INSERT + 1.0, t_g0 + 4.2), 0.5)
cam.E(t_g0, OTS_EYE + _mg * 1.0, HEAD_G - V(0, 0.3, 0), 41)                  # past Max's shoulder (he leaves the frame in motion)
cam.K(t_g0 + (t_g3 - t_g0) * 0.4, HEAD_G - V(0, 0.2, 0), 3.4, Y_FRONT - 28, 10, 38)              # "staring at her phone"
cam.K(t_g0 + (t_g3 - t_g0) * 0.66, HEAD_G - V(0, 0.25, 0), 3.5, Y_FRONT - 58, 11, 40, ease="linear")   # "very smug": 3/4 (round 5: wider, the shelf / calendar behind her keep the background detailed)
cam.K(t_g0 + (t_g3 - t_g0) * 0.86, lerp(HEAD_G, PHONE0, 0.75), 2.6, Y_RIGHT + 16, 24, 35, ease="linear")   # from her right-front (not past her back)
tp = t_g3
cam.E(tp, orbit_eye(PHONE0, INS_D, INS_YAW, INS_PITCH), PHONE0, 32, unwrap_near=INS_YAW)   # over her shoulder, the screen
_LAST[0] = tp
tp2 = kt(max(tp + 0.55, LE(7) - 0.95), 0.5)
cam.hold(tp, tp2)
cam.E(tp2, orbit_eye(PHONE0, INS_D - 0.05, INS_YAW + 2, INS_PITCH), PHONE0, 32, unwrap_near=INS_YAW)
# Max's jaw drop: from her right side the lens turns ~30 deg AWAY from her (never across her head) onto Max's 3/4 face
# across the island
JAW_EYE = V(M3[0], 0, M3[2]) + _mg * 1.9 + _pp * 2.4 + V(0, 3.45, 0)   # Max's 3/4 face, from across the island end
# round 4: out of the screen the lens dollies straight back along its own axis (no turn across empty wall) to a wide
# side three-shot (Grandma + phone, Dad laughing, Max) as Max's jaw drops, then pushes in on Max's 3/4 face
WIDE_EYE = TWO_AIM + _pp * 7.4 - _mg * 0.35 + V(0, 1.35, 0)
tq = kt(max(tp2 + 0.95, T_JAW - 0.2), 0.5)
cam.E(tq, WIDE_EYE, TWO_AIM + V(0, 0.05, 0) - _mg * 0.05, 56, unwrap_near=INS_YAW)
tj = kt(max(T_JAW + 0.75, tq + 1.05), 0.5)
cam.E(tj, JAW_EYE, max_head(tj) - V(0, 0.15, 0), 36, unwrap_near=INS_YAW)
tj2 = kt(tj + 0.4, 0.3)
cam.E(tj2, JAW_EYE - _mg * 0.12 + V(0, 0.03, 0), max_head(tj2) - V(0, 0.2, 0), 35, unwrap_near=INS_YAW)
# the end: pull back to a wide side two-shot from her right (Max and Grandma both in frame; ~50 deg of turn), then push
# in on her 3/4 front for the thumbs up (her right hand is on the lens side)
REV_AIM = HEAD_GT - V(0, 0.45, 0) + _pp * 0.18
SIDE_EYE = TWO_AIM + _pp * 7.8 - _mg * 0.7 + V(0, 1.4, 0)
t_a1 = kt(max(tj2 + 1.5, LW(9, "Grandma")), 0.5)
t_rev = kt(max(t_a1 + 1.1, LW(9, "thumbs") + 0.3), 0.5)
cam.E(t_a1, SIDE_EYE, TWO_AIM + V(0, 0.1, 0) - _mg * 0.05, 56, unwrap_near=INS_YAW)
cam.K(t_rev, REV_AIM, 4.3, yaw_of(_pp - _mg * 0.45, INS_YAW), 9, 42)
cam.K(kt(END, 0.6), REV_AIM, 3.9, yaw_of(_pp - _mg * 0.5, INS_YAW), 8, 40)                # slow push in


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
def subjects(t):
    """what the one-take must always frame (house rule 2026-12-25: never more than 0.25 s with none of them): the
    three story characters' heads and chests, Grandma's phone, the front door while it opens"""
    out = []
    for who, A in (("Max", MAXS), ("Grandma", GRANS), ("Dad", DADS)):
        out.append((who + " head", A.head_at(t)))
        out.append((who + " chest", np.asarray(A.state(t)[0], float) + V(0, 1.75 * float(A.spec.scale), 0)))
    out.append(("phone", phone_frame(t)[0]))
    if T_KNOB0 - 0.3 < t < T_DOOR1 + 0.3:
        out.append(("door", HINGE + door_R(t) @ V(DOOR_W / 2, 2.4, 0.0)))
    return out


# occluders for the subject check: walls / roof / furniture boxes, minus the thin set dressing nothing hides behind
CAMERA_REPORT = cam.check(solids=list(SOLIDS), clear=0.25, out=str(HERE / "camera.json"), movers=movers, max_yaw_rate=70.0,
                          subjects=subjects, max_empty=0.25, max_dist=30.0)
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
scene.stiick_qa = dict(inserts=[(tp - 0.25, tp2 + 0.35)])    # the phone-screen insert: no face / subject rule there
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
