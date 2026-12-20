#!/usr/bin/env python3
"""Writes projects/pisa/project.json (kept as a script so the long part lists stay readable; the JSON is what the
pipeline reads). Run: python3 projects/pisa/make_project.py"""
import json, os

SCRIPT = [
    "The most famous tower in Italy started falling over before anyone had even finished building it.",
    "It's 1173 in Pisa, and the town is putting up a brand new bell tower in shining white marble.",
    "The builders stack up the first floor, then the second.",
    "And that's when somebody notices the whole thing is leaning.",
    "The foundation is only three metres deep, sitting on soft, soggy ground, and one side is sinking.",
    "Then Pisa goes to war, and the builders put their tools down for almost a hundred years.",
    "Luckily, that was the best thing that could have happened.",
    "You see, soft ground gets firmer when you leave a heavy thing on it, like a new mattress slowly settling under you.",
    "The long break gave the soil time to squeeze tight, so the tower stopped sinking just in time.",
    "When work restarts, the builders try a clever fix: every new floor is a little taller on the low side.",
    "So now the tower doesn't just lean, it bends, like a banana.",
    "In 2001, engineers dug soil out from under the high side and pulled it back by forty-five centimetres.",
    "But not all the way, because nobody would cross the world to see the Straight Tower of Pisa.",
]

# ---------------- the tower: a pivot on its low-side base edge (+x), eight tiers of marble ----------------
R_PIV = 7.4
parts = [
    {"id": "tower", "shape": "group", "pos": [R_PIV, 0, 0], "rot": [0, 0, -3.0],
     "keys": [{"at": "L2-0.05", "dur": 0.04, "rot": [0, 0, 0]},                       # the hook was a flash-forward
              {"at": "L4:leaning", "dur": 0.9, "ease": "out", "rot": [0, 0, -2.4]},
              {"at": "L5:sinking", "dur": 1.6, "ease": "smooth", "rot": [0, 0, -4.2], "pos": [R_PIV, -0.55, 0]},
              {"at": "L10:every", "until": "L11:so", "ease": "lin", "rot": [0, 0, -5.2]},
              {"at": "L12:pulled", "dur": 1.8, "ease": "smooth", "rot": [0, 0, -3.9]}]},
    {"id": "body", "parent": "tower", "shape": "group", "pos": [-R_PIV, 0, 0]},
]
def tier(k, y, h, r_core, r_cols, n_cols, show=None, grow=None, comp=0.0, bell=False):
    tid = f"t{k}"
    g = {"id": tid, "parent": "body", "shape": "group", "pos": [0, y, 0], "rot": [0, 0, comp]}
    if show: g["show"] = show
    if grow:  # floors appear on their word: a tiny slice, then up to full height
        g["scale"] = 1 if k <= 3 else [1, 0.02, 1]
        g["keys"] = ([{"at": f"{grow}-0.06", "dur": 0.03, "scale": [1, 0.02, 1]}] if k <= 3 else []) + [{"at": grow, "dur": 0.4, "ease": "out", "scale": 1}]
    out = [g,
           {"parent": tid, "shape": "cyl", "size": [r_core, r_core, h, 40], "mat": "cream", "tile": 1.6},
           {"parent": tid, "shape": "cyl", "size": [r_cols + 0.35, r_cols + 0.35, 0.35, 48], "mat": "marble", "tile": 2},
           {"parent": tid, "shape": "cyl", "size": [0.2 if not bell else 0.22, 0.24, h - 0.75, 10], "pos": [0, 0.35, 0], "ring": {"n": n_cols, "r": r_cols}, "mat": "marble", "tile": 1},
           {"parent": tid, "shape": "cyl", "size": [r_cols + 0.4, r_cols + 0.3, 0.4, 48], "pos": [0, h - 0.4, 0], "mat": "marble", "tile": 2}]
    if bell:
        out.append({"parent": tid, "shape": "dome", "size": [r_core * 0.8], "pos": [0, h, 0], "scale": [1, 0.42, 1], "mat": "slate:#8f97a8", "tile": 2})
    return out
H1, H = 9.0, 5.6
parts += [{"parent": "body", "shape": "cyl", "size": [7.4, 7.7, 0.7, 56], "mat": "marble", "tile": 2}]
parts += tier(1, 0.7, H1 - 0.7, 6.4, 6.85, 15)
parts += tier(2, H1, H, 6.1, 6.9, 24, show=[[0, "L2-0.05"], ["L3:first-0.06", None]], grow="L3:first")
parts += tier(3, H1 + H, H, 6.1, 6.9, 24, show=[[0, "L2-0.05"], ["L3:second-0.06", None]], grow="L3:second")
for k, (word, comp) in enumerate([("L10:every", 0.6), ("L10:new", 1.0), ("L10:floor", 1.4), ("L10:little", 1.8)], start=4):
    parts += tier(k, H1 + (k - 2) * H, H, 6.1, 6.9, 24, show=[f"{word}-0.02", None], grow=word, comp=comp)
parts += tier(8, H1 + 6 * H, 5.2, 4.6, 5.2, 12, show=["L10:low-0.02", None], grow="L10:low", comp=2.2, bell=True)
# scaffolding while they build (it leans with the tower)
def scaffold(y0, h, r, show, levels):
    return [{"parent": "body", "shape": "cyl", "size": [0.09, 0.09, h, 6], "pos": [0, y0, 0], "ring": {"n": 14, "r": r, "a0": 8}, "mat": "wood", "show": show},
            *[{"parent": "body", "shape": "torus", "size": [r, 0.1], "pos": [0, y0 + l, 0], "mat": "wood", "show": show} for l in levels]]
parts += scaffold(0, 21.5, 8.3, [[0, "L6:down"]], [4.5, 9.5, 14.8, 20.2])
parts += scaffold(20, 29, 7.9, ["L10", "L11"], [5, 10.5, 16, 21.5, 27])
# the ground under the low side: soggy, then firm
parts += [{"shape": "disc", "size": [7.5], "pos": [8.0, 0.025, 0.5], "mat": "mud", "show": ["L5:soft", "L9:tight+0.4"], "cast": False},
          {"shape": "disc", "size": [7.5], "pos": [8.0, 0.025, 0.5], "mat": "dirt", "show": ["L9:tight+0.4", None], "cast": False}]
# builders' stone blocks and a cart of marble by the base
for x, z, yaw in [(-3.6, 11.6, 10), (-4.6, 10.4, -20), (-4.1, 11.0, 35), (6.9, 12.2, 5)]:
    parts.append({"shape": "box", "size": [1.1, 0.55, 0.7], "pos": [x, 0, z], "rot": [0, yaw, 0], "mat": "marble", "tile": 1})
parts.append({"shape": "box", "size": [1.0, 0.5, 0.65], "pos": [-4.1, 0.55, 11.0], "rot": [0, 5, 0], "mat": "marble", "tile": 1})
# the Baptistery and the Cathedral beside it (Piazza dei Miracoli), simplified
parts += [{"shape": "cyl", "size": [9.5, 9.5, 13, 48], "pos": [-40, 0, -16], "mat": "marble", "tile": 2},
          {"shape": "cyl", "size": [10.2, 10.2, 0.6, 48], "pos": [-40, 12.6, -16], "mat": "cream"},
          {"shape": "dome", "size": [9.3], "pos": [-40, 13, -16], "scale": [1, 0.72, 1], "mat": "slate:#9aa1b0", "tile": 2},
          {"shape": "cyl", "size": [1.3, 1.5, 3.2, 16], "pos": [-40, 19.6, -16], "mat": "marble"},
          {"shape": "box", "size": [44, 17, 16], "pos": [-4, 0, -44], "mat": "marble", "tile": 2},
          {"shape": "box", "size": [44.6, 11.6, 11.6], "pos": [-4, 12.2, -44], "rot": [45, 0, 0], "mat": "roof:#c9775a", "tile": 2},
          {"shape": "box", "size": [14, 26, 14], "pos": [20, 0, -44], "mat": "marble", "tile": 2},
          {"shape": "dome", "size": [6.8], "pos": [20, 26, -44], "scale": [1, 0.8, 1], "mat": "slate:#9aa1b0"}]
# the bed of the mattress analogy, out on the lawn
BED = [7.0, 25.0]
parts += [{"shape": "box", "size": [2.3, 0.32, 1.35], "pos": [BED[0], 0, BED[1]], "mat": "wood", "tile": 1},
          {"shape": "box", "size": [0.12, 1.1, 1.35], "pos": [BED[0] - 1.17, 0, BED[1]], "mat": "wood", "tile": 1},
          {"id": "mattress", "shape": "box", "size": [2.15, 0.3, 1.25], "pos": [BED[0] + 0.05, 0.32, BED[1]], "mat": "paint:#f2ead8",
           "keys": [{"at": "L8:mattress", "until": "L8:under", "ease": "out", "scale": [1, 0.45, 1]}]},
          {"shape": "box", "size": [0.45, 0.16, 0.9], "pos": [BED[0] - 0.8, 0.62, BED[1]], "mat": "paint:#ffffff"}]
# the soil the engineers dig out from under the high side (2001)
parts.append({"shape": "sphere", "size": [1], "pos": [-11.5, -0.2, 3.0], "scale": [0.6, 0.25, 0.6], "mat": "mud", "show": ["L12", None],
              "keys": [{"at": "L12:dug", "until": "L12:side", "ease": "out", "scale": [2.4, 1.1, 2.2]}]})

world = {
    "seed": 1173,
    "paving": [{"disc": [0, 0, 12.5], "mat": "cobble"}, {"rect": [-2.4, 12, 2.4, 140], "mat": "cobble"}, {"rect": [-140, -2.2, -13, 2.2], "mat": "cobble"}],
    "rows": [{"x": -120, "z": -72, "dir": 0, "len": 240, "yaw": 0, "seed": 3},
             {"x": -78, "z": -60, "dir": 90, "len": 190, "yaw": 90, "seed": 4},
             {"x": 78, "z": 130, "dir": -90, "len": 190, "yaw": -90, "seed": 5},
             {"x": -120, "z": 140, "dir": 0, "len": 240, "yaw": 180, "seed": 6}],
    "props": [{"kit": "cart", "x": 9.2, "z": 13.5, "h": 1.9, "yaw": 40}, {"kit": "lantern", "x": 3.6, "z": 18, "h": 2.8}, {"kit": "lantern", "x": -3.6, "z": 30, "h": 2.8},
              {"kit": "stall-red", "x": -14, "z": 22, "h": 3.2, "yaw": 30}, {"kit": "stall-green", "x": 16, "z": 32, "h": 3.2, "yaw": -30}],
    "scatter": [{"kinds": ["tree_oak", "tree_default", "tree_detailed", "tree_fat", "tree-high-round", "tree"], "count": 110, "area": [-150, -150, 150, 150], "h": [7, 11],
                 "avoid": [[0, 0, 34], [-40, -16, 16], [-4, -44, 30], [0, 60, 8]], "seed": 9},
                {"kinds": ["plant_bushLarge", "plant_bushDetailed", "plant_bush"], "count": 26, "area": [-40, 14, 40, 60], "h": [1.0, 1.5], "avoid": [[0, 0, 16], [7, 25, 4], [0, 30, 4]], "seed": 12}],
    "hills": True,
    "parts": parts,
    "smoke": [[60, 18, -90], [-90, 16, 60]],
}

# ---------------- cast ----------------
MASON = lambda jacket, cap, skin: {"base": "townsfolk:0", "jacket": jacket, "pants": "#4a4038", "boots": "#4a3426", "hat": "cap", "cap": cap, "skin": skin}
BUILDERS_SHOW = [[0, "L7"], ["L9", "L12"]]
actors = [
    {"id": "foreman", "outfit": {"base": "townsfolk:0", "jacket": "#b5653f", "pants": "#3b3f52", "boots": "#4a3426", "hat": "hair", "hair": "#3a2a20",
                                 "moustache": "#3a2a20", "build": "stout", "skin": 1},
     "x": 2.6, "z": 10.2, "show": BUILDERS_SHOW,
     "acts": [{"at": 0, "expr": "shock", "facing": 1}, {"at": "L2", "expr": "smile", "facing": 0}, {"at": "L4:notices", "expr": "neutral", "look": 1},
              {"at": "L4:leaning", "expr": "shock", "look": 0}, {"at": "L5:soggy", "expr": "nervous"}, {"at": "L6:down", "mode": "sit", "expr": "dazed"},
              {"at": "L9", "mode": "stand", "expr": "relief"}, {"at": "L10:clever", "expr": "grin"}]},
    {"id": "luca", "outfit": MASON("#3f6fb5", "#e2453c", 0), "x": -1.9, "z": 9.7, "show": BUILDERS_SHOW,
     "hits": ["L3:first", "L3:second", "L10:every", "L10:floor", "L10:low"],
     "acts": [{"at": 0, "expr": "nervous"}, {"at": "L2", "expr": "grin", "prop": "hammer"}, {"at": "L4:leaning", "expr": "shock", "prop": None},
              {"at": "L6:down", "mode": "sit", "expr": "neutral"}, {"at": "L10", "mode": "stand", "expr": "grin", "prop": "hammer"}]},
    {"id": "gino", "outfit": MASON("#5d7a3a", "#f3d35a", 2), "x": 5.6, "z": 9.3, "show": BUILDERS_SHOW,
     "hits": ["L3:stack", "L10:new", "L10:little"],
     "acts": [{"at": 0, "expr": "shock"}, {"at": "L2", "expr": "smile", "prop": "hammer"}, {"at": "L4:leaning", "expr": "nervous", "prop": None},
              {"at": "L5:sinking", "expr": "shock"}, {"at": "L6:down", "mode": "sit", "expr": "dazed"},
              {"at": "L10", "mode": "stand", "expr": "smile", "prop": "hammer"}]},
    {"id": "kid", "outfit": "kid", "x": BED[0] + 0.15, "y": 0.62, "z": BED[1] + 0.25, "shots": [8],
     "moves": [{"at": "L8:mattress", "until": "L8:under", "to": [BED[0] + 0.15, BED[1] + 0.25], "y": 0.47}],
     "acts": [{"at": 0, "mode": "sit", "expr": "smile"}, {"at": "L8:heavy", "expr": "grin"}, {"at": "L8:settling", "expr": "relief"}]},
    {"id": "eng1", "outfit": {"base": "townsfolk:2", "jacket": "#f08a2c", "pants": "#3b5b9a", "boots": "#4a3426", "hat": "cap", "cap": "#f3d35a", "skin": 3},
     "x": -9.4, "z": 6.6, "shots": [12], "hits": ["L12:dug", "L12:soil", "L12:under"],
     "acts": [{"at": 0, "expr": "stern", "prop": "hammer"}, {"at": "L12:pulled", "expr": "grin", "prop": None}]},
    {"id": "eng2", "outfit": {"base": "townsfolk:4", "jacket": "#f08a2c", "pants": "#3b3f52", "boots": "#4a3426", "hat": "cap", "cap": "#f3d35a", "skin": 0},
     "x": -13.2, "z": 7.6, "shots": [12], "acts": [{"at": 0, "expr": "neutral", "look": 1}, {"at": "L12:pulled", "expr": "relief", "look": 0}]},
    # tourists "holding the tower up" (an arm raised toward it) and one with an ice cream
    {"id": "tour1", "outfit": "townsfolk:3", "x": 1.2, "z": 17.2, "shots": [13], "acts": [{"at": 0, "expr": "grin", "wave": 1}, {"at": "L13:Straight", "expr": "laugh"}]},
    {"id": "tour2", "outfit": "townsfolk:1", "x": 3.4, "z": 18.4, "shots": [13], "acts": [{"at": 0, "expr": "smile", "wave": 0.6}]},
    {"id": "tour3", "outfit": "townsfolk:5", "x": -1.3, "z": 19.2, "shots": [13], "acts": [{"at": 0, "expr": "smile_closed", "prop": "icecream"}, {"at": "L13:nobody", "expr": "lick"}]},
    {"id": "tour4", "outfit": "kid", "x": 4.9, "z": 19.6, "shots": [13], "acts": [{"at": 0, "expr": "laugh", "wave": True}]},
]
SOLDIER = lambda j: {"base": "soldier:" + str(j), "hat": "cap", "cap": "#8d949c", "jacket": "#a8343a", "rifle": False, "belt": "#e8e2d0"}
groups = [{"id": "army", "outfits": [SOLDIER(0), SOLDIER(1), SOLDIER(2), SOLDIER(3)], "rows": 5, "files": 3, "gap": 1.3, "spacing": 1.0,
           "x": -9.5, "z": 18.5, "dir": 90, "march": True, "shots": [6], "exprs": ["stern", "neutral", "stern", "grin"],
           "moves": [{"at": "L6", "until": "L6:builders", "to": [3.5, 18.5], "mode": "march"}]}]
crowds = [{"id": "town", "outfits": ["townsfolk:0", "townsfolk:1", "townsfolk:2", "townsfolk:3", "townsfolk:4", "townsfolk:5"], "count": 28,
           "area": [-16, 14, 16, 26], "kidEvery": 5, "shots": [2], "cheer": [["L2:brand", "L2.end+0.3"]], "seed": 2},
          {"id": "visitors", "outfits": ["townsfolk:1", "townsfolk:3", "townsfolk:4", "townsfolk:0", "townsfolk:5"], "count": 34,
           "ring": [0, 0, 13.5, 26], "kidEvery": 6, "shots": [13], "cheer": [["L13:Straight", "end"]], "avoid": [[2.5, 25, 5], [0, 18, 5.5]], "seed": 4}]

fx = [{"at": "L4:leaning", "until": "L4.end+0.3", "kind": "creak", "pos": [7.8, 2.6, 6.2], "size": 0.9, "loop": 0.8},
      {"at": "L5:sinking", "until": "L5.end", "kind": "creak", "pos": [8.8, 1.2, 5.6], "size": 0.8, "loop": 0.8},
      {"at": "L5:soft", "until": "L6", "kind": "ring", "pos": [10.5, 0, 6.2], "size": 1.6, "loop": 1.1},
      {"at": "L5:soggy", "until": "L6", "kind": "ring", "pos": [12.2, 0, 3.8], "size": 1.2, "loop": 1.4},
      {"at": "L12:dug", "kind": "puff", "pos": [-11.0, 0.5, 4.2], "size": 1.4, "dur": 0.6},
      {"at": "L12:soil", "kind": "puff", "pos": [-10.6, 0.5, 4.8], "size": 1.2, "dur": 0.6},
      {"at": "L12:pulled", "kind": "burst", "pos": [-7.4, 1.0, 5.0], "size": 1.4, "dur": 0.3},
      {"at": "L11:banana", "kind": "stars", "pos": [9.5, 47, 2], "size": 5, "dur": 1.2},
      {"at": "L8:settling", "kind": "puff", "pos": [BED[0] + 1.1, 0.5, BED[1] + 0.7], "size": 0.6, "dur": 0.5}]

# ---------------- shots (one per script line); every camera key lands on a word ----------------
F = lambda who, dy=1.6: {"actor": who, "dy": dy}
shots = [
    {"from": "L1", "light": "day", "note": "hook (flash-forward): the half-built tower already leaning, builders aghast",
     "cams": [{"pos": [7.5, 1.5, 27], "look": [2.5, 8.5, 0], "fov": 46, "push": 0.0025},
              {"at": "L1:falling", "dur": 30, "pos": [3.6, 1.3, 18.5], "look": [2.0, 6.0, 0], "fov": 44, "roll": 0.045, "push": 0.002},
              {"at": "L1:finished", "cut": True, "pos": [1.9, 1.62, 14.4], "look": [2.6, 1.55, 10.2], "fov": 38, "roll": -0.035, "push": 0.003}],
     "dof": [{"cInf": 9, "focus": F("foreman")}, {"at": "L1:finished", "cInf": 14, "focus": F("foreman")}]},
    {"from": "L2", "light": "day", "note": "establishing: the piazza, the town, the first floor going up",
     "cams": [{"pos": [46, 34, 82], "look": [0, 5, 4], "fov": 42, "zoom": True, "push": 0.002},
              {"at": "L2:brand", "dur": 30, "pos": [22, 12, 50], "look": [0, 4, 8], "fov": 40, "push": 0.0018}],
     "dof": [{"cInf": 0}]},
    {"from": "L3", "light": "day", "note": "the masons; floors 2 and 3 pop up on their words",
     "cams": [{"pos": [-3.4, 0.9, 19], "look": [0, 6.5, 2], "fov": 44, "push": 0.0022},
              {"at": "L3:second", "dur": 26, "pos": [-3.0, 1.0, 21.5], "look": [0.5, 11.5, 0], "fov": 48, "push": 0.002}],
     "dof": [{"cInf": 6, "focus": F("luca")}]},
    {"from": "L4", "light": "day", "note": "the foreman notices; cut wide on 'leaning' as it tips",
     "cams": [{"pos": [2.1, 1.66, 14.7], "look": [2.6, 1.55, 10.2], "fov": 38, "push": 0.0025},
              {"at": "L4:leaning", "cut": True, "pos": [16, 2.2, 44], "look": [3, 11, 0], "fov": 44, "roll": -0.05, "push": 0.003, "punch": 0.006}],
     "dof": [{"cInf": 12, "focus": F("foreman")}, {"at": "L4:leaning", "cInf": 0}],
     "kicks": [{"at": "L4:leaning", "g": 0.7}]},
    {"from": "L5", "light": "day", "note": "low at the soggy low side; the base sinks on 'sinking'",
     "cams": [{"pos": [15, 1.3, 17], "look": [7.5, 1.6, 3], "fov": 42, "push": 0.0022},
              {"at": "L5:sinking", "dur": 24, "pos": [13.5, 0.7, 14], "look": [7.8, 1.0, 3.5], "fov": 40, "roll": 0.045, "punch": 0.006}],
     "dof": [{"cInf": 10, "focus": [8.5, 0.8, 5]}],
     "kicks": [{"at": "L5:sinking+0.4", "g": 0.6}]},
    {"from": "L6", "light": "day", "note": "the army marches through; the builders sit down",
     "cams": [{"pos": [0.6, 1.9, 31.5], "look": [-0.5, 3.4, 10], "fov": 42, "push": 0.0018},
              {"at": "L6:builders", "cut": True, "pos": [1.2, 1.35, 16.0], "look": [1.6, 1.1, 9.8], "fov": 42, "push": 0.0025}],
     "dof": [{"cInf": 8, "focus": F("army")}, {"at": "L6:builders", "cInf": 11, "focus": F("foreman", 0.9)}]},
    {"from": "L7", "light": "golden", "xfade": 8, "note": "a hundred quiet years: the lonely tower at sunset",
     "cams": [{"pos": [-24, 4.5, 58], "look": [0, 10, 0], "fov": 42, "zoom": True, "push": 0.0016}],
     "dof": [{"cInf": 5}]},
    {"from": "L8", "light": "golden", "xfade": 8, "note": "the mattress analogy, the tower soft in the background",
     "cams": [{"pos": [8.7, 1.25, 29.6], "look": [7.1, 0.85, 25.2], "fov": 40, "push": 0.002},
              {"at": "L8:settling", "dur": 28, "pos": [8.3, 1.0, 28.0], "look": [7.1, 0.75, 25.2], "fov": 38, "roll": 0.04, "push": 0.0018}],
     "dof": [{"cInf": 12, "focus": F("kid", 1.0)}]},
    {"from": "L9", "light": "day", "xfade": 8, "note": "the soil firms up; the tower holds",
     "cams": [{"pos": [19, 2.2, 34], "look": [4, 6.5, 0], "fov": 44, "push": 0.0022},
              {"at": "L9:stopped", "dur": 26, "pos": [16, 1.6, 27], "look": [5, 5.5, 0], "fov": 44, "push": 0.002}],
     "dof": [{"cInf": 0}]},
    {"from": "L10", "light": "day", "note": "work restarts: floors 4-8 rise, each tipped back a little",
     "cams": [{"pos": [-1.5, 1.0, 22.5], "look": [2.0, 15, 0], "fov": 50, "push": 0.002},
              {"at": "L10:floor", "dur": 34, "pos": [4, 2.2, 42], "look": [4.5, 23, 0], "fov": 50, "push": 0.0018}],
     "dof": [{"cInf": 0}]},
    {"from": "L11", "light": "day", "note": "the banana: full profile",
     "cams": [{"pos": [2, 22, 100], "look": [5, 23, 0], "fov": 38, "push": 0.002},
              {"at": "L11:bends", "dur": 24, "pos": [2, 22, 92], "look": [5.5, 23, 0], "fov": 38, "roll": -0.06},
              {"at": "L11:banana", "dur": 20, "pos": [2, 22, 86], "look": [6, 24, 0], "fov": 38, "roll": 0.02, "punch": 0.006}],
     "dof": [{"cInf": 0}]},
    {"from": "L12", "light": "day", "xfade": 8, "note": "2001: engineers dig under the high side; it straightens a little",
     "cams": [{"pos": [-14.2, 1.75, 17.5], "look": [-10.2, 2.0, 4.5], "fov": 42, "push": 0.0022},
              {"at": "L12:pulled", "cut": True, "pos": [-6, 14, 78], "look": [3, 20, 0], "fov": 42, "push": 0.002}],
     "dof": [{"cInf": 10, "focus": F("eng1")}, {"at": "L12:pulled", "cInf": 0}],
     "kicks": [{"at": "L12:pulled", "g": 0.5}]},
    {"from": "L13", "light": "day", "note": "tourists hold it up; crane out",
     "cams": [{"pos": [3.0, 1.75, 26.5], "look": [1.8, 3.2, 14], "fov": 42, "push": 0.0022},
              {"at": "L13:Straight", "dur": 66, "start": True, "via": [22, 16, 58], "pos": [12, 26, 98], "look": [4, 19, 0], "fov": 44}],
     "dof": [{"cInf": 8, "focus": F("tour1")}, {"at": "L13:Straight", "dur": 30, "cInf": 0}]},
]

project = {
    "style": "cartoon3d",
    "engine": "kit",
    "title": "The Tower That Leaned Before It Was Finished",
    "facts": [
        "Construction of the Pisa bell tower began in August 1173 (white marble campanile of Pisa Cathedral, Piazza del Duomo).",
        "In 1178 the tower began to sink after construction progressed to the second floor: a mere three-metre foundation in weak, unstable subsoil.",
        "Construction was halted for the better part of a century (wars with Genoa, Lucca and Florence); this let the soil settle, otherwise the tower would almost certainly have toppled.",
        "In 1272 construction resumed; to compensate for the tilt the engineers built upper floors with one side taller than the other, so the tower is curved.",
        "1990-2001 stabilisation: 38 cubic metres of soil removed from underneath the raised end reduced the tilt by 45 centimetres; it reopened on 15 December 2001.",
        "Retaining the tilt was considered important because of its role in promoting Pisa's tourism.",
        "Source: Wikipedia, Leaning Tower of Pisa (https://en.wikipedia.org/wiki/Leaning_Tower_of_Pisa), read 2026-12-20.",
        "Analogy (soil consolidation): load squeezes water out of soft clay over time and it gets firmer, like a mattress settling under you.",
    ],
    "script": SCRIPT,
    "voice": {"voice": "am_michael", "speed": 1.08, "lang": "a", "lead": 0.12, "gap": 0.12, "tail": 0.9},
    "flash": "L2",
    "world": world,
    "cast": {"actors": actors, "groups": groups, "crowds": crowds},
    "fx": fx,
    "shots": shots,
    "music": {"bpm": 120, "key": 58, "seed": 1173, "level": -10,
              "sections": [{"at": 0, "mood": "hook"}, {"at": "L2", "mood": "light"}, {"at": "L4:leaning", "mood": "tension"}, {"at": "L6", "mood": "march"},
                           {"at": "L7", "mood": "calm"}, {"at": "L9", "mood": "light"}, {"at": "L10", "mood": "march"}, {"at": "L12", "mood": "light"},
                           {"at": "L13", "mood": "finale"}],
              "hits": [{"at": "L4:leaning", "kind": "sting"}, {"at": "L5:sinking", "kind": "timpani"}, {"at": "L11:banana", "kind": "cymbal"},
                       {"at": "L12:pulled", "kind": "timpani"}, {"at": "L13:Straight", "kind": "sting"}]},
    "sfx": [{"at": "L4:leaning", "kind": "creak", "dur": 1.3, "level": -12}, {"at": "L5:sinking", "kind": "groan", "dur": 1.6, "level": -12},
            {"at": "L5:soggy", "kind": "bubbles", "dur": 0.9, "level": -16}, {"at": "L8:settling", "kind": "squeak", "level": -16},
            {"at": "L11:banana", "kind": "whoosh", "dur": 0.6, "level": -12}, {"at": "L12:pulled", "kind": "groan", "dur": 1.4, "level": -12}],
}
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project.json")
json.dump(project, open(out, "w"), indent=1)
print("wrote", out, len(parts), "parts")
