#!/usr/bin/env bash
# Render step: machine I of J draws frames [I*N/J, (I+1)*N/J) into parts/part_II.mp4 and the frame count is checked.
#   bash pipeline/render.sh <I> <J> [style]      (build/ from the plan step; style B or C for the moderngl engine)
set -euo pipefail
I="$1"; J="$2"; STYLE="${3:-B}"
N=$(python3 -c "import json;print(json.load(open('build/plan.json'))['frames'])")
ENGINE=$(python3 -c "import json;print(json.load(open('build/plan.json'))['engine'])")
# a range render (produce input "range", moderngl) splits only frames [RANGE_A, RANGE_B) between the machines
RA=${RANGE_A:-0}; RB=${RANGE_B:-$N}; [ -n "$RA" ] || RA=0; [ -n "$RB" ] || RB=$N; M=$(( RB - RA ))
A=$(( RA + I * M / J )); B=$(( RA + (I + 1) * M / J - 1 )); mkdir -p parts; P=parts/part_$(printf %02d "$I").mp4
echo "$ENGINE style $STYLE: frames $A-$B of $N"; S=$(date +%s)
if [ "$ENGINE" = moderngl ]; then
  eval "${AE_RUN:-} python3 engines/moderngl/tools/ae.py render --style $STYLE --from $A --to $B --out $P"
else
  bash engines/three/tools/stage.sh "$ENGINE" build/story.json
  node engines/three/tools/render.mjs --out "$P" --from $A --to $B --scale "${SCALE:-1}" ${CONC:+--conc $CONC}
fi
GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$P")
[ "$GOT" = "$((B - A + 1))" ] || { echo "part $I has $GOT frames, want $((B - A + 1))"; exit 1; }
echo "part $I ok: $GOT frames ($A-$B) in $(( $(date +%s) - S )) s"
