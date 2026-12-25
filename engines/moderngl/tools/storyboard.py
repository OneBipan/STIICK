#!/usr/bin/env python3
"""STIICK storyboard: projects/<name>/storyboard.json, the director's board (after the OneTake kit's edit.json).

  {"camera": "one_take" | "shots",
   "cast": {"arjun": "boy, 9", ...},
   "beats": [{"title", "lines": [first, last] (1-based script lines), "start", "end" (planned s, from the estimate),
              "narration" (the beat's script text), "emotion": {"who": expression, ...},
              "action": "what the characters do", "gesture": [{"who", "g", "word"?}], "camera": "direction",
              "sound": [sfx kind, ...]}, ...]}

Copied into the story as stiick_storyboard.py (a scene calls beats(folder, S) to get each beat's real start / end on
the narration). CLI (plan / preview jobs, after prepare):
  storyboard.py validate [--out build/storyboard.json]   schema + script match + contiguity + known expressions,
                                                          gestures and sound kinds; one_take: the camera never cuts
  storyboard.py range <spec>       "12.5-24" stays; "beat:7-8" / "beats:7" -> seconds of those beats (+0.3 s tail)
  storyboard.py times              mid time of every beat (comma separated) for preview stills
"""
import json
import sys
from pathlib import Path

FIELDS = ("title", "lines", "narration", "emotion", "action", "camera", "sound")


def load(folder):
    p = Path(folder) / "storyboard.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def beats(folder, S, length=None):
    """the board's beats with real times: start = first line's start, end = next beat's start (last: film end)"""
    B = load(folder)
    if not B:
        return []
    out = []
    for i, b in enumerate(B["beats"]):
        a, z = b["lines"]
        out.append(dict(b, i=i + 1, t0=round(S.lw(int(a)), 3), t1=None, last_line_end=round(S.lw(int(z), end=True), 3)))
    for i in range(len(out) - 1):
        out[i]["t1"] = out[i + 1]["t0"]
    out[-1]["t1"] = round(length if length else out[-1]["last_line_end"] + 1.0, 3)
    if out:
        out[0]["t0"] = 0.0
    return out


def validate(B, script, expressions, gestures, sfx_kinds, cast=None):
    errs, warn = [], []
    if not isinstance(B, dict) or "beats" not in B:
        return ["storyboard.json needs {\"beats\": [...]}"], warn
    bs = B["beats"]
    if len(bs) < 5:
        errs.append(f"only {len(bs)} beats: a story needs at least a hook, a wrong guess, a demonstration, a reversal and a payoff")
    nxt = 1
    for i, b in enumerate(bs, 1):
        tag = f"beat {i} ({b.get('title', '?')})"
        for f in FIELDS:
            if f not in b or b[f] in ("", None, [], {}):
                errs.append(f"{tag}: missing {f}")
        try:
            a, z = (int(x) for x in b["lines"])
        except Exception:  # noqa: BLE001
            errs.append(f"{tag}: lines must be [first, last]"); continue
        if a != nxt:
            errs.append(f"{tag}: starts at line {a}, expected {nxt} (beats must cover the script in order, no gaps)")
        if z < a or z > len(script):
            errs.append(f"{tag}: lines {a}-{z} outside the script (1-{len(script)})")
        nxt = z + 1
        want = " ".join(script[a - 1:z]).split()
        have = str(b.get("narration", "")).split()
        if [w.strip(".,!?;:\"'").lower() for w in want] != [w.strip(".,!?;:\"'").lower() for w in have]:
            errs.append(f"{tag}: narration differs from script lines {a}-{z}")
        for who, e in (b.get("emotion") or {}).items():
            if e not in expressions:
                errs.append(f"{tag}: {who}: unknown expression {e!r}")
            if cast and who not in cast:
                errs.append(f"{tag}: emotion for {who!r} who is not in the cast")
        for g in b.get("gesture") or []:
            if g.get("g") not in gestures:
                errs.append(f"{tag}: unknown gesture {g.get('g')!r}")
            if cast and g.get("who") not in cast:
                errs.append(f"{tag}: gesture by {g.get('who')!r} who is not in the cast")
        for s in b.get("sound") or []:
            if s not in sfx_kinds:
                errs.append(f"{tag}: unknown sound cue {s!r}")
        if "start" in b and "end" in b and float(b["end"]) <= float(b["start"]):
            errs.append(f"{tag}: end <= start")
    if nxt != len(script) + 1:
        errs.append(f"the beats end at line {nxt - 1} of {len(script)}")
    if cast is not None and not (3 <= len(cast) <= 4):
        warn.append(f"cast of {len(cast)} (house rule: 3 to 4 characters)")
    return errs, warn


def _cli():
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    import ae  # noqa: E402
    cmd = sys.argv[1] if len(sys.argv) > 1 else "validate"
    plan = json.load(open(ae.BUILD / "plan.json"))
    style = plan["styles"][0]
    story = ae.BUILD / f"story-{style}"
    if cmd == "range":
        spec = sys.argv[2] if len(sys.argv) > 2 else ""
        if not spec or ":" not in spec:
            print(spec); return
        scene = ae.load_scene(story)
        bt = getattr(scene, "stiick_beats", None) or []
        kind, rng = spec.split(":", 1)
        a, b = (int(x) for x in (rng.split("-", 1) if "-" in rng else (rng, rng)))
        sel = [x for x in bt if a <= x["i"] <= b]
        if not sel:
            sys.exit(f"range {spec}: no such beats (have 1-{len(bt)})")
        print(f"{sel[0]['t0']:.3f}-{min(scene.length - 0.05, sel[-1]['t1'] + 0.3):.3f}")
        return
    scene = ae.load_scene(story)
    bt = getattr(scene, "stiick_beats", None) or []
    if cmd == "times":
        print(",".join(f"{(x['t0'] + x['t1']) / 2:.3f}" for x in bt))
        return
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else str(ae.BUILD / "storyboard.json")
    B = load(story)
    if B is None:
        print("storyboard: none (projects/<name>/storyboard.json is optional for older projects)"); return
    P = json.load(open(ae.ROOT / "projects" / plan["name"] / "project.json", encoding="utf-8"))
    import stiick_toon as A  # noqa: E402 (the story's copy: expressions + gestures of the toon kit)
    kinds = set()
    try:
        sys.path.insert(0, str(ae.ROOT / "engines/three/audio"))
        import sfx_lib  # noqa: E402
        kinds = set(sfx_lib.kinds())
    except Exception as e:  # noqa: BLE001
        print(f"::warning::sound kinds not checked: {e}")
    errs, warn = validate(B, P["script"], A.EXPRESSIONS, list(A.GESTURES) + ["point", "grab", "shrug", "turn"], kinds or {s for b in B["beats"] for s in b.get("sound", [])},
                          list((B.get("cast") or {}).keys()) or None)
    cam = B.get("camera", "shots")
    import numpy as np  # noqa: E402
    from engine.camera import project  # noqa: E402
    joins = []
    if cam == "one_take":
        if getattr(scene, "stiick_camera", None) != "one_take":
            errs.append("storyboard camera one_take but the scene's camera is not a OneTake (scene.stiick_camera)")
        for s0, s1 in zip(scene.shots, scene.shots[1:]):
            t = s1.start
            a1, a2 = project(s0.spline(t)), project(s1.spline(t))
            de = float(np.linalg.norm(a1[0] - a2[0])); db = float(np.abs(a1[1] - a2[1]).max())
            joins.append(dict(at=round(t, 3), eye_jump=round(de, 5), basis_jump=round(db, 5)))
            if de > 1e-3 or db > 1e-3:
                errs.append(f"one_take: the camera jumps at the window edge {t:.2f} s (eye {de:.4f}, basis {db:.4f})")
    rep = dict(camera=cam, beats=[{k: v for k, v in x.items() if k in ("i", "title", "t0", "t1", "emotion", "gesture", "sound", "camera")} for x in bt],
               windows=[dict(name=s.name, start=s.start) for s in scene.shots], joins=joins, errors=errs, warnings=warn, passed=not errs)
    cr = getattr(scene, "stiick_camera_report", None)
    if cam == "one_take" and (not cr or "empty_frames_longest_s" not in cr or cr.get("max_empty_s") is None):
        # house rule 2026-12-25: every one-take scene runs the per-frame subject check (onetake.check(subjects=,
        # max_empty=0.25)); a scene that skips it fails here instead of shipping a pan over an empty wall
        errs.append("one_take: the camera report has no per-frame subject check (call cam.check(..., subjects=..., max_empty=0.25))")
    if cr:
        rep["camera_check"] = cr
        if not cr.get("passed", True):
            errs.append("camera check failed: " + json.dumps({"solids_hit": cr["solids_hit"][:4], "movers_hit": cr.get("movers_hit", [])[:6],
                                                               "lens": [x for x in cr["lens_changes"] if not x["passed"]],
                                                               "too_fast": cr.get("too_fast", []), "max_yaw": cr.get("max_yaw_rate_deg_s"),
                                                               "empty_stretches": cr.get("empty_stretches", [])[:4],
                                                               "max_empty_s": cr.get("max_empty_s")})[:1200])
            rep["passed"] = False
    Path(out).write_text(json.dumps(rep, indent=1))
    for w in warn:
        print("::warning::storyboard: " + w)
    print(f"storyboard: {len(bt)} beats, camera {cam}, {len(scene.shots)} window(s) " + ("PASS" if not errs else "FAIL"))
    for e in errs:
        print("  - " + e)
    sys.exit(0 if not errs else 1)


if __name__ == "__main__":
    _cli()
