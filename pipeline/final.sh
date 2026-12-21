#!/usr/bin/env bash
# Final step for every engine: join the parts, mux the soundtrack, verify, QA, review material -> final/
#   bash pipeline/final.sh <project> <frames> <machines> [style]
set -euo pipefail
ENGINE=$(python3 -c "import json;print(json.load(open('build/plan.json'))['engine'])")
if [ "$ENGINE" = moderngl ]; then bash engines/moderngl/tools/final.sh "$@"; else bash engines/three/tools/final.sh "$@"; fi
