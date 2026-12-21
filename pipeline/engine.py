#!/usr/bin/env python3
"""Which renderer draws a project, and in which style(s): prints engine=, family= and styles= (GitHub output lines).
  bridge   : mromidev/claude-animated-shorts' reference short exactly as shipped (three.js in Remotion)
  kit      : any new story in that look through the reusable kit (engines/three/kit)       <- default
  moderngl : nocodehack/animation-engine scene.py stories (Python + ModernGL), in style
               B = the engine as shipped (its camera, one-word captions, cue synth + waltz mix at -14 LUFS, its checks)
               C = the same picture with mromidev's camera grammar and sound (score + SFX, ducked, -15 LUFS) + short_qa.py
  python3 pipeline/engine.py projects/<p>/project.json [style]     style: B | C | both | "" (= the project's "style")"""
import json, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))
e = p.get("engine", "kit")
if e not in ("bridge", "kit", "moderngl"):
    sys.exit(f"engine must be bridge, kit or moderngl, not {e!r}")
want = (sys.argv[2] if len(sys.argv) > 2 else "").strip().upper()
if e == "moderngl":
    raw = want or str(p.get("style", "B")).upper()
    styles = ["B", "C"] if raw in ("BOTH", "B,C", "C,B", "BC") else [raw]
    if any(s not in ("B", "C") for s in styles):
        sys.exit(f"style must be B, C or both, not {raw!r}")
else:
    if want and want != "A":
        print(f"::warning::style {want} applies to the moderngl engine only; {e} renders its own look", file=sys.stderr)
    styles = ["A"]
print("engine=" + e); print("family=" + ("moderngl" if e == "moderngl" else "three")); print("styles=" + json.dumps(styles))
print("style_list=" + ",".join(styles))
