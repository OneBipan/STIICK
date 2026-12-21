#!/usr/bin/env python3
"""STIICK driver around nocodehack/animation-engine (ModernGL), pinned in locks/animation-engine.json and fetched
to ./upstream-ae/src by engines/moderngl/tools/fetch.sh. The engine itself runs unmodified; this file only
  * chooses the headless GL backend (AE_GL_BACKEND=egl on Mesa llvmpipe, or the default x11 under xvfb-run),
  * lays out a story folder the engine understands (scene.py, voice.mp3, words.json) from projects/<name>/,
  * renders one frame range per machine with the engine's own Renderer.draw() (frames are pure functions of time,
    so a range equals the same frames of a full render) and encodes it like engine.export.render (no audio),
  * makes the engine's own soundtrack (engine.audio.mix) once for the whole film,
  * runs the engine's CLI (still / sheet / check) with the same backend.

  python3 engines/moderngl/tools/ae.py prepare <project> [--estimate]      -> build/story/, build/plan.json, build/shots.json
  python3 engines/moderngl/tools/ae.py render --from A --to B --out part.mp4 [--quality preview]
  python3 engines/moderngl/tools/ae.py mix --out build/audio/mix.wav
  python3 engines/moderngl/tools/ae.py engine <upstream CLI args...>      (e.g. check build/story --video final/x.mp4)
"""
import argparse, json, math, os, runpy, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
UP = ROOT / "upstream-ae" / "src"
BUILD = ROOT / "build"
STORY = BUILD / "story"
SIZES = {"draft": 540, "preview": 1080, "final": 2160}
sys.path.insert(0, str(UP))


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


def load_scene(folder=STORY):
    sys.path.insert(0, str(folder))
    scene = runpy.run_path(str(folder / "scene.py"))["scene"]
    return scene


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
    elif provider == "elevenlabs" and os.environ.get("ELEVENLABS_API_KEY"):
        args = ["voice", str(STORY), "--text", str(STORY / "script.txt")]
        if V.get("voice_id"): args += ["--voice", V["voice_id"]]
        if V.get("speed"): args += ["--speed", str(V["speed"])]
        engine_cli(args)
    else:
        if provider == "elevenlabs":
            print("::warning::voice.provider elevenlabs but no ELEVENLABS_API_KEY secret: using Kokoro + faster-whisper")
        vd = BUILD / "voice"
        subprocess.run([sys.executable, str(ROOT / "pipeline/voice.py"), str(proj_dir / "project.json"), "--out", str(vd)], check=True)
        subprocess.run([sys.executable, str(ROOT / "pipeline/words.py"), str(vd / "voice.wav"), str(proj_dir / "project.json")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(vd / "voice.wav"), "-ac", "1", "-ar", "44100", "-b:a", "192k", str(STORY / "voice.mp3")], check=True)
        words = strict_words(json.load(open(vd / "words.json")))
        json.dump(words, open(STORY / "words.json", "w"), indent=2, ensure_ascii=False)
    from engine.voice import _validate
    words = _validate(json.load(open(STORY / "words.json", encoding="utf-8-sig")))
    scene = load_scene()
    if isinstance(scene, dict):
        sys.exit("STIICK renders one film per project: export a single Scene (variants: one project each)")
    N = len(scene.frames())
    shots = [dict(id=i + 1, name=s.name, a=s_.start, b=s_.stop) for i, (s, s_) in enumerate((s, scene.frames(s.name)) for s in scene.shots)]
    json.dump(dict(shots=[dict(id=s["id"], a=s["a"], b=s["b"]) for s in shots]), open(BUILD / "shots.json", "w"))
    q = M.get("quality", "preview")
    plan = dict(name=a.project, engine="moderngl", family="moderngl", frames=N, fps=scene.fps, quality=q, size=f"{SIZES[q]}x{SIZES[q] * 16 // 9}",
                length=scene.length, audio_start=scene.audio_start, words=len(words), shots=shots, estimate=bool(a.estimate))
    json.dump(plan, open(BUILD / "plan.json", "w"), indent=1)
    lines = [f"# {a.project}: {N} frames = {N / scene.fps:.2f} s at {scene.fps} fps, {len(shots)} shots, {len(words)} words, quality {q}", "",
             "| shot | name | frames | seconds |", "|---|---|---|---|"]
    lines += [f"| {s['id']} | {s['name']} | {s['a']}-{s['b']} | {s['a'] / 30:.2f}-{s['b'] / 30:.2f} |" for s in shots]
    lines += ["", "words: " + " ".join(f"{w['w']}@{w['s']:.2f}" for w in words)]
    (BUILD / "timeline.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def render(a):
    gl_patch()
    import moderngl
    from engine.audio import ffmpeg
    from engine.renderer import Renderer
    scene = load_scene()
    words = json.load(open(STORY / "words.json", encoding="utf-8-sig"))
    w = SIZES[a.quality]; h = w * 16 // 9
    r = Renderer(scene, w, words)
    print("GL", r.ctx.info["GL_VERSION"], "|", r.ctx.info["GL_RENDERER"], flush=True)
    frames = range(a.start, a.stop + 1)
    cmd = [ffmpeg(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pixel_format", "bgr24", "-s", f"{w}x{h}", "-r", str(scene.fps), "-i", "-",
           "-c:v", "libx264", "-preset", "fast" if w < 2160 else "slow", "-threads", "4", "-crf", "17" if w == 540 else "14",
           "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-movflags", "+faststart", a.out]
    import time
    t0 = time.monotonic()
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as pipe:
            for i, f in enumerate(frames):
                pipe.stdin.write(r.draw(f).tobytes())
                if i % 5 == 0:
                    print(f"frame {f} ({i + 1}/{len(frames)}) {time.monotonic() - t0:.1f}s", flush=True)
            pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError("H.264 encode failed")
    finally:
        r.ctx.release()
    print(f"{a.out}: {len(frames)} frames in {time.monotonic() - t0:.1f}s")


def mix(a):
    from engine.audio import mix as engine_mix
    scene = load_scene()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    engine_mix(scene, STORY / "voice.mp3", scene.frames(), Path(a.out))
    print("mix", a.out)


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
    p = sub.add_parser("prepare"); p.add_argument("project"); p.add_argument("--estimate", action="store_true")
    p = sub.add_parser("render"); p.add_argument("--from", dest="start", type=int, required=True); p.add_argument("--to", dest="stop", type=int, required=True)
    p.add_argument("--out", required=True); p.add_argument("--quality", default=None)
    p = sub.add_parser("mix"); p.add_argument("--out", default=str(BUILD / "audio" / "mix.wav"))
    a = ap.parse_args()
    if a.cmd == "render" and not a.quality:
        a.quality = json.load(open(BUILD / "plan.json")).get("quality", "preview")
    {"prepare": prepare, "render": render, "mix": mix}[a.cmd](a)
