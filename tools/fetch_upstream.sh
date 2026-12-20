#!/usr/bin/env bash
# Fetch the pinned upstream skill (engine code, fonts, art) into ./upstream with a sparse, blob-filtered fetch.
# The list of paths and the commit come from upstream.lock.json. About 60 MB instead of the full 756 MB.
#   bash tools/fetch_upstream.sh            (idempotent: skips when ./upstream/.stiick-sha matches the lock)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
LOCK="$HERE/upstream.lock.json"
REPO=$(python3 -c "import json;print(json.load(open('$LOCK'))['repo'])")
SHA=$(python3 -c "import json;print(json.load(open('$LOCK'))['sha'])")
DEST="$HERE/upstream"
if [ -f "$DEST/.stiick-sha" ] && [ "$(cat "$DEST/.stiick-sha")" = "$SHA" ] && [ -f "$DEST/skills/directing-stickman-videos/scripts/autopilot-render.mjs" ]; then
  echo "upstream $REPO@${SHA:0:12} already present"; exit 0
fi
rm -rf "$DEST"; mkdir -p "$DEST"
git -C "$DEST" init -q
git -C "$DEST" remote add origin "https://github.com/$REPO.git"
git -C "$DEST" config core.sparseCheckout true
python3 -c "import json;print('\n'.join('/'+p for p in json.load(open('$LOCK'))['include']))" > "$DEST/.git/info/sparse-checkout"
for i in 1 2 3; do
  if timeout 900 git -C "$DEST" fetch -q --depth 1 --filter=blob:none origin "$SHA"; then break; fi
  echo "fetch attempt $i failed; retrying"; sleep $((i * 10))
  [ $i = 3 ] && exit 1
done
timeout 900 git -C "$DEST" checkout -q FETCH_HEAD
rm -rf "$DEST/.git"
echo "$SHA" > "$DEST/.stiick-sha"
S="$DEST/skills/directing-stickman-videos"
[ -f "$S/scripts/autopilot-render.mjs" ] || { echo "engine missing after fetch"; exit 1; }
echo "upstream $REPO@${SHA:0:12}: $(du -sh "$DEST" | cut -f1)"
du -sh "$S"/assets/* | sed 's/^/  /'
