"""Recorded CC0 foley for the house soundtrack (replaces the synthesized kitchen foley when a cue's kind is listed here).

Packs are pinned in locks/sfx.json (URL + sha256 + licence) and fetched at run time into $STIICK_SFX_CACHE
(default ~/.cache/stiick-sfx); nothing is vendored. Each KIND is LAYERED: a contact transient, a body and a tail, each
picked at random from its own variants, with its own small offset, gain, pitch (+-semitones) and volume jitter, so no
two hits sound the same. Credits: CREDITS.md.

  kinds()                       the kind names
  render(kind, rng, sr, dur)    mono float array; its attack is the contact layer's (score.py aligns onsets)
"""
import hashlib
import json
import os
import subprocess
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LOCK = json.loads((ROOT / "locks" / "sfx.json").read_text())
CACHE = Path(os.environ.get("STIICK_SFX_CACHE", Path.home() / ".cache" / "stiick-sfx"))

R, C, X = "kenney-rpg", "kenney-casino", "rubberduck-80"


def _v(pack, pat, n, start=1, fmt="{:d}"):
    return [(pack, pat.format(fmt.format(i))) for i in range(start, start + n)]


STEPS = [(R, f"footstep0{i}.ogg") for i in range(10)]
CLOTH = [(R, f"cloth{i}.ogg") for i in range(1, 5)]
# kind: [(layer, variants, gain dB, offset ms, pitch +-semitones, max length s)]
KINDS = {
    "step":       [("contact", STEPS, 0, 0, 1.5, 0.3), ("body", CLOTH, -16, 10, 2, 0.25)],
    "run_step":   [("contact", STEPS, 0, 0, 2.0, 0.25), ("body", CLOTH, -12, 5, 2, 0.2)],
    "soft_step":  [("contact", STEPS, -5, 0, 3.0, 0.25)],
    "door_open":  [("contact", [(R, "doorOpen_1.ogg"), (R, "doorOpen_2.ogg")], 0, 0, 1, 1.2), ("tail", [(R, "creak1.ogg"), (R, "creak2.ogg")], -10, 120, 1, 0.8)],
    "door_close": [("contact", [(R, f"doorClose_{i}.ogg") for i in range(1, 5)], 0, 0, 1, 1.0)],
    "box_set":    [("contact", [(R, f"bookPlace{i}.ogg") for i in range(1, 4)], 0, 0, 1.5, 0.5), ("tail", [(C, f"dice-grab-{i}.ogg") for i in (1, 2)], -9, 25, 2, 0.4)],
    "box_rattle": [("contact", [(C, f"dice-shake-{i}.ogg") for i in (1, 2, 3)], 0, 0, 1.5, 0.9)],
    "handoff":    [("contact", [(R, f"bookPlace{i}.ogg") for i in range(1, 4)], -4, 0, 2, 0.4), ("body", CLOTH, -6, 15, 2, 0.5)],
    "egg_set":    [("contact", [(C, f"chip-lay-{i}.ogg") for i in (1, 2, 3)], 0, 0, 2.5, 0.3), ("body", [(C, f"dice-grab-{i}.ogg") for i in (1, 2)], -12, 8, 2, 0.25)],
    "egg_spin":   [("contact", [(C, f"chips-collide-{i}.ogg") for i in (1, 2, 3, 4)], -2, 0, 2, 0.3), ("body", [(C, f"card-slide-{i}.ogg") for i in range(1, 9)], -6, 20, 3, 0.9),
                   ("tail", [(C, f"card-slide-{i}.ogg") for i in range(1, 9)], -10, 380, 4, 0.8)],
    "egg_wobble": [("contact", [(C, f"chips-collide-{i}.ogg") for i in (1, 2, 3, 4)], -2, 0, 2, 0.3), ("body", [(C, f"die-throw-{i}.ogg") for i in range(1, 5)], -9, 40, 5, 0.7),
                   ("tail", [(C, f"card-shove-{i}.ogg") for i in range(1, 5)], -8, 260, 4, 0.8)],
    "egg_stop":   [("contact", [(C, f"chip-lay-{i}.ogg") for i in (1, 2, 3)], 0, 0, 3, 0.25)],
    "egg_crack":  [("contact", [(C, f"chips-collide-{i}.ogg") for i in (1, 2, 3, 4)], 0, 0, 2, 0.2), ("body", [(X, "wood_01.ogg"), (X, "wood_02.ogg"), (R, "chop.ogg")], -3, 6, 4, 0.3),
                   ("tail", [(X, f"creature_slime_0{i}.ogg") for i in (1, 2, 3)], -6, 70, 2, 0.6)],
    "splat":      [("contact", [(X, f"creature_slime_0{i}.ogg") for i in (1, 2, 3, 4)], 0, 0, 3, 0.6)],
    "paper":      [("contact", [(R, f"bookFlip{i}.ogg") for i in (1, 2, 3)], 0, 0, 2, 0.8)],
    "cloth":      [("contact", CLOTH, 0, 0, 2, 0.6)],
    "click":      [("contact", [(R, "metalClick.ogg")], -4, 0, 3, 0.3)],
    "pot":        [("contact", [(R, f"metalPot{i}.ogg") for i in (1, 2, 3)], 0, 0, 2, 0.8)],
    "clap":       [("contact", [(R, f"bookPlace{i}.ogg") for i in range(1, 4)], -2, 0, 4, 0.3), ("body", CLOTH, -14, 0, 2, 0.2)],
}


def kinds():
    return list(KINDS)


def _fetch(pack):
    meta = LOCK["packs"][pack]
    d = CACHE / pack
    ok = d / ".ok"
    if ok.exists():
        return d
    d.mkdir(parents=True, exist_ok=True)
    z = d / "pack.zip"
    req = urllib.request.Request(meta["url"], headers={"User-Agent": "Mozilla/5.0 (STIICK; +https://github.com/OneBipan/STIICK)"})
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                z.write_bytes(r.read())
            break
        except Exception:  # noqa: BLE001
            if i == 3:
                raise
    h = hashlib.sha256(z.read_bytes()).hexdigest()
    if h != meta["sha256"]:
        raise SystemExit(f"sfx pack {pack}: sha256 {h} != pinned {meta['sha256']} ({meta['url']})")
    with zipfile.ZipFile(z) as f:
        f.extractall(d)
    ok.write_text(h)
    return d


_DEC = {}


def _load(pack, name, sr):
    key = (pack, name, sr)
    if key not in _DEC:
        d = _fetch(pack)
        sub = LOCK["packs"][pack].get("dir", "")
        p = d / sub / name if sub else d / name
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
                             check=True, capture_output=True).stdout
        x = np.frombuffer(raw, dtype="<f4").astype(float)
        if not len(x):
            raise SystemExit(f"sfx {pack}/{name}: decoded to nothing")
        _DEC[key] = x / max(1e-6, np.max(np.abs(x)))
    return _DEC[key]


def _onset(x, frac=0.25):
    y = np.abs(x)
    return int(np.argmax(y >= frac * y.max())) if y.any() else 0


def render(kind, rng, sr=48000, dur=None):
    layers = KINDS[kind]
    parts, n = [], 0
    for li, (name, variants, gain, off_ms, semis, maxlen) in enumerate(layers):
        pack, f = variants[int(rng.integers(len(variants)))]
        x = _load(pack, f, sr)
        a = _onset(x)
        x = x[max(0, a - int(0.004 * sr)):]                 # trim leading silence: the attack starts the layer
        L = int((dur if (dur and li == 0) else maxlen) * sr)
        x = x[:L].copy()
        fade = min(len(x), int(0.03 * sr))
        if fade > 1:
            x[-fade:] *= np.linspace(1, 0, fade)
        ratio = 2 ** (float(rng.uniform(-semis, semis)) / 12)  # pitch + speed together, like a varispeed
        if abs(ratio - 1) > 1e-3:
            idx = np.arange(0, len(x) - 1, ratio)
            x = np.interp(idx, np.arange(len(x)), x)
        g = 10 ** ((gain + float(rng.uniform(-1.5, 1.5))) / 20)
        o = int(off_ms / 1000 * sr * float(rng.uniform(0.85, 1.15))) if li else 0
        parts.append((o, x * g))
        n = max(n, o + len(x))
    out = np.zeros(n)
    for o, x in parts:
        out[o:o + len(x)] += x
    return out
