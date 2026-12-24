#!/usr/bin/env bash
# Range final (produce input "range", moderngl): the parts of frames [RA, RB) -> one verified short clip, full-size
# stills at every scripted contact time and 0.15 s before it (from build/action_check-<style>.json) plus the range's
# first and last frame, a ~6 fps labelled contact sheet of the range, and the action check report, in final/.
# No full-film checks here (the engine check needs the whole film or one whole shot); the action check already ran in
# the plan job and gates the run.
#   bash engines/moderngl/tools/clip.sh <project> <RA> <RB> <machines> <style>
set -euo pipefail
NAME="$1"; RA="$2"; RB="$3"; J="$4"; STYLE="${5:-H}"; FPS=30; M=$((RB - RA))
mkdir -p final/stills
: > list.txt; SUM=0
for F in $(ls parts/c_*.mp4 | sort); do
  GOT=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$F")
  SUM=$((SUM+GOT)); echo "file '$F'" >> list.txt
done
[ "$SUM" = "$M" ] || { echo "parts sum to $SUM frames, want $M"; exit 1; }
ffmpeg -v error -y -f concat -safe 0 -i list.txt -vf "setpts=N/($FPS*TB)" -r $FPS -fps_mode cfr -c:v libx264 -preset medium -crf 14 -pix_fmt yuv420p -movflags +faststart video.mp4
OUTF="final/$NAME-$STYLE-range-f${RA}-f$((RB-1)).mp4"
WAV=build/audio/mix-$STYLE.wav
if [ -s "$WAV" ]; then
  ffmpeg -v error -y -i video.mp4 -ss "$(python3 -c "print($RA/$FPS)")" -t "$(python3 -c "print($M/$FPS)")" -i "$WAV" -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart "$OUTF"
else
  cp video.mp4 "$OUTF"
fi
V=$(ffprobe -v error -select_streams v -count_packets -show_entries stream=nb_read_packets -of default=nw=1:nk=1 "$OUTF")
[ "$V" = "$M" ] || { echo "clip has $V frames, want $M"; exit 1; }
ffmpeg -v error -i "$OUTF" -f null - 2>err.txt; [ ! -s err.txt ] || { cat err.txt; exit 1; }
cp build/action_check*.json build/action_check.txt final/ 2>/dev/null || true
cp build/timeline.md build/plan.json build/story-$STYLE/words.json build/story-$STYLE/actions.json final/ 2>/dev/null || true
cp build/story-$STYLE/scene.py build/story-$STYLE/camera.json final/ 2>/dev/null || true
cp build/audio-$STYLE/sfx_sync.json build/audio-$STYLE/cues.md build/storyboard.json build/story-$STYLE/storyboard.json final/ 2>/dev/null || true
[ -f build/storyboard.json ] && cp build/storyboard.json final/storyboard_check.json || true
[ -f build/story-$STYLE/scene_base.py ] && cp build/story-$STYLE/scene_base.py final/ || true
python3 - "$OUTF" "$RA" "$RB" "$STYLE" <<'PY'
import json, os, subprocess, sys
from PIL import Image, ImageDraw
f, ra, rb, style = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
fps = 30
want = {ra: "start", rb - 1: "end"}
p = f"build/action_check-{style}.json"
rep = json.load(open(p)) if os.path.exists(p) else {"actions": []}
for a in rep["actions"]:
    for k, h in enumerate(a.get("hits") or []):
        for dt, tag in ((0.0, f"{a['id']}-hit{k + 1}"), (-0.15, f"{a['id']}-hit{k + 1}-before")):
            fr = round((h["t"] + dt) * fps)
            if ra <= fr < rb:
                want[fr] = tag
    if a.get("do") in ("gesture", "handoff"):     # the gesture's middle / the hand-off contact, and 0.15 s before
        at = a.get("at") or []
        for h in (at if isinstance(at, list) else [at]):
            if isinstance(h, dict) and h.get("t") is not None:
                for dt, tag in ((0.0, a["id"]), (-0.15, a["id"] + "-before")):
                    fr = round((h["t"] + dt) * fps)
                    if ra <= fr < rb:
                        want.setdefault(fr, tag)
    if a.get("do") == "walk":
        for t, tag in ((a["t_arrive"], "walk-arrive"), (a["t_settled"], "walk-settled")):
            fr = round(t * fps)
            if ra <= fr < rb:
                want.setdefault(fr, f"{a['id']}-{tag.split('-')[1]}")
def grab(fr, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"select=eq(n\\,{fr - ra})", "-frames:v", "1", out], check=True)
made = []
for fr in sorted(want):
    out = f"final/stills/{want[fr]}_t{fr / fps:06.3f}_f{fr:05d}.png"
    grab(fr, out); made.append(out)
# contact sheet: every 5th frame (6 fps), labelled with time and frame
frames = list(range(ra, rb, 5))
os.makedirs("sheet_tmp", exist_ok=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", "select=not(mod(n\\,5)),scale=216:384", "-fps_mode", "passthrough", "sheet_tmp/s_%04d.png"], check=True)
tiles = sorted(os.listdir("sheet_tmp"))
cols = 8
W, H = 216, 384 + 22
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * W, rows * H), (16, 16, 24))
d = ImageDraw.Draw(sheet)
for i, name in enumerate(tiles):
    fr = ra + 5 * i
    im = Image.open(os.path.join("sheet_tmp", name)).convert("RGB")
    x, y = (i % cols) * W, (i // cols) * H
    sheet.paste(im, (x, y + 22))
    d.text((x + 4, y + 4), f"{fr / fps:.2f}s f{fr}" + (" *" if fr in want else ""), fill=(255, 255, 255))
sheet.save("final/contact_sheet_6fps.jpg", quality=88)
info = dict(clip=os.path.basename(f), range_frames=[ra, rb - 1], range_s=[round(ra / fps, 3), round((rb - 1) / fps, 3)], frames=rb - ra,
            stills=[os.path.basename(x) for x in made], sheet="contact_sheet_6fps.jpg", action_check=rep.get("passed"),
            run=os.environ.get("GITHUB_RUN_ID"), commit=os.environ.get("GITHUB_SHA"))
json.dump(info, open("final/info.json", "w"), indent=1)
print(json.dumps(info, indent=1))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(f"### range clip {info['clip']}: frames {ra}-{rb - 1} ({info['range_s'][0]}-{info['range_s'][1]} s), {len(made)} stills, action check {'PASS' if rep.get('passed') else 'FAIL'}\n")
PY
ls -la final final/stills
