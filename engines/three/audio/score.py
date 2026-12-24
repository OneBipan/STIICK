#!/usr/bin/env python3
"""Soundtrack for a kit short: an original march-band score + synthesized SFX + the voice, mixed the way the bridge
short was (mromidev/claude-animated-shorts templates/audio/mix.py): music ducked -3 dB under the words, music about
10 LU and SFX events about 12-20 LU under the voice ("music +3 dB, SFX -6 dB, voice unchanged"), master to -15 LUFS
with a 4x-oversampled look-ahead limiter at -1.2 dBTP. Every instrument and sound generator is upstream's own
(instruments.py, sfx_gen.py, dsp.py, fetched at the pinned commit); only the notes and the cue list come from the
project file, so every short gets its own score.

  python engines/three/audio/score.py build/story.json build/voice --up upstream-c3/src/templates/audio --out build/audio
"""
import argparse, json, math, os, subprocess, sys
import numpy as np
from scipy import ndimage, signal

ap = argparse.ArgumentParser()
ap.add_argument("story"); ap.add_argument("voice_dir")
ap.add_argument("--up", required=True); ap.add_argument("--out", default="build/audio")
a = ap.parse_args()
sys.path.insert(0, a.up)
from dsp import (SR, ns, rng, dbg, pan, st, place, fades, lp, hp, bp, colored, smooth_noise, make_ir, convolve_st, integrated, momentary, momentary_max, lra,
                 true_peak, read_wav, write_wav, short_term)
import instruments as I
import sfx_gen as G

S = json.load(open(a.story))
FPS, TOTAL = S["fps"], S["total"]
DUR = TOTAL / FPS
N = ns(DUR)
M = S.get("music", {}) or {}
TARGET_LUFS = float(M.get("lufs", -15.0)); CEIL = -1.2; DUCK = float(M.get("duck", -3.0))
COMP = M.get("compress")            # {"ratio", "above_db", "attack", "release"}: bus glue compressor before the limiter
WIDTH = float(M.get("width", 1.0))   # stereo width of music + sfx (1 = as made, 0 = mono); the voice is always centred
MUSIC_LU = float(M.get("level", -10.0)); SFX_DB = -6.0
R0 = rng(int(M.get("seed", 1173)))
rr = lambda: rng(int(R0.integers(1 << 30)))
LOG = []
log = lambda *x: (print(*x), LOG.append(" ".join(str(v) for v in x)))

# ---------------- voice ----------------
vx, sr = read_wav(os.path.join(a.voice_dir, "voice.wav")); assert sr == SR, sr
v = np.zeros(N); vm = vx.mean(0); v[: min(N, len(vm))] = vm[:N]; V = st(v)
v_ref = integrated(V)
words = json.load(open(os.path.join(a.voice_dir, "words.json")))
log(f"voice {v_ref:.2f} LUFS, TP {true_peak(V):.2f} dBTP, {len(words)} words")

# ---------------- score ----------------
Q = 60.0 / float(M.get("bpm", 120))            # quarter note
BAR = 4 * Q
KEY = int(M.get("key", 58))                     # MIDI of the tonic (58 = Bb3)
F = I.m2f
# chords as (bass roots for beats 1/3, after-beat triad), relative to the tonic
CH = {"I": ([0, -5], [4, 7, 12]), "IV": ([5, 0], [9, 12, 17]), "V": ([7, 2], [11, 14, 19]), "V7": ([7, 2], [10, 14, 17]),
      "vi": ([9, 4], [12, 16, 21]), "ii": ([2, -3], [5, 9, 14])}
PROG = {"march": ["I", "I", "IV", "I", "V7", "V7", "I", "I"], "light": ["I", "vi", "IV", "V", "I", "vi", "ii", "V7"],
        "tension": ["V7"] * 8, "calm": ["I", "IV", "vi", "V", "I", "IV", "V", "I"], "hook": ["I", "V7", "I", "V7", "IV", "I", "V7", "I"]}
# an original 8-bar tune per short (seeded): stepwise on the scale, phrase ends on chord tones, long notes at bar 4 and 8
SCALE = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]
def tune(seed):
    r = rng(seed); out = []; deg = 4
    for bar in range(8):
        chord = PROG["march"][bar]
        rhythm = [[2, 1, 1], [1, 1, 2], [1, 1, 1, 1], [3, 1]][r.integers(4)] if bar not in (3, 7) else [3, 1] if bar == 3 else [4]
        beat = 0
        for k, d in enumerate(rhythm):
            if k == 0 or bar == 7:
                tones = [SCALE.index(x) for x in [c % 12 for c in CH[chord][1]] + [CH[chord][1][0]] if x in SCALE]
                deg = min(tones, key=lambda tdeg: abs(tdeg - deg)) if tones else deg
            else:
                deg = int(np.clip(deg + r.choice([-1, 1, 1, -2, 2]), 0, len(SCALE) - 1))
            out.append((bar, beat, d, SCALE[deg]))
            beat += d
    return out
THEME = tune(int(M.get("seed", 1173)))

class Band:
    def __init__(self): self.tr, self.send = {}, {}
    def add(self, name, x, t, p=0.0, g=1.0, send=0.15):
        if name not in self.tr: self.tr[name] = np.zeros((2, N)); self.send[name] = send
        place(self.tr[name], pan(x, p) if np.ndim(x) == 1 else x, t, g)
B = Band()
def oompah(t_bar, chord, vel=0.6, pah=True):
    roots, triad = CH[chord]
    for beat in range(4):
        t = t_bar + beat * Q
        m = KEY - 24 + roots[0 if beat in (0, 1) else 1]
        if beat in (0, 2): B.add("tuba", I.brass(F(m), 0.3, vel, rr(), "tuba"), t, -0.1)
        if pah:
            for k, x in enumerate(triad):
                B.add("pah", I.brass(F(KEY - 12 + x), 0.15, vel * 0.66, rr(), "horn", scoop=-12), t + Q / 2 + 0.004 * k, 0.32 - 0.12 * k)
SN = {"march": [3, 0, 1, 1, 2, 0, 1, 0, 3, 0, 1, 1, 2, 0, 1, 0], "light": [1, 0, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 2, 0, 1, 1]}
def snare_bar(t_bar, pat, vel):
    for s, k in enumerate(SN[pat]):
        if k: B.add("snare", I.snare(vel * [0, 0.45, 0.7, 1.0][k], rr()), t_bar + s * Q / 4, 0.05)
def melody(t_bar0, bar, name, fn, vel, transpose=12, p=0.15):
    for (b, beat, d, deg) in THEME:
        if b != bar: continue
        t, f = t_bar0 + beat * Q, F(KEY + transpose + deg)
        x = I.glock(f, vel, rr()) if fn == "glock" else I.musicbox(f, vel, rr()) if fn == "musicbox" else I.pluck(f, vel, rr()) if fn == "pluck" else I.fife(f, d * Q * 0.92, vel, rr())
        B.add(name, x, t, p)

# ---------------- house style arranger (style H): an arrangement chosen per story ----------------
# A preset (picked from project.json "music.preset", else the story's "mood", else words of the story itself) sets
# tempo, key, mode, progression and the instrument palette (lead / second lead / bass / comp / percussion) and the
# default ambience; "music" can override any of them, and its "sections" give a feel per part of the story:
#   intro (sparse), calm, groove, sneaky (bass + percussion + light lead), tension (dominant pedal, timpani, snare
#   roll rising), payoff (full + cymbal), stop. Every instrument is upstream's (instruments.py).
PRESETS = {
    "cozy-winter":   dict(bpm=84, key=63, mode="major", prog=["I", "vi", "IV", "V", "I", "IV", "ii", "V7"], lead="musicbox", lead2="vibes",
                          bass="pluck", comp="pad", perc="brush", ambience="winter-wind", feel="calm", level=-11.0),
    "sunny-morning": dict(bpm=104, key=65, mode="major", prog=["I", "IV", "I", "V", "I", "IV", "V7", "I"], lead="fife", lead2="glock",
                          bass="pluck", comp="arp", perc="light", ambience="birds-breeze", feel="groove", level=-10.0),
    "playful":       dict(bpm=124, key=60, mode="major", prog=["I", "vi", "IV", "V", "I", "vi", "ii", "V7"], lead="pluck", lead2="glock",
                          bass="tuba", comp="pah", perc="light", ambience="birds-breeze", feel="groove", level=-10.0),
    "heroic":        dict(bpm=116, key=58, mode="major", prog=["I", "I", "IV", "I", "V7", "V7", "I", "I"], lead="fife", lead2="glock",
                          bass="tuba", comp="pah", perc="march", ambience="breeze", feel="groove", level=-10.0),
    "mysterious":    dict(bpm=76, key=57, mode="minor", prog=["i", "VI", "iv", "V7", "i", "III", "iv", "V7"], lead="vibes", lead2="musicbox",
                          bass="pluck", comp="pad", perc="none", ambience="night-crickets", feel="calm", level=-11.0),
    "tense":         dict(bpm=132, key=62, mode="minor", prog=["i", "i", "VI", "V7", "i", "iv", "V7", "V7"], lead="pluck", lead2="vibes",
                          bass="tuba", comp="pad", perc="light", ambience="wind", feel="sneaky", level=-10.0),
    "melancholy":    dict(bpm=70, key=62, mode="minor", prog=["i", "VI", "III", "VII", "i", "iv", "V7", "i"], lead="musicbox", lead2="vibes",
                          bass="pluck", comp="pad", perc="none", ambience="breeze", feel="calm", level=-11.0),
    "city":          dict(bpm=112, key=67, mode="major", prog=["I", "V", "vi", "IV", "I", "V", "IV", "V7"], lead="vibes", lead2="pluck",
                          bass="pluck", comp="arp", perc="brush", ambience="city", feel="groove", level=-10.0),
}
MOOD_WORDS = {
    "cozy-winter": ["cozy", "cosy", "snow", "winter", "cold", "warm", "blanket", "frost", "chimney", "christmas"],
    "sunny-morning": ["morning", "dawn", "sunny", "quiet", "walk", "spring", "meadow", "stroll", "fresh"],
    "playful": ["silly", "funny", "playful", "joke", "prank", "goofy", "comedy", "ridiculous"],
    "heroic": ["hero", "heroic", "march", "brave", "army", "victory", "parade", "triumph", "band"],
    "mysterious": ["mystery", "mysterious", "secret", "strange", "cave", "ghost", "night", "dark"],
    "tense": ["danger", "chase", "escape", "storm", "avalanche", "panic", "race", "tense"],
    "melancholy": ["sad", "lonely", "loss", "rain", "goodbye", "miss", "melancholy"],
    "city": ["city", "street", "traffic", "office", "town", "subway", "downtown"],
}
FEEL_ALIAS = {"march": "groove", "light": "groove", "hook": "payoff", "finale": "payoff", "sting": "payoff"}
CH.update({"i": ([0, -5], [3, 7, 12]), "iv": ([5, 0], [8, 12, 17]), "v": ([7, 2], [10, 14, 19]), "VI": ([8, 3], [12, 15, 20]),
           "III": ([3, -2], [7, 10, 15]), "VII": ([10, 5], [14, 17, 22])})


def pick_preset():
    name = M.get("preset")
    if name in PRESETS:
        return name, "music.preset"
    mood = S.get("mood")
    mood = mood if isinstance(mood, str) else ""
    if mood.strip().lower() in PRESETS:
        return mood.strip().lower(), "mood"
    import re as _re
    def score(text):
        ws = _re.findall(r"[a-z]+", text.lower())
        return {k: sum(ws.count(w) for w in v) for k, v in MOOD_WORDS.items()}
    a, b = score(mood), score(S.get("story_text", ""))
    tot = {k: 3 * a[k] + b[k] for k in PRESETS}
    best = max(tot, key=lambda k: (tot[k], -list(PRESETS).index(k)))
    if tot[best] == 0:
        return "playful", "default (no mood words found)"
    return best, ("mood words" if a[best] else "story words") + f" ({tot[best]})"


def house_score():
    global KEY, THEME
    name, why = pick_preset()
    pr = dict(PRESETS[name]); pr.update({k: M[k] for k in ("bpm", "key", "mode", "prog", "level") if k in M})
    pr.update(M.get("palette", {}))
    KEY = int(pr["key"]); minor = pr["mode"] == "minor"
    scale = [0, 2, 3, 5, 7, 8, 10, 12, 14, 15] if minor else [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]
    prog = pr["prog"]
    seed = int(M.get("seed", 1173))
    # an original 8-bar tune on the preset's scale and progression (seeded per story)
    r = rng(seed); theme = []; deg = 4
    for bar in range(8):
        chord = prog[bar % len(prog)]
        rhythm = [[2, 1, 1], [1, 1, 2], [1, 1, 1, 1], [3, 1], [2, 2]][r.integers(5)] if bar not in (3, 7) else [3, 1] if bar == 3 else [4]
        beat = 0
        for k, d in enumerate(rhythm):
            if k == 0 or bar == 7:
                tones = [scale.index(x % 12) for x in CH[chord][1] if x % 12 in scale]
                deg = min(tones, key=lambda tdeg: abs(tdeg - deg)) if tones else deg
            else:
                deg = int(np.clip(deg + r.choice([-1, 1, 1, -2, 2]), 0, len(scale) - 1))
            theme.append((bar, beat, d, scale[deg]))
            beat += d
    THEME = theme
    raw = M.get("sections")
    if raw:
        secs = [dict(t=float(x["t"]), feel=FEEL_ALIAS.get(x.get("feel", x.get("mood", pr["feel"])), x.get("feel", x.get("mood", pr["feel"]))),
                     bpm=float(x.get("bpm", pr["bpm"]))) for x in raw]
    else:                                   # derived: the preset's feel, tension into the first impact, payoff on it
        secs = [dict(t=0.0, feel=pr["feel"], bpm=float(pr["bpm"]))]
        ks = sorted(k[0] for k in S.get("kicks", []))
        if ks and ks[0] > 2.5:
            secs += [dict(t=max(1.5, ks[0] - 1.8), feel="tension", bpm=float(pr["bpm"])), dict(t=ks[0], feel="payoff", bpm=float(pr["bpm"]))]
            M.setdefault("hits", []).append(dict(kind="sting", t=ks[0]))
    secs = sorted(secs, key=lambda x: x["t"])
    def note(inst, f, vel, dur, rr_):
        if inst == "fife": return I.fife(f, dur * 0.92, vel, rr_)
        if inst == "glock": return I.glock(f, vel, rr_)
        if inst == "musicbox": return I.musicbox(f, vel, rr_)
        if inst == "vibes": return I.vibes(f, vel, rr_, dur=max(0.8, dur * 1.6))
        if inst == "horn": return I.brass(f, dur * 0.9, vel, rr_, "horn", scoop=-12)
        return I.pluck(f, vel, rr_)
    for i, sec in enumerate(secs):
        t0, t1, feel = max(0.0, sec["t"]), (secs[i + 1]["t"] if i + 1 < len(secs) else DUR), sec["feel"]
        q = 60.0 / sec["bpm"]; bar_len = 4 * q
        nb = max(0, int(math.floor((t1 - t0) / bar_len + 1e-6)))
        for k in range(nb + 1):
            tb = t0 + k * bar_len
            if tb >= t1 - 0.05 or feel == "stop": break
            bar = k % 8; chord = prog[bar % len(prog)]; roots, triad = CH[chord]
            left = min(bar_len, t1 - tb)
            full = feel in ("groove", "payoff"); vel = 0.62 if feel == "payoff" else 0.55 if full else 0.45
            if feel == "tension":
                root5 = 7
                B.add("bass", I.brass(F(KEY - 24 + root5), left * 0.95, 0.5, rr(), "soft"), tb, -0.1)
                for beat in range(4):
                    if beat * q < left: B.add("timpani", I.timpani(F(KEY - 24 + root5), 0.35 + 0.08 * (k % 4) + 0.1 * (beat == 0), rr()), tb + beat * q, 0.0)
                for (ts, vv) in I.snare_roll(tb, tb + left, min(0.8, 0.15 + 0.1 * k), min(0.9, 0.3 + 0.1 * k), rr(), 18.0):
                    B.add("snare", I.snare(vv, rr(), 0.16, 1.0, 0.8, True), ts, 0.05)
                B.add("pad", I.pad([F(KEY - 12 + x) for x in CH["V7"][1]], left * 1.02, 0.4, rr()), tb, 0.0)
                continue
            # bass
            if feel != "intro":
                for beat, ri in ((0, 0), (2, 1)) if feel != "sneaky" else ((0, 0), (1, 0), (2, 1), (3, 1)):
                    if beat * q >= left: continue
                    m = KEY - 24 + roots[ri]
                    if pr["bass"] == "tuba": B.add("bass", I.brass(F(m), 0.3, vel, rr(), "tuba"), tb + beat * q, -0.1)
                    elif pr["bass"] == "timpani": B.add("bass", I.timpani(F(m), vel * 0.7, rr()), tb + beat * q, -0.1)
                    else: B.add("bass", I.pluck(F(m + 12), vel, rr(), dur=1.2 if feel != "sneaky" else 0.4, bright=0.3), tb + beat * q, -0.1)
            # comp
            if feel != "sneaky":
                if pr["comp"] == "pad" or feel in ("intro", "calm"):
                    B.add("pad", I.pad([F(KEY - 12 + x) for x in triad], left * 1.02, 0.5 if full else 0.42, rr()), tb, 0.0)
                if pr["comp"] == "arp" and feel != "intro":
                    for e8 in range(8):
                        if e8 * q / 2 < left: B.add("arp", I.pluck(F(KEY + triad[[0, 1, 2, 1][e8 % 4]]), 0.4, rr(), dur=0.5), tb + e8 * q / 2, 0.25 * (-1) ** e8)
                if pr["comp"] == "pah" and full:
                    for beat in range(4):
                        for j, x in enumerate(triad):
                            if beat * q + q / 2 < left: B.add("pah", I.brass(F(KEY - 12 + x), 0.15, vel * 0.66, rr(), "horn", scoop=-12), tb + beat * q + q / 2 + 0.004 * j, 0.32 - 0.12 * j)
            # percussion
            perc = pr["perc"] if feel in ("groove", "payoff", "sneaky") else "brush" if pr["perc"] == "brush" and feel == "calm" else "none"
            if perc == "brush":
                for beat in range(4):
                    if beat * q < left: B.add("brush", I.brush(0.55 if beat % 2 else 0.3, rr(), swish=beat % 2 == 1), tb + beat * q, 0.1)
            elif perc in ("light", "march"):
                for s16, kk in enumerate(SN[perc]):
                    if kk and s16 * q / 4 < left: B.add("snare", I.snare(0.5 * [0, 0.45, 0.7, 1.0][kk], rr()), tb + s16 * q / 4, 0.05)
            if feel == "payoff" and bar == 0: B.add("cymbal", I.cymbal(0.6, rr()), tb, 0.2)
            # melody (and the second lead an octave up on full sections)
            if feel != "sneaky" or bar % 2 == 0:
                for (b, beat, d, dg) in THEME:
                    if b != bar or beat * q >= left: continue
                    B.add("lead", note(pr["lead"], F(KEY + 12 + dg), 0.6 if feel != "intro" else 0.45, d * q, rr()), tb + beat * q, 0.15)
                    if full: B.add("lead2", note(pr["lead2"], F(KEY + 24 + dg), 0.32, d * q, rr()), tb + beat * q, -0.25)
    for x in secs: x["mood"] = x["feel"]
    log(f"house score: preset {name} (chosen by {why}), {pr['bpm']} bpm, key {KEY} {pr['mode']}, lead {pr['lead']} / {pr['lead2']}, "
        f"bass {pr['bass']}, comp {pr['comp']}, perc {pr['perc']}, seed {seed}; sections " + ", ".join(f"{x['t']:.2f}s {x['feel']}" for x in secs))
    return secs, name, pr


HOUSE = bool(M.get("house"))
FEAT = dict(music=True, sfx=True, ambience=True, narration=True)
FEAT.update({k: bool(v) for k, v in (S.get("features") or {}).items() if k in FEAT})
log("features: " + ", ".join(f"{k} {'on' if v else 'off'}" for k, v in FEAT.items()))
PRESET, PR = None, {}
if HOUSE:
    # the project's SFX lift applies whether or not the score is on (it used to be set only inside the music branch, so
    # with music off every event cue stayed at the module default -6 dB and "sfx_db" was silently ignored)
    SFX_DB = float(S.get("sfx_db", 0.0))
    log(f"sfx: event cues {SFX_DB:+.1f} dB (project sfx_db)")
if HOUSE and not FEAT["music"]:
    # music switched off: no score at all (no silent track, no ducking, no stings), only the other stems
    secs = []
    M["hits"] = []
    log("music: off (project features / workflow input): no score, no ducking")
elif HOUSE:
    secs, PRESET, PR = house_score()
    MUSIC_LU = float(M.get("level", PR.get("level", -10.0)))
    SFX_DB = float(S.get("sfx_db", 0.0))
else:
    secs = sorted(M.get("sections", [{"t": 0, "mood": "march"}]), key=lambda s: s["t"])
    for i, s in enumerate(secs):
        t0, t1, mood = max(0.0, s["t"]), (secs[i + 1]["t"] if i + 1 < len(secs) else DUR), s["mood"]
        nb = max(0, int(math.floor((t1 - t0) / BAR + 1e-6)))
        for k in range(nb + 1):
            tb = t0 + k * BAR
            if tb >= t1 - 0.05: break
            bar = k % 8
            if mood in ("march", "hook", "finale"):
                oompah(tb, PROG["march"][bar], 0.62 if mood != "hook" else 0.55)
                snare_bar(tb, "march" if mood != "hook" else "light", 0.55)
                melody(tb, bar, "fife" if mood != "hook" else "glock", "fife" if mood != "hook" else "glock", 0.6)
                if mood == "finale" and bar == 0: B.add("cymbal", I.cymbal(0.6, rr()), tb, 0.2)
            elif mood == "light":
                oompah(tb, PROG["light"][bar], 0.45, pah=False)
                melody(tb, bar, "pluck", "pluck", 0.55, 12, -0.2); melody(tb, bar, "glock", "glock", 0.35, 24, 0.3)
                snare_bar(tb, "light", 0.3)
            elif mood == "tension":
                B.add("tuba", I.brass(F(KEY - 24 + 7), min(BAR, t1 - tb) * 0.95, 0.5, rr(), "soft"), tb, -0.1)
                for beat in range(4): B.add("timpani", I.timpani(F(KEY - 24 + 7), 0.35 + 0.1 * (k % 4) + 0.1 * (beat == 0), rr()), tb + beat * Q, 0.0)
                for (ts, vv) in I.snare_roll(tb, tb + min(BAR, t1 - tb), min(0.8, 0.15 + 0.1 * k), min(0.9, 0.3 + 0.1 * k), rr(), 18.0):
                    B.add("snare", I.snare(vv, rr(), 0.16, 1.0, 0.8, True), ts, 0.05)
            elif mood == "calm":
                roots, triad = CH[PROG["calm"][bar]]
                B.add("pad", I.pad([F(KEY - 12 + x) for x in triad], min(BAR, t1 - tb) * 1.02, 0.5, rr()), tb, 0.0)
                melody(tb, bar, "musicbox", "musicbox", 0.55, 12, 0.2)
            # "stop": nothing
for h in M.get("hits", []):
    kind, t = h.get("kind", "sting"), h["t"]
    if kind in ("sting", "stab"):
        for k, x in enumerate([0, 3, 7, 12] if PR.get("mode") == "minor" else [0, 4, 7, 12]): B.add("stab", I.brass(F(KEY - 12 + x), 0.3, 0.8, rr(), "stab"), t + 0.003 * k, 0.1 * k - 0.15)
        B.add("cymbal", I.cymbal(0.7, rr()), t, 0.2)
    elif kind == "cymbal": B.add("cymbal", I.cymbal(0.7, rr()), t, 0.2)
    elif kind == "timpani": B.add("timpani", I.timpani(F(KEY - 24), 0.9, rr()), t, 0.0)
    elif kind == "triangle": B.add("triangle", I.triangle(0.6, rr()), t, 0.3)
TGT = {"fife": -3.0, "glock": -6.0, "tuba": -2.5, "pah": -7.5, "snare": -5.5, "cymbal": -11.0, "stab": -3.0, "timpani": -5.0, "pad": -3.5,
       "musicbox": -1.5, "pluck": -4.0, "triangle": -15.0, "bass": -3.0, "arp": -7.0, "lead": -2.0, "lead2": -9.0, "brush": -9.0}
hall = make_ir(1.5, 7, pre=0.018, hf=1.4)
dry, wet = np.zeros((2, N)), np.zeros((2, N))
for k, x in B.tr.items():
    if not np.any(x): continue
    L = integrated(x); x = x * dbg(-20 + TGT.get(k, -6) - L) if np.isfinite(L) else x
    dry += x; wet += B.send[k] * x
music = hp(dry + 0.7 * convolve_st(wet.mean(0), hall), 30, 2) if np.any(dry) and FEAT["music"] else np.zeros((2, N))

# duck under the words (upstream duck_db), then the whole music bed to MUSIC_LU under the voice
def speech_spans(ws, merge=0.3):
    sp = []
    for w in ws:
        s, e = float(w["s"]), float(w["e"])
        if sp and s - sp[-1][1] < merge: sp[-1][1] = max(sp[-1][1], e)
        else: sp.append([s, e])
    return sp
def duck_db(spans, depth=DUCK, pre=0.08, post=0.12, att=0.07, rel=0.45):
    ctrl = 1000; nc = int(DUR * ctrl) + 2; va = np.zeros(nc)
    for s, e in spans: va[max(0, int((s - pre) * ctrl)): int((e + post) * ctrl)] = 1.0
    ka, kr = 1 - np.exp(-1 / (att * ctrl)), 1 - np.exp(-1 / (rel * ctrl)); env = np.zeros(nc); e = 0.0
    for i in range(nc):
        tg = va[i]; e += (tg - e) * (ka if tg > e else kr); env[i] = e
    return np.interp(np.arange(N) / SR, np.arange(nc) / ctrl, depth * env)
if np.any(music):
    music = music * dbg(duck_db(speech_spans(words)))[None, :]
    Lm = integrated(music)
    if np.isfinite(Lm): music = music * dbg(v_ref + MUSIC_LU - Lm)
    stops = [s["t"] for s in secs if s["mood"] == "stop"]
    music[:, ns(DUR - 0.4):] *= np.linspace(1, 0, N - ns(DUR - 0.4))[None, :]

# ---------------- SFX: cue list from the story ----------------
CUES = []  # (t, name, gen -> (x, anchor), level LU vs voice, kind, pan)
def cue(t, name, gen, level, kind="event", p=0.0): CUES.append((t, name, gen, level, kind, p))
fr = lambda f: f / FPS
def addm(*parts):
    """sum mono generator outputs of different lengths (a plain + fails on (14400,) + (57600,): the impact of the
    first style C renders was silently dropped by the cue loop's guard for exactly this reason)"""
    n = max(len(p) for p in parts); out = np.zeros(n)
    for p in parts: out[: len(p)] += p
    return out
# camera glides get a soft whoosh centred on the move (upstream: whoosh_cam), crossfades a longer one
for s in S["shots"]:
    for j, c in enumerate(s["cams"]):
        if j == 0 or c.get("cut"): continue
        d = c.get("dur", 24); tm = fr(c["f"] + d / 2)
        cue(tm, "whoosh_cam", (lambda r=rr(), d=d: (G.whoosh(max(0.35, d / FPS * 0.8), r, 0.08, 380, 2200, 0.8, 0.15, 0.2), 0.08)), -14)
    if s.get("xfade"):
        cue(fr(s["a"]), "whoosh_xfade", (lambda r=rr(): (G.whoosh(0.8, r, 0.32, 300, 1600, 0.9, 0.22, 0.1), 0.32)), -14)
if S.get("flash") is not None:
    cue(fr(S["flash"]), "flash", (lambda r=rr(): (G.whoosh(0.5, r, 0.12, 500, 4200, 0.9, 0.09, 0.4), 0.12)), -12)
for k in S.get("kicks", []):
    if S.get("kick_sound") == "none":
        continue
    if HOUSE:   # a soft heavy "flump" (body thump + a short low powder burst) instead of the wood crack
        cue(k[0], "impact", (lambda r=rr(), g=k[1]: (addm(G.push_thump(r) * 0.75, G.whoosh(0.45, r, 0.03, 180, 1400, 0.9, 0.3, 0.3) * 0.5 * g), 0.0)),
            float(S.get("kick_level", -4.0)) + 2 * (k[1] - 1))
    else:
        cue(k[0], "impact", (lambda r=rr(), g=k[1]: (addm(G.push_thump(r) * 0.6, G.wood_crack(r) * 0.35 * g), 0.0)), -9 + 2 * (k[1] - 1))
# actors' footsteps while they walk, hammer blows
def walk_steps(x0, z0, moves):
    out = []; x, z = x0, z0
    for m in moves or []:
        L = math.hypot(m["to"][0] - x, m["to"][1] - z); step = 0.8 if m.get("mode") == "march" else 0.7; n = int(L / step)
        out += [m["t"] + (i + 0.5) * m["dur"] / max(1, n) for i in range(n)]; x, z = m["to"]
    return out
for act in S["cast"].get("actors", []):
    for t in walk_steps(act["x"], act["z"], act.get("moves")):
        cue(t, "step", (lambda r=rr(): (G.stroll_step(r, r.uniform(0.3, 1.0)), 0.0)), -24, p=float(np.clip(act["x"] / 20, -0.6, 0.6)))
    for th in act.get("hits", []):
        cue(th - 0.09, "hammer_swish", (lambda r=rr(): (G.whoosh(0.18, r, 0.08, 600, 2500, 0.6, 0.04, 0.2), 0.08)), -22)
        cue(th, "hammer", (lambda r=rr(): (G.hammer_hit(r, 1.0), 0.0)), -10)
for g in S["cast"].get("groups", []):
    if not g.get("march", True): continue
    for m in g.get("moves", []):
        n = int(m["dur"] * 2)
        for i in range(n): cue(m["t"] + i * 0.5, "stomp", (lambda r=rr(), i=i: (G.column_stomp(r, 0.8, i % 2, boots=g["rows"] * g["files"], width=0.6, boom_gain=0.5)[0], 0.0)), -16)
for c in S["cast"].get("crowds", []):
    for (t0, t1) in c.get("cheer", []):
        d = max(0.6, t1 - t0)
        def cheer(r=rr(), d=d, n=c["count"]):
            out = G.applause(d, r, min(40, 2 * n)) * 0.6
            for k in range(min(8, n)):
                h = G.hurrah(r, r.uniform(110, 230), r.uniform(1.0, 1.18)); place(out, pan(h, r.uniform(-0.6, 0.6)), r.uniform(0, max(0.05, d - 0.8)), 0.5)
            return fades(out, 0.05, 0.3), 0.0
        cue(t0, "cheer", cheer, -13)
FXS = {"burst": lambda r: addm(G.clink(r, None, 0.12) * 0.7, G.push_thump(r) * 0.4), "splash": lambda r: G.splash_big(r), "puff": lambda r: G.push_thump(r),
       "ring": lambda r: G.bubbles(0.6, r, 18)}
for e in S.get("fx", []):
    if e["kind"] in FXS and not e.get("loop"): cue(e["t"], "fx_" + e["kind"], (lambda r=rr(), k=e["kind"]: (FXS[k](r), 0.0)), -14)
    if e["kind"] == "creak":
        d = (e.get("until") or e["t"] + e.get("dur", 1.0)) - e["t"]
        cue(e["t"], "creak", (lambda r=rr(), d=d: (fades(G.creak(max(0.4, d), r), 0.05, 0.2), 0.0)), -16)
# explicit cues from the project file
GEN = {
    "whoosh": lambda r, d: G.whoosh(d or 0.5, r, 0.12, 400, 2600, 0.9, 0.12, 0.2), "thud": lambda r, d: G.push_thump(r), "hammer": lambda r, d: G.hammer_hit(r, 1.0),
    "creak": lambda r, d: G.creak(d or 0.8, r), "crack": lambda r, d: G.wood_crack(r), "snap": lambda r, d: G.bolt_snap(r), "splash": lambda r, d: G.splash_big(r),
    "bubbles": lambda r, d: G.bubbles(d or 0.8, r, 18), "applause": lambda r, d: G.applause(d or 2.0, r, 30), "oof": lambda r, d: G.oof(r),
    "whoa": lambda r, d: G.whoa(r), "step": lambda r, d: G.stroll_step(r, 0.7), "squeak": lambda r, d: G.swing_squeak(r, 1.0, True),
    "rattle": lambda r, d: G.rattle(d or 0.6, r), "clink": lambda r, d: G.clink(r), "groan": lambda r, d: G.chain_groan(d or 1.5, r),
    "tear": lambda r, d: G.timber_tear(r, d or 0.8), "stomp": lambda r, d: G.column_stomp(r, 1.0, 0)[0], "boot": lambda r, d: G.boot(r, 1.0),
    "cheer": lambda r, d: G.hurrah(r, r.uniform(120, 200), 1.05), "flutter": lambda r, d: G.flag_flutter(d or 2.0, r),
}
# kitchen / household foley (house style): short, dry, each with its attack at the start so its onset can be put on
# the action's frame
def _glass_tinks(r, n, d, lo=3200, hi=6800, gain=0.5):
    out = np.zeros(ns(d + 0.2))
    for j in range(n):
        G._place_mono(out, G.clink(r, r.uniform(lo, hi), 0.09, 1.2) * gain * r.uniform(0.5, 1.0), r.uniform(0.0, d))
    return out
def _pour(r, d):
    n = ns(d); t = np.arange(n) / SR
    env = np.clip(t / 0.06, 0, 1) * np.clip((d - t) / 0.15, 0, 1)
    trickle = bp(colored(n, r, 0.6), 500, 3800, 1) * (0.6 + 0.4 * smooth_noise(n, r, 6.0)) * env * 0.5
    return trickle + G.bubbles(d, r, 140, 500, 2600, (0.004, 0.018), env) * 0.9
def _hiss(r, d):
    n = ns(d); t = np.arange(n) / SR
    env = np.clip(t / 0.08, 0, 1) * np.exp(-t / max(0.2, d * 0.6))
    return hp(colored(n, r, 0.0), 2800, 2) * env * 0.35
def _drip(r, d=None):
    t = np.arange(ns(0.09)) / SR; f = r.uniform(700, 1100)
    return np.exp(-t / 0.018) * np.sin(2 * np.pi * np.cumsum(f * (1 + 1.6 * t / 0.09)) / SR) * 0.8 + hp(r.standard_normal(len(t)), 4000) * np.exp(-t / 0.001) * 0.3
def _spill(r, d):
    n = ns(d); t = np.arange(n) / SR
    env = np.clip(t / 0.02, 0, 1) * np.exp(-t / max(0.15, d * 0.45))
    slosh = bp(colored(n, r, 0.5), 250, 2600, 1) * env * 0.9
    return slosh + G.bubbles(d, r, 300 * env + 10, 300, 2200, (0.005, 0.02), env) * 0.8
def _crack(r):
    snap = G.bolt_snap(r) * 0.8
    return addm(snap, _glass_tinks(r, 7, 0.28, gain=0.6), hp(r.standard_normal(ns(0.05)), 2500) * np.exp(-np.arange(ns(0.05)) / SR / 0.006) * 0.8)
def _laugh(r, d=None):
    out = np.zeros(ns(0.9))
    for j in range(4):
        y = G.oof(r, "oh", base=r.uniform(230, 270), scale=1.25) * (0.9 - 0.15 * j)
        G._place_mono(out, y[: ns(0.12)] * np.hanning(min(len(y), ns(0.12))), 0.17 * j)
    return out
def _kettle(r, d=None, set_down=False):
    y = G.clink(r, r.uniform(700, 1100), 0.16, 0.6) * 0.5
    return addm(y, G.push_thump(r) * (0.55 if set_down else 0.25))
def _step(r, d=None):
    return G.stroll_step(r, 0.3) * 0.8
GEN.update({"clink_glass": lambda r, d: G.clink(r, r.uniform(2400, 3200), 0.22, 1.0), "spoon_set": lambda r, d: G.clink(r, r.uniform(1500, 2000), 0.12, 0.7) * 0.8,
            "pour": lambda r, d: _pour(r, d or 1.0), "hiss": lambda r, d: _hiss(r, d or 1.2), "drip": _drip, "spill": lambda r, d: _spill(r, d or 1.0),
            "glass_crack": lambda r, d: _crack(r), "shard": lambda r, d: _glass_tinks(r, 2, 0.05, 4000, 7000, 0.7), "laugh": _laugh,
            "gasp": lambda r, d: G.whoa(r, base=r.uniform(220, 260), dur=0.35), "kettle_lift": lambda r, d: _kettle(r), "kettle_set": lambda r, d: _kettle(r, set_down=True),
            "glass_set": lambda r, d: addm(G.clink(r, r.uniform(1800, 2400), 0.1, 0.5) * 0.5, G.push_thump(r) * 0.2), "kitchen_step": _step,
            "chair": lambda r, d: G.creak(d or 0.5, r) * 0.6, "cupboard": lambda r, d: addm(G.creak(0.35, r) * 0.4, G.push_thump(r) * 0.3)})
# recorded CC0 foley (engines/three/audio/sfx_lib.py, packs pinned in locks/sfx.json, fetched at run time): these kinds
# replace the synthesized ones of the same name; each is layered contact + body + tail with per-hit pitch / volume jitter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_lib  # noqa: E402
for _k in sfx_lib.kinds():
    GEN[_k] = (lambda r, d, _k=_k: sfx_lib.render(_k, r, SR, d))
def onset(x, frac=0.25):
    """index of a sound's attack: the first sample at frac of its peak (mono sum)"""
    y = np.abs(np.asarray(x, float)); y = y.mean(0) if y.ndim == 2 else y
    if not np.any(y): return 0
    return int(np.argmax(y >= frac * y.max()))
SYNC = []
for e in S.get("sfx", []):
    k = e["kind"]
    if k in ("birds", "breeze", "water"): continue
    if k not in GEN: log(f"unknown sfx kind {k}"); raise SystemExit(f"house style: unknown sfx kind {k!r}") if HOUSE else None; continue
    al = e.get("align") == "onset"
    def g(r=rr(), k=k, d=e.get("dur"), al=al, e=e):
        x = np.asarray(GEN[k](r, d), float)
        a = onset(x) / SR if al else 0.0
        if al: SYNC.append(dict(action=e.get("action"), kind=k, t=round(float(e["t"]), 4), at=round(float(e.get("at", e["t"])), 4), onset_in_clip_s=round(a, 4)))
        return x, a
    cue(e["t"], k, g, float(e.get("level", -12)), p=float(e.get("pan", 0)))
# ambience beds: day = breeze + sparrows, golden = soft breeze + blackbird; water beds where asked
def bed(t0, t1, light, seed):
    def g():
        r = rng(seed); d = t1 - t0
        x = G.breeze(d, r, 1.0 if light == "day" else 0.7, 0.15, 850 if light == "day" else 650)
        x = st(x) if np.ndim(x) == 1 else x
        kind = "sparrow" if light == "day" else "blackbird"
        x = x + pan(G.bird_chirps(d, r, 0.45 if light == "day" else 0.3, kind) * 0.08, 0.5) + pan(G.bird_chirps(d, r, 0.3, kind) * 0.05, -0.6)
        return fades(x, 0.3, 0.4), 0.0
    return g
# house style: an ambience chosen per story (project.json "ambience": a preset name, or [{t | word, kind}] sections),
# else the music preset's own; beds of upstream's generators (breeze, bird_chirps, crickets, babble, water_bed, whoosh)
def amb_bed(kind, t0, t1, seed):
    def g():
        r = rng(seed); d = max(0.5, t1 - t0); n = ns(d)
        if kind in ("birds-breeze", "forest-dawn", "breeze"):
            x = G.breeze(d, r, 1.0 if kind != "forest-dawn" else 0.8, 0.15, 850)
            if kind == "birds-breeze":
                x = x + pan(G.bird_chirps(d, r, 0.5, "sparrow") * 0.09, 0.5) + pan(G.bird_chirps(d, r, 0.3, "sparrow") * 0.06, -0.6)
            elif kind == "forest-dawn":
                x = x + pan(G.bird_chirps(d, r, 0.35, "blackbird") * 0.1, -0.4) + pan(G.bird_chirps(d, r, 0.25, "sparrow") * 0.05, 0.6)
        elif kind in ("winter-wind", "wind"):
            x = G.breeze(d, r, 1.3 if kind == "wind" else 1.1, 0.35, 520)
            howl = bp(colored(n, r, 0.5), 650, 1500, 1) * (0.5 + 0.5 * smooth_noise(n, r, 0.25)) ** 2
            x = x + st(howl * (0.45 if kind == "wind" else 0.3))
        elif kind == "night-crickets":
            x = G.breeze(d, r, 0.5, 0.1, 600) + pan(G.crickets(d, r, 4) * 0.05, 0.3) + pan(G.crickets(d, r, 2) * 0.03, -0.5)
        elif kind == "city":
            x = st(lp(colored(n, r, 1.0), 260, 2) * 1.4)
            for k in range(3):
                x = x + pan(lp(G.babble(d, r, r.uniform(110, 220), r.uniform(0.9, 1.15)), 2400) * 0.12, r.uniform(-0.7, 0.7))
            tm = r.uniform(0.3, 2.0)
            while tm < d - 1.0:
                place(x, pan(G.whoosh(2.2, r, 0.5, 150, 900, 0.9, 0.5, 0.05) * 0.5, r.uniform(-0.8, 0.8)), tm)
                tm += r.uniform(2.5, 5.0)
        elif kind == "water":
            x = G.water_bed(d, r, 0.8, 0.8)
        elif kind in ("room", "kitchen"):
            x = st(lp(colored(n, r, 1.2), 500, 2) * 0.8)
            if kind == "kitchen":
                tm = 0.5
                while tm < d - 0.1:
                    place(x, pan(G.clink(r, 2600, 0.03, 0.3) * 0.05, 0.4), tm); tm += 1.0
        else:
            return np.zeros((2, n)), 0.0
        x = st(x) if np.ndim(x) == 1 else x
        return fades(x, 0.3, 0.4), 0.0
    return g
if HOUSE and not FEAT["ambience"]:
    log("ambience: off (project features / workflow input)")
elif HOUSE:
    A = S.get("ambience")
    if A is None or A == "":
        A = [dict(t=0.0, kind=PR.get("ambience", "breeze"))]
    elif isinstance(A, str):
        A = [dict(t=0.0, kind=A)]
    A = sorted(A, key=lambda x: float(x["t"]))
    AMB_LU = float(S.get("ambience_level", M.get("ambience_level", -25.0)))
    for i, x in enumerate(A):
        t0 = max(0.0, float(x["t"])); t1 = float(A[i + 1]["t"]) + 0.4 if i + 1 < len(A) else DUR
        if x["kind"] != "none":
            cue(t0, "amb_" + x["kind"], amb_bed(x["kind"], t0, t1, 40 + i), float(x.get("level", AMB_LU)), "bed")
    log("ambience: " + ", ".join(f"{float(x['t']):.2f}s {x['kind']}" for x in A))
else:
    for i, s in enumerate(S["shots"]):
        t0, t1 = fr(s["a"]), fr(s["b"])
        cue(t0, "amb_" + s["light"], bed(t0, t1, s["light"], 40 + i), -30, "bed")
for e in S.get("sfx", []):
    if e["kind"] == "water":
        d = (e.get("until") or DUR) - e["t"]
        cue(e["t"], "water", (lambda r=rr(), d=d: (fades(G.water_bed(d, r, 0.8, 0.8), 0.3, 0.4), 0.0)), float(e.get("level", -24)), "bed")
sfx = np.zeros((2, N)); send = np.zeros(N); rows = []
if not FEAT["sfx"]:
    n0 = len(CUES); CUES = [c for c in CUES if c[4] == "bed"]; log(f"sfx: off (project features / workflow input): {n0 - len(CUES)} cues dropped")
for (t, name, gen, level, kind, p) in sorted(CUES, key=lambda c: c[0]):
    n_sync = len(SYNC)
    try:
        x, anchor = gen()
    except Exception as ex:  # one bad generator never sinks the mix
        log(f"cue {name} at {t:.2f} failed: {ex}")
        if HOUSE: raise SystemExit(f"house style: sound cue {name} at {t:.2f} s failed: {ex}")   # never drop a sound silently
        continue
    x = np.asarray(x, float); x = pan(x, p) if x.ndim == 1 else x
    applied = level + (SFX_DB if kind == "event" else 0.0)
    cur = momentary_max(x) if kind == "event" else integrated(x)
    if np.isfinite(cur): x = x * dbg(v_ref + applied - cur)
    place(sfx, x, t - anchor)
    G._place_mono(send, 0.12 * x.mean(0), t - anchor)
    if len(SYNC) > n_sync:      # measured: the sample where this sound's attack now sits in the sfx stem
        SYNC[-1]["landed_s"] = (ns(t - anchor) + onset(x)) / SR
    rows.append((round(t, 2), name, applied, kind))
sfx += 0.55 * convolve_st(send, make_ir(1.1, 77, pre=0.01, hf=1.6, early=[(0.09, 0.45, -0.5), (0.14, 0.3, 0.6)]))
sfx = hp(sfx, 25, 2)

# ---------------- master (upstream limiter) ----------------
def limiter(x, ceil_db=CEIL, look=0.003, rel=0.08):
    c = dbg(ceil_db); n = x.shape[1]
    up = np.abs(signal.resample_poly(x, 4, 1, axis=-1)).max(0)
    pk = np.pad(up, (0, max(0, 4 * n - len(up))))[: 4 * n].reshape(n, 4).max(1)
    gr = np.minimum(1.0, c / np.maximum(pk, 1e-12)); La = max(1, ns(look))
    g1 = ndimage.minimum_filter1d(gr, 2 * La + 1, mode="nearest"); g2 = g1.copy(); idx = np.flatnonzero(g1 < 1.0)
    if len(idx):
        kr = 1 - np.exp(-1 / (rel * SR)); gap = ns(rel * 8); brk = np.flatnonzero(np.diff(idx) > gap)
        for a0, b0 in zip(np.concatenate([[idx[0]], idx[brk + 1]]), np.concatenate([idx[brk], [idx[-1]]])):
            e = min(n, b0 + gap); seg = g1[a0:e]; o = np.empty(len(seg)); g = 1.0
            for k in range(len(seg)): g = min(seg[k], g + (1 - g) * kr); o[k] = g
            g2[a0:e] = o
    g3 = np.minimum(ndimage.uniform_filter1d(g2, 2 * La + 1, mode="nearest"), 1.0)
    return x * g3[None, :], g3
def narrow(x, w):
    """mid/side width: w=1 unchanged, w=0 mono (TOI's near-mono mix: side about 24 dB under mid)"""
    if w >= 0.999 or not np.any(x): return x
    mid, side = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2 * w
    return np.stack([mid + side, mid - side])
def glue(x, ratio=3.0, above=2.0, att=0.012, rel=0.25):
    """RMS bus compressor (30 ms detector) above the mix's own integrated loudness + `above` dB: evens the narration,
    music and hits into TOI's tight range (LRA ~4)"""
    L0 = integrated(x)
    if not np.isfinite(L0): return x, 0.0
    m = (x[0] + x[1]) / 2
    ctrl = 1000; hop = SR // ctrl
    n = len(m) // hop
    e = ndimage.uniform_filter1d(m[: n * hop] ** 2, int(0.03 * SR), mode="nearest")[::hop][:n]
    lev = 10 * np.log10(np.maximum(e, 1e-12)) + 3.0 - 0.691
    thr = L0 + above
    tgt = np.minimum(0.0, (thr - lev) * (1 - 1 / ratio))
    ka, kr = 1 - np.exp(-1 / (att * ctrl)), 1 - np.exp(-1 / (rel * ctrl)); g = np.zeros(n); v = 0.0
    for i in range(n):
        v += (tgt[i] - v) * (ka if tgt[i] < v else kr); g[i] = v
    gs = np.interp(np.arange(x.shape[1]) / SR, np.arange(n) / ctrl, g)
    return x * dbg(gs)[None, :], float(g.min())
music = narrow(music, WIDTH); sfx = narrow(sfx, WIDTH)
VM = V if FEAT["narration"] else np.zeros_like(V)
if not FEAT["narration"]: log("narration: off (project features / workflow input): the voice only sets the reference level")
mix0 = VM + music + sfx
if COMP:
    mix0, gr = glue(mix0, float(COMP.get("ratio", 3.0)), float(COMP.get("above_db", 2.0)), float(COMP.get("attack", 0.012)), float(COMP.get("release", 0.25)))
    log(f"glue compressor: ratio {COMP.get('ratio', 3.0)}, max gain reduction {gr:.1f} dB; music/sfx width {WIDTH}")
G0 = TARGET_LUFS - integrated(mix0)
for it in range(6):
    y, g3 = limiter(mix0 * dbg(G0)); L = integrated(y)
    log(f"master iter {it}: gain {G0:+.2f} dB -> {L:.2f} LUFS, TP {true_peak(y):.2f} dBTP")
    if abs(L - TARGET_LUFS) < 0.02: break
    G0 += TARGET_LUFS - L
y = fades(y, 0.0, 0.03)
os.makedirs(a.out, exist_ok=True)
write_wav(os.path.join(a.out, "mix.wav"), y)
for nm, x in (("voice", VM), ("music", music), ("sfx", sfx)):
    if np.any(x): write_wav(os.path.join(a.out, f"stem_{nm}.wav"), x * dbg(G0))      # a switched-off stem is not written at all
# SFX sync: where each action sound's attack really lands vs its action time (frame = 1/FPS s)
sync = []
for row in SYNC:
    landed = row.get("landed_s", row["t"])
    off = landed - row["at"]
    fr_off = row["at"] * FPS - round(row["at"] * FPS)
    sync.append(dict(row, landed_s=round(landed, 5), offset_ms=round(off * 1000, 2), action_frame=round(row["at"] * FPS),
                     action_off_frame_ms=round(fr_off / FPS * 1000, 2), within_one_frame=abs(off) <= 1.0 / FPS + 1e-9))
if sync:
    worst = max(abs(x["offset_ms"]) for x in sync)
    log(f"sfx sync: {len(sync)} action sounds, worst attack offset {worst:.2f} ms (limit {1000 / FPS:.1f} ms = 1 frame)")
    json.dump(dict(fps=FPS, limit_ms=round(1000 / FPS, 2), worst_ms=worst, passed=all(x["within_one_frame"] for x in sync), sounds=sync),
              open(os.path.join(a.out, "sfx_sync.json"), "w"), indent=1)
    if not all(x["within_one_frame"] for x in sync): raise SystemExit("sfx sync: an action sound lands more than one frame off its action")
lu = lambda x: integrated(x) if np.any(x) else float("nan")
stats = {"I": round(integrated(y), 2), "TP": round(true_peak(y), 2), "LRA": round(lra(y), 2), "voice": round(lu(VM * dbg(G0)), 2),
         "music": round(lu(music * dbg(G0)), 2), "sfx": round(lu(sfx * dbg(G0)), 2),
         "sfx_peak_momentary": round(momentary_max(sfx * dbg(G0)), 2) if np.any(sfx) else None, "preset": PRESET, "samples": int(y.shape[1]), "seconds": round(y.shape[1] / SR, 3), "features": FEAT,
         "stems": [nm for nm, x in (("voice", VM), ("music", music), ("sfx", sfx)) if np.any(x)]}
# loudness of the sfx stem around each action sound (3 s from the attack, K-weighted, as in the final mix) + a guard
hits = []
for t, n, lv, k in rows:
    if k != "event" or not np.any(sfx): continue
    seg = sfx[:, max(0, ns(t - 0.1)):ns(t + 2.9)] * dbg(G0)
    v = integrated(seg) if np.any(seg) else float("nan")
    if np.isfinite(v): hits.append(v)
if hits:
    hv = sorted(hits)
    stats["sfx_hits_3s"] = dict(n=len(hv), median=round(hv[len(hv) // 2], 2), min=round(hv[0], 2), max=round(hv[-1], 2), sfx_db=SFX_DB)
    log(f"sfx hits: {len(hv)} cues, 3 s loudness median {hv[len(hv) // 2]:.1f} LUFS (min {hv[0]:.1f}, max {hv[-1]:.1f}), sfx_db {SFX_DB:+.1f}")
    if HOUSE and FEAT["sfx"] and hv[len(hv) // 2] < -32.0:
        raise SystemExit(f"sfx far too quiet: median 3 s loudness at the hits {hv[len(hv) // 2]:.1f} LUFS (< -32); check sfx_db / levels")
log(json.dumps(stats))
L = [f"# {S['name']} soundtrack cue sheet", "", "All sound is synthesized with upstream's own generators (mromidev/claude-animated-shorts templates/audio:",
     "instruments.py, sfx_gen.py, dsp.py); the tune is generated per short from its seed. Voice: Kokoro TTS, gain only.", "",
     f"Master: {stats['I']} LUFS, true peak {stats['TP']} dBTP, LRA {stats['LRA']} LU. Stems: voice {stats['voice']}, music {stats['music']}, sfx {stats['sfx']} LUFS.", "",
     "## Music sections", ""] + [f"- {s['t']:.2f} s: {s['mood']}" for s in secs] + ["", "## SFX cues (level = LU vs the voice)", "", "| t (s) | cue | level | kind |", "|---|---|---|---|"] + \
    [f"| {t} | {n} | {lv:+.1f} | {k} |" for t, n, lv, k in rows] + ["", "## Log", ""] + [f"    {l}" for l in LOG]
open(os.path.join(a.out, "cues.md"), "w").write("\n".join(L) + "\n")
json.dump(stats, open(os.path.join(a.out, "mix.json"), "w"))
