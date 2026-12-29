#!/usr/bin/env bash
# Render step. moderngl: this machine draws the chunks in $CHUNKS ("a-b a-b ...", frames [a, b), never spanning two
# shots; from cache.py split) into parts/c_<a>_<b>.mp4, each frame-counted. three.js: machine I of J draws frames
# [I*N/J, (I+1)*N/J) into parts/part_II.mp4.
#   CHUNKS="0-180 180-212" bash pipeline/render.sh <I> <J> [style]
set -euo pipefail
I="$1"; J="$2"; STYLE="${3:-H}"
N=$(python3 -c "import json;print(json.load(open('build/plan.json'))['frames'])")
ENGINE=$(python3 -c "import json;print(json.load(open('build/plan.json'))['engine'])")
mkdir -p parts; S=$(date +%s); TOT=0
if [ "$ENGINE" = moderngl ] && [ -n "${DEAL:-}" ]; then
  # card-dealing: frames[DEAL::jobs] of build/deal-<style>.json, one lossless part (deal.py merge restores film order)
  P=parts/d_${STYLE}_$(printf %02d "$DEAL").mkv; mkdir -p parts/timing
  WANT=$(python3 -c "import json;d=json.load(open('build/deal-$STYLE.json'));print(len(d['frames'][$DEAL::d['jobs']]))")
  echo "moderngl style $STYLE machine $I: card-dealt frames $DEAL, $DEAL+J, ... ($WANT frames of $N), mode ${STIICK_RENDER_MODE:-Q}"
  eval "${AE_RUN:-} python3 engines/moderngl/tools/ae.py render --style $STYLE --deal-file build/deal-$STYLE.json --deal $DEAL --out $P --timing parts/timing/r_${STYLE}_$(printf %02d "$I").json"
  GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$P")
  [ "$GOT" = "$WANT" ] || { echo "dealt part $DEAL has $GOT frames, want $WANT"; exit 1; }
  TOT=$GOT
elif [ "$ENGINE" = moderngl ]; then
  [ -n "${CHUNKS:-}" ] || { echo "no CHUNKS for machine $I"; exit 1; }
  for C in $CHUNKS; do
    A=${C%-*}; B=${C#*-}; P=parts/c_$(printf %05d "$A")_$(printf %05d "$B").mp4
    echo "moderngl style $STYLE machine $I: frames $A-$((B-1)) of $N"
    eval "${AE_RUN:-} python3 engines/moderngl/tools/ae.py render --style $STYLE --from $A --to $((B-1)) --out $P"
    GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$P")
    [ "$GOT" = "$((B - A))" ] || { echo "chunk $C has $GOT frames, want $((B - A))"; exit 1; }
    TOT=$((TOT + GOT))
  done
else
  A=$(( I * N / J )); B=$(( (I + 1) * N / J - 1 )); P=parts/part_$(printf %02d "$I").mp4
  echo "$ENGINE: frames $A-$B of $N"
  bash engines/three/tools/stage.sh "$ENGINE" build/story.json
  node engines/three/tools/render.mjs --out "$P" --from $A --to $B --scale "${SCALE:-1}" ${CONC:+--conc $CONC}
  GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$P")
  [ "$GOT" = "$((B - A + 1))" ] || { echo "part $I has $GOT frames, want $((B - A + 1))"; exit 1; }
  TOT=$GOT
fi
T=$(( $(date +%s) - S ))
echo "machine $I ok: $TOT frames in $T s ($(python3 -c "print(round($T/max(1,$TOT),2))") s/frame)"
CPU=$(lscpu | sed -n 's/^Model name: *//p' | head -1)
mkdir -p parts/timing; echo "{\"machine\": $I, \"style\": \"$STYLE\", \"frames\": $TOT, \"seconds\": $T, \"cpu\": \"$CPU\", \"deal\": \"${DEAL:-}\", \"mode\": \"${STIICK_RENDER_MODE:-Q}\"}" > parts/timing/m_${STYLE}_$(printf %02d "$I").json
