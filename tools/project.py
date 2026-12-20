#!/usr/bin/env python3
"""Read a project's video.json and drive the CI steps that depend on it.

  python tools/project.py info  <project>                 key=value lines (append to $GITHUB_OUTPUT)
  python tools/project.py voice <project> --duration S [--voice V] [--speed X]   narration + word timings (voice/)
  python tools/project.py score <project> --duration S [--mood M]                music + sfx + mix (audio_out/)
  python tools/project.py audio <project> --duration S [...]                     voice (if any) then score

<project> is a folder name under projects/ (e.g. milk-shop), a folder path, or a path to its video.json.
Only the standard library is needed for `info`; voice/score run the repo's own python scripts.
"""
import argparse, json, os, shlex, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLE_ASSETS = {"B1": "b1", "B2": "b1 b2", "B3": "b1 b3", "B4": "b1 b4", "B5": "b5", "B6": "b6", "B7": "b7", "B8": "b8", "B9": "b9", "B10": "b10"}


def load(arg):
    cands = [arg, os.path.join(arg, "video.json"), os.path.join(ROOT, "projects", arg, "video.json"), os.path.join(ROOT, arg, "video.json")]
    for c in cands:
        if os.path.isfile(c) and c.endswith(".json"):
            v = json.load(open(c, encoding="utf-8"))
            v["_file"] = os.path.relpath(os.path.abspath(c), ROOT)
            v["_dir"] = os.path.dirname(v["_file"])
            v.setdefault("name", os.path.basename(v["_dir"]))
            return v
    sys.exit(f"no video.json for project '{arg}' (looked in {cands[:3]})")


def info(v):
    e = v.get("engine")
    if e not in ("remotion", "cartoon25d", "stickman"):
        sys.exit(f"{v['_file']}: engine must be remotion, cartoon25d or stickman")
    out = {"name": v["name"], "engine": e, "dir": v["_dir"]}
    if e == "remotion":
        out["target"] = v.get("composition", "BridgeShort")
        out["entry"] = v.get("entry", "src/index.ts")
        out["stills"] = v.get("stills", "100,400,900")
    elif e == "cartoon25d":
        out["target"] = v["scene"]
        out["stills"] = v.get("stills", "0.5,2,4")
    else:
        s = v.get("stickman", {})
        out["target"] = v.get("project", os.path.join(v["_dir"], "project.json"))
        style = json.load(open(os.path.join(ROOT, out["target"]))).get("style", "B1")
        out["style"] = style
        out["kind"] = s.get("kind", "preview")
        out["seconds"] = str(s.get("seconds", 20))
        out["assets"] = s.get("assets", STYLE_ASSETS.get(style, "b1"))
        out["stills"] = v.get("stills", "1,5,10")
    au = v.get("audio", {})
    out["audio"] = au.get("mode", "builtin" if e == "stickman" else "auto")
    out["duration"] = str(v.get("duration", ""))
    for k, val in out.items():
        print(f"{k}={val}")


def sh(cmd, cwd=ROOT, env=None):
    print("+", " ".join(shlex.quote(c) for c in cmd), flush=True)
    r = subprocess.run(cmd, cwd=cwd, env={**os.environ, **(env or {})})
    if r.returncode:
        sys.exit(r.returncode)


def voice(v, a):
    au = v.get("audio", {})
    if not au.get("script"):
        print("no narration script in video.json: skipping voice")
        return False
    t = au.get("timing", {})
    cmd = [sys.executable, "scripts/make_voice.py", "--script", au["script"], "--out", "voice",
           "--voice", a.voice or au.get("voice", "am_michael"), "--speed", str(a.speed or au.get("speed", 1.05)),
           "--lang", au.get("lang", "a"), "--fps", str(v.get("fps", 30))]
    if a.duration:
        cmd += ["--duration", str(a.duration)]
    for key, flag in [("anchors", "--anchors"), ("anchors_file", "--anchors-file"), ("anchors_regex", "--anchors-regex"),
                      ("anchors_unit", "--anchors-unit"), ("offset", "--offset"), ("lead", "--lead"), ("gap", "--gap"),
                      ("tail", "--tail"), ("max_speed", "--max-speed")]:
        if key in t:
            val = t[key]
            cmd += [flag, ",".join(map(str, val)) if isinstance(val, list) else str(val)]
    sh(cmd)
    sh([sys.executable, "scripts/words.py", "--wav", "voice/voice.wav", "--script", au["script"], "--out", "voice/words.json",
        "--model", au.get("whisper_model", "small.en"), "--lang", au.get("whisper_lang", "en")])
    return True


def score(v, a, have_voice):
    au = v.get("audio", {})
    mode = au.get("mode", "auto")
    os.makedirs(os.path.join(ROOT, "audio_out"), exist_ok=True)
    if mode == "custom":
        # a project's own sound code, e.g. the Bridge score: audio/mix.py reads voice/voice.wav + voice/words.json
        sh(["bash", "-c", au["command"]])
        for f in au.get("outputs", ["audio/mix.wav"]):
            shutil.copy(os.path.join(ROOT, f), os.path.join(ROOT, "audio_out", os.path.basename(f)))
        return
    cmd = [sys.executable, "audio/auto_score.py", "--duration", str(a.duration), "--out", "audio_out",
           "--mood", a.mood or au.get("mood", "bright" if mode != "none" else "none")]
    if have_voice and os.path.exists(os.path.join(ROOT, "voice/voice.wav")):
        cmd += ["--voice", "voice/voice.wav", "--words", "voice/words.json"]
    if au.get("cues"):
        cmd += ["--cues", au["cues"]]
    for key, flag in [("bpm", "--bpm"), ("key", "--key"), ("lufs", "--lufs"), ("music_db", "--music-db"), ("sfx_db", "--sfx-db"), ("seed", "--seed")]:
        if key in au:
            cmd += [flag, str(au[key])]
    sh(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["info", "voice", "score", "audio"])
    ap.add_argument("project")
    ap.add_argument("--duration", type=float, default=0.0)
    ap.add_argument("--voice", default="")
    ap.add_argument("--speed", type=float, default=0.0)
    ap.add_argument("--mood", default="")
    a = ap.parse_args()
    v = load(a.project)
    if a.cmd == "info":
        return info(v)
    if not a.duration and v.get("duration"):
        a.duration = float(v["duration"])
    mode = v.get("audio", {}).get("mode", "auto")
    if mode == "builtin":
        print("audio is built into this engine's render (stickman Code Engine B): nothing to do")
        return
    if a.cmd in ("voice", "audio") and mode != "none":
        hv = voice(v, a)
    else:
        hv = os.path.exists(os.path.join(ROOT, "voice/voice.wav"))
    if a.cmd in ("score", "audio"):
        if not a.duration:
            sys.exit("--duration (seconds) is required for the score (or set duration in video.json)")
        score(v, a, hv)


if __name__ == "__main__":
    main()
