#!/usr/bin/env python3
"""Character sheets, expression sheet and set views for a story built on stiick_acting (preview job, at=sheets).

The scene module exposes scene.stiick_sheets = {"cast": [Look, ...], "views": [(name, t, eye, aim, fov), ...]}.
  cast-<name>.jpg   front / three-quarter / side of each character on a neutral backdrop (neutral face)
  expressions.jpg   every expression of every character (rows = characters, columns = EXPRESSIONS), eyes to camera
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
    from engine.core import V
    from engine.renderer import Renderer
    import stiick_acting as A
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cast = info["cast"]
    EX = list(A.EXPRESSIONS)
    views = []          # (label, draw_fn, eye, aim, fov)
    yaws = [("front", 0.0), ("three-quarter", 0.75), ("side", 1.5708)]
    for L in cast:
        for lab, yw in yaws:
            views.append((f"{L.name}|{lab}", (lambda m, t, L=L, yw=yw: L.draw(m, 0.0, V(0, 0, 0), yw, expression="neutral")),
                          (0.0, 2.1, 10.5), (0.0, 1.75 * L.scale, 0.0), 24.0))
    for L in cast:
        hp = L.head_point(0.0, V(0, 0, 0), 0.0)
        for e in EX:
            cam = (float(hp[0]), float(hp[1]) + 0.1, float(hp[2]) + 6.4)   # whole head + hair in the tile (4.2 cropped it)
            g = A.Gaze([(0, np.array(cam))])
            views.append((f"{L.name}|{e}", (lambda m, t, L=L, e=e, g=g: L.draw(m, 0.0, V(0, 0, 0), 0.0, face=A.Face(L, [(0, e, 0.01)], blink_every=1e9), gaze=g)),
                          cam, (float(hp[0]), float(hp[1]) + 0.05, float(hp[2])), 21.0))
    K = A.K

    def world(m):
        m.box(V(0, -0.05, 0), V(40, 0.1, 40), K("sheet_floor"))
        m.box(V(0, 8, -4), V(40, 16, 0.2), K("sheet_bg"))

    def animate(m, t):
        views[min(len(views) - 1, int(t + 1e-6))][1](m, t)

    shots = [Shot(f"v{i}", float(i), [(i, v[2], v[3], v[4]), (i + 1, v[2], v[3], v[4])], light="noon", sd=0.02) for i, v in enumerate(views)]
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
        sheet = Image.new("RGB", (W * 3, H + 40), (240, 240, 240))
        d = ImageDraw.Draw(sheet)
        for j, (lab, _) in enumerate(yaws):
            sheet.paste(tiles[f"{L.name}|{lab}"], (j * W, 40))
            d.text((j * W + 10, 12), f"{L.name}: {lab}", fill=(20, 20, 20))
        sheet.save(out / f"cast-{L.name.lower()}.jpg", quality=90)
    cw = W
    ch = W                                    # square crop around the face
    grid = Image.new("RGB", (cw * len(EX) // 2 + 120, (ch // 2 + 24) * len(cast) + 10), (240, 240, 240))
    d = ImageDraw.Draw(grid)
    for ri, L in enumerate(cast):
        d.text((6, ri * (ch // 2 + 24) + ch // 4), L.name, fill=(20, 20, 20))
        for ci, e in enumerate(EX):
            t = tiles[f"{L.name}|{e}"]
            c = t.crop((0, (H - ch) // 2, cw, (H + ch) // 2)).resize((cw // 2, ch // 2))
            x, y = 120 + ci * (cw // 2), ri * (ch // 2 + 24) + 20
            grid.paste(c, (x, y))
            d.text((x + 4, y - 16), e, fill=(20, 20, 20))
    grid.save(out / "expressions.jpg", quality=90)
    # set views on the story's own world
    sv = info.get("views", [])
    if sv:
        shots = [Shot(f"s{i}", float(i), [(i, e, q, f), (i + 1, e, q, f)], light=scene.shots[0].light, sd=0.02) for i, (n, t, e, q, f) in enumerate(sv)]
        sc2 = dataclasses.replace(scene, length=float(len(sv)), shots=shots, animate=(lambda m, tt: scene.animate(m, sv[min(len(sv) - 1, int(tt + 1e-6))][1])), cues=())
        r = Renderer(sc2, a.width, [])
        try:
            for i, (n, t, e, q, f) in enumerate(sv):
                im = r.draw(i * 30 + 5, still=True)
                Image.fromarray(im[:, :, ::-1].copy()).save(out / f"set-{n}.png")
        finally:
            r.ctx.release()
    json.dump(dict(cast=[L.name for L in cast], expressions=EX, views=[v[0] for v in views], set_views=[x[0] for x in sv]), open(out / "sheets.json", "w"), indent=1)
    print(f"sheets: {len(cast)} characters x 3 views, {len(cast) * len(EX)} expressions, {len(sv)} set views -> {out}")


if __name__ == "__main__":
    main()
