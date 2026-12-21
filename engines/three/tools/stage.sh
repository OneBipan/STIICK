#!/usr/bin/env bash
# Assemble the Remotion project for one kit|bridge project from the pinned upstream (fetched by fetch.sh):
#   bash engines/three/tools/stage.sh bridge            -> src/videos/bridge = upstream templates/bridge (the reference short)
#   bash engines/three/tools/stage.sh kit <story.json>  -> src/videos/kit = upstream look modules + engines/three/kit drivers,
#                                                   src/project/story.json = the resolved story
# Both register one composition, "Short" (1080x1920 at scale 1). public/bridge/kenney/ gets the CC0 Kenney models.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/../../.." && pwd)"; UP="$HERE/upstream-c3/src/templates/bridge"; ENGINE="$1"; STORY="${2:-}"
cd "$HERE"
rm -rf src public; mkdir -p src/videos public/bridge/kenney
cp -r upstream-c3/kenney/. public/bridge/kenney/ 2>/dev/null || true
rm -f public/bridge/kenney/.ok
patch_dispose() { # the fork's guarded dispose (OneBipan/claude-animated-shorts): same render, no teardown throw
  python3 - "$1" <<'PY'
import sys; p = sys.argv[1]; s = open(p).read()
old = "useEffect(() => () => fx.ink.dispose(), [fx]);"
new = "useEffect(() => () => { const d = (fx.ink as { dispose?: () => void })?.dispose; if (typeof d === \"function\") d.call(fx.ink); }, [fx]);"
assert old in s, "upstream Bridge.tsx changed: dispose line not found"; open(p, "w").write(s.replace(old, new))
PY
}
case "$ENGINE" in
  bridge)
    mkdir -p src/videos/bridge && cp "$UP"/*.ts "$UP"/*.tsx src/videos/bridge/
    patch_dispose src/videos/bridge/Bridge.tsx
    DIR=bridge; FPS=30 ;;
  kit)
    [ -f "$STORY" ] || { echo "stage.sh kit needs the resolved story.json"; exit 1; }
    mkdir -p src/videos/kit src/project
    for f in Bridge.tsx ink.ts lensblur.ts grade.ts lights.ts shade.ts paint.ts toon.ts cardshade.ts build.ts; do cp "$UP/$f" src/videos/kit/; done
    patch_dispose src/videos/kit/Bridge.tsx
    printf '\n// STIICK kit patch: let the kit reuse the sight-line culling outside buildTown()\nexport const setSight = (rays: Ray[]) => { sight = rays; };\n' >> src/videos/kit/build.ts
    cp engines/three/kit/*.ts src/videos/kit/
    cp "$STORY" src/project/story.json
    DIR=kit; FPS=$(python3 -c "import json;print(json.load(open('$STORY'))['fps'])") ;;
  *) echo "engine must be bridge or kit"; exit 1 ;;
esac
cat > src/Root.tsx <<TSX
import React from "react";
import { Composition } from "remotion";
import { BridgeShort, BRIDGE_FRAMES } from "./videos/$DIR/Bridge";
export const Root: React.FC = () => (
  <Composition id="Short" component={BridgeShort} durationInFrames={BRIDGE_FRAMES} fps={$FPS} width={1080} height={1920} />
);
TSX
printf 'import { registerRoot } from "remotion";\nimport { Root } from "./Root";\nregisterRoot(Root);\n' > src/index.ts
echo "staged $ENGINE: $(ls src/videos/$DIR | tr '\n' ' ')"; echo "kenney: $(ls public/bridge/kenney | wc -l) files"
