#!/usr/bin/env python3
"""print style=cartoon3d|stickman and engine=kit|bridge for a project.json (no style field = the stickman manifest)"""
import json, sys
p = json.load(open(sys.argv[1]))
print("style=" + ("cartoon3d" if p.get("style") == "cartoon3d" else "stickman"))
print("engine=" + p.get("engine", "kit"))
