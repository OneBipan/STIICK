#!/usr/bin/env bash
# Fetch the pinned ModernGL engine (nocodehack/animation-engine, locks/animation-engine.json) into ./upstream-ae/src.
# Idempotent (cached by actions/cache).   bash engines/moderngl/tools/fetch.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")/../../.." && pwd)"; LOCK="$HERE/locks/animation-engine.json"; DEST="$HERE/upstream-ae"
REPO=$(python3 -c "import json;print(json.load(open('$LOCK'))['repo'])"); SHA=$(python3 -c "import json;print(json.load(open('$LOCK'))['sha'])")
mkdir -p "$DEST"
if [ ! -f "$DEST/src/.sha" ] || [ "$(cat "$DEST/src/.sha")" != "$SHA" ]; then
  rm -rf "$DEST/src"; mkdir -p "$DEST/src"
  for i in 1 2 3; do
    if curl -fsSL --retry 3 "https://codeload.github.com/$REPO/tar.gz/$SHA" -o /tmp/ae.tgz; then break; fi
    echo "download attempt $i failed"; sleep $((i * 10)); [ $i = 3 ] && exit 1
  done
  tar -xzf /tmp/ae.tgz -C "$DEST/src" --strip-components=1
  echo "$SHA" > "$DEST/src/.sha"
fi
[ -f "$DEST/src/engine/renderer/__init__.py" ] || { echo "engine missing"; exit 1; }
# STIICK look patches (expressions / face layer, toon ramp, outline, gloves hook, no-sway switch, indoor box, scale):
# exact, counted text edits re-applied from upstream-ae/pristine every run (engines/moderngl/tools/patch_engine.py)
python3 "$HERE/engines/moderngl/tools/patch_engine.py" "$DEST/src"
echo "moderngl engine $REPO@${SHA:0:12}: $(du -sh "$DEST/src" | cut -f1)"
