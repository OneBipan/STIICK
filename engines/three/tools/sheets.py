#!/usr/bin/env python3
"""Side-by-side review sheets for stills: row 1 ours (4 per sheet), row 2 three upstream reference frames
(mromidev/claude-animated-shorts references/frames: style study only), via upstream's sbs_sheet.py.
  python3 engines/three/tools/sheets.py stills"""
import glob, subprocess, sys
d = sys.argv[1]
ours = sorted(glob.glob(f"{d}/f_*.png")); refs = sorted(glob.glob("upstream-c3/src/references/frames/*_0060.jpg"))
for k in range(0, len(ours), 4):
    r = refs[(k // 4 * 3) % max(1, len(refs)):][:3]
    subprocess.run(["python3", "upstream-c3/src/templates/scripts/sbs_sheet.py", f"{d}/sbs_{k // 4:02d}.jpg", "--ours", *ours[k:k + 4], *(["--ref", *r] if r else []), "--h", "640"], check=True)
open(f"{d}/README.txt", "w").write("sbs_*.jpg: row 1 ours, row 2 upstream reference frames (mromidev/claude-animated-shorts references/frames, style study only, never publish).\n")
