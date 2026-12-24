#!/usr/bin/env python3
"""Narration for any STIICK project: one script line at a time with Kokoro TTS (Apache-2.0, offline, CPU).

  python pipeline/voice.py projects/<name>/project.json --out build/voice [--anchors 0,4.33,...]

Modes
  flow    (kit shorts): lines follow each other with voice.gap seconds between them from voice.lead; the picture is
          then timed to the words (resolve.py), so nothing has to be fitted. Reference pace: 3.5-4.1 words/s, almost
          no pauses (STYLE_BIBLE); voice.speed raises Kokoro's pace.
  anchors (the bridge port): line k starts at anchor k + 0.12 s (the reference short's shot starts); a line that does
          not fit before the next anchor is re-synthesised faster (max 1.35x).
Writes <out>/voice.wav (48 kHz mono, 16-bit) and <out>/fit.json.
"""
import argparse, json, os, sys
import numpy as np, soundfile as sf
from scipy.signal import resample_poly

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("--out", default="build/voice")
ap.add_argument("--anchors", default="", help="comma list of line start times in seconds (anchored mode)")
ap.add_argument("--duration", type=float, default=0.0, help="anchored mode: exact length in seconds")
ap.add_argument("--voice", default="")
a = ap.parse_args()
P = json.load(open(a.project, encoding="utf-8"))
V = P.get("voice", {})
SR = 48000
lines = [l.strip() for l in P["script"] if l.strip()]
voice = a.voice or V.get("voice", "am_michael"); speed = float(V.get("speed", 1.05)); lang = V.get("lang", "a")
# Pluggable voice: "provider": "elevenlabs" uses the ElevenLabs API when the ELEVENLABS_API_KEY secret is set (voice
# block "elevenlabs": {"voice_id", "model", "stability", "similarity", "style"}); with no key it falls back to Kokoro
# with a warning, so nothing ever requires the key. The key is read from the environment only and never printed.
EL_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
PROVIDER = "elevenlabs" if V.get("provider") == "elevenlabs" and EL_KEY else "kokoro"
if V.get("provider") == "elevenlabs" and not EL_KEY:
    print("::warning::voice.provider elevenlabs but no ELEVENLABS_API_KEY secret: narrating with Kokoro")
if PROVIDER == "kokoro":
    from kokoro import KPipeline
    pipe = KPipeline(lang_code=lang)


def _eleven(t, sp):
    import subprocess, tempfile, urllib.request
    E = dict(V.get("elevenlabs", {}))
    vid = E.get("voice_id", "pNInz6obpgDQGcFmaJgB")
    body = json.dumps(dict(text=t, model_id=E.get("model", "eleven_multilingual_v2"),
                           voice_settings=dict(stability=float(E.get("stability", 0.45)), similarity_boost=float(E.get("similarity", 0.8)),
                                               style=float(E.get("style", 0.3)), speed=max(0.7, min(1.2, sp))))).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128", data=body, method="POST",
                                 headers={"xi-api-key": EL_KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    for i in range(3):
        try:
            mp3 = urllib.request.urlopen(req, timeout=120).read(); break
        except Exception as e:  # noqa: BLE001
            if i == 2: sys.exit(f"ElevenLabs request failed: {type(e).__name__}")
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "a.mp3"), "wb").write(mp3)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(d, "a.mp3"), "-ac", "1", "-ar", str(SR), os.path.join(d, "a.wav")], check=True)
        x, _ = sf.read(os.path.join(d, "a.wav"), dtype="float32")
    return x


def say(t, sp):
    if PROVIDER == "elevenlabs":
        x = _eleven(t, sp)
    else:
        parts = [np.asarray(r.audio, dtype=np.float32) for r in pipe(t, voice=voice, speed=sp)]
        x = resample_poly(np.concatenate(parts), 2, 1)
    # trim Kokoro's own lead/tail silence so the gap setting is the real gap
    nz = np.flatnonzero(np.abs(x) > 0.004)
    return x[max(0, nz[0] - 240): nz[-1] + 1200] if len(nz) else x

fit, clips = [], []
anchors = [float(x) for x in a.anchors.split(",") if x.strip()]
if anchors:
    if len(anchors) != len(lines): sys.exit(f"{len(lines)} lines but {len(anchors)} anchors")
    dur = a.duration or anchors[-1] + 8
    for k, t in enumerate(lines):
        s0 = anchors[k] + 0.12; s1 = anchors[k + 1] + 0.05 if k + 1 < len(lines) else dur - 0.6
        sp = speed; x = say(t, sp)
        if len(x) / SR > s1 - s0:
            sp = min(1.35, speed * (len(x) / SR) / (s1 - s0) * 1.02); x = say(t, sp)
        clips.append((s0, x))
        fit.append(dict(k=k + 1, text=t, start=round(s0, 3), len=round(len(x) / SR, 3), window=round(s1 - s0, 3), speed=round(sp, 3), overflow=round(max(0, len(x) / SR - (s1 - s0)), 3)))
else:
    lead, gap, tail = float(V.get("lead", 0.12)), float(V.get("gap", 0.14)), float(V.get("tail", 0.9))
    s0 = lead
    for k, t in enumerate(lines):
        x = say(t, speed); clips.append((s0, x))
        fit.append(dict(k=k + 1, text=t, start=round(s0, 3), len=round(len(x) / SR, 3), speed=speed))
        s0 += len(x) / SR + gap
    dur = s0 - gap + tail
out = np.zeros(int(round(dur * SR)), np.float32)
for s0, x in clips:
    i = int(round(s0 * SR)); x = x[: max(0, len(out) - i)]; out[i: i + len(x)] += x
out *= 0.5 / (np.abs(out).max() + 1e-9)
os.makedirs(a.out, exist_ok=True)
sf.write(os.path.join(a.out, "voice.wav"), out, SR, subtype="PCM_16")
words = sum(len(l.split()) for l in lines)
json.dump({"lines": fit, "duration": round(dur, 3), "provider": PROVIDER, "voice": voice if PROVIDER == "kokoro" else V.get("elevenlabs", {}).get("voice_id", "default"), "speed": speed, "words": words, "wps": round(words / dur, 2)}, open(os.path.join(a.out, "fit.json"), "w"), indent=1)
for f in fit: print(f)
print(f"voice.wav {dur:.3f} s, {len(lines)} lines, {words} words, {words / dur:.2f} words/s")
