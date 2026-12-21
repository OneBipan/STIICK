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
from dsp import (SR, ns, rng, dbg, pan, st, place, fades, lp, hp, make_ir, convolve_st, integrated, momentary, momentary_max, lra,
                 true_peak, read_wav, write_wav, short_term)
import instruments as I
import sfx_gen as G

S = json.load(open(a.story))
FPS, TOTAL = S["fps"], S["total"]
DUR = TOTAL / FPS
N = ns(DUR)
M = S.get("music", {}) or {}
TARGET_LUFS = float(M.get("lufs", -15.0)); CEIL = -1.2; DUCK = -3.0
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
        for k, x in enumerate([0, 4, 7, 12]): B.add("stab", I.brass(F(KEY - 12 + x), 0.3, 0.8, rr(), "stab"), t + 0.003 * k, 0.1 * k - 0.15)
        B.add("cymbal", I.cymbal(0.7, rr()), t, 0.2)
    elif kind == "cymbal": B.add("cymbal", I.cymbal(0.7, rr()), t, 0.2)
    elif kind == "timpani": B.add("timpani", I.timpani(F(KEY - 24), 0.9, rr()), t, 0.0)
    elif kind == "triangle": B.add("triangle", I.triangle(0.6, rr()), t, 0.3)
TGT = {"fife": -3.0, "glock": -6.0, "tuba": -2.5, "pah": -7.5, "snare": -5.5, "cymbal": -11.0, "stab": -3.0, "timpani": -5.0, "pad": -3.5,
       "musicbox": -1.5, "pluck": -4.0, "triangle": -15.0}
hall = make_ir(1.5, 7, pre=0.018, hf=1.4)
dry, wet = np.zeros((2, N)), np.zeros((2, N))
for k, x in B.tr.items():
    if not np.any(x): continue
    L = integrated(x); x = x * dbg(-20 + TGT.get(k, -6) - L) if np.isfinite(L) else x
    dry += x; wet += B.send[k] * x
music = hp(dry + 0.7 * convolve_st(wet.mean(0), hall), 30, 2) if np.any(dry) else np.zeros((2, N))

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
    cue(k[0], "impact", (lambda r=rr(), g=k[1]: (G.push_thump(r) * 0.6 + G.wood_crack(r) * 0.35 * g, 0.0)), -9 + 2 * (k[1] - 1))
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
FXS = {"burst": lambda r: G.clink(r, None, 0.12) * 0.7 + G.push_thump(r) * 0.4, "splash": lambda r: G.splash_big(r), "puff": lambda r: G.push_thump(r),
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
for e in S.get("sfx", []):
    k = e["kind"]
    if k in ("birds", "breeze", "water"): continue
    if k not in GEN: log(f"unknown sfx kind {k}"); continue
    cue(e["t"], k, (lambda r=rr(), k=k, d=e.get("dur"): (GEN[k](r, d), 0.0)), float(e.get("level", -12)), p=float(e.get("pan", 0)))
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
for i, s in enumerate(S["shots"]):
    t0, t1 = fr(s["a"]), fr(s["b"])
    cue(t0, "amb_" + s["light"], bed(t0, t1, s["light"], 40 + i), -30, "bed")
for e in S.get("sfx", []):
    if e["kind"] == "water":
        d = (e.get("until") or DUR) - e["t"]
        cue(e["t"], "water", (lambda r=rr(), d=d: (fades(G.water_bed(d, r, 0.8, 0.8), 0.3, 0.4), 0.0)), float(e.get("level", -24)), "bed")
sfx = np.zeros((2, N)); send = np.zeros(N); rows = []
for (t, name, gen, level, kind, p) in sorted(CUES, key=lambda c: c[0]):
    try:
        x, anchor = gen()
    except Exception as ex:  # one bad generator never sinks the mix
        log(f"cue {name} at {t:.2f} failed: {ex}"); continue
    x = np.asarray(x, float); x = pan(x, p) if x.ndim == 1 else x
    applied = level + (SFX_DB if kind == "event" else 0.0)
    cur = momentary_max(x) if kind == "event" else integrated(x)
    if np.isfinite(cur): x = x * dbg(v_ref + applied - cur)
    place(sfx, x, t - anchor)
    G._place_mono(send, 0.12 * x.mean(0), t - anchor)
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
mix0 = V + music + sfx
G0 = TARGET_LUFS - integrated(mix0)
for it in range(6):
    y, g3 = limiter(mix0 * dbg(G0)); L = integrated(y)
    log(f"master iter {it}: gain {G0:+.2f} dB -> {L:.2f} LUFS, TP {true_peak(y):.2f} dBTP")
    if abs(L - TARGET_LUFS) < 0.02: break
    G0 += TARGET_LUFS - L
y = fades(y, 0.0, 0.03)
os.makedirs(a.out, exist_ok=True)
write_wav(os.path.join(a.out, "mix.wav"), y)
for nm, x in (("voice", V), ("music", music), ("sfx", sfx)): write_wav(os.path.join(a.out, f"stem_{nm}.wav"), x * dbg(G0))
lu = lambda x: integrated(x) if np.any(x) else float("nan")
stats = {"I": round(integrated(y), 2), "TP": round(true_peak(y), 2), "LRA": round(lra(y), 2), "voice": round(lu(V * dbg(G0)), 2),
         "music": round(lu(music * dbg(G0)), 2), "sfx": round(lu(sfx * dbg(G0)), 2), "samples": int(y.shape[1]), "seconds": round(y.shape[1] / SR, 3)}
log(json.dumps(stats))
L = [f"# {S['name']} soundtrack cue sheet", "", "All sound is synthesized with upstream's own generators (mromidev/claude-animated-shorts templates/audio:",
     "instruments.py, sfx_gen.py, dsp.py); the tune is generated per short from its seed. Voice: Kokoro TTS, gain only.", "",
     f"Master: {stats['I']} LUFS, true peak {stats['TP']} dBTP, LRA {stats['LRA']} LU. Stems: voice {stats['voice']}, music {stats['music']}, sfx {stats['sfx']} LUFS.", "",
     "## Music sections", ""] + [f"- {s['t']:.2f} s: {s['mood']}" for s in secs] + ["", "## SFX cues (level = LU vs the voice)", "", "| t (s) | cue | level | kind |", "|---|---|---|---|"] + \
    [f"| {t} | {n} | {lv:+.1f} | {k} |" for t, n, lv, k in rows] + ["", "## Log", ""] + [f"    {l}" for l in LOG]
open(os.path.join(a.out, "cues.md"), "w").write("\n".join(L) + "\n")
json.dump(stats, open(os.path.join(a.out, "mix.json"), "w"))
