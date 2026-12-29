#!/usr/bin/env python3
"""STIICK driver around nocodehack/animation-engine (ModernGL), pinned in locks/animation-engine.json and fetched
to ./upstream-ae/src by engines/moderngl/tools/fetch.sh. The engine itself runs unmodified; this file only
  * chooses the headless GL backend (AE_GL_BACKEND=egl on Mesa llvmpipe, or the default x11 under xvfb-run),
  * lays out a story folder the engine understands (scene.py, voice.mp3, words.json) from projects/<name>/,
  * renders one frame range per machine with the engine's own Renderer.draw() (frames are pure functions of time,
    so a range equals the same frames of a full render) and encodes it like engine.export.render (no audio),
  * makes the engine's own soundtrack (engine.audio.mix) once for the whole film,
  * runs the engine's CLI (still / sheet / check) with the same backend.

  * builds one story folder per style: build/story-B (the engine exactly: its camera, captions, -14 LUFS mix),
    build/story-C (the same scene wrapped with mromidev's camera grammar, grammar.py; no captions; mromidev's
    score + SFX + ducking mix at -15 LUFS through engines/three/audio/score.py) and build/story-H, the HOUSE style
    (the default): style C's picture and sound pipeline with the user's rules - captions switch (off by default,
    safe-zone placement when on), a score + ambience chosen per story (project.json "mood" / "music" / "ambience"),
    wide framing with no creep and at most 2 gentle punch-ins that ease back out, impact kicks + crossfades kept,
    louder SFX, soft background blur on close / medium shots.

  python3 engines/moderngl/tools/ae.py prepare <project> [--estimate] [--styles B,C] -> build/story-<S>/, plan.json, shots.json
  python3 engines/moderngl/tools/ae.py render --style B --from A --to B --out part.mp4 [--quality preview]
  python3 engines/moderngl/tools/ae.py mix --style B|C --out mix.wav
  python3 engines/moderngl/tools/ae.py engine <upstream CLI args...>      (e.g. check build/story-B --video final/x.mp4)
"""
import argparse, json, math, os, re, runpy, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
UP = ROOT / "upstream-ae" / "src"
BUILD = ROOT / "build"
STORY = BUILD / "story"
SIZES = {"draft": 540, "preview": 1080, "final": 2160}
sys.path.insert(0, str(UP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
STYLES = ("B", "C", "H")


def gl_patch():
    """moderngl picks x11 on Linux; on a headless runner EGL (Mesa llvmpipe) needs no display at all."""
    import moderngl
    backend = os.environ.get("AE_GL_BACKEND", "").strip()
    if backend and not getattr(moderngl, "_stiick", False):
        orig = moderngl.create_standalone_context

        def ctx(*a, **k):
            k.setdefault("backend", backend)
            return orig(*a, **k)

        moderngl.create_standalone_context = ctx
        moderngl._stiick = True


FEATURE_DEFAULTS = dict(music=True, sfx=True, ambience=True, narration=True, captions=False)


def features(P, override=None):
    """the project's on/off switches: project.json "features" (or "audio") {music, sfx, ambience, narration, captions},
    the legacy top-level "captions", then the workflow input / STIICK_FEATURES ("music=off,ambience=on", also
    true/false/1/0) on top. Audio switches only change the mix; captions change the picture (and the clip hashes)."""
    f = dict(FEATURE_DEFAULTS)
    if "captions" in P:
        f["captions"] = bool(P["captions"])
    for key in ("audio", "features"):
        for k, v in (P.get(key) or {}).items():
            if k in f:
                f[k] = bool(v)
    raw = os.environ.get("STIICK_FEATURES", "") if override is None else override
    for part in re.split(r"[,\s]+", raw.strip()):
        if not part:
            continue
        k, _, v = part.partition("=")
        k = k.strip().lower()
        if k not in f:
            sys.exit(f"unknown feature {k!r} (known: {', '.join(f)})")
        f[k] = v.strip().lower() in ("1", "true", "on", "yes", "")
    return f


def powder_guard(allow):
    """house rule: the engine's soft translucent powder cloud (Air.powder) is banned unless the project opts in with
    "allow_powder": true; a call fails the frame instead of drawing milky patches (lint.py catches it statically too)"""
    from engine.effects import Air
    if allow or getattr(Air, "_stiick_guard", False):
        return

    def banned(self, *a, **k):
        raise RuntimeError("air.powder is banned by the house effects rule (soft translucent cloud); use stiick_fx.debris / "
                           "flecks (solid pieces) or set \"allow_powder\": true in project.json")
    Air.powder = banned
    Air._stiick_guard = True


def _allow_powder():
    try:
        plan = json.load(open(BUILD / "plan.json"))
        P = json.load(open(ROOT / "projects" / plan["name"] / "project.json", encoding="utf-8"))
        return bool(P.get("allow_powder", False))
    except Exception:  # noqa: BLE001
        return False


def load_scene(folder=STORY, allow_powder=None):
    powder_guard(_allow_powder() if allow_powder is None else allow_powder)
    sys.path.insert(0, str(folder))
    scene = runpy.run_path(str(folder / "scene.py"))["scene"]
    return scene


def script_spelling(words, script):
    """Keep the recogniser's times but the script's spelling (captions read "Dew", not "Du"): wherever the heard words
    and the script words differ one-for-one, the script word is used."""
    import difflib
    ref = re.findall(r"\S+", script)
    a, b = [_norm(x) for x in ref], [_norm(w["w"]) for w in words]
    out = [dict(w) for w in words]
    for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("equal", "replace") and j - i == l - k:
            for n in range(j - i):
                if a[i + n] != b[k + n]:
                    print(f"words: heard {words[k + n]['w']!r}, script says {ref[i + n]!r}")
                out[k + n]["w"] = ref[i + n]
    return out


def voice_key(P):
    """what the narration depends on: the script lines, the voice block and the voice / word-time code"""
    import hashlib
    v = P.get("voice", {})
    el = v.get("provider") == "elevenlabs" and bool(os.environ.get("ELEVENLABS_API_KEY", "").strip())
    h = hashlib.sha256(json.dumps(dict(script=P["script"], voice=v, eleven=el), sort_keys=True).encode())
    for f in ("pipeline/voice.py", "pipeline/words.py", "pipeline/requirements.txt"):
        h.update((ROOT / f).read_bytes())
    return h.hexdigest()[:20]


def strict_words(words):
    """faster-whisper times -> the engine's words.json contract: ordered, s <= e, no overlap, non-empty words."""
    out, last = [], 0.0
    for w in words:
        t = str(w["w"]).strip()
        if not t:
            continue
        s = max(float(w["s"]), last); e = max(float(w["e"]), s)
        out.append(dict(w=t, s=round(s, 3), e=round(e, 3))); last = e
    return out


def resolve_styles(P, arg):
    """H (house, the default), B, C or both (B,C): the produce/preview input, else the project's "style" """
    raw = (arg or os.environ.get("STIICK_STYLE", "") or P.get("style", "H")).upper().replace(" ", "")
    styles = ["B", "C"] if raw in ("BOTH", "B,C", "C,B", "BC") else [raw]
    for x in styles:
        if x not in STYLES:
            sys.exit(f"style must be H, B, C or both, not {raw!r}")
    return styles


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


def word_time(words, word, nth=1):
    k = 0
    for w in words:
        if _norm(w["w"]) == _norm(word):
            k += 1
            if k == nth:
                return float(w["s"])
    return None


def style_c(P, scene, words):
    """style.json for build/story-C: mromidev's camera grammar with its times resolved from the narration"""
    C = dict(P.get("styles", {}).get("C", {}))
    shift = scene.audio_start
    cfg = dict(style="C", creep=float(C.get("creep", 0.0025)), punch=[], kicks=[], xfade=C.get("xfade", 6), captions=False)
    for p in C.get("punch", []):
        t = p.get("t")
        if t is None:
            t = word_time(words, p["word"], p.get("nth", 1))
            if t is None:
                print(f"::warning::style C punch word {p['word']!r} not heard in the narration: skipped"); continue
            t -= shift
        cfg["punch"].append(dict(t=round(float(t), 3), rate=float(p.get("rate", 0.006)), n=int(p.get("n", 35)), word=p.get("word")))
    cues = list(scene.cues)
    for k in C.get("kicks", []):
        if "t" in k:
            ts = [float(k["t"])]
        elif "cue" in k:
            ts = [float(t) for t, c in cues if c == k["cue"]]
            if "nth" in k:
                ts = ts[int(k["nth"]) - 1: int(k["nth"])]
        else:
            t = word_time(words, k["word"], k.get("nth", 1))
            ts = [] if t is None else [t - shift]
        cfg["kicks"] += [[round(t, 3), float(k.get("g", 1.0))] for t in ts]
    return cfg


def resolve_kicks(spec, scene, words):
    cues, shift, out = list(scene.cues), scene.audio_start, []
    for k in spec:
        if "t" in k:
            ts = [float(k["t"])]
        elif "cue" in k:
            ts = [float(t) for t, c in cues if c == k["cue"]]
            if "nth" in k:
                ts = ts[int(k["nth"]) - 1: int(k["nth"])]
        else:
            t = word_time(words, k["word"], k.get("nth", 1))
            ts = [] if t is None else [t - shift]
        out += [[round(t, 3), float(k.get("g", 1.0))] for t in ts]
    return out


def style_h(P, scene, words):
    """style.json for build/story-H, the house style. project.json keys (all optional):
      "captions": false            one-word pop captions in a safe band, only when true
      "camera": {"creep": 0, "lens": {"shot": 1.2}, "punch": [{"word", "nth", "zoom" <= 1.25, "in", "hold", "out"}] (<= 2),
                 "kicks": [{"cue"|"word"|"t", "nth", "g"}], "xfade": 0 (house default: clean hard cuts) | n | {"shot": n}, "dof": 0.9}"""
    cam = dict(P.get("camera", {}))
    cfg = dict(style="H", creep=float(cam.get("creep", 0.0)), punch=[], bumps=[], kicks=resolve_kicks(cam.get("kicks", []), scene, words),
               xfade=cam.get("xfade", 0), lens=cam.get("lens", 1.0), dof=float(cam.get("dof", 0.9)), captions=features(P)["captions"],
               bg_blur=float(cam.get("bg_blur", 1.0)), close_blur=float(cam.get("close_blur", cam.get("bg_blur", 1.0))))
    punches = list(cam.get("punch", []))
    if len(punches) > 2:
        print(f"::warning::house style allows at most 2 punch-ins per short; using the first 2 of {len(punches)}")
        punches = punches[:2]
    for p in punches:
        t = p.get("t")
        if t is None:
            t = word_time(words, p["word"], p.get("nth", 1))
            if t is None:
                print(f"::warning::house punch word {p['word']!r} not heard in the narration: skipped"); continue
            t -= scene.audio_start
        cfg["bumps"].append(dict(t=round(float(t) + float(p.get("offset", 0)), 3), zoom=min(1.25, float(p.get("zoom", 1.12))),
                                 **{k: float(p.get(k, d)) for k, d in (("in", 12), ("hold", 12), ("out", 24))}, word=p.get("word")))
    return cfg


def make_style(P, st, scene, words, N):
    d = BUILD / f"story-{st}"
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(STORY, d, ignore=shutil.ignore_patterns("out", ".cache"))
    if st == "B":
        (d / "style.json").write_text(json.dumps(dict(style="B", captions=True), indent=1))
        return
    cfg = style_c(P, scene, words) if st == "C" else style_h(P, scene, words)
    (d / "style.json").write_text(json.dumps(cfg, indent=1))
    os.rename(d / "scene.py", d / "scene_base.py")
    shutil.copyfile(Path(__file__).resolve().parent / "grammar.py", d / "stiick_grammar.py")
    (d / "scene.py").write_text(
        f"# STIICK style {st}: the project's scene (scene_base.py) with mromidev/claude-animated-shorts' camera grammar\n"
        "# (stiick_grammar.py = engines/moderngl/tools/grammar.py, settings in style.json). Generated by ae.py prepare.\n"
        "import json, runpy, sys\nfrom pathlib import Path\n\n_d = Path(__file__).resolve().parent\nsys.path.insert(0, str(_d))\n"
        "from stiick_grammar import apply  # noqa: E402\n\n"
        "scene = apply(runpy.run_path(str(_d / \"scene_base.py\"))[\"scene\"], json.loads((_d / \"style.json\").read_text()))\n")
    sc = load_scene(d)
    import grammar
    if len(sc.frames()) != N:
        sys.exit(f"style {st} changed the frame count")
    meta = json.load(open(BUILD / "shots.json"))
    meta["xfade"] = [[a, b] for _, a, b, _ in grammar.xfade_spans(sc, cfg)]
    meta["planned"] = [[round(t * sc.fps), round(t * sc.fps) + 7] for t, _ in cfg["kicks"]]
    json.dump(meta, open(BUILD / f"qa-{st}.json", "w"))


def prepare(a):
    proj_dir = ROOT / "projects" / a.project
    P = json.load(open(proj_dir / "project.json", encoding="utf-8"))
    M = P.get("moderngl", {})
    if STORY.exists():
        shutil.rmtree(STORY)
    STORY.mkdir(parents=True)
    scene_src = M.get("scene", "scene.py")
    src = UP / scene_src[len("upstream:"):] if scene_src.startswith("upstream:") else proj_dir / scene_src
    shutil.copyfile(src, STORY / "scene.py")
    for f in proj_dir.iterdir():                       # extra shader files, story.md, brief.md
        if f.suffix in (".glsl", ".md") and f.name != "README.md":
            shutil.copyfile(f, STORY / f.name)
    (STORY / "script.txt").write_text(" ".join(P["script"]) + "\n", encoding="utf-8")
    (STORY / "lines.json").write_text(json.dumps(P["script"], indent=1, ensure_ascii=False), encoding="utf-8")
    # the action library + world helpers (a scene imports them as stiick_actions / stiick_props) and the story's scripted
    # actions (project.json "actions" -> actions.json; the scene resolves their times on words.json and
    # engines/moderngl/tools/action_check.py checks every one of them before anything renders)
    tools = Path(__file__).resolve().parent
    shutil.copyfile(tools / "actions.py", STORY / "stiick_actions.py")
    shutil.copyfile(tools / "props.py", STORY / "stiick_props.py")
    shutil.copyfile(tools / "fx.py", STORY / "stiick_fx.py")
    # acting kit (drawn cast, faces, gestures, props), one-take camera, storyboard (projects/<name>/storyboard.json)
    shutil.copyfile(tools / "toon.py", STORY / "stiick_toon.py")
    shutil.copyfile(tools / "sets.py", STORY / "stiick_sets.py")
    if P.get("assets"):
        # CC0 prop packs (locks/assets.json, sha256 pinned) -> one compact npz in the story (render machines get it
        # with the plan artifact and never download anything)
        subprocess.run([sys.executable, str(tools / "assets.py"), "build", str(proj_dir / "project.json"), str(STORY / "stiick_assets.npz")], check=True)
    shutil.copyfile(tools / "onetake.py", STORY / "stiick_onetake.py")
    shutil.copyfile(tools / "storyboard.py", STORY / "stiick_storyboard.py")
    if (proj_dir / "storyboard.json").exists():
        shutil.copyfile(proj_dir / "storyboard.json", STORY / "storyboard.json")
    (STORY / "actions.json").write_text(json.dumps(P.get("actions", []), indent=1), encoding="utf-8")
    V = P.get("voice", {})
    provider = V.get("provider", "kokoro")
    if a.estimate:
        # stills only: a 3.7 words/s guess, a silent voice
        t, words = V.get("lead", 0.12), []
        for w in " ".join(P["script"]).split():
            words.append(dict(w=w, s=round(t, 3), e=round(t + 0.22, 3))); t += 1 / 3.7
        json.dump(words, open(STORY / "words.json", "w"), indent=1)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "1", "-b:a", "128k", str(STORY / "voice.mp3")], check=True)
    elif provider == "upstream":
        # the example's own recording + word times, as the engine ships them
        ex = UP / "examples" / M["example"]
        shutil.copyfile(ex / "voice.mp3", STORY / "voice.mp3"); shutil.copyfile(ex / "words.json", STORY / "words.json")
    else:
        # Kokoro, or ElevenLabs when the project asks for it AND the secret exists (pipeline/voice.py decides; no key
        # = Kokoro with a warning); word times always come from faster-whisper, line starts from fit.json
        vd = BUILD / "voice"
        key = voice_key(P)
        if (vd / "key.txt").exists() and (vd / "key.txt").read_text().strip() == key and (vd / "words.json").exists():
            print(f"voice: reusing the cached narration {key} (same script and voice settings: word times stay identical)")
        else:
            subprocess.run([sys.executable, str(ROOT / "pipeline/voice.py"), str(proj_dir / "project.json"), "--out", str(vd)], check=True)
            subprocess.run([sys.executable, str(ROOT / "pipeline/words.py"), str(vd / "voice.wav"), str(proj_dir / "project.json")], check=True)
            (vd / "key.txt").write_text(key + "\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(vd / "voice.wav"), "-ac", "1", "-ar", "44100", "-b:a", "192k", str(STORY / "voice.mp3")], check=True)
        words = strict_words(script_spelling(json.load(open(vd / "words.json")), " ".join(P["script"])))
        json.dump(words, open(STORY / "words.json", "w"), indent=2, ensure_ascii=False)
    if (BUILD / "voice" / "fit.json").exists() and not a.estimate:
        # the exact start (and length) of every script line as voice.py placed it: scenes key line starts on these
        shutil.copyfile(BUILD / "voice" / "fit.json", STORY / "fit.json")
    from engine.voice import _validate
    words = _validate(json.load(open(STORY / "words.json", encoding="utf-8-sig")))
    scene = load_scene()
    if isinstance(scene, dict):
        sys.exit("STIICK renders one film per project: export a single Scene (variants: one project each)")
    N = len(scene.frames())
    shots = [dict(id=i + 1, name=s.name, a=s_.start, b=s_.stop) for i, (s, s_) in enumerate((s, scene.frames(s.name)) for s in scene.shots)]
    json.dump(dict(shots=[dict(id=s["id"], a=s["a"], b=s["b"]) for s in shots]), open(BUILD / "shots.json", "w"))
    styles = resolve_styles(P, a.styles)
    for st in styles:
        make_style(P, st, scene, words, N)
    q = M.get("quality", "preview")
    plan = dict(name=a.project, engine="moderngl", family="moderngl", frames=N, fps=scene.fps, quality=q, size=f"{SIZES[q]}x{SIZES[q] * 16 // 9}",
                length=scene.length, audio_start=scene.audio_start, words=len(words), shots=shots, estimate=bool(a.estimate), styles=styles)
    json.dump(plan, open(BUILD / "plan.json", "w"), indent=1)
    lines = [f"# {a.project}: {N} frames = {N / scene.fps:.2f} s at {scene.fps} fps, {len(shots)} shots, {len(words)} words, quality {q}, styles {','.join(styles)}", "",
             "| shot | name | frames | seconds |", "|---|---|---|---|"]
    lines += [f"| {s['id']} | {s['name']} | {s['a']}-{s['b']} | {s['a'] / 30:.2f}-{s['b'] / 30:.2f} |" for s in shots]
    lines += ["", "words: " + " ".join(f"{w['w']}@{w['s']:.2f}" for w in words)]
    if "H" in styles:
        c = json.load(open(BUILD / "story-H" / "style.json"))
        lines += ["", f"house style H: captions {'on' if c['captions'] else 'off'}; creep {c['creep'] * 100:.2f} %/f; lens {c['lens']}; punch-ins "
                  + (", ".join(f"{p.get('word') or ''}@{p['t']:.2f}s x{p['zoom']}" for p in c["bumps"]) or "none")
                  + "; kicks " + ", ".join(f"{k[0]:.2f}s x{k[1]}" for k in c["kicks"]) + f"; crossfade {c['xfade']} f; dof {c['dof']}"]
    if "C" in styles:
        c = json.load(open(BUILD / "story-C" / "style.json"))
        lines += ["", f"style C: creep {c['creep'] * 100:.2f} %/f; punch " + ", ".join(f"{p.get('word') or ''}@{p['t']:.2f}s" for p in c["punch"])
                  + "; kicks " + ", ".join(f"{k[0]:.2f}s x{k[1]}" for k in c["kicks"]) + f"; crossfade {c['xfade']} f"]
    (BUILD / "timeline.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def render(a):
    """frames A..B (or, card-dealing, every J-th frame of build/deal-<style>.json starting at index I) -> one video.
    Contiguous ranges are encoded like engine.export.render (H.264 crf 14, bt709, yuv420p); a card-dealt part is
    encoded LOSSLESS (libx264rgb qp 0, bgr24, .mkv) because the final job re-encodes it once, in film order
    (engines/moderngl/tools/deal.py merge). Render mode: STIICK_RENDER_MODE (qmode.py; default Q, V0 = shipped)."""
    gl_patch()
    import moderngl
    from engine.audio import ffmpeg
    from engine.renderer import Renderer
    story = BUILD / f"story-{a.style}"
    scene = load_scene(story)
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    w = SIZES[a.quality]; h = w * 16 // 9
    import qmode
    mode = qmode.render_mode() if a.style in ("C", "H") else "V0"
    t_setup = time.monotonic()
    if a.style in ("C", "H"):
        import grammar
        r = qmode.wrap(grammar.styled_renderer(Renderer), mode)(scene, w, json.load(open(story / "style.json")), words)
    else:
        r = Renderer(scene, w, words)          # the engine as shipped: its camera and its one-word captions
    print("style", a.style, "render mode", mode, flush=True)
    print("GL", r.ctx.info["GL_VERSION"], "|", r.ctx.info["GL_RENDERER"], flush=True)
    if a.deal_file:
        d = json.load(open(a.deal_file))
        frames = d["frames"][a.deal::d["jobs"]]
        enc = ["-c:v", "libx264rgb", "-preset", "veryfast", "-qp", "0", "-pix_fmt", "bgr24"]
    else:
        frames = list(range(a.start, a.stop + 1))
        enc = ["-c:v", "libx264", "-preset", "fast" if w < 2160 else "slow", "-threads", "4", "-crf", "17" if w == 540 else "14",
               "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-movflags", "+faststart"]
    cmd = [ffmpeg(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pixel_format", "bgr24", "-s", f"{w}x{h}", "-r", str(scene.fps), "-i", "-",
           *enc, a.out]
    t0 = time.monotonic()
    per = []
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as pipe:
            for i, f in enumerate(frames):
                tf = time.monotonic()
                pipe.stdin.write(r.draw(f).tobytes())
                per.append(round(time.monotonic() - tf, 3))
                if i % 5 == 0:
                    print(f"frame {f} ({i + 1}/{len(frames)}) {time.monotonic() - t0:.1f}s", flush=True)
            pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError("H.264 encode failed")
    finally:
        r.ctx.release()
    loop = time.monotonic() - t0
    print(f"{a.out}: {len(frames)} frames in {loop:.1f}s")
    if a.timing:
        steady = per[1:] or per
        info = dict(out=os.path.basename(a.out), mode=mode, style=a.style, frames=len(frames), first=frames[0] if frames else None,
                    last=frames[-1] if frames else None, deal=a.deal if a.deal_file else None, setup_s=round(t0 - t_setup, 2),
                    loop_s=round(loop, 2), s_per_frame=round(loop / max(1, len(frames)), 3),
                    s_per_frame_steady=round(sum(steady) / max(1, len(steady)), 3), per_frame_s=per, cpu=cpu_model(), nproc=os.cpu_count(),
                    split_mean_s={k: round(sum(x[k] for x in r.split) / len(r.split), 3) for k in ("geom", "gl", "read")} if getattr(r, "split", None) else None)
        Path(a.timing).parent.mkdir(parents=True, exist_ok=True)
        Path(a.timing).write_text(json.dumps(info, indent=1))


def cpu_model():
    try:
        for l in subprocess.check_output(["lscpu"], text=True).splitlines():
            if l.startswith("Model name:"):
                return l.split(":", 1)[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return ""



def mix(a):
    story = BUILD / f"story-{a.style}"
    scene = load_scene(story)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    if a.style == "B":
        # nocodehack: synthesized cues + pizzicato waltz + voice, mastered to -14 LUFS (engine.audio.mix)
        from engine.audio import mix as engine_mix
        engine_mix(scene, story / "voice.mp3", scene.frames(), Path(a.out))
    elif a.style == "C":
        mix_c(scene, story, Path(a.out))
    else:
        mix_h(scene, story, Path(a.out))
    print("mix", a.style, a.out)


LIGHT_C = {"noon": "day", "alpine": "day", "dawn": "golden", "dusk": "golden", "night": "golden"}


def mix_c(scene, story, out):
    """mromidev/claude-animated-shorts templates/audio: original march-band score + synthesized SFX + the voice, music
    ducked under the words, -15 LUFS, true peak <= -1.2 dBTP (engines/three/audio/score.py runs upstream's own
    instruments.py / sfx_gen.py / dsp.py). The scene's cue list is mapped onto upstream's SFX generators."""
    plan = json.load(open(BUILD / "plan.json"))
    P = json.load(open(ROOT / "projects" / plan["name"] / "project.json", encoding="utf-8"))
    C = P.get("styles", {}).get("C", {})
    cfg = json.load(open(story / "style.json"))
    if scene.audio_start:
        sys.exit("style C mixes the Kokoro narration from 0 s: audio_start must be 0")
    if not (BUILD / "voice" / "voice.wav").exists():
        sys.exit("style C needs the Kokoro narration (build/voice/voice.wav)")
    import grammar
    faded = {k for k, *_ in grammar.xfade_spans(scene, cfg)}
    shots = []
    for k, s in enumerate(scene.shots):
        r = scene.frames(s.name)
        shots.append(dict(a=r.start, b=r.stop, light=LIGHT_C.get(s.light, "day"), cams=[], xfade=k in faded))
    music = json.loads(json.dumps(C.get("music", {})))
    music.setdefault("lufs", -15.0)
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    for item in music.get("sections", []) + music.get("hits", []):
        if "word" in item:            # a section or hit keyed to a spoken word
            t = word_time(words, item["word"], item.get("nth", 1))
            if t is None:
                sys.exit(f"style C music: word {item['word']!r} not heard in the narration")
            item["t"] = round(t + float(item.get("offset", 0)), 3)
    hits, sfx = list(music.get("hits", [])), []
    kick_t = [k[0] for k in cfg.get("kicks", [])]
    MAP = {"step": ("step", -22), "thump": ("thud", -8), "crack": ("crack", -14), "click": ("thud", -18), "pass": ("whoosh", -14),
           "wind": ("whoosh", -18), "ski": ("whoosh", -14)}
    for t, c in scene.cues:
        t = float(t)
        if c == "chime":
            hits.append(dict(kind="triangle", t=t))
        elif c == "rumble":
            hits.append(dict(kind="timpani", t=t))
            sfx.append(dict(kind="rattle", t=t, dur=1.6, level=-14))
        elif c == "thump" and any(abs(t - k) < 0.05 for k in kick_t):
            continue                      # the kick's own impact sound (push_thump + wood_crack) plays here
        elif c in MAP:
            sfx.append(dict(kind=MAP[c][0], t=t, level=MAP[c][1]))
        else:
            print(f"::warning::style C has no sound for cue {c!r}")
    sfx += C.get("sfx", [])
    music["hits"] = hits
    S = dict(name=plan["name"], fps=scene.fps, total=len(scene.frames()), music=music, shots=shots, flash=None, kicks=cfg.get("kicks", []),
             cast=dict(actors=[], groups=[], crowds=[]), fx=[], sfx=sfx)
    d = BUILD / "audio-C"
    d.mkdir(parents=True, exist_ok=True)
    (d / "score-input.json").write_text(json.dumps(S, indent=1))
    subprocess.run([sys.executable, str(ROOT / "engines/three/audio/score.py"), str(d / "score-input.json"), str(BUILD / "voice"),
                    "--up", str(ROOT / "upstream-c3/src/templates/audio"), "--out", str(d)], check=True)
    shutil.copyfile(d / "mix.wav", out)


# house style: every scene cue gets an audible sound (levels are LU of the event's loudest 400 ms vs the voice's
# integrated loudness, with no extra -6 dB as in style C): footsteps clearly there, impacts a few LU under the words
SFX_H = {"step": ("step", -14), "thump": ("thud", -5), "crack": ("crack", -7), "click": ("boot", -7), "pass": ("whoosh", -9),
         "wind": ("whoosh", -12), "ski": ("whoosh", -10)}


def _resolve_words(items, words, what):
    for item in items:
        if isinstance(item, dict) and "word" in item and "t" not in item:
            t = word_time(words, item["word"], item.get("nth", 1))
            if t is None:
                sys.exit(f"house {what}: word {item['word']!r} not heard in the narration")
            item["t"] = round(t + float(item.get("offset", 0)), 3)


def mix_h(scene, story, out):
    """House soundtrack: engines/three/audio/score.py in its house mode (mromidev's instruments / SFX generators / dsp,
    an arrangement and ambience chosen per story from project.json "mood" / "music" / "ambience", or derived from the
    story text when the project sets none), music ducked under the words, louder SFX, -15 LUFS, <= -1.2 dBTP."""
    plan = json.load(open(BUILD / "plan.json"))
    P = json.load(open(ROOT / "projects" / plan["name"] / "project.json", encoding="utf-8"))
    cfg = json.load(open(story / "style.json"))
    if scene.audio_start:
        sys.exit("the house style mixes the Kokoro narration from 0 s: audio_start must be 0")
    if not (BUILD / "voice" / "voice.wav").exists():
        sys.exit("the house style needs the Kokoro narration (build/voice/voice.wav)")
    import grammar
    faded = {k for k, *_ in grammar.xfade_spans(scene, cfg)}
    shots = [dict(a=scene.frames(s.name).start, b=scene.frames(s.name).stop, light=s.light, name=s.name, cams=[], xfade=k in faded)
             for k, s in enumerate(scene.shots)]
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    music = json.loads(json.dumps(P.get("music", {})))
    music["house"] = True
    music.setdefault("lufs", -15.0)
    music.setdefault("seed", int(__import__("hashlib").sha1(plan["name"].encode()).hexdigest()[:6], 16))
    _resolve_words(music.get("sections", []) + music.get("hits", []), words, "music")
    amb = P.get("ambience")
    amb = json.loads(json.dumps(amb)) if isinstance(amb, list) else amb
    if isinstance(amb, list):
        _resolve_words(amb, words, "ambience")
    hits, sfx = list(music.get("hits", [])), []
    kick_t = [k[0] for k in cfg.get("kicks", [])]
    for t, c in scene.cues:
        t = float(t)
        if c == "chime":
            hits.append(dict(kind="triangle", t=t))
        elif c == "rumble":
            hits.append(dict(kind="timpani", t=t))
            sfx.append(dict(kind="rattle", t=t, dur=1.6, level=-8))
        elif c == "thump" and any(abs(t - k) < 0.05 for k in kick_t):
            continue                      # the kick's own impact sound plays here
        elif c in SFX_H:
            sfx.append(dict(kind=SFX_H[c][0], t=t, level=SFX_H[c][1]))
        else:
            print(f"::warning::house style has no sound for cue {c!r}")
    extra = json.loads(json.dumps(P.get("sfx", [])))
    _resolve_words(extra, words, "sfx")
    sfx += extra
    # per-action foley from the scene (scene.stiick_sfx: [{t, kind, level, dur, pan, action, at}]): times are the
    # scripted action / contact times (frame-snapped); score.py places each sound so its ONSET lands on t and checks it
    for e in getattr(scene, "stiick_sfx", []) or []:
        e = dict(e)
        e.setdefault("align", "onset")
        e.setdefault("at", e["t"])
        sfx.append(e)
    music["hits"] = hits
    F = features(P)
    story_text = " ".join([P.get("title", ""), P.get("mood", "") if isinstance(P.get("mood"), str) else "", " ".join(P.get("script", []))])
    S = dict(name=plan["name"], fps=scene.fps, total=len(scene.frames()), music=music, mood=P.get("mood"), story_text=story_text,
             ambience=amb, shots=shots, flash=None, kicks=cfg.get("kicks", []), cast=dict(actors=[], groups=[], crowds=[]), fx=[], sfx=sfx,
             sfx_db=float(P.get("sfx_db", 0.0)), kick_level=float(P.get("kick_level", -4.0)), kick_sound=P.get("kick_sound", "flump"),
             features={k: F[k] for k in ("music", "sfx", "ambience", "narration")})
    d = BUILD / "audio-H"
    d.mkdir(parents=True, exist_ok=True)
    (d / "score-input.json").write_text(json.dumps(S, indent=1))
    subprocess.run([sys.executable, str(ROOT / "engines/three/audio/score.py"), str(d / "score-input.json"), str(BUILD / "voice"),
                    "--up", str(ROOT / "upstream-c3/src/templates/audio"), "--out", str(d)], check=True)
    shutil.copyfile(d / "mix.wav", out)


def still(a):
    """stills of either style at the given seconds (1 shutter sample, like the engine's `still`), 540x960 by default:
    build/story-<S>/out/frame-NNNNN.png + grid.jpg. Style C shows its zoom, kick and crossfade, and no captions."""
    gl_patch()
    import cv2 as cv
    from engine.renderer import Renderer
    from engine.review import grid, save
    story = BUILD / f"story-{a.style}"
    scene = load_scene(story)
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    w = SIZES[a.quality]
    if a.style in ("C", "H"):
        import grammar
        r = grammar.styled_renderer(Renderer)(scene, w, json.load(open(story / "style.json")), words)
    else:
        r = Renderer(scene, w, words)
    out = story / "out"; out.mkdir(parents=True, exist_ok=True)
    items = []
    try:
        qa_on = os.environ.get("STIICK_QA", "1") != "0"
        inserts = [tuple(x) for x in (getattr(scene, "stiick_qa", {}) or {}).get("inserts", [])]
        for t in a.at:
            f = min(round(t * scene.fps), scene.frames()[-1])
            im = r.draw(f, still=True)
            save(out / f"frame-{f:05}.png", im)
            if qa_on:                                   # quality gate measurements (docs/QUALITY_GATE.md)
                try:
                    import numpy as np
                    import quality_gate as QG
                    from engine.camera import project
                    raw = np.frombuffer(r.img.read(components=4, dtype="f2"), dtype="f2").reshape(r.img.height, r.img.width, 4)
                    depth = cv.resize(raw[::-1, :, 3].astype("f4"), (im.shape[1], im.shape[0]), interpolation=cv.INTER_NEAREST)
                    ids = r._mask()[..., 0].astype("i4")
                    focus = float(project(scene.shot(f).spline(f / scene.fps))[4])
                    q = QG.measure(im, depth, ids, focus, tuple(scene.cast), any(x0 <= f / scene.fps <= x1 for x0, x1 in inserts))
                    q.update(frame=f, t=round(f / scene.fps, 3), focus=round(focus, 3))
                    (out / f"qa-{f:05}.json").write_text(json.dumps(q, indent=1))
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::quality measurement failed at frame {f}: {e!r}")
            items.append((f"{a.style} {t:g}s", cv.resize(im, (360, 640), interpolation=cv.INTER_AREA)))
    finally:
        r.ctx.release()
    grid(items, out / "grid.jpg", 5)
    print("stills", a.style, [round(t * scene.fps) for t in a.at])




RENDER_VERSION = "stiick-render-3"      # bump when render() / the encoder settings change in a way the hash cannot see


def _shot_hash_worker(args):
    """content hash of one shot's frames: everything the renderer consumes to draw them (see hashes())"""
    import hashlib, inspect
    style, k, gbytes = args
    story = BUILD / f"story-{style}"
    scene = load_scene(story)
    from engine.camera import project
    cfg = json.load(open(story / "style.json")) if (story / "style.json").exists() else {}
    plan = json.load(open(BUILD / "plan.json"))
    w = SIZES[plan.get("quality", "preview")]
    import grammar
    spans = grammar.xfade_spans(scene, cfg) if style in ("C", "H") else []
    kicks = [(float(a), float(b)) for a, b in cfg.get("kicks", [])]
    shot = scene.shots[k]
    r = scene.frames(shot.name)
    h = hashlib.blake2b(gbytes, digest_size=20)
    h.update(repr((shot.name, r.start, r.stop, shot.light, shot.shadow, shot.sd, shot.rim, shot.fast, shot.rush)).encode())

    def geo(sh, t):
        a = sh.spline(t)
        h.update(np.asarray(a, "f8").tobytes())
        eye, B, lens, vp, focus = project(a)
        m = scene.geometry(t, eye, sh)
        pk = m.pack()
        if pk is not None:
            h.update(pk[0].tobytes()); h.update(pk[1].tobytes())
        fl = m.air.pack()
        if fl is not None:
            h.update(fl.tobytes())
        h.update(repr(sorted((kk, np.asarray(v).tolist() if hasattr(v, "__len__") else v) for kk, v in m.uniforms.items())).encode())
        h.update(np.asarray(m.soles[:20], "f8").tobytes() if m.soles else b"-")
        h.update(repr([(sp.name, ex) for sp, ex in m.materials]).encode())
        h.update(repr(dataclass_repr(scene.cast)).encode())

    import numpy as np
    for f in r:
        drawn = []
        span = next((x for x in spans if x[1] <= f < x[2]), None)
        if span is None:
            drawn = [(scene.shot(f), 1.0)]
        else:
            kk, a0, b0, n = span
            al = (f - a0 + 1) / (n + 1)
            drawn = [(scene.shots[kk - 1], 1 - al), (scene.shots[kk], al)]
        for sh, al in drawn:
            quick = any(a <= f / scene.fps <= b for a, b in sh.fast)
            rush = any(a <= f / scene.fps <= b for a, b in sh.rush)
            samples = (10 if rush else 5 if quick else 2) if w == 540 else (20 if rush else 11 if quick else 5)
            samples *= 2 if w == 2160 else 1
            shutter = 0.253 if quick else 0.23
            h.update(repr((sh.name, round(al, 6), samples)).encode())
            for i in range(samples):
                geo(sh, (f + ((i + 0.5) / samples - 0.5) * shutter) / scene.fps)
        h.update(repr(round(grammar.kick_at(f / scene.fps, kicks), 9)).encode())
    return k, h.hexdigest()


def dataclass_repr(cast):
    return [repr(c) for c in cast]


def hashes(a):
    """Per-shot content hashes for the clip cache (engines/moderngl/tools/cache.py). A shot's hash covers what its
    frames are drawn from, measured, not guessed: for every frame and every shutter sample of the shot, the camera
    spline values (lens / punch-ins included), the frame's full mesh (scene.geometry: every vertex, index, material,
    particle row, uniform, contact pad, palette), crossfade partners and weights, the impact-kick offset; plus the
    static world mesh, the style settings that act on the frame (dof, captions + words when on), the render size,
    the pinned engine commit, grammar.py and this file's render code. So an edit to one shot's camera or timing
    re-renders exactly the shots whose pictures change, and a narration change re-renders every shot it moves.
    Audio switches (music / sfx / ambience / narration) are not in it: toggling them re-mixes only."""
    import hashlib, inspect
    from multiprocessing import Pool
    story = BUILD / f"story-{a.style}"
    scene = load_scene(story)
    plan = json.load(open(BUILD / "plan.json"))
    cfg = json.load(open(story / "style.json")) if (story / "style.json").exists() else {}
    from engine.core import Mesh
    m = Mesh()
    scene.world(m)
    g = hashlib.blake2b(digest_size=20)
    pk = m.pack()
    if pk is not None:
        g.update(pk[0].tobytes()); g.update(pk[1].tobytes())
    lock = json.load(open(ROOT / "locks" / "animation-engine.json"))
    g.update(repr((RENDER_VERSION, a.style, plan.get("quality"), scene.fps, lock["sha"], tuple(scene.signs), scene.shader,
                   cfg.get("dof"), cfg.get("captions"), cfg.get("xfade"), cfg.get("bg_blur"), cfg.get("close_blur"))).encode())
    g.update((Path(__file__).resolve().parent / "patch_engine.py").read_bytes())   # engine look patches change pixels too
    g.update((Path(__file__).resolve().parent / "grammar.py").read_bytes())
    import qmode                                                                  # render mode Q / V0 changes pixels
    g.update(repr(("render-mode", qmode.render_mode() if a.style in ("C", "H") else "V0")).encode())
    g.update((Path(__file__).resolve().parent / "qmode.py").read_bytes())
    g.update(inspect.getsource(render).encode())
    if cfg.get("captions") or a.style == "B":
        g.update((story / "words.json").read_bytes())
    gb = g.digest()
    import time
    t0 = time.monotonic()
    jobs = [(a.style, k, gb) for k in range(len(scene.shots))]
    with Pool(max(1, min(os.cpu_count() or 2, len(jobs)))) as pool:
        res = dict(pool.map(_shot_hash_worker, jobs))
    shots = []
    for k, s in enumerate(scene.shots):
        r = scene.frames(s.name)
        shots.append(dict(id=k + 1, name=s.name, a=r.start, b=r.stop, frames=len(r), hash=res[k]))
    man = dict(project=plan["name"], style=a.style, quality=plan.get("quality"), size=plan.get("size"), fps=scene.fps, frames=plan["frames"],
               engine=f"{lock['repo']}@{lock['sha']}", render_version=RENDER_VERSION, global_hash=gb.hex(), shots=shots,
               seconds=round(time.monotonic() - t0, 1))
    Path(a.out).write_text(json.dumps(man, indent=1))
    for x in shots:
        print(f"clip hash: shot {x['id']:2d} {x['name']:<12} frames {x['a']}-{x['b'] - 1} ({x['frames']}) {x['hash']}")
    print(f"clip hashes for {len(shots)} shots in {man['seconds']} s -> {a.out}")


def engine_cli(args):
    gl_patch()
    os.environ.setdefault("ENGINE_CACHE", str(BUILD / ".engine-cache"))
    sys.argv = ["engine", *args]
    from engine.__main__ import main
    code = main()
    return code or 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "engine":
        try:
            sys.exit(engine_cli(sys.argv[2:]))
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError, KeyError) as exc:
            print(f"engine: {exc}", file=sys.stderr); sys.exit(1)
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare"); p.add_argument("project"); p.add_argument("--estimate", action="store_true"); p.add_argument("--styles", default="")
    p = sub.add_parser("render"); p.add_argument("--from", dest="start", type=int, default=0); p.add_argument("--to", dest="stop", type=int, default=-1)
    p.add_argument("--out", required=True); p.add_argument("--quality", default=None); p.add_argument("--style", default="B", choices=STYLES)
    p.add_argument("--deal-file", default=None, help="card-dealing: build/deal-<style>.json; renders frames[deal::jobs] (then --from/--to are ignored)")
    p.add_argument("--deal", type=int, default=0); p.add_argument("--timing", default=None, help="write per-machine timing json here")
    p = sub.add_parser("still"); p.add_argument("--style", default="B", choices=STYLES); p.add_argument("--at", nargs="+", type=float, required=True)
    p.add_argument("--quality", default="draft")
    p = sub.add_parser("mix"); p.add_argument("--out", required=True); p.add_argument("--style", default="B", choices=STYLES)
    p = sub.add_parser("hashes"); p.add_argument("--out", required=True); p.add_argument("--style", default="H", choices=STYLES)
    a = ap.parse_args()
    if a.cmd == "render" and not a.quality:
        a.quality = json.load(open(BUILD / "plan.json")).get("quality", "preview")
    {"prepare": prepare, "render": render, "mix": mix, "still": still, "hashes": hashes}[a.cmd](a)
