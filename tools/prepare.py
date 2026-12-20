#!/usr/bin/env python3
"""STIICK prepare: projects/<name>/project.json -> build/<name>/project.json, a ready upstream Code Engine B manifest.

  python tools/prepare.py <name> [--out build] [--estimate]

A STIICK project IS an upstream B1-B4 manifest (see upstream references/autopilot-runtime.md and
examples/b1/project.json) plus one optional "stiick" block that this script removes:

  "stiick": {
    "upstream_files": {"narration.m4a": "examples/b1/narration.m4a"},   copy files from the pinned upstream skill
    "tts":   {"voice": "am_michael", "speed": 1.0, "lang": "a"},         narrate with Kokoro (needs shots[].say)
    "music": {"mood": "calm", "db": -14} | "none",                      original procedural bed (audio/auto_score.py)
    "sfx":   "auto" | "none",                                           soft pop on reveals, whoosh on cuts
    "lufs":  -15,                                                       mix loudness target
    "gap":   0.45                                                       silence between shots (s)
  }

Two ways to give the voice:
  * recorded/bundled: "voice": {"path": ...}, "captions" and numeric shot start/end, exactly as upstream. Copied as is.
  * TTS: every shot has "say": "<narration>", and no start/end. Kokoro voices each shot, faster-whisper (no
    initial_prompt) times every word, shot start/end follow the speech, captions are grouped from the timed words by
    upstream's own `autopilot.mjs captions`, and music/SFX/voice are mixed to the loudness target. Layer "from"/"to"
    and key "t" may then be a spoken word instead of seconds: "camera", "camera#2" (2nd time in the shot),
    "camera+0.2", "end", "end-0.5". Numbers stay seconds from the shot start, as upstream.
    A layer may carry "sfx": "<kind>" (or "none") for its entrance.

--estimate skips Kokoro/whisper (silent track, timing from word counts): used by preview.yml for quick stills.
Writes build/<name>/project.json (+ audio, words.json, captions.srt), build/plan.md and build/plan.env.
"""
import argparse, copy, difflib, json, math, os, re, shutil, subprocess, sys, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.environ.get("STICKMAN_ROOT") or os.path.join(ROOT, "upstream/skills/directing-stickman-videos")
SR = 48000
SFX_KINDS = {"whoosh", "pop", "ding", "chime", "boot", "step", "stomp", "hammer", "thump", "splash", "clink", "crack", "snare", "cymbal",
             "timpani", "oof", "whoa", "hurrah", "applause", "swoosh"}
MOODS = {"bright", "calm", "tense", "march"}


def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower().replace("’", "'"))
def tokens_of(text): return [t for t in text.split() if t.strip()]


def walk(layers):
    for l in layers or []:
        yield l
        yield from walk(l.get("children"))


# ------------------------------------------------------------------ voice (Kokoro) + word timings (faster-whisper)
def synth(shots, tts, gap, est):
    lead = 0.3
    t, placed, clips = lead, [], []
    pipe = None
    if not est:
        import numpy as np
        from scipy.signal import resample_poly
        from kokoro import KPipeline
        voice = tts.get("voice", "am_michael")
        pipe = KPipeline(lang_code=tts.get("lang", voice[0] if voice[0] in "abefhijpz" else "a"))
    speed = float(tts.get("speed", 1.0))
    for k, sh in enumerate(shots):
        if k:
            t += gap + float(shots[k - 1].get("after", 0))
        text = sh["say"].strip()
        if est:
            d = 0.3 + len(tokens_of(text)) / 2.6 / speed
        else:
            import numpy as np
            parts = [np.asarray(r.audio, dtype=np.float32) for r in pipe(text, voice=tts.get("voice", "am_michael"), speed=speed)]
            x = resample_poly(np.concatenate(parts), 2, 1)
            clips.append((t, x)); d = len(x) / SR
        placed.append((text, t, t + d)); t += d
    total = round(t + 0.8 + float(shots[-1].get("after", 0)), 3)
    track = None
    if not est:
        import numpy as np
        track = np.zeros(int(round(total * SR)), np.float32)
        for s0, x in clips:
            i = int(round(s0 * SR)); track[i:i + len(x)] += x[: len(track) - i]
        track *= 0.5 / (np.abs(track).max() + 1e-9)
    return placed, track, total


def whisper_words(wav, model):
    # no initial_prompt and no conditioning on previous text: with the script as a prompt whisper skipped
    # most of the narration and looped on the last sentence
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(wav, word_timestamps=True, language="en", beam_size=5, condition_on_previous_text=False)
    return [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)) for sg in segs for w in sg.words]


def align_line(text, ls, le, heard):
    """Script tokens of one line -> [[token, start, end]] using heard words; unmatched words are interpolated."""
    toks = tokens_of(text)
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
        out.append([tk, max(s, ls - 0.08), max(e, ls)])   # whisper often starts the first word at 0.0 of a segment
    for i in range(1, len(out)):  # monotonic, no overlap (upstream groupWords requires it)
        out[i][1] = max(out[i][1], out[i - 1][2] + 0.001); out[i][2] = max(out[i][2], out[i][1] + 0.05)
    return out, len(toks) - len(matched)


def silent_wav(path, seconds):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"\0\0" * int(round(seconds * SR)))


def srt(cues):
    def ts(x):
        ms = int(round(x * 1000)); return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    return "\n".join(f"{i + 1}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n" for i, c in enumerate(cues))


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default="build")
    ap.add_argument("--estimate", action="store_true")
    a = ap.parse_args()
    src = a.project if os.path.isdir(a.project) else os.path.join(ROOT, "projects", a.project)
    name = os.path.basename(os.path.normpath(src))
    pj = os.path.join(src, "project.json")
    if not os.path.isfile(pj):
        sys.exit(f"no project.json in {src}")
    p = json.load(open(pj, encoding="utf-8"))
    st = p.pop("stiick", {}) or {}
    dest = os.path.join(a.out, name)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("project.json", "output", "up"))
    for rel, up in (st.get("upstream_files") or {}).items():
        f = os.path.join(SKILL, up)
        if not os.path.isfile(f):
            sys.exit(f"upstream file {up} not found in {SKILL} (is it in upstream.lock.json include?)")
        os.makedirs(os.path.dirname(os.path.join(dest, rel)) or dest, exist_ok=True)
        shutil.copy(f, os.path.join(dest, rel))
    tts_mode = any("say" in sh for sh in p.get("shots", []))
    report = [f"# {name}: {p.get('style')} {p.get('width')}x{p.get('height')} @ {p.get('fps')} fps", ""]
    env = {"name": name, "style": p.get("style", ""), "tts": "yes" if tts_mode else "no", "project": os.path.join(dest, "project.json")}

    if not tts_mode:
        report.append("Voice, captions and shot timing come from the project itself (no TTS).")
    else:
        if not all(sh.get("say", "").strip() for sh in p["shots"]):
            sys.exit("TTS project: every shot needs a non-empty 'say'")
        tts = st.get("tts") or {}
        gap = float(st.get("gap", 0.45))
        shots = p["shots"]
        placed, track, total = synth(shots, tts, gap, a.estimate)
        heard = []
        voice_wav = os.path.join(dest, "voice.wav")
        if track is not None:
            import soundfile as sf
            sf.write(voice_wav, track, SR, subtype="PCM_16")
            heard = whisper_words(voice_wav, st.get("whisper_model", "small.en"))
        # each heard word belongs to the line whose window holds its middle
        by_line = {i: [] for i in range(len(placed))}
        for w in heard:
            mid = (w["s"] + w["e"]) / 2
            best = min(range(len(placed)), key=lambda i: 0 if placed[i][1] - 0.2 <= mid <= placed[i][2] + 0.2 else min(abs(mid - placed[i][1]), abs(mid - placed[i][2])) + 1)
            by_line[best].append(w)
        line_tokens, unmatched = [], 0
        for i, (text, ls, le) in enumerate(placed):
            toks, um = align_line(text, ls, le, by_line[i]); line_tokens.append(toks); unmatched += um
        for i in range(1, len(line_tokens)):  # keep the whole film monotonic across lines too
            if line_tokens[i] and line_tokens[i - 1] and line_tokens[i][0][1] < line_tokens[i - 1][-1][2]:
                line_tokens[i][0][1] = line_tokens[i - 1][-1][2] + 0.001
                for j in range(1, len(line_tokens[i])):
                    line_tokens[i][j][1] = max(line_tokens[i][j][1], line_tokens[i][j - 1][2] + 0.001)
                    line_tokens[i][j][2] = max(line_tokens[i][j][2], line_tokens[i][j][1] + 0.05)
        n_words = sum(len(t) for t in line_tokens)
        if heard and unmatched > 0.4 * n_words:
            print(f"::warning::only {n_words - unmatched} of {n_words} script words were heard; the rest are interpolated")
        # shot ranges follow the speech
        starts = [0.0]
        for k in range(1, len(shots)):
            starts.append(round(max(line_tokens[k][0][1] - 0.2, line_tokens[k - 1][-1][2] + 0.05), 3))
        ends = starts[1:] + [total]

        def resolve(k, spec, where):
            if isinstance(spec, (int, float)):
                return float(spec)
            m = re.match(r"^\s*(.*?)(?:#(\d+))?\s*([+-]\s*\d+(?:\.\d+)?)?\s*$", str(spec))
            phrase, nth, off = m.group(1).strip(), int(m.group(2) or 1), float((m.group(3) or "0").replace(" ", ""))
            toks = line_tokens[k]
            if phrase == "end":
                t = toks[-1][2]
            elif phrase in ("", "start"):
                t = starts[k]
            else:
                want = [norm(x) for x in phrase.split() if norm(x)]
                hits = [i for i in range(len(toks)) if [norm(x[0]) for x in toks[i:i + len(want)]] == want]
                if len(hits) < nth:
                    sys.exit(f"shot {k} {where}: word {phrase!r} (#{nth}) is not in this shot's 'say'")
                t = toks[hits[nth - 1]][1]
            return t + off - starts[k]

        cues = {"events": [], "beds": []}
        auto = st.get("sfx", "auto") != "none"
        for k, sh in enumerate(shots):
            span = round(ends[k] - starts[k], 3)
            for l in walk(sh.get("layers")):
                for fld in ("from", "to"):
                    if fld in l:
                        l[fld] = round(min(span, max(0.0, resolve(k, l[fld], f"layer {fld}"))), 3)
                prev = -1.0
                for key in l.get("keys") or []:
                    key["t"] = round(min(span, max(0.0, resolve(k, key["t"], "key t"))), 3)
                    if key["t"] <= prev:
                        key["t"] = round(prev + 0.01, 3)
                    prev = key["t"]
                kind = l.pop("sfx", None)
                if kind == "none":
                    continue
                if kind and kind not in SFX_KINDS:
                    sys.exit(f"shot {k}: unknown sfx {kind!r}; kinds: {sorted(SFX_KINDS)}")
                if kind or (auto and l.get("type") in ("image", "pose") and l.get("from", 0) > 0.05):
                    cues["events"].append({"t": round(starts[k] + l.get("from", 0), 3), "kind": kind or "pop", "gain_db": 0 if kind else -9})
            if auto and k:
                cues["events"].append({"t": round(starts[k], 3), "kind": "whoosh", "gain_db": -12, "dur": 0.45})
            sh.pop("say", None); sh.pop("after", None)
            sh["start"], sh["end"] = starts[k], round(ends[k], 3)
        cues["events"].sort(key=lambda e: e["t"])
        music = st.get("music", {"mood": "calm"})
        mood = "none" if music == "none" else (music or {}).get("mood", "calm")
        if mood not in MOODS | {"none"}:
            sys.exit(f"stiick.music.mood must be one of {sorted(MOODS)} or 'none'")
        json.dump(cues, open(os.path.join(dest, "cues.json"), "w"), indent=1)
        words = [{"word": t[0], "start": round(t[1], 3), "end": round(t[2], 3)} for toks in line_tokens for t in toks]
        for i in range(1, len(words)):
            words[i]["start"] = max(words[i]["start"], words[i - 1]["end"]); words[i]["end"] = max(words[i]["end"], round(words[i]["start"] + 0.01, 3))
        json.dump({"words": words}, open(os.path.join(dest, "words.json"), "w"), indent=0)
        # captions: upstream's own phrase grouping of the timed words
        if "captions" not in p:
            cap = os.path.join(dest, "captions.json")
            if os.path.exists(cap):
                os.remove(cap)
            r = subprocess.run(["node", os.path.join(SKILL, "scripts/autopilot.mjs"), "captions", os.path.join(dest, "words.json"), cap],
                               capture_output=True, text=True)
            if r.returncode:
                sys.exit("upstream captions failed: " + r.stderr[-1500:])
            p["captions"] = [{"start": round(c["start"], 3), "end": round(min(c["end"], total), 3), "text": c["text"]} for c in json.load(open(cap))]
            os.remove(cap)
        open(os.path.join(dest, "captions.srt"), "w").write(srt(p["captions"]))
        # the mix (voice + music + SFX at the loudness target) is the track upstream muxes, marked contains_sfx
        mix = os.path.join(dest, "mix.wav")
        if a.estimate:
            silent_wav(mix, total)
        else:
            outd = os.path.join(a.out, "audio")
            cmd = [sys.executable, os.path.join(ROOT, "audio/auto_score.py"), "--duration", str(total), "--out", outd, "--voice", voice_wav,
                   "--cues", os.path.join(dest, "cues.json"), "--mood", mood, "--music-db", str((music if isinstance(music, dict) else {}).get("db", -14)),
                   "--lufs", str(st.get("lufs", -15)), "--seed", str(st.get("seed", 1))]
            print(" ".join(cmd)); subprocess.run(cmd, check=True)
            shutil.copy(os.path.join(outd, "mix.wav"), mix)
            if os.path.exists(os.path.join(outd, "cues.md")):
                report += ["", "## Sound", open(os.path.join(outd, "cues.md")).read()]
        p["voice"] = {"path": "mix.wav", "lead": 0, "tail": 0, "contains_sfx": True}
        p.pop("sfx", None)
        report += [f"TTS: Kokoro {tts.get('voice', 'am_michael')} x{tts.get('speed', 1.0)}{' (ESTIMATED timing, silent)' if a.estimate else ''}; "
                   f"{len(heard)} words heard, {n_words - unmatched}/{n_words} script words matched; {total:.2f} s", "",
                   "| shot | start | end | say |", "|---|---|---|---|"]
        for k, (text, _, _) in enumerate(placed):
            report.append(f"| {k} | {starts[k]:.2f} | {ends[k]:.2f} | {text} |")
        env["lufs"] = str(st.get("lufs", -15))
    json.dump(p, open(os.path.join(dest, "project.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    report += ["", f"{len(p.get('shots', []))} shots, {len(p.get('captions', []))} captions"]
    open(os.path.join(a.out, "plan.md"), "w").write("\n".join(report) + "\n")
    with open(os.path.join(a.out, "plan.env"), "w") as f:
        for k, v in env.items():
            f.write(f"{k}={v}\n")
    print("\n".join(report))


main()
