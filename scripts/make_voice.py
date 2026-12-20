# Narration for any short: one script line per sentence/shot, Kokoro TTS (Apache-2.0, offline, CPU).
# Generalised from the Bridge version (which anchored 15 sentences to the 15 shot starts in story.ts).
#
#   python scripts/make_voice.py --script projects/<name>/script.txt --duration 67.5 [options]
#
# Timing modes
#   anchored : --anchors "0.12,3.4,..." (seconds)  or  --anchors-file F --anchors-regex R [--anchors-unit frames --fps 30]
#              each line starts at its anchor (+ --offset); if it does not fit before the next anchor it is
#              re-synthesised faster (max --max-speed). Exactly the Bridge behaviour.
#   flow     : (no anchors) lines follow each other with --gap seconds between them, starting at --lead.
#              If the whole read is longer than the video, every line is re-synthesised a little faster (max --max-speed).
# Writes <out>/voice.wav (48 kHz mono 16-bit, exactly --duration long when given) and <out>/fit.json.
import argparse, json, os, re, sys
import numpy as np, soundfile as sf
from scipy.signal import resample_poly

ap = argparse.ArgumentParser()
ap.add_argument("--script", required=True, help="text file: one line per sentence; blank lines and lines starting with # are ignored; text after a line '---' only, if present")
ap.add_argument("--out", default="voice")
ap.add_argument("--duration", type=float, default=0.0, help="video length in seconds (0 = voice length + tail)")
ap.add_argument("--fps", type=float, default=30.0)
ap.add_argument("--voice", default=os.environ.get("VOICE", "am_michael"))
ap.add_argument("--speed", type=float, default=float(os.environ.get("SPEED", "1.05")))
ap.add_argument("--lang", default=os.environ.get("LANG_CODE", "a"), help="kokoro lang_code: a=US English, b=UK English, e, f, h, i, j, p, z")
ap.add_argument("--anchors", default="")
ap.add_argument("--anchors-file", default="")
ap.add_argument("--anchors-regex", default="")
ap.add_argument("--anchors-unit", default="frames", choices=["frames", "seconds"])
ap.add_argument("--offset", type=float, default=0.12, help="anchored: seconds after the anchor the line starts")
ap.add_argument("--lead", type=float, default=0.3, help="flow: first line starts here")
ap.add_argument("--gap", type=float, default=0.35, help="flow: pause between lines")
ap.add_argument("--tail", type=float, default=0.6, help="keep this much silence at the end")
ap.add_argument("--max-speed", type=float, default=1.35)
a = ap.parse_args()

SR = 48000
raw = open(a.script, encoding="utf-8").read()
if re.search(r"^---\s*$", raw, re.M):
    raw = re.split(r"^---\s*$", raw, maxsplit=1, flags=re.M)[1]
lines = [l.strip() for l in raw.splitlines() if l.strip() and not l.strip().startswith("#")]
if not lines:
    sys.exit("script has no lines")

anchors = []
if a.anchors.strip():
    anchors = [float(x) for x in a.anchors.split(",") if x.strip()]
elif a.anchors_file:
    vals = [float(x) for x in re.findall(a.anchors_regex, open(a.anchors_file, encoding="utf-8").read())]
    anchors = [v / a.fps for v in vals] if a.anchors_unit == "frames" else vals
if anchors and len(anchors) != len(lines):
    sys.exit(f"{len(lines)} script lines but {len(anchors)} anchors: they must match one to one")

from kokoro import KPipeline
pipe = KPipeline(lang_code=a.lang)

def say(t, sp):
    parts = [np.asarray(r.audio, dtype=np.float32) for r in pipe(t, voice=a.voice, speed=sp)]
    return resample_poly(np.concatenate(parts), 2, 1)  # 24 kHz -> 48 kHz

fit, clips = [], []
if anchors:
    dur = a.duration or (anchors[-1] + 8.0)
    for k, t in enumerate(lines):
        s0 = anchors[k] + a.offset
        s1 = (anchors[k + 1] + 0.05) if k + 1 < len(lines) else dur - a.tail
        sp = a.speed; x = say(t, sp)
        if len(x) / SR > s1 - s0:
            sp = min(a.max_speed, a.speed * (len(x) / SR) / (s1 - s0) * 1.02); x = say(t, sp)
        clips.append((s0, x))
        fit.append(dict(k=k + 1, text=t, start=round(s0, 3), len=round(len(x) / SR, 3), window=round(s1 - s0, 3), speed=round(sp, 3),
                        overflow=round(max(0, len(x) / SR - (s1 - s0)), 3)))
else:
    sp = a.speed
    xs = [say(t, sp) for t in lines]
    need = a.lead + sum(len(x) / SR for x in xs) + a.gap * (len(xs) - 1) + a.tail
    if a.duration and need > a.duration:
        speech = sum(len(x) / SR for x in xs)
        room = a.duration - a.lead - a.tail - a.gap * (len(xs) - 1)
        sp = min(a.max_speed, a.speed * speech / max(room, 0.5) * 1.02)
        print(f"read is {need:.2f}s for a {a.duration:.2f}s video: re-synthesising at speed {sp:.3f}")
        xs = [say(t, sp) for t in lines]
    dur = a.duration or (a.lead + sum(len(x) / SR for x in xs) + a.gap * (len(xs) - 1) + a.tail)
    s0 = a.lead
    for k, (t, x) in enumerate(zip(lines, xs)):
        clips.append((s0, x))
        fit.append(dict(k=k + 1, text=t, start=round(s0, 3), len=round(len(x) / SR, 3), speed=round(sp, 3),
                        overflow=round(max(0, s0 + len(x) / SR - (dur - a.tail)), 3)))
        s0 += len(x) / SR + a.gap

out = np.zeros(int(round(dur * SR)), np.float32)
for s0, x in clips:
    i = int(s0 * SR); x = x[: max(0, len(out) - i)]
    out[i: i + len(x)] += x
for f in fit:
    print(f)
os.makedirs(a.out, exist_ok=True)
out *= 0.5 / (np.abs(out).max() + 1e-9)
sf.write(os.path.join(a.out, "voice.wav"), out, SR, subtype="PCM_16")
json.dump(fit, open(os.path.join(a.out, "fit.json"), "w"), indent=1)
over = [f for f in fit if f["overflow"] > 0]
print(f"voice.wav {dur:.3f}s, {len(lines)} lines, {len(over)} overflowing")
