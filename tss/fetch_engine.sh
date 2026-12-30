#!/usr/bin/env bash
# Downloads the toon-story-studio skill (the owner's file, shared by the user from Google Drive) at run time.
# The engine is NOT committed to this repo: its licence is not stated, so it is only fetched for the run.
set -euo pipefail
DEST="${1:-$RUNNER_TEMP/tss}"
ID="1yUIGcsGrfMFZ3wOnAfHheZuJp7XfdC2w"
SHA="16b630be933693610807a9b53768d6af02e9c4e88c31b8abb760836973eb1bdd"
mkdir -p "$DEST"
curl -fsSL --retry 4 -o "$DEST/tss.zip" "https://drive.usercontent.google.com/download?id=$ID&export=download&confirm=t"
echo "$SHA  $DEST/tss.zip" | sha256sum -c -
unzip -q -o "$DEST/tss.zip" -d "$DEST"
rm -rf "$DEST/toon-story-studio/assets/music" "$DEST/toon-story-studio/assets/sfx"   # not used; licence unknown
echo "engine at $DEST/toon-story-studio/engine"
