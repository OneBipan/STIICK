#!/usr/bin/env python3
"""moderngl look sheet: our stills (row 1) over frames of the engine's README gifs docs/img/tower.gif and flight.gif
(row 2, nocodehack/animation-engine's own renders, for look comparison only).
  python3 engines/moderngl/tools/refs.py stills"""
import glob, os, sys
from PIL import Image, ImageSequence
d = sys.argv[1]; H = 640
ours = sorted(glob.glob(f"{d}/frame-*.png"))[:4]
refs = []
for g in ("tower", "flight"):
    p = f"upstream-ae/src/docs/img/{g}.gif"
    if os.path.exists(p):
        fr = [x.convert("RGB") for x in ImageSequence.Iterator(Image.open(p))]
        refs += [fr[len(fr) // 3], fr[2 * len(fr) // 3]]
fit = lambda im: im.resize((round(im.width * H / im.height), H))
rows = [[fit(Image.open(p).convert("RGB")) for p in ours], [fit(r) for r in refs]]
W = max(sum(i.width for i in r) + 8 * (len(r) + 1) for r in rows if r)
sheet = Image.new("RGB", (W, 2 * H + 24), "white")
for y, r in enumerate(rows):
    x = 8
    for im in r:
        sheet.paste(im, (x, 8 + y * (H + 8))); x += im.width + 8
sheet.save(f"{d}/sbs_00.jpg", quality=90)
open(f"{d}/README.txt", "w").write("sbs_00.jpg: row 1 our stills, row 2 frames of nocodehack/animation-engine docs/img/tower.gif and flight.gif (look comparison only).\n")
print("sbs", len(ours), "ours", len(refs), "refs")
