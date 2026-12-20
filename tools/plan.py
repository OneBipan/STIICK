#!/usr/bin/env python3
"""STIICK planner: project -> voice -> word timings -> timeline (the renderer's only input).

  python tools/plan.py <project> [--out build] [--estimate]

<project> is a folder name under projects/ (or a path to the folder). It needs video.json and script.json
(see SKILL.md). Steps:
  1. validate video.json + script.json (styles, poses, icons, faces, assets)
  2. narration: every scene line is spoken with Kokoro and laid out on one track (build/voice.wav)
     --estimate skips the voice and estimates timing from word counts (used by preview.yml for fast stills)
  3. faster-whisper word timings of the real voice, aligned to the script words
  4. scenes start with their first spoken line; actions whose "at" names a word fire on that word
  5. captions: one line per cue, grouped at punctuation/pauses, sized for the style and aspect
  6. sound cues: automatic SFX for reveals and cuts + the project's own sfx actions (build/cues.json)
Writes build/timeline.json, voice.wav, words.json, cues.json, captions.srt, plan.md, plan.env.
"""
import argparse, difflib, json, math, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLES = json.load(open(os.path.join(ROOT, "src/styles/styles.json")))
SR = 48000


def names_in(path, pattern):
    return set(re.findall(pattern, open(os.path.join(ROOT, path), encoding="utf-8").read(), re.M))


POSES = names_in("src/characters/poses.ts", r"^  (\w+):\s*\{")
ICONS = names_in("src/elements/icons.tsx", r"^  (\w+): \(")
FACES = set(re.search(r"FACES = \[([^\]]*)\]", open(os.path.join(ROOT, "src/characters/poses.ts")).read()).group(1).replace('"', "").replace(" ", "").split(","))
UPSTREAM = json.load(open(os.path.join(ROOT, "assets/upstream.json")))
UP_FILES = {f["path"] for f in UPSTREAM["files"]}
ELEMENTS = {"heading", "text", "prop", "image", "icon", "arrow", "underline", "circle", "counter", "sticky", "chart", "shape", "emote"}
CHAR_ACTS = {"character", "pose", "face", "move", "turn", "look", "exit"}
OTHER = {"camera", "sfx", "hide"}
SFX_KINDS = {"whoosh", "pop", "ding", "chime", "boot", "step", "stomp", "hammer", "thump", "splash", "clink", "crack", "snare", "cymbal",
             "timpani", "oof", "whoa", "hurrah", "applause", "swoosh"}
BEDS = {"breeze", "birds", "crickets", "water", "crowd"}
MOODS = {"bright", "calm", "tense", "march", "none"}

errors, warnings = [], []


def err(m): errors.append(m)
def warn(m): warnings.append(m)
def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower().replace("’", "'"))


# ------------------------------------------------------------------ load + validate
def load(arg):
    d = arg if os.path.isdir(arg) else os.path.join(ROOT, "projects", arg)
    if not os.path.isfile(os.path.join(d, "video.json")):
        sys.exit(f"no video.json in {d}")
    v = json.load(open(os.path.join(d, "video.json"), encoding="utf-8"))
    sp = os.path.join(d, v.get("script", "script.json"))
    if not os.path.isfile(sp):
        sys.exit(f"no script file {sp}")
    s = json.load(open(sp, encoding="utf-8"))
    return d, os.path.basename(os.path.normpath(d)), v, s


def validate(v, s, pdir):
    if v.get("style") not in ("B1", "B2", "B3", "B4"):
        err(f"video.json style must be B1, B2, B3 or B4 (got {v.get('style')!r})")
    if v.get("aspect", "9:16") not in ("9:16", "16:9"):
        err("video.json aspect must be 9:16 or 16:9")
    mood = (v.get("music") or {}).get("mood")
    if mood and mood not in MOODS:
        err(f"music.mood must be one of {sorted(MOODS)}")
    if not s.get("scenes"):
        err("script.json needs a non-empty scenes list")
    ids = set()
    for i, sc in enumerate(s.get("scenes", [])):
        sid = sc.get("id", f"s{i + 1}")
        if sid in ids:
            err(f"duplicate scene id {sid}")
        ids.add(sid)
        if not lines_of(sc) and not sc.get("hold"):
            err(f"scene {sid}: needs 'say' (narration) or a 'hold' duration")
        for j, a in enumerate(sc.get("actions", [])):
            do = a.get("do")
            where = f"scene {sid} action {j + 1} ({do})"
            if do not in ELEMENTS | CHAR_ACTS | OTHER:
                err(f"{where}: unknown action; use one of {sorted(ELEMENTS | CHAR_ACTS | OTHER)}")
                continue
            if a.get("pose") and a["pose"] not in POSES:
                err(f"{where}: unknown pose {a['pose']!r}; poses: {sorted(POSES)}")
            if a.get("face") and a["face"] not in FACES:
                err(f"{where}: unknown face {a['face']!r}; faces: {sorted(FACES)}")
            if do == "icon" and a.get("name") not in ICONS:
                err(f"{where}: unknown icon {a.get('name')!r}; icons: {sorted(ICONS)}")
            if do in ("prop", "image"):
                src = a.get("src", "")
                if src.startswith("upstream:"):
                    if src[9:] not in UP_FILES:
                        err(f"{where}: {src} is not in assets/upstream.json")
                elif not os.path.isfile(os.path.join(pdir, "assets", src.replace("project:", ""))):
                    err(f"{where}: missing project asset assets/{src.replace('project:', '')}")
            if do == "sfx" and a.get("kind") not in SFX_KINDS:
                err(f"{where}: unknown sfx kind {a.get('kind')!r}; kinds: {sorted(SFX_KINDS)}")
            if do in CHAR_ACTS and not a.get("id"):
                err(f"{where}: character actions need the character's id")
            if do == "arrow" and not (a.get("from") and a.get("to")):
                err(f"{where}: arrow needs from [x, y] and to [x, y]")


def lines_of(sc):
    s = sc.get("say", [])
    return [s] if isinstance(s, str) else [x for x in s if x.strip()]


def tokens_of(text):
    return [t for t in text.split() if t.strip()]


# ------------------------------------------------------------------ voice
def synth_all(scenes, voice, speed, lang, est):
    """Returns per-line placements [(scene_idx, line_idx, text, start, end)] and the voice track (or None)."""
    lead, line_gap, scene_gap = 0.3, 0.22, 0.45
    t, out, clips = lead, [], []
    pipe = None
    if not est:
        import numpy as np
        from scipy.signal import resample_poly
        from kokoro import KPipeline
        pipe = KPipeline(lang_code=lang)
    for k, sc in enumerate(scenes):
        ls = lines_of(sc)
        if k > 0:
            t += scene_gap + float(scenes[k - 1].get("hold", 0))
        if not ls:
            out.append((k, -1, "", t, t))
            continue
        for j, text in enumerate(ls):
            if j:
                t += line_gap
            if est:
                n = len(tokens_of(text))
                d = 0.3 + n / 2.6 / speed
            else:
                parts = [np.asarray(r.audio, dtype=np.float32) for r in pipe(text, voice=voice, speed=speed)]
                x = resample_poly(np.concatenate(parts), 2, 1)
                clips.append((t, x))
                d = len(x) / SR
            out.append((k, j, text, t, t + d))
            t += d
    total = t + 0.9 + float(scenes[-1].get("hold", 0))
    track = None
    if not est:
        import numpy as np
        track = np.zeros(int(math.ceil(total * SR)), np.float32)
        for s0, x in clips:
            i = int(round(s0 * SR)); track[i:i + len(x)] += x[: len(track) - i]
        track *= 0.5 / (np.abs(track).max() + 1e-9)
    return out, track, total


def whisper_words(wav, model):
    # no initial_prompt and no conditioning on previous text: with the script as a prompt whisper skipped
    # most of the narration and looped on the last sentence
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(wav, word_timestamps=True, language="en", beam_size=5, condition_on_previous_text=False)
    return [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)) for sg in segs for w in sg.words]


def align_line(text, ls, le, heard):
    """Script tokens of one line -> [(token, s, e)] using heard words; unmatched words are interpolated."""
    toks = tokens_of(text)
    if not toks:
        return [], 0
    lens = [max(1, len(norm(x))) for x in toks]
    tot = sum(lens) + 0.6 * (len(toks) - 1)
    est, c = [], 0.0
    for L in lens:
        s = ls + (le - ls) * c / tot; c += L; e = ls + (le - ls) * c / tot; c += 0.6
        est.append([s, e])
    real = [None] * len(toks)
    if heard:
        a = [norm(x) for x in toks]; b = [norm(w["w"]) for w in heard]
        for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
            for q in range(blk.size):
                w = heard[blk.b + q]; real[blk.a + q] = [w["s"], w["e"]]
    matched = [i for i, r in enumerate(real) if r]
    out = []
    for i, tk in enumerate(toks):
        if real[i]:
            s, e = real[i]
        else:
            p = max([m for m in matched if m < i], default=None); n = min([m for m in matched if m > i], default=None)
            dp = real[p][0] - est[p][0] if p is not None else None
            dn = real[n][0] - est[n][0] if n is not None else None
            d = dp if dn is None else dn if dp is None else (dp * (n - i) + dn * (i - p)) / (n - p)
            s, e = est[i][0] + (d or 0), est[i][1] + (d or 0)
        out.append([tk, s, e])
    for i in range(1, len(out)):  # monotonic
        out[i][1] = max(out[i][1], out[i - 1][1] + 0.01); out[i][2] = max(out[i][2], out[i][1] + 0.05)
    return out, len(toks) - len(matched)


# ------------------------------------------------------------------ captions
def caption_cues(tokens, max_chars, soft=30):
    """One-line caption cues for one spoken line: split at sentence ends, then at the comma nearest the middle
    when a piece is longer than `soft`, then balanced splits (never leaving a lone word) when over `max_chars`."""
    txt = lambda ts: " ".join(x[0] for x in ts)
    def by_sentence(ts):
        out, cur = [], []
        for i, tk in enumerate(ts):
            cur.append(tk)
            if i + 1 < len(ts) and re.search(r"[.?!]$", tk[0]) and len(txt(cur)) >= 6 and len(txt(ts[i + 1:])) >= 6:
                out.append(cur); cur = []
        return out + ([cur] if cur else [])
    def split(ts):
        n = len(txt(ts))
        if n <= soft or len(ts) < 3:
            return [ts]
        commas = [i for i in range(1, len(ts) - 1) if re.search(r"[,;:—–]$", ts[i][0])]
        if n <= max_chars and not commas:
            return [ts]
        best, bi = None, None
        for i in range(1, len(ts)):
            L, R = txt(ts[:i]), txt(ts[i:])
            cost = abs(len(L) - len(R))
            if i - 1 in commas or re.search(r"[,;:]$", ts[i - 1][0]):
                cost -= 14
            cost -= min(10, max(0.0, ts[i][1] - ts[i - 1][2]) * 30)
            if i == 1 or i == len(ts) - 1:
                cost += 40
            if n <= max_chars and not (i - 1 in commas):
                continue
            if best is None or cost < best:
                best, bi = cost, i
        if bi is None:
            return [ts]
        return split(ts[:bi]) + split(ts[bi:])
    cues = []
    for part in by_sentence(tokens):
        for ts in split(part):
            cues.append([txt(ts), ts[0][1], ts[-1][2]])
    return cues


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default="build")
    ap.add_argument("--estimate", action="store_true", help="no voice: estimate timing from word counts")
    a = ap.parse_args()
    pdir, name, v, s = load(a.project)
    validate(v, s, pdir)
    if errors:
        print("\n".join("ERROR: " + e for e in errors)); sys.exit(1)

    style = v["style"]; T = STYLES[style]; aspect = v.get("aspect", "9:16"); fps = int(v.get("fps", 30))
    portrait = aspect == "9:16"
    W, H = (1080, 1920) if portrait else (1920, 1080)
    Hu = 1000 * H / W
    vc = v.get("voice") or {}
    if isinstance(vc, str):
        vc = {"name": vc}
    voice = vc.get("name", "am_michael"); speed = float(vc.get("speed", 1.0)); lang = vc.get("lang", voice[0] if voice[0] in "abefhijpz" else "a")
    scenes_in = s["scenes"]
    os.makedirs(a.out, exist_ok=True)

    # 2. voice
    placed, track, total = synth_all(scenes_in, voice, speed, lang, a.estimate)
    heard = []
    if track is not None:
        import soundfile as sf
        sf.write(os.path.join(a.out, "voice.wav"), track, SR, subtype="PCM_16")
        heard = whisper_words(os.path.join(a.out, "voice.wav"), v.get("whisper_model", "small.en"))
        json.dump(heard, open(os.path.join(a.out, "words.json"), "w"), indent=0)
    max_s = float(v.get("max_seconds", 180))
    if total > max_s:
        sys.exit(f"narration is {total:.1f}s, over max_seconds {max_s} (video.json)")

    # 3. align every line
    windows = [(p[3], p[4]) for p in placed]
    by_line = {i: [] for i in range(len(placed))}
    for w in heard:
        mid = (w["s"] + w["e"]) / 2
        best = min(range(len(placed)), key=lambda i: 0 if windows[i][0] - 0.2 <= mid <= windows[i][1] + 0.2 else min(abs(mid - windows[i][0]), abs(mid - windows[i][1])) + 1)
        by_line[best].append(w)
    scene_tokens = {k: [] for k in range(len(scenes_in))}
    unmatched, line_tokens = 0, []
    for i, (k, j, text, ls, le) in enumerate(placed):
        toks, um = align_line(text, ls, le, by_line[i]) if text else ([], 0)
        unmatched += um; scene_tokens[k] += toks; line_tokens.append(toks)

    n_script = sum(len(tokens_of(p[2])) for p in placed)
    if track is not None and unmatched > 0.4 * n_script:
        warn(f"only {n_script - unmatched} of {n_script} script words were matched in the voice; timings of the rest are interpolated")

    # 4. scene ranges
    starts = []
    for k in range(len(scenes_in)):
        first = next(p for p in placed if p[0] == k)
        t0 = 0.0 if k == 0 else first[3] - 0.25
        if k > 0:
            prev_end = max(p[4] for p in placed if p[0] == k - 1)
            t0 = max(t0, prev_end + 0.05)
        starts.append(t0)
    frames = int(math.ceil(total * fps))
    sf_ = [int(round(x * fps)) for x in starts] + [frames]

    cap = T["caption"]; csize = cap["size"][aspect]
    maxw = 1000 * (1 - 0.06 - 0.12) if portrait else 900
    max_chars = max(12, min(38, int(maxw / (cap["charW"] * csize * (1.08 if cap.get("upper") else 1)))))
    soft_chars = min(30, max_chars)

    cast = s.get("cast", {})
    cstate = {}  # character continuity across scenes
    scenes_out, sfx_events = [], []
    level = float(T.get("sfxLevel", 0)) + float(v.get("sfx_level", 0))
    auto_sfx = v.get("sfx", "auto") != "none"

    def find_word(k, spec):
        m = re.match(r"^(.*?)(?:#(\d+))?([+-]\d+(?:\.\d+)?)?$", spec.strip())
        phrase, nth, off = m.group(1), int(m.group(2) or 1), float(m.group(3) or 0)
        if phrase in ("start", ""):
            return starts[k] + off
        toks = scene_tokens[k]
        if phrase == "end":
            return (toks[-1][2] if toks else starts[k]) + off
        want = [norm(x) for x in phrase.split() if norm(x)]
        hits = [i for i in range(len(toks)) if [norm(x[0]) for x in toks[i:i + len(want)]] == want]
        if len(hits) >= nth:
            return toks[hits[nth - 1]][1] + off
        return None

    for k, sc in enumerate(scenes_in):
        sid = sc.get("id", f"s{k + 1}")
        s0, s1 = sf_[k], sf_[k + 1]
        def fr(t): return max(s0, min(s1 - 1, int(round(t * fps))))
        def at(x, default, where):
            if x is None:
                return default
            if isinstance(x, (int, float)):
                return starts[k] + float(x)
            t = find_word(k, str(x))
            if t is None:
                warn(f"scene {sid} {where}: word {x!r} is not in this scene's narration; using the scene start")
                return default
            return t
        els, chars, cam = [], {}, []
        def char_el(cid, t):
            if cid in chars:
                return chars[cid]
            base = dict(cstate.get(cid, {"x": 0.5, "y": 0.72 if portrait else 0.82, "pose": "stand", "face": "neutral", "facing": 1}))
            e = {"id": f"{sid}:{cid}", "char": cid, "type": "character", "in": fr(t), "out": None, "keys": [dict(base, f=fr(t))]}
            chars[cid] = e; els.append(e)
            return e
        prev_t = starts[k] + 0.05
        for j, act in enumerate(sc.get("actions", [])):
            do = act["do"]
            t = at(act.get("at"), prev_t if j else starts[k], f"action {j + 1} ({do})")
            if act.get("delay"):
                t += float(act["delay"])
            prev_t = t
            until = act.get("until")
            out = None if until is None else fr(at(until, starts[k], f"action {j + 1} until"))
            if do in CHAR_ACTS:
                cid = act["id"]
                if do == "character":
                    e = char_el(cid, t)
                    first = e["keys"][0]
                    for key in ("x", "y", "pose", "face", "facing", "scale", "look"):
                        if key in act:
                            first[key] = act[key]
                    if "look" in act and isinstance(act["look"], dict):
                        e["look"] = act["look"]; first.pop("look", None)
                    if "scale" in act:
                        e["scale"] = act["scale"]
                    e["in"] = fr(t)
                    first["f"] = e["in"]
                    if out is not None:
                        e["out"] = out
                    continue
                e = char_el(cid, starts[k])
                key = {"f": fr(t)}
                if do == "exit":
                    e["out"] = fr(t) + 6; continue
                for kk in ("pose", "face", "facing", "look"):
                    if kk in act:
                        key[kk] = act[kk]
                if do == "turn" and "facing" not in act:
                    last = [x.get("facing") for x in e["keys"] if x.get("facing")]
                    key["facing"] = -(last[-1] if last else 1)
                if do == "move":
                    to = act.get("to") or [act.get("x"), act.get("y")]
                    if to[0] is not None:
                        key["x"] = to[0]
                    if to[1] is not None:
                        key["y"] = to[1]
                    key["walk"] = act.get("walk", True)
                    key["dur"] = int(round(float(act.get("dur", 0.8)) * fps))
                    if auto_sfx and key["walk"]:
                        n = max(1, int(float(act.get("dur", 0.8)) / 0.32))
                        for q in range(n):
                            sfx_events.append({"t": round(t + 0.1 + q * 0.32, 3), "kind": "step", "gain_db": -12 + level})
                elif "dur" in act:
                    key["dur"] = int(round(float(act["dur"]) * fps))
                e["keys"].append(key)
                continue
            if do == "camera":
                cam.append({"f": fr(t), "zoom": float(act.get("zoom", 1)), "x": float(act.get("x", 0.5)), "y": float(act.get("y", 0.5)),
                            "dur": int(round(float(act.get("dur", 0.8)) * fps))})
                continue
            if do == "sfx":
                sfx_events.append({"t": round(t, 3), "kind": act["kind"], "gain_db": float(act.get("gain", 0)) + level, **({"dur": act["dur"]} if "dur" in act else {})})
                continue
            if do == "hide":
                for e in els:
                    if e["id"] == f"{sid}:{act.get('target')}" or e.get("char") == act.get("target"):
                        e["out"] = fr(t) + 6
                continue
            typ = "prop" if do == "image" else do
            e = {k2: v2 for k2, v2 in act.items() if k2 not in ("do", "at", "until", "delay")}
            e.update({"type": typ, "id": f"{sid}:{act.get('id', f'e{j + 1}')}", "in": fr(t), "out": out})
            if typ == "prop":
                src = act["src"]
                e["src"] = "upstream/" + src[9:] if src.startswith("upstream:") else f"project/{name}/" + src.replace("project:", "")
            if typ == "emote":
                e["target"] = act.get("target") or act.get("id")
            if typ in ("heading", "text", "counter", "sticky", "prop", "icon", "chart"):
                e.setdefault("x", 0.5); e.setdefault("y", (0.2 if portrait else 0.2) if typ == "heading" else 0.45)
            if typ in ("underline", "circle", "shape"):
                e.setdefault("x", 0.5); e.setdefault("y", 0.5)
            els.append(e)
            if auto_sfx:
                kind = {"prop": "pop", "icon": "ding" if act.get("name") == "check" else "pop", "sticky": "pop", "chart": "pop",
                        "arrow": "swoosh", "counter": "clink", "emote": None, "heading": "timpani" if style == "B4" and k == 0 else None}.get(typ)
                if kind:
                    sfx_events.append({"t": round(t, 3), "kind": kind, "gain_db": (-10 if kind in ("pop", "ding") else -14 if kind == "swoosh" else -8) + level})
        # remember where everyone ended for the next scene
        for cid, e in chars.items():
            st = {}
            for key in e["keys"]:
                for kk in ("x", "y", "pose", "face", "facing", "scale"):
                    if kk in key:
                        st[kk] = key[kk]
            cstate[cid] = st
        tr = sc.get("transition", T.get("transition", "fade"))
        if k > 0 and auto_sfx and tr != "cut":
            sfx_events.append({"t": round(starts[k], 3), "kind": "swoosh", "gain_db": -16 + level})
        scenes_out.append({"id": sid, "start": s0, "end": s1, "transition": tr, "bg": sc.get("bg", {}), "camera": sorted(cam, key=lambda c: c["f"]), "elements": els})

    # 5. captions
    cues = []
    for toks in line_tokens:
        for text, cs, ce in caption_cues(toks, max_chars, soft_chars):
            cues.append({"text": text, "start": max(0, int(round((cs - 0.05) * fps))), "end": int(round((ce + 0.3) * fps))})
    for i in range(len(cues) - 1):
        cues[i]["end"] = min(cues[i]["end"], cues[i + 1]["start"])
    for c in cues:
        c["end"] = min(max(c["end"], c["start"] + 6), frames)
        if len(c["text"]) > max_chars:
            warn(f"caption longer than {max_chars} chars (one word too long?): {c['text']!r}")

    tl = {"version": 1, "project": name, "title": v.get("title", name), "style": style, "aspect": aspect, "fps": fps, "width": W, "height": H,
          "frames": frames, "captions": v.get("captions", True), "label": v.get("label", v.get("title", "")) if style == "B3" else "",
          "cast": cast, "scenes": scenes_out, "cues": cues}
    json.dump(tl, open(os.path.join(a.out, "timeline.json"), "w"), indent=1)

    # project assets for the renderer
    src_assets = os.path.join(pdir, "assets")
    if os.path.isdir(src_assets):
        dst = os.path.join(ROOT, "public", "project", name)
        shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src_assets, dst)

    # 6. sound cues for audio/auto_score.py
    music = v.get("music") or {}
    mood = music.get("mood", T.get("music", "calm"))
    beds = [{"kind": b, "start": 0, "end": round(total, 3), "gain_db": float(music.get("bed_level", -2))} for b in ([music["bed"]] if isinstance(music.get("bed"), str) else music.get("bed", [])) if b in BEDS]
    json.dump({"events": sorted(sfx_events, key=lambda e: e["t"]), "beds": beds, "music": {"mood": mood, **({"bpm": music["bpm"]} if "bpm" in music else {}), **({"key": music["key"]} if "key" in music else {})}},
              open(os.path.join(a.out, "cues.json"), "w"), indent=1)

    def ts(fr_):
        x = fr_ / fps; return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round((x % 1) * 1000)) % 1000:03d}"
    with open(os.path.join(a.out, "captions.srt"), "w") as fh:
        for i, c in enumerate(cues):
            fh.write(f"{i + 1}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n\n")

    music_db = float(music.get("level", {"B1": -16, "B2": -13, "B3": -12, "B4": -11}[style]))
    env = {"name": name, "style": style, "aspect": aspect, "fps": fps, "frames": frames, "duration": round(frames / fps, 4), "width": W, "height": H,
           "mood": mood, "music_db": music_db, "lufs": float(v.get("loudness", -14)), "sfx_db": -6, "seed": int(v.get("seed", 1)), "estimate": int(a.estimate)}
    open(os.path.join(a.out, "plan.env"), "w").write("".join(f"{k2}={v2}\n" for k2, v2 in env.items()))

    md = [f"## plan: {name}", "", f"- style **{style}** ({T['name']}), {aspect} {W}x{H} @ {fps} fps, **{frames} frames = {frames / fps:.2f} s**",
          f"- voice `{voice}` speed {speed}{' (ESTIMATED timing, no voice)' if a.estimate else ''}; heard {len(heard)} words, matched {n_script - unmatched} of {n_script} script words",
          f"- captions: {len(cues)} cues, max {max_chars} chars per line; music **{mood}** at {music_db:+.0f} LU vs voice; {len(sfx_events)} SFX cues",
          "", "| scene | start s | end s | narration |", "|---|---|---|---|"]
    for k, sc in enumerate(scenes_out):
        md.append(f"| {sc['id']} | {sc['start'] / fps:.2f} | {sc['end'] / fps:.2f} | {' / '.join(lines_of(scenes_in[k]))[:90]} |")
    if warnings:
        md += ["", "### warnings"] + [f"- {w_}" for w_ in warnings]
    open(os.path.join(a.out, "plan.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
