#!/usr/bin/env bash
# Fetch the pinned cartoon upstream (mromidev/claude-animated-shorts, locks/claude-animated-shorts.json) into ./upstream-c3/src and the
# CC0 Kenney models the bridge world loads into ./upstream-c3/kenney. Idempotent (cached by actions/cache).
#   bash engines/three/tools/fetch.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")/../../.." && pwd)"; LOCK="$HERE/locks/claude-animated-shorts.json"; DEST="$HERE/upstream-c3"
REPO=$(python3 -c "import json;print(json.load(open('$LOCK'))['repo'])"); SHA=$(python3 -c "import json;print(json.load(open('$LOCK'))['sha'])")
mkdir -p "$DEST"
if [ ! -f "$DEST/src/.sha" ] || [ "$(cat "$DEST/src/.sha")" != "$SHA" ]; then
  rm -rf "$DEST/src"; mkdir -p "$DEST/src"
  for i in 1 2 3; do
    if curl -fsSL --retry 3 "https://codeload.github.com/$REPO/tar.gz/$SHA" -o /tmp/c3.tgz; then break; fi
    echo "download attempt $i failed"; sleep $((i * 10)); [ $i = 3 ] && exit 1
  done
  tar -xzf /tmp/c3.tgz -C "$DEST/src" --strip-components=1
  echo "$SHA" > "$DEST/src/.sha"
fi
[ -f "$DEST/src/templates/bridge/Bridge.tsx" ] || { echo "upstream templates missing"; exit 1; }
echo "cartoon upstream $REPO@${SHA:0:12}: $(du -sh "$DEST/src" | cut -f1)"
if [ "${SKIP_KENNEY:-0}" != 1 ] && [ ! -f "$DEST/kenney/.ok" ]; then
  rm -rf "$DEST/kenney"; mkdir -p "$DEST/kenney/Textures" /tmp/kz
  python3 - "$LOCK" "$DEST/kenney" <<'PY' || echo "::warning::Kenney kits not downloaded: the world renders without lanterns/stalls/carts (trees are drawn by the kit itself)"
import hashlib, json, os, shutil, subprocess, sys, zipfile
lock, out = json.load(open(sys.argv[1]))["kenney"], sys.argv[2]
here = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1])))
want = set(lock["models"])
for slug, k in lock["kits"].items():
    z = f"/tmp/kz/{slug}.zip"
    subprocess.run([sys.executable, os.path.join(here, "engines/three/tools/kenney.py"), slug, z], check=True)
    h = hashlib.sha256(open(z, "rb").read()).hexdigest()
    if h != k["sha256"]: print(f"::warning::{slug}.zip sha256 {h} differs from the lock {k['sha256']}")
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            base = os.path.basename(n)
            if n.startswith(k["dir"] + "/") and base.endswith(".glb") and base[:-4] in want and not os.path.exists(os.path.join(out, base)):
                open(os.path.join(out, base), "wb").write(zf.read(n))
            if n.endswith("Textures/colormap.png") and k["dir"] in n:
                open(os.path.join(out, "Textures", "colormap.png"), "wb").write(zf.read(n))
got = sorted(f[:-4] for f in os.listdir(out) if f.endswith(".glb"))
print("kenney models", len(got), "of", len(want), "missing", sorted(want - set(got)))
if len(got) >= len(want) - 2: open(os.path.join(out, ".ok"), "w").write("ok")
PY
fi
[ -d "$DEST/kenney" ] && ls "$DEST/kenney" | head -40 || true
