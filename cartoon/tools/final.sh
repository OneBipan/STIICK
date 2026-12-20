#!/usr/bin/env bash
# c3-final: parts -> one verified film with its soundtrack, QA and review material in final/.
#   bash cartoon/tools/final.sh <project> <frames> <machines>
set -euo pipefail
NAME="$1"; N="$2"; J="$3"; FPS=30; UP=upstream-c3/src
mkdir -p final/frames final/review
: > list.txt; SUM=0
for I in $(seq 0 $((J-1))); do
  F=parts/part_$(printf %02d $I).mp4; A=$(( I * N / J )); B=$(( (I + 1) * N / J - 1 )); WANT=$((B-A+1))
  [ -s "$F" ] || { echo "missing $F (frames $A-$B)"; exit 1; }
  GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$F")
  [ "$GOT" = "$WANT" ] || { echo "$F has $GOT frames, want $WANT ($A-$B)"; exit 1; }
  SUM=$((SUM+GOT)); echo "file '$F'" >> list.txt
done
[ "$SUM" = "$N" ] || { echo "parts sum to $SUM frames, want $N"; exit 1; }
# concat-copy leaves timestamp gaps at the joins, so every frame is re-timed to N/fps once (upstream final: crf 16)
ffmpeg -v error -y -f concat -safe 0 -i list.txt -an -vf "setpts=N/($FPS*TB)" -r $FPS -fps_mode cfr -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p -movflags +faststart video.mp4
D=$(python3 -c "print($N/$FPS)")
OUTF="final/$NAME.mp4"
if [ -f build/audio/mix.wav ]; then
  # Remotion would write a silent track; the parts are muted anyway, and only the mix is mapped
  ffmpeg -v error -y -i video.mp4 -i build/audio/mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -ar 48000 -af apad -t "$D" -movflags +faststart "$OUTF"
else cp video.mp4 "$OUTF"; echo "::warning::no soundtrack (estimate run)"; fi
V=$(ffprobe -v error -select_streams v -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$OUTF")
[ "$V" = "$N" ] || { echo "final has $V frames, want $N"; exit 1; }
ffmpeg -v error -i "$OUTF" -f null - 2>err.txt; [ ! -s err.txt ] || { cat err.txt; exit 1; }
ffmpeg -nostats -i "$OUTF" -map 0:a? -af ebur128=peak=true -f null - 2>&1 | sed -n '/Summary/,$p' > final/loudness.txt || true
cat final/loudness.txt
# contact sheet: one frame per second
C=8; R=$(python3 -c "import math;print(math.ceil(math.ceil($D)/8))")
ffmpeg -v error -y -i "$OUTF" -vf "fps=1,scale=216:-1,tile=${C}x${R}:padding=4:margin=8:color=white" -frames:v 1 final/contact_sheet.png
# one full-size frame from the middle of every shot, for review against upstream's reference frames
python3 - "$OUTF" <<'PY'
import json, subprocess, sys
f = sys.argv[1]; s = json.load(open("build/shots.json"))["shots"]
for sh in s:
    m = (sh["a"] + sh["b"]) // 2
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"select=eq(n\\,{m})", "-frames:v", "1", f"final/frames/shot{sh['id']:02d}_f{m:05d}.png"], check=True)
print("review frames:", len(s))
PY
# side-by-side: three of ours (start / middle / end shots) over two upstream reference frames (style study only)
python3 - <<'PY'
import glob, os, subprocess
ours = sorted(glob.glob("final/frames/*.png")); pick = [ours[1 if len(ours) > 1 else 0], ours[len(ours) // 2], ours[-2 if len(ours) > 2 else -1]]
refs = ["upstream-c3/src/references/frames/short05_0060.jpg", "upstream-c3/src/references/frames/short12_0060.jpg"]
refs = [r for r in refs if os.path.exists(r)]
subprocess.run(["python3", "upstream-c3/src/templates/scripts/sbs_sheet.py", "final/review/sbs_ours_vs_reference.jpg", "--ours", *pick, *(["--ref", *refs] if refs else []), "--h", "640"], check=True)
open("final/review/README.txt", "w").write("Row 1: our frames. Row 2: upstream reference frames from mromidev/claude-animated-shorts references/frames,\n"
    "included for style comparison only (study material, not ours, never publish).\n")
PY
# upstream frame-by-frame QA (black / white / frozen / pop frames, loudness, 2 s sheets)
python3 "$UP/templates/scripts/short_qa.py" "$OUTF" final/qa build/shots.json > final/qa.txt 2>&1 || echo "::warning::short_qa.py failed"
tail -n 30 final/qa.txt || true
cp build/plan.json build/shots.json final/; for f in build/story.json build/timeline.md build/voice/fit.json build/voice/words.json build/audio/cues.md build/audio/mix.json; do [ -f "$f" ] && cp "$f" final/ || true; done
python3 - "$OUTF" <<'PY'
import json, os, re, subprocess, sys
f = sys.argv[1]; L = open("final/loudness.txt").read()
g = lambda k: (re.search(k + r":\s+(-?[\d.]+)", L) or [None, None])[1]
size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", f], capture_output=True, text=True).stdout.strip()
p = json.load(open("build/plan.json")); lock = json.load(open("cartoon.lock.json"))
info = {"project": p["name"], "style": "cartoon3d", "engine": p["engine"], "file": os.path.basename(f), "resolution": size, "fps": 30,
        "frames": int(os.environ.get("N", p["frames"])), "frames_verified": True, "duration_s": round(p["frames"] / 30, 3), "machines": int(os.environ.get("J", 0)) or None,
        "loudness_lufs": float(g("I")) if g("I") else None, "true_peak_dbfs": float(g("Peak")) if g("Peak") else None, "bytes": os.path.getsize(f),
        "upstream": f"{lock['repo']}@{lock['sha']}", "run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA")}
json.dump(info, open("final/info.json", "w"), indent=1); print(json.dumps(info, indent=1))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(f"### {info['file']}: {size}, {info['frames']} frames verified, {info['duration_s']} s, {info['loudness_lufs']} LUFS, TP {info['true_peak_dbfs']} dBFS\n")
PY
ls -la final final/frames | head -50
