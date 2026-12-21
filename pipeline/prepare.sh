#!/usr/bin/env bash
# Plan step for every engine: narration (Kokoro, or ElevenLabs when chosen and a key exists), word times
# (faster-whisper -> words.json [{w,s,e}]), the resolved story / scene (moderngl: one folder per style), the
# soundtrack where the engine makes it up front, build/plan.json (frames, fps, engine) and build/shots.json.
#   STIICK_STYLE=B|C|both bash pipeline/prepare.sh <project> [--estimate]
set -euo pipefail
NAME="$1"; MODE="${2:-}"
eval "$(python3 pipeline/engine.py "projects/$NAME/project.json" "${STIICK_STYLE:-}" | grep -E '^(engine|family|style_list)=')"
mkdir -p build
if [ "$family" = moderngl ]; then
  python3 engines/moderngl/tools/ae.py prepare "$NAME" ${MODE:+--estimate} --styles "$style_list"
else
  bash engines/three/tools/prepare.sh "$NAME" $MODE
fi
