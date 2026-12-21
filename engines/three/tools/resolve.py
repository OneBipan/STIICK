#!/usr/bin/env python3
"""Turn a kit project (projects/<name>/project.json) + its narration's word timings into the resolved story the
renderer and the sound read: every time in seconds, every shot and camera key in frames.

  python engines/three/tools/resolve.py projects/<name>/project.json --words build/voice/words.json --voice build/voice/fit.json --out build
  python engines/three/tools/resolve.py projects/<name>/project.json --estimate --out build   (no voice yet: 3.7 words/s)

Writes build/story.json (engines/three/kit/spec.ts), build/shots.json (upstream short_qa.py), build/timeline.md (review).

Time anchors (any `at`, `until`, `show`, `hits`, `cheer`, shot `from`):
  12.5 / "@12.5"      seconds
  "L3"                first word of script line 3        "L3.end"   end of its last word
  "L3:bolt"           first "bolt" in line 3             "L3:bolt#2" its second one in that line
  "bolt" / "bolt#2"   first / second "bolt" anywhere     "end"      the end of the film
  any of them + "+0.3" / "-0.2" seconds
Reactions land 2 frames before their word (the cast applies it); shot cuts land on their word; a camera glide is
centred on its word (it starts dur/2 earlier) unless the key says "start": true.
"""
import argparse, difflib, json, math, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("--words", default="")
ap.add_argument("--voice", default="")
ap.add_argument("--estimate", action="store_true")
ap.add_argument("--out", default="build")
a = ap.parse_args()
P = json.load(open(a.project, encoding="utf-8"))
NAME = os.path.basename(os.path.dirname(os.path.abspath(a.project)))
FPS = int(P.get("fps", 30))
LINES = [l.strip() for l in P["script"] if l.strip()]
norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())

# ---------------- script tokens with times ----------------
TOK = []  # (line, word, s, e)
for k, l in enumerate(LINES, 1):
    for w in l.split():
        if norm(w): TOK.append([k, norm(w), None, None])
if a.estimate or not a.words:
    t = 0.15
    for tk in TOK:
        d = max(0.12, 0.045 * len(tk[1]) + 0.04); tk[2], tk[3] = t, t + d; t += d + 0.03
        if tk is not TOK[-1] and TOK[TOK.index(tk) + 1][0] != tk[0]: t += 0.14
    DUR = t + 0.9
else:
    W = json.load(open(a.words))
    hyp = []  # whisper words split like the script (hyphens joined, numbers kept)
    for w in W:
        n = norm(w["w"])
        if n: hyp.append((n, w["s"], w["e"]))
    sm = difflib.SequenceMatcher(None, [t[1] for t in TOK], [h[0] for h in hyp], autojunk=False)
    for op, i0, i1, j0, j1 in sm.get_opcodes():
        if op == "equal" or (op == "replace" and i1 - i0 == j1 - j0):
            for i, j in zip(range(i0, i1), range(j0, j1)): TOK[i][2], TOK[i][3] = hyp[j][1], hyp[j][2]
        elif op == "replace" and j1 > j0:  # spread the heard span over the script words (e.g. "1173" vs "eleven seventy-three")
            s, e = hyp[j0][1], hyp[j1 - 1][2]
            for n, i in enumerate(range(i0, i1)):
                TOK[i][2] = s + (e - s) * n / (i1 - i0); TOK[i][3] = s + (e - s) * (n + 1) / (i1 - i0)
    # interpolate anything still unknown
    for i, tk in enumerate(TOK):
        if tk[2] is None:
            p = next((TOK[j] for j in range(i - 1, -1, -1) if TOK[j][3] is not None), None)
            q = next((TOK[j] for j in range(i + 1, len(TOK)) if TOK[j][2] is not None), None)
            s = p[3] if p else 0.1; e = q[2] if q else s + 0.4
            tk[2], tk[3] = s, max(s + 0.05, min(e, s + 0.4))
    DUR = json.load(open(a.voice))["duration"] if a.voice else TOK[-1][3] + 0.9
TOTAL = int(round(DUR * FPS))
DUR = TOTAL / FPS

ERR = []
def at(x, where="?"):
    """resolve one anchor to seconds"""
    if x is None: return None
    if isinstance(x, (int, float)): return float(x)
    s = str(x).strip(); off = 0.0
    m = re.match(r"^(.*?)([+-]\d+(?:\.\d+)?)$", s)
    if m and m.group(1) and not re.match(r"^@?-?\d+(\.\d+)?$", s): s, off = m.group(1), float(m.group(2))
    if s == "end": return DUR + off
    if re.match(r"^@?-?\d+(\.\d+)?$", s): return float(s.lstrip("@")) + off
    m = re.match(r"^L(\d+)(\.end)?(?::(.+?))?(?:#(\d+))?$", s)
    line, word, nth, end = None, None, 1, False
    if m:
        line, end, word, nth = int(m.group(1)), bool(m.group(2)), m.group(3), int(m.group(4) or 1)
    else:
        m = re.match(r"^(.+?)(?:#(\d+))?$", s); word, nth = m.group(1), int(m.group(2) or 1)
    toks = [t for t in TOK if line is None or t[0] == line]
    if not toks: ERR.append(f"{where}: no script line in '{x}'"); return 0.0
    if word is None: return (toks[-1][3] if end else toks[0][2]) + off
    hits = [t for t in toks if t[1] == norm(word)]
    if len(hits) < nth: ERR.append(f"{where}: '{x}' not found in the script"); return 0.0
    return hits[nth - 1][2] + off
fr = lambda t: int(round(t * FPS))

# ---------------- generic time fields ----------------
def times(o, where):
    if isinstance(o, list): return [times(v, f"{where}[{i}]") for i, v in enumerate(o)]
    if not isinstance(o, dict): return o
    d = {k: times(v, f"{where}.{k}") for k, v in o.items()}
    if "at" in d: d["t"] = at(d.pop("at"), where)
    for k in ("until",):
        if k in d: d[k] = at(d[k], where)
    if "show" in d and isinstance(d["show"], list):
        win = lambda w: [at(v, where) if v is not None else None for v in w]
        d["show"] = [win(w) for w in d["show"]] if d["show"] and isinstance(d["show"][0], list) else win(d["show"])
    if "hits" in d and all(not isinstance(v, dict) for v in d["hits"]): d["hits"] = [at(v, where) for v in d["hits"]]
    if "cheer" in d: d["cheer"] = [[at(p[0], where), at(p[1], where)] for p in d["cheer"]]
    if "keys" in d and isinstance(d["keys"], list): d["keys"] = sorted(d["keys"], key=lambda k: k.get("t", 0))
    for k in ("acts", "moves"):
        if k in d and isinstance(d[k], list):
            for m in d[k]:
                if "until" in m and "t" in m and "dur" not in m: m["dur"] = max(0.05, m["until"] - m["t"])
            d[k] = sorted(d[k], key=lambda m: m.get("t", 0))
    return d

world = times(P.get("world", {}), "world")
for p in world.get("parts", []):
    for k in p.get("keys", []):
        if "until" in k and "dur" not in k: k["dur"] = max(0.05, k["until"] - k["t"])
cast = times(P.get("cast", {}), "cast")
fx = times(P.get("fx", []), "fx")
for e in fx:
    if "until" in e and "dur" not in e and not e.get("loop"): e["dur"] = max(0.05, e["until"] - e["t"])

# ---------------- shots, cameras, lens ----------------
shots, dof, kicks, fg = [], [], [], []
src = P["shots"]
starts = [0] + [max(0, fr(at(s["from"], f"shots[{i}].from")) - 0) for i, s in enumerate(src) if i > 0]
for i in range(1, len(starts)):
    if starts[i] <= starts[i - 1]: ERR.append(f"shot {i + 1} starts at frame {starts[i]}, not after shot {i} ({starts[i - 1]})")
for i, s in enumerate(src):
    sid, A, B = i + 1, starts[i], starts[i + 1] if i + 1 < len(src) else TOTAL
    cams = []
    for j, c in enumerate(s["cams"]):
        c = dict(c); w = f"shot {sid} cam {j + 1}"
        if j == 0 and "at" not in c: f = A
        else:
            t = at(c.pop("at", None), w) if "at" in c else A / FPS
            dur = c.get("dur", 24)
            f = fr(t) if c.get("cut") or c.pop("start", False) else fr(t) - dur // 2
        c.pop("start", None); c["f"] = max(A, f) if j else A; cams.append(c)
    shots.append({"id": sid, "a": A, "b": B, "light": s.get("light", "day"), "cams": cams,
                  **{k: s[k] for k in ("sunAz", "sunEl", "xfade") if k in s}, "note": s.get("note", "")})
    for d in s.get("dof", [{"cInf": 0}]):
        d = dict(d)
        f = max(A, fr(at(d.pop("at"), f"shot {sid} dof")) - int(d.get("dur", 0)) // 2) if "at" in d else A
        dof.append({"f": f, **{k: v for k, v in d.items() if k in ("dur", "cInf", "focus")}})
    for k in s.get("kicks", []): kicks.append([at(k["at"], f"shot {sid} kick"), k.get("g", 1)])
    for g in s.get("foreground", []):
        fg.append({"a": fr(at(g["at"], "fg")) if "at" in g else A, "b": fr(at(g["until"], "fg")) if "until" in g else B,
                   "kit": g["kit"], "pos": g["pos"], "s": g.get("s", 1), "yaw": g.get("yaw", 0)})
dof.sort(key=lambda d: d["f"])
flash = fr(at(P["flash"], "flash")) if P.get("flash") is not None else None

spec = {"name": NAME, "fps": FPS, "total": TOTAL, "flash": flash, "shots": shots, "dof": dof, "kicks": kicks, "foreground": fg,
        "world": world, "cast": cast, "fx": fx,
        "music": times(P.get("music", {}), "music"), "sfx": times(P.get("sfx", []), "sfx"),
        "words": [{"line": t[0], "w": t[1], "s": round(t[2], 3), "e": round(t[3], 3)} for t in TOK]}
if ERR:
    print("\n".join("ERROR " + e for e in ERR)); sys.exit(1)
os.makedirs(a.out, exist_ok=True)
json.dump(spec, open(os.path.join(a.out, "story.json"), "w"), indent=1)
xf = [[s["a"] - s["xfade"] // 2, s["a"] + s["xfade"] // 2] for s in shots if s.get("xfade")]
planned = [[c["f"], c["f"]] for s in shots for c in s["cams"] if c.get("cut")] + [[fr(k[0]), fr(k[0]) + 8] for k in kicks]
json.dump({"shots": [{"id": s["id"], "a": s["a"], "b": s["b"]} for s in shots], "xfade": xf, **({"flash": [flash, flash + 4]} if flash is not None else {}),
           "planned": planned}, open(os.path.join(a.out, "shots.json"), "w"), indent=1)
md = [f"# {NAME}: {TOTAL} frames = {DUR:.2f} s at {FPS} fps, {len(shots)} shots, {len(TOK)} words ({len(TOK) / DUR:.2f} words/s)", "",
      "| shot | frames | seconds | light | cams (frame) | first words |", "|---|---|---|---|---|---|"]
for s, src_s in zip(shots, src):
    line = " ".join(t[1] for t in TOK if s["a"] / FPS - 0.05 <= t[2] < s["b"] / FPS)[:70]
    md.append(f"| {s['id']} | {s['a']}-{s['b']} | {s['a'] / FPS:.2f}-{s['b'] / FPS:.2f} | {s['light']} | {', '.join(str(c['f']) + ('c' if c.get('cut') else '') for c in s['cams'])} | {line} |")
open(os.path.join(a.out, "timeline.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
