#!/usr/bin/env bash
# moderngl final for one style: parts -> one verified film with that style's soundtrack, the engine's sheet + check,
# and (style C) mromidev's frame-by-frame short_qa.py, in final/.
#   B: the engine's own mix (cues + pizzicato waltz + voice, -14 LUFS); engine check
#   C: mromidev's score + SFX + ducked voice (-15 LUFS, <= -1.2 dBTP); engine check + short_qa.py (black / frozen gate)
#   H: the house style (default): C's pipeline with a per-story score + ambience and louder SFX; same checks as C
#   bash engines/moderngl/tools/final.sh <project> <frames> <machines> <style>
set -euo pipefail
NAME="$1"; N="$2"; J="$3"; STYLE="${4:-B}"; FPS=30; AE="python3 engines/moderngl/tools/ae.py"; RUN="${AE_RUN:-}"
STORY="build/story-$STYLE"
mkdir -p final/frames final/review final/checks build/audio
# the film = the shot segments in order (engines/moderngl/tools/cache.py assemble: rendered now or from the clip cache)
SEGS=build/segments-$STYLE.txt
[ -s "$SEGS" ] || { echo "no $SEGS (cache.py assemble did not run)"; exit 1; }
cp "$SEGS" list.txt; SUM=0
while read -r _ F; do F=${F//\'/}; GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$F" </dev/null); SUM=$((SUM+GOT)); done < list.txt
[ "$SUM" = "$N" ] || { echo "segments sum to $SUM frames, want $N"; exit 1; }
# every segment was encoded with the same x264 settings as engine.export.render, so they join without re-encoding;
# a join that does not come out at exactly N frames is re-timed and re-encoded once instead
ffmpeg -v error -y -f concat -safe 0 -i list.txt -c copy -movflags +faststart video.mp4
V=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 video.mp4)
AVG=$(ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate -of default=nw=1:nk=1 video.mp4)
# the engine's check (OpenCV) insists on exactly 30 fps: a join whose timestamps drift (avg 30.0009) is re-timed too
if [ "$V" != "$N" ] || [ "$AVG" != "$FPS/1" ]; then
  echo "::warning::stream-copy join gave $V frames at $AVG fps; re-encoding the join at exactly $FPS fps"
  ffmpeg -v error -y -f concat -safe 0 -i list.txt -vf "setpts=N/($FPS*TB)" -r $FPS -fps_mode cfr -c:v libx264 -preset medium -crf 14 -pix_fmt yuv420p -movflags +faststart video.mp4
fi
# the style's soundtrack (B: engine.audio.mix; C: mromidev templates/audio through engines/three/audio/score.py)
# (C and H: already made in the plan job, so a sound fault fails before any frame is rendered)
[ -s build/audio/mix-$STYLE.wav ] || $AE mix --style "$STYLE" --out build/audio/mix-$STYLE.wav
case "$STYLE" in C|H) cp build/audio-$STYLE/cues.md build/audio-$STYLE/mix.json build/audio-$STYLE/sfx_sync.json final/ 2>/dev/null || true;; esac
cp build/segments-$STYLE.json build/cache-$STYLE.json build/manifest-$STYLE.json final/ 2>/dev/null || true
OUTF="final/$NAME-$STYLE.mp4"
ffmpeg -v error -y -i video.mp4 -i build/audio/mix-$STYLE.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -ar 48000 -movflags +faststart "$OUTF"
V=$(ffprobe -v error -select_streams v -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$OUTF")
[ "$V" = "$N" ] || { echo "final has $V frames, want $N"; exit 1; }
ffmpeg -v error -i "$OUTF" -f null - 2>err.txt; [ ! -s err.txt ] || { cat err.txt; exit 1; }
ffmpeg -nostats -i "$OUTF" -map 0:a -af ebur128=peak=true -f null - 2>&1 | sed -n '/Summary/,$p' > final/loudness.txt
cat final/loudness.txt
# engine sheet: one frame per second, labelled (writes sheet.jpg beside the video)
$AE engine sheet "$OUTF" | tee final/sheet.txt
mv final/sheet.jpg final/contact_sheet.jpg
# engine check: head / rim / feet / camera against the finished film (exit 1 = a check failed)
set +e
eval "$RUN $AE engine check $STORY --video $OUTF" 2>&1 | tee final/checks.txt
CHECK=${PIPESTATUS[0]}
set -e
cp $STORY/out/checks.json $STORY/out/feet.json final/checks/ 2>/dev/null || true
REQ=$(python3 -c "import json;print(int(json.load(open('projects/$NAME/project.json')).get('moderngl',{}).get('require_checks',True)))")
# one full-size frame from the middle of every shot + the engine still grid of the same frames
python3 - "$OUTF" <<'PY'
import json, subprocess, sys
f = sys.argv[1]
for sh in json.load(open("build/shots.json"))["shots"]:
    m = (sh["a"] + sh["b"]) // 2
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"select=eq(n\\,{m})", "-frames:v", "1", f"final/frames/shot{sh['id']:02d}_f{m:05d}.png"], check=True)
PY
# style C: mromidev's frame-by-frame QA (black / white / frozen / pop frames, loudness, 2 s sheets); crossfades and
# kicks are passed as planned so they are not counted as pops. Black frames or a frozen span >= 12 f fail the run.
QA=0
if [ "$STYLE" = C ] || [ "$STYLE" = H ]; then
  python3 upstream-c3/src/templates/scripts/short_qa.py "$OUTF" final/qa build/qa-$STYLE.json > final/qa.txt 2>&1 || { echo "short_qa.py failed"; cat final/qa.txt; QA=1; }
  cat final/qa.txt || true
  python3 - <<'PY' || QA=1
import re, sys
t = open("final/qa.txt").read()
m = re.search(r"FRAMES (\d+); black (\[.*?\]); unplanned white (\[.*?\]); frozen spans >=12f (\[.*?\])", t)
if not m: sys.exit("short_qa: no FRAMES line")
black, frozen = eval(m.group(2)), eval(m.group(4))
pops = re.search(r"POPS[^:]*: (\[.*?\])", t)
print("short_qa gate: black", black, "frozen", frozen, "pops (report only)", pops.group(1) if pops else "?")
sys.exit(1 if black or frozen else 0)
PY
fi
# reference frames for review: the engine's own README frames (docs/img), study only
python3 - <<'PY'
from PIL import Image, ImageSequence
import os
for g in ("tower", "flight"):
    p = f"upstream-ae/src/docs/img/{g}.gif"
    if not os.path.exists(p): continue
    fr = [x.convert("RGB") for x in ImageSequence.Iterator(Image.open(p))]
    for k in (len(fr) // 4, len(fr) // 2, 3 * len(fr) // 4):
        fr[k].save(f"final/review/ref_{g}_{k:03d}.png")
open("final/review/README.txt", "w").write("ref_*.png: frames of nocodehack/animation-engine docs/img/tower.gif and flight.gif (the engine's README frames), for look comparison only.\n")
PY
cp build/plan.json build/shots.json build/timeline.md $STORY/words.json $STORY/scene.py $STORY/style.json final/ 2>/dev/null || true
[ -f $STORY/scene_base.py ] && cp $STORY/scene_base.py final/ || true
[ -f build/voice/fit.json ] && cp build/voice/fit.json final/ || true
python3 - "$OUTF" "$CHECK" "$STYLE" "$QA" <<'PY'
import json, os, re, subprocess, sys
f, check, style, qa = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]); L = open("final/loudness.txt").read()
g = lambda k: (re.search(k + r":\s+(-?[\d.]+)", L) or [None, None])[1]
size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", f], capture_output=True, text=True).stdout.strip()
p = json.load(open("build/plan.json")); lock = json.load(open("locks/animation-engine.json"))
c = json.load(open("final/checks/checks.json")) if os.path.exists("final/checks/checks.json") else {}
summ = {"passed": c.get("passed"), "head": {k: round(v["ratio"], 4) for k, v in c.get("head", {}).items()},
        "rim_gain_pct": {k: round(v["gain_pct"], 1) for k, v in c.get("rim", {}).items()},
        "feet_max_px": round(c.get("feet", {}).get("max_px", float("nan")), 4) if c.get("feet") else None,
        "camera": {k: dict(jerk_pct=round(v["isolated_jerk_pct"], 3), rot_deg=round(v["isolated_rotation_deg"], 4), passed=v["passed"]) for k, v in c.get("camera", {}).items()}}
info = {"project": p["name"], "engine": "moderngl", "style": style, "file": os.path.basename(f), "resolution": size, "fps": 30, "frames": p["frames"], "frames_verified": True,
        "duration_s": round(p["frames"] / 30, 3), "machines": int(os.environ.get("J", 0)) or None, "quality": p["quality"],
        "loudness_lufs": float(g("I")) if g("I") else None, "true_peak_dbfs": float(g("Peak")) if g("Peak") else None, "bytes": os.path.getsize(f),
        "checks_exit": check, "checks": summ, "short_qa_exit": qa if style in ("C", "H") else None,
        "style_cfg": json.load(open(f"build/story-{style}/style.json")) if style in ("C", "H") else None,
        "sound": json.load(open("final/mix.json")) if os.path.exists("final/mix.json") else None, "gl": os.environ.get("AE_GL_BACKEND") or "x11/xvfb",
        "upstream": f"{lock['repo']}@{lock['sha']}", "run": os.environ.get("GITHUB_RUN_ID"), "commit": os.environ.get("GITHUB_SHA")}
json.dump(info, open("final/info.json", "w"), indent=1); print(json.dumps(info, indent=1))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(f"### {info['file']}: {size}, {info['frames']} frames verified, {info['loudness_lufs']} LUFS, TP {info['true_peak_dbfs']} dBFS, style {style}, engine check {'PASS' if check == 0 else 'FAIL'}{', short_qa ' + ('PASS' if qa == 0 else 'FAIL') if style in ('C', 'H') else ''}\n\n```\n" + open("final/checks.txt").read()[-3000:] + "\n```\n")
PY
ls -la final final/frames final/checks | head -60
if [ "$CHECK" != 0 ] && [ "$REQ" = 1 ]; then echo "engine check failed (see final/checks.txt); the artifact is still uploaded"; exit 1; fi
if [ "$QA" != 0 ]; then echo "short_qa gate failed (see final/qa.txt); the artifact is still uploaded"; exit 1; fi
