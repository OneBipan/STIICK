#!/usr/bin/env bash
# Plan step for every engine: narration (Kokoro, or ElevenLabs when chosen and a key exists), word times
# (faster-whisper -> words.json [{w,s,e}]), the resolved story / scene, the soundtrack where the engine makes it
# up front, build/plan.json (frames, fps, engine) and build/shots.json (shot ranges for QA).
#   bash pipeline/prepare.sh <project> [--estimate]
set -euo pipefail
NAME="$1"; MODE="${2:-}"
eval "$(python3 pipeline/engine.py "projects/$NAME/project.json")"
mkdir -p build
if [ "$family" = moderngl ]; then
  python3 engines/moderngl/tools/ae.py prepare "$NAME" ${MODE:+--estimate}
else
  bash engines/three/tools/prepare.sh "$NAME" $MODE
fi
