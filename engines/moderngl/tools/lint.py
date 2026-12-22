#!/usr/bin/env python3
"""Effects lint (plan job, before anything renders): the house effects rule bans the engine's soft translucent powder
cloud (m.air.powder: 90 half-transparent sprites that read as milky ghost patches) and any other soft particle cloud
the scene emits by hand (m.air.emit of kind 1 powder / 2 steam / 3 smoke), in every project scene file, unless
project.json says "allow_powder": true. Snow flakes (air.snow), breath and chimney smoke are the engine's own small
weather effects and stay allowed. Fails (exit 1) with the file and line of each call.
  python3 engines/moderngl/tools/lint.py projects/<name>"""
import json, re, sys
from pathlib import Path

d = Path(sys.argv[1])
P = json.loads((d / "project.json").read_text(encoding="utf-8"))
allow = bool(P.get("allow_powder", False))
bad = []
pat = re.compile(r"\.powder\s*\(|air\.emit\s*\(")
for f in sorted(d.rglob("*.py")):
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        code = line.split("#", 1)[0]
        if pat.search(code):
            bad.append(f"{f}:{i}: {line.strip()}")
xf = (P.get("camera") or {}).get("xfade", 0)
print(f"effects lint {d.name}: allow_powder={allow}; crossfade {xf or 0} (house default 0 = hard cut)")
if bad and not allow:
    print("EFFECTS LINT FAIL: soft translucent particle clouds are banned (house rule); use stiick_fx.debris / flecks / puddle "
          "(solid pieces) or set \"allow_powder\": true in project.json:")
    print("\n".join("  " + b for b in bad))
    sys.exit(1)
print("EFFECTS LINT PASS" + (f" (allowed by allow_powder: {len(bad)} calls)" if bad else ""))
