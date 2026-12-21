#!/usr/bin/env python3
"""Which renderer draws a project: prints engine=<bridge|kit|moderngl> and family=<three|moderngl> (GitHub output lines).
  bridge   : mromidev/claude-animated-shorts' reference short exactly as shipped (three.js in Remotion)
  kit      : any new story in that look through the reusable kit (engines/three/kit)       <- default
  moderngl : nocodehack/animation-engine scene.py stories (Python + ModernGL)"""
import json, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))
e = p.get("engine", "kit")
if e not in ("bridge", "kit", "moderngl"):
    sys.exit(f"engine must be bridge, kit or moderngl, not {e!r}")
print("engine=" + e); print("family=" + ("moderngl" if e == "moderngl" else "three"))
