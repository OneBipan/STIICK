#!/usr/bin/env python3
"""Look sheets for a story built on stiick_toon (engine characters, Dec 22 look) - preview job, at=sheets.

The scene exposes scene.stiick_sheets = {"cast": [CharacterSpec, ...], "views": [(name, t, eye, aim, fov), ...],
"indoor": ((x0, y0, z0), (x1, y1, z1)) | None}.
  cast-<name>.jpg   front / three-quarter / side / back of each character (neutral face, relaxed gloves)
  expressions.jpg   every expression of every character (rows = characters, columns = stiick_toon.EXPRESSIONS)
  gestures.jpg      the first cast member in every gesture of stiick_toon.GESTURES (both hands, glove poses)
  set-<name>.png    the story's own world + animation at time t through the given camera (outside / inside views)
  sheets.json       what was drawn
  python3 engines/moderngl/tools/sheets.py --out stills/sheets [--style H] [--width 540]
"""
import argparse, dataclasses, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ae  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="stills/sheets")
    ap.add_argument("--style", default="")
    ap.add_argument("--width", type=int, default=540)
    a = ap.parse_args()
    plan = json.load(open(ae.BUILD / "plan.json"))
    style = a.style or plan["styles"][0]
    story = ae.BUILD / f"story-{style}"
    scene = ae.load_scene(story)
    info = getattr(scene, "stiick_sheets", None)
    if not info:
        print("sheets: the scene exposes no stiick_sheets"); return
    ae.gl_patch()
    import numpy as np
    from PIL import Image, ImageDraw
    from engine.camera import Shot
    from engine.core import V, rot
    from engine.renderer import Renderer
    import engine.characters as EC
    import stiick_actions as act
    import stiick_toon as T
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cast = info["cast"]
    EX = list(T.EXPRESSIONS)
    views = []          # (label, draw_fn, eye, aim, fov)
    yaws = [("front", 0.0), ("three-quarter", 0.7), ("side", 1.5708), ("back", 3.1416)]

    def draw(m, spec, yaw, expr, gesture=None):
        EC.HAND_POSES_NOW.clear()
        hands = None
        o = V(0, 0, 0)
        if gesture:
            pts = []
            for d in (-1, 1):
                x, y, z = T.GESTURES[gesture][0]
                s = float(getattr(spec, "scale", 1.0) or 1.0)
                pts.append(o + (rot(yaw) @ V(x * d, y, z)) * s)
                EC.HAND_POSES_NOW[(spec.name, d)] = T.GESTURES[gesture][1]
            hands = pts
        act._draw(m, 0.0, spec, o, yaw, expression=expr, hands=hands)
        T.uniforms(m)

    for L in cast:
        s = float(getattr(L, "scale", 1.0) or 1.0)
        for lab, yw in yaws:
            views.append((f"{L.name}|{lab}", (lambda m, t, L=L, yw=yw: draw(m, L, yw, "neutral")),
                          (0.0, 2.0 * s + 0.3, 10.8), (0.0, 1.8 * s, 0.0), 24.0))
    for L in cast:
        s = float(getattr(L, "scale", 1.0) or 1.0)
        hy = (1.36 + 1.49) * s
        for e in EX:
            views.append((f"{L.name}|{e}", (lambda m, t, L=L, e=e: draw(m, L, 0.0, e)),
                          (0.0, hy + 0.15, 5.6), (0.0, hy, 0.0), 17.0))
    G = list(T.GESTURES)
    hero = cast[0]
    hs = float(getattr(hero, "scale", 1.0) or 1.0)
    for g in G:
        views.append((f"gesture|{g}", (lambda m, t, g=g: draw(m, hero, 0.35, "happy", g)),
                      (1.2, 2.3 * hs + 0.4, 8.4), (0.0, 2.1 * hs, 0.0), 26.0))

    def world(m):
        m.box(V(0, -0.05, 0), V(40, 0.1, 40), 44, 0.55)
        m.box(V(0, 8, -4), V(40, 16, 0.2), 47, 0.9)

    def animate(m, t):
        views[min(len(views) - 1, int(t + 1e-6))][1](m, t)

    shots = [Shot(f"v{i}", float(i), [(i, v[2], v[3], v[4]), (i + 1, v[2], v[3], v[4])], light="noon", sd=0.02, shadow=((0, 0, 0), 8))
             for i, v in enumerate(views)]
    sc = dataclasses.replace(scene, length=float(len(views)), shots=shots, world=world, animate=animate, cues=())
    tiles = {}
    r = Renderer(sc, a.width, [])
    try:
        for i, v in enumerate(views):
            im = r.draw(i * 30 + 5, still=True)
            tiles[v[0]] = Image.fromarray(im[:, :, ::-1].copy())
    finally:
        r.ctx.release()
    W, H = tiles[views[0][0]].size
    for L in cast:
        sheet = Image.new("RGB", (W * len(yaws), H + 40), (240, 240, 240))
        d = ImageDraw.Draw(sheet)
        for j, (lab, _) in enumerate(yaws):
            sheet.paste(tiles[f"{L.name}|{lab}"], (j * W, 40))
            d.text((j * W + 10, 12), f"{L.name}: {lab}", fill=(20, 20, 20))
        sheet.save(out / f"cast-{L.name.lower()}.jpg", quality=92)
    # expressions: square crops around the face
    cw = W // 2
    grid = Image.new("RGB", (cw * 6 + 110, (cw + 22) * 2 * len(cast) + 10), (240, 240, 240))
    d = ImageDraw.Draw(grid)
    for ri, L in enumerate(cast):
        for ci, e in enumerate(EX):
            t = tiles[f"{L.name}|{e}"]
            c = t.crop((0, (H - W) // 2, W, (H + W) // 2)).resize((cw, cw))
            row = ri * 2 + ci // 6
            x, y = 110 + (ci % 6) * cw, row * (cw + 22) + 20
            grid.paste(c, (x, y))
            d.text((x + 4, y - 16), e, fill=(20, 20, 20))
        d.text((6, ri * 2 * (cw + 22) + cw // 2), L.name, fill=(20, 20, 20))
    grid.save(out / "expressions.jpg", quality=92)
    gw = W // 2
    gs = Image.new("RGB", (gw * 6, (H // 2 + 20) * ((len(G) + 5) // 6)), (240, 240, 240))
    d = ImageDraw.Draw(gs)
    for i, g in enumerate(G):
        t = tiles[f"gesture|{g}"].resize((gw, H // 2))
        x, y = (i % 6) * gw, (i // 6) * (H // 2 + 20)
        gs.paste(t, (x, y + 18))
        d.text((x + 4, y + 2), g, fill=(20, 20, 20))
    gs.save(out / "gestures.jpg", quality=92)
    # set views on the story's own world (and its own animation at that time)
    sv = info.get("views", [])
    if sv:
        shots = [Shot(f"s{i}", float(i), [(i, e, q, f), (i + 1, e, q, f)], light=scene.shots[0].light, sd=0.02, shadow=scene.shots[0].shadow)
                 for i, (n, t, e, q, f) in enumerate(sv)]
        sc2 = dataclasses.replace(scene, length=float(len(sv)), shots=shots,
                                  animate=(lambda m, tt: scene.animate(m, sv[min(len(sv) - 1, int(tt + 1e-6))][1])), cues=())
        r = Renderer(sc2, a.width, [])
        try:
            for i, (n, t, e, q, f) in enumerate(sv):
                im = r.draw(i * 30 + 5, still=True)
                Image.fromarray(im[:, :, ::-1].copy()).save(out / f"set-{n}.png")
        finally:
            r.ctx.release()
    json.dump(dict(cast=[L.name for L in cast], expressions=EX, gestures=G, views=[v[0] for v in views], set_views=[x[0] for x in sv]),
              open(out / "sheets.json", "w"), indent=1)
    print(f"sheets: {len(cast)} characters x {len(yaws)} views, {len(cast) * len(EX)} expressions, {len(G)} gestures, {len(sv)} set views -> {out}")


if __name__ == "__main__":
    main()
