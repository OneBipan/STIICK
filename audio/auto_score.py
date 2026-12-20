# Generic soundtrack for any short: an original procedural music bed + synthesized SFX cues + the narration,
# mixed voice-first with ducking keyed from words.json, mastered to a loudness target with a true-peak ceiling.
# Re-uses the Bridge DSP kit (dsp.py, instruments.py, sfx_gen.py: own numpy/scipy synthesis, no samples, no licences).
#
#   python audio/auto_score.py --duration 6.8 --out audio_out \
#       [--voice voice/voice.wav] [--words voice/words.json] [--cues projects/<name>/cues.json] \
#       [--mood bright|calm|tense|march|none] [--bpm 104] [--key C] [--seed 1] [--lufs -15] [--music-db -10] [--sfx-db -6]
#
# cues.json (all optional):
#   {"events": [{"t": 1.2, "kind": "whoosh", "gain_db": 0, "pan": 0, "dur": 0.6}, ...],
#    "beds":   [{"kind": "breeze", "start": 0, "end": 6.8, "gain_db": 0}, ...],
#    "music":  {"mood": "bright", "bpm": 104, "key": "C"}}
# Event kinds: whoosh, pop, ding, chime, boot, step, stomp, hammer, thump, splash, clink, crack, snare, cymbal,
#              timpani, oof, whoa, hurrah, applause, swoosh.  Bed kinds: breeze, birds, crickets, water, crowd.
# Writes <out>/mix.wav (48 kHz stereo 24-bit, exactly --duration), stem_voice/music/sfx.wav and cues.md.
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dsp import (SR, ns, st, dbg, rng, read_wav, write_wav, integrated, momentary_max, true_peak, fades, pan, place,
                 make_ir, convolve_st, lp, hp)
import instruments as I
import sfx_gen as G

ap = argparse.ArgumentParser()
ap.add_argument("--duration", type=float, required=True)
ap.add_argument("--out", default="audio_out")
ap.add_argument("--voice", default="")
ap.add_argument("--words", default="")
ap.add_argument("--cues", default="")
ap.add_argument("--mood", default="")
ap.add_argument("--bpm", type=float, default=0)
ap.add_argument("--key", default="")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--lufs", type=float, default=-15.0)
ap.add_argument("--ceiling", type=float, default=-1.2, help="true-peak ceiling dBTP")
ap.add_argument("--music-db", type=float, default=-10.0, help="music level in LU relative to the voice (after ducking)")
ap.add_argument("--sfx-db", type=float, default=-6.0, help="SFX event peaks relative to the voice")
ap.add_argument("--duck-db", type=float, default=-3.0)
a = ap.parse_args()

N = ns(a.duration)
cues = json.load(open(a.cues)) if a.cues and os.path.exists(a.cues) else {}
mcfg = cues.get("music", {})
MOOD = a.mood or mcfg.get("mood", "bright")
BPM = a.bpm or mcfg.get("bpm", {"bright": 104, "calm": 80, "tense": 92, "march": 112}.get(MOOD, 100))
KEY = a.key or mcfg.get("key", "C")
R = rng(a.seed)

# ------------------------------------------------------------------ voice
voice = np.zeros((2, N))
if a.voice and os.path.exists(a.voice):
    x, sr = read_wav(a.voice) if a.voice.endswith(".wav") else (None, None)
    if sr != SR:
        from scipy.signal import resample_poly
        from math import gcd
        g = gcd(SR, sr); x = resample_poly(x, SR // g, sr // g, axis=-1)
    x = st(x.mean(0) if x.shape[0] > 1 else x[0])
    voice[:, : min(N, x.shape[1])] = x[:, :N]
has_voice = np.abs(voice).max() > 1e-6
LV = integrated(voice) if has_voice else -18.0
print(f"voice {'%.1f LUFS' % LV if has_voice else 'none (reference -18 LUFS)'}; music {MOOD} {BPM} bpm in {KEY}")

# ------------------------------------------------------------------ music bed
NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
root = 48 + NOTE.get(KEY.replace("m", ""), 0)
MAJ = {"I": [0, 4, 7], "ii": [2, 5, 9], "IV": [5, 9, 12], "V": [7, 11, 14], "vi": [9, 12, 16], "iii": [4, 7, 11]}
MIN = {"i": [0, 3, 7], "VI": [8, 12, 15], "III": [3, 7, 10], "VII": [10, 14, 17], "iv": [5, 8, 12], "v": [7, 10, 14]}
PROG = {"bright": [MAJ[c] for c in ["I", "V", "vi", "IV"]], "calm": [MAJ[c] for c in ["I", "vi", "IV", "V"]],
        "tense": [MIN[c] for c in ["i", "VI", "III", "VII"]], "march": [MAJ[c] for c in ["I", "IV", "V", "I"]]}


def music_bed():
    bed = np.zeros((2, N + ns(3)))
    if MOOD == "none":
        return bed[:, :N]
    beat = 60.0 / BPM
    bar = 4 * beat
    prog = PROG.get(MOOD, PROG["bright"])
    nbars = int(np.ceil(a.duration / bar)) + 1
    for b in range(nbars):
        t0 = b * bar
        if t0 > a.duration:
            break
        ch = prog[b % len(prog)]
        f = [I.m2f(root + 12 + n) for n in ch]
        bed_pad = I.pad(f, bar, vel=0.35 if MOOD != "tense" else 0.45, r=R, att=0.25 * bar, rel=0.6, warm=700 if MOOD == "calm" else 1000)
        place(bed, bed_pad * 0.5, t0)
        # bass on 1 and 3
        for k in (0, 2):
            place(bed, pan(I.pluck(I.m2f(root - 12 + ch[0]), vel=0.8, r=R, dur=beat * 1.8, bright=0.25), -0.1), t0 + k * beat)
        if MOOD in ("bright", "calm", "march"):
            # arpeggio on eighths (calm: quarters)
            step = beat / 2 if MOOD != "calm" else beat
            pattern = [0, 1, 2, 1, 2, 0, 1, 2]
            for i in range(int(round(bar / step))):
                n = ch[pattern[i % len(pattern)]] + 24
                v = 0.32 if i % 2 == 0 else 0.22
                fn = I.glock if (MOOD == "bright" and i % 4 == 0) else I.pluck
                x = fn(I.m2f(root + n), vel=v, r=R) if fn is I.glock else fn(I.m2f(root + n), vel=v, r=R, dur=0.6, bright=0.6)
                place(bed, pan(x * (0.6 if fn is I.glock else 1.0), 0.35 * (1 if i % 2 else -1)), t0 + i * step)
        if MOOD in ("bright", "march"):
            for k in (1, 3):
                place(bed, pan(I.brush(vel=0.55, r=R), 0.15), t0 + k * beat)
            if MOOD == "march":
                for k in range(4):
                    place(bed, pan(I.snare(vel=0.35 + 0.15 * (k == 0), r=R), 0.1), t0 + k * beat)
        if MOOD == "tense":
            for k in range(8):
                place(bed, pan(I.timpani(I.m2f(root - 12 + ch[0]), vel=0.35 + 0.1 * (k % 4 == 0), r=R, dur=0.9), 0.0), t0 + k * beat / 2)
    bed = bed[:, :N]
    wet = convolve_st(bed.mean(0), make_ir(1.6, a.seed + 3, hf=1.4))
    bed = bed + 0.22 * wet
    fo = min(1.5, a.duration * 0.25)
    return fades(bed, 0.4, fo)


# ------------------------------------------------------------------ sfx
def gen(kind, dur, r):
    k = kind.lower()
    if k in ("whoosh", "swoosh"):
        return G.whoosh(dur or 0.6, r, peak=0.25 if k == "whoosh" else 0.12)
    if k == "pop":
        return I.pluck(1320, vel=0.9, r=r, dur=0.18, bright=0.9)
    if k in ("ding", "chime"):
        return I.glock(I.m2f(84 if k == "ding" else 88), vel=0.8, r=r, dur=1.4)
    if k == "boot":
        return G.boot(r)
    if k == "step":
        return G.stroll_step(r)
    if k == "stomp":
        return G.column_stomp(r, intensity=0.8)[0]
    if k == "hammer":
        return G.hammer_hit(r)
    if k == "thump":
        return G.push_thump(r)
    if k == "splash":
        return G.splash_big(r)
    if k == "clink":
        return G.clink(r)
    if k == "crack":
        return G.wood_crack(r)
    if k == "snare":
        return I.snare(vel=0.8, r=r)
    if k == "cymbal":
        return I.cymbal(vel=0.7, r=r)
    if k == "timpani":
        return I.timpani(I.m2f(41), vel=0.8, r=r)
    if k == "oof":
        return G.oof(r)
    if k == "whoa":
        return G.whoa(r)
    if k == "hurrah":
        return G.hurrah(r, 140.0, 1.0)
    if k == "applause":
        return G.applause(dur or 2.5, r)
    if k == "breeze":
        return G.breeze(dur, r)
    if k == "birds":
        return G.bird_chirps(dur, r)
    if k == "crickets":
        return G.crickets(dur, r)
    if k == "water":
        return G.water_bed(dur, r)
    if k == "crowd":
        return G.babble(dur, r, 150.0, 1.0)
    raise SystemExit(f"unknown sfx kind '{kind}'")


def sfx_stem(ref):
    out = np.zeros((2, N)); log = []
    for i, e in enumerate(cues.get("events", [])):
        r = rng(a.seed * 1000 + i)
        x = st(gen(e["kind"], e.get("dur", 0), r))
        if x.shape[0] == 2 and "pan" in e:
            x = pan(x.mean(0), e["pan"])
        elif "pan" in e:
            x = pan(x[0], e["pan"])
        m = momentary_max(x) if x.shape[1] > ns(0.4) else integrated(np.pad(x, ((0, 0), (0, ns(0.45)))))
        g = dbg(ref + a.sfx_db + e.get("gain_db", 0) - m) if np.isfinite(m) else 0.0
        place(out, x * g, e["t"])
        log.append((e["t"], e["kind"], e.get("gain_db", 0)))
    for i, b in enumerate(cues.get("beds", [])):
        d = max(0.1, min(a.duration, b.get("end", a.duration)) - b.get("start", 0))
        x = st(gen(b["kind"], d, rng(a.seed * 7000 + i)))
        L = integrated(x)
        g = dbg(ref - 18 + b.get("gain_db", 0) - L) if np.isfinite(L) else 0.0
        place(out, fades(x * g, 0.5, 0.8), b.get("start", 0))
        log.append((b.get("start", 0), b["kind"] + " (bed)", b.get("gain_db", 0)))
    return out, log


# ------------------------------------------------------------------ mix
music = music_bed()
LM = integrated(music) if MOOD != "none" else -np.inf
if np.isfinite(LM):
    music *= dbg(LV + a.music_db - LM)
duck = np.ones(N)
if a.words and os.path.exists(a.words) and has_voice:
    for w in json.load(open(a.words)):
        i0, i1 = ns(max(0, w["s"] - 0.08)), ns(w["e"] + 0.12)
        duck[i0:i1] = dbg(a.duck_db)
    k = ns(0.08); duck = np.convolve(duck, np.ones(k) / k, mode="same")
music *= duck[None, :]
sfx, log = sfx_stem(LV)
y = voice + music + sfx
L = integrated(y)
g = dbg(a.lufs - L) if np.isfinite(L) else 1.0
y *= g; voice_g, music_g, sfx_g = voice * g, music * g, sfx * g


def limit(x, ceil_db):
    thr = dbg(ceil_db - 0.3)
    for _ in range(4):
        if true_peak(x) <= ceil_db:
            break
        env = np.abs(x).max(0)
        gain = np.minimum(1.0, thr / np.maximum(env, 1e-9))
        w = ns(0.005)
        from scipy.ndimage import minimum_filter1d, uniform_filter1d
        gain = minimum_filter1d(gain, 2 * w + 1)
        gain = uniform_filter1d(gain, w)
        x = x * gain[None, :]
    tp = true_peak(x)
    if tp > ceil_db:          # inter-sample overs left after the sample-peak limiter: trim the whole master
        x = x * dbg(ceil_db - tp - 0.05)
    return x


y = limit(y, a.ceiling)
y = y[:, :N]
os.makedirs(a.out, exist_ok=True)
write_wav(os.path.join(a.out, "mix.wav"), y)
write_wav(os.path.join(a.out, "stem_voice.wav"), voice_g)
write_wav(os.path.join(a.out, "stem_music.wav"), music_g)
write_wav(os.path.join(a.out, "stem_sfx.wav"), sfx_g)
rep = [f"# Soundtrack report", "", f"- duration {a.duration:.3f} s = {N} samples at {SR} Hz, stereo 24-bit",
       f"- voice {'%.1f LUFS (gain only)' % LV if has_voice else 'none'}; music mood **{MOOD}**, {BPM:g} bpm, key {KEY}, "
       f"{a.music_db:+.0f} LU vs voice, duck {a.duck_db:+.0f} dB under words; SFX peaks {a.sfx_db:+.0f} dB vs voice",
       f"- master: integrated {integrated(y):.2f} LUFS (target {a.lufs}), true peak {true_peak(y):.2f} dBTP (ceiling {a.ceiling})",
       "", "| t (s) | cue | gain dB |", "|---|---|---|"] + [f"| {t:.2f} | {k} | {gd:+.1f} |" for t, k, gd in log]
open(os.path.join(a.out, "cues.md"), "w").write("\n".join(rep) + "\n")
print("\n".join(rep))
