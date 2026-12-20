#!/usr/bin/env bash
# Fetch only the style asset folders a stickman (Code Engine B) project needs from the upstream skill repo,
# at a pinned commit, into skills/directing-stickman-videos/assets/. The upstream assets/ folder is ~756 MB,
# so this repo does not vendor it; a sparse, blob-filtered fetch pulls just the folders asked for.
#   tools/fetch-stickman-assets.sh "b1 b2"        (folder names under skills/directing-stickman-videos/assets/)
# Env: STICKMAN_ASSETS_REPO (default doorlessai/stickman-video-director), STICKMAN_ASSETS_SHA (pinned default below).
set -euo pipefail
FOLDERS="${1:-b1}"
REPO="${STICKMAN_ASSETS_REPO:-doorlessai/stickman-video-director}"
SHA="${STICKMAN_ASSETS_SHA:-d0a258a6d01139b2671c23f39d218ad15f287da2}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HERE/skills/directing-stickman-videos/assets"
mkdir -p "$DEST"
NEED=""
for f in $FOLDERS; do [ -d "$DEST/$f" ] && [ -n "$(ls -A "$DEST/$f" 2>/dev/null)" ] && echo "assets/$f present" || NEED="$NEED $f"; done
[ -z "$NEED" ] && exit 0
TMP="$(mktemp -d)"
git -C "$TMP" init -q
git -C "$TMP" remote add origin "https://github.com/$REPO.git"
git -C "$TMP" config core.sparseCheckout true
git -C "$TMP" sparse-checkout init --no-cone >/dev/null 2>&1 || true
: > "$TMP/.git/info/sparse-checkout"
for f in $NEED; do echo "/skills/directing-stickman-videos/assets/$f/" >> "$TMP/.git/info/sparse-checkout"; done
for i in 1 2 3; do
  if timeout 900 git -C "$TMP" fetch -q --depth 1 --filter=blob:none origin "$SHA"; then break; fi
  echo "fetch attempt $i failed; retrying"; sleep $((i * 10))
done
timeout 900 git -C "$TMP" checkout -q FETCH_HEAD
for f in $NEED; do
  [ -d "$TMP/skills/directing-stickman-videos/assets/$f" ] || { echo "no assets/$f at $REPO@$SHA"; exit 1; }
  rm -rf "$DEST/$f"; cp -r "$TMP/skills/directing-stickman-videos/assets/$f" "$DEST/$f"
  echo "assets/$f: $(du -sh "$DEST/$f" | cut -f1) from $REPO@${SHA:0:12}"
done
rm -rf "$TMP"
