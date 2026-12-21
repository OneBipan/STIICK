#!/usr/bin/env bash
# Everything a three.js (kit|bridge) render needs before the first frame, in build/: the narration (Kokoro), its word timings
# (faster-whisper), the resolved story (kit) and the finished soundtrack, plus build/plan.json (frames, fps, engine).
#   bash engines/three/tools/prepare.sh <project> [--estimate]      (--estimate: no voice/sound, 3.7 words/s timing; stills only)
# The bridge port runs upstream's own sound code unchanged (templates/audio: timeline, sfx, music, mix) on our voice.
set -euo pipefail
NAME="$1"; MODE="${2:-}"; P="projects/$NAME/project.json"; OUT=build; UP=upstream-c3/src/templates
[ -f "$P" ] || { echo "no $P"; exit 1; }
ENGINE=$(python3 -c "import json;print(json.load(open('$P')).get('engine','kit'))")
mkdir -p "$OUT"
if [ "$ENGINE" = bridge ]; then
  read -r ANCH TOTAL < <(python3 - "$UP/bridge/story.ts" <<'PY'
import re, sys
s = open(sys.argv[1]).read(); total = int(re.search(r"TOTAL = (\d+)", s).group(1))
a = [int(x) / 30 for x in re.findall(r"\{ id: \d+, a: (\d+), b:", s)]
print(",".join(f"{x:.4f}" for x in a), total)
PY
)
  mkdir -p "$OUT/qa/out/bridge"; (cd "$OUT/qa" && python3 "../../$UP/scripts/bridge_shots.py" "../../$UP/bridge/story.ts"); mv "$OUT/qa/out/bridge/shots.json" "$OUT/shots.json"
  if [ "$MODE" != --estimate ]; then
    python3 pipeline/voice.py "$P" --out "$OUT/voice" --anchors "$ANCH" --duration "$(python3 -c "print($TOTAL/30)")"
    python3 pipeline/words.py "$OUT/voice/voice.wav" "$P"
    rm -rf "$OUT/bridge-audio"; mkdir -p "$OUT/bridge-audio/audio" "$OUT/bridge-audio/voice" "$OUT/audio"
    cp "$UP"/audio/*.py "$OUT/bridge-audio/audio/"; cp "$OUT/voice/voice.wav" "$OUT/voice/words.json" "$OUT/bridge-audio/voice/"
    (cd "$OUT/bridge-audio/audio" && python3 mix.py)
    cp "$OUT"/bridge-audio/audio/{mix.wav,stem_voice.wav,stem_music.wav,stem_sfx.wav,cues.md} "$OUT/audio/"
  fi
  FR=$TOTAL
else
  python3 engines/three/tools/resolve.py "$P" --estimate --out "$OUT"          # anchors checked before any TTS
  if [ "$MODE" != --estimate ]; then
    python3 pipeline/voice.py "$P" --out "$OUT/voice"
    python3 pipeline/words.py "$OUT/voice/voice.wav" "$P"
    python3 engines/three/tools/resolve.py "$P" --words "$OUT/voice/words.json" --voice "$OUT/voice/fit.json" --out "$OUT"
    python3 engines/three/audio/score.py "$OUT/story.json" "$OUT/voice" --up "$UP/audio" --out "$OUT/audio"
  fi
  FR=$(python3 -c "import json;print(json.load(open('$OUT/story.json'))['total'])")
fi
python3 -c "import json;json.dump({'name':'$NAME','engine':'$ENGINE','frames':$FR,'fps':30,'estimate':'$MODE'=='--estimate'},open('$OUT/plan.json','w'))"
cat "$OUT/plan.json"; echo
