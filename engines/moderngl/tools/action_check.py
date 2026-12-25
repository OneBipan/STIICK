#!/usr/bin/env python3
"""ACTION CHECK: every scripted action of a ModernGL story must happen on screen, measured on the frame's real geometry.
Runs in the plan job right after the story is prepared (before any frame is rendered) and fails the run on any miss.

  python3 engines/moderngl/tools/action_check.py [--style H] [--out build/action_check.json] [--width 540]

The scene lists its actions in `scene.stiick_actions` (engines/moderngl/tools/actions.py: Walk, Stand, Knock, Push,
Grab, Point, Event); project.json "actions" (copied to the story folder as actions.json) is the script, and every id
there must be implemented by the scene. Each action logs what it really drew into the frame's mesh (m.stiick_log), and
this check builds those frames with the scene's own geometry() through the style's own camera (house / C grammar
lens and punch-ins included):

  contact (knock, push) at each contact time (snapped to a frame):
    gap       the fist's front surface within 0.03 m of the target surface (signed distance - fist radius)
    on_target the contact point lies on the surface's extent (when the surface has a size)
    in_frame  the hand projects inside the safe area (|ndc| <= 0.9 on both axes)
    visible   depth test: the engine draws the frame (1 shutter sample) and the depth buffer at the hand's pixel is not
              nearer than the fist's camera-facing surface (5 of the 9 pixels around it); plus a geometric test that the
              line of sight does not pass through the actor's own head or torso
    facing    the actor's body yaw within 30 deg of facing the surface (or the target)
    no_clip   the actor's head (hat) is not inside the surface
  grab: hand within 0.03 m of the grip point; point: arm aimed within 10 deg of the target; both in_frame/visible/facing
  walk: from 0.4 s after arrival (and for 1 s), both feet planted with a plant id, not moving (< 0.1 mm), and side by
        side (standing, not a stride: < 0.12 m apart along the heading)
  event: the object's logged point inside the safe area and visible (depth within its radius) at the event time

Writes action_check.json (every measurement) and exits 1 on any failure.
"""
import argparse, json, math, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ae  # noqa: E402  (puts the pinned engine on sys.path)

import numpy as np  # noqa: E402

SAFE = 0.9
GAP = 0.03
YAW = 30.0
NEAR, FAR = 0.06, 900.0


def ndc(vp, p):
    c = vp @ np.r_[np.asarray(p, float), 1.0]
    if c[3] <= 1e-6:
        return None
    return c[:3] / c[3]


def view_z(eye, B, p):
    return float(np.dot(np.asarray(p, float) - eye, -B[:, 2]))


def seg_hits_sphere(a, b, c, r, stop=0.97):
    """does the segment a->b pass through the sphere (c, r) before `stop` of its length (b itself outside the sphere)?"""
    a, b, c = (np.asarray(x, float) for x in (a, b, c))
    if np.linalg.norm(b - c) <= r:
        return False
    d = b - a
    L = np.linalg.norm(d)
    d = d / L
    s = np.dot(c - a, d)
    if s < 0 or s > stop * L:
        return False
    return float(np.linalg.norm(a + d * s - c)) < r


class Frames:
    def __init__(self, scene, style, words, width):
        self.scene, self.style, self.words, self.width = scene, style, words, width
        self.r = None
        self.depth_cache = {}
        self.err = None

    def geo(self, f):
        from engine.camera import project
        t = f / self.scene.fps
        shot = self.scene.shot(f)
        eye, B, lens, vp, focus = project(shot.spline(t))
        m = self.scene.geometry(t, eye, shot)
        return dict(t=t, shot=shot.name, eye=eye, B=B, vp=vp, log=getattr(m, "stiick_log", []))

    def depth(self, f):
        if f in self.depth_cache:
            return self.depth_cache[f]
        if self.r is None and self.err is None:
            try:
                ae.gl_patch()
                from engine.renderer import Renderer
                story = ae.BUILD / f"story-{self.style}"
                if self.style in ("C", "H"):
                    import grammar
                    self.r = grammar.styled_renderer(Renderer)(self.scene, self.width, json.load(open(story / "style.json")), self.words)
                else:
                    self.r = Renderer(self.scene, self.width, self.words)
            except Exception as e:  # noqa: BLE001
                self.err = f"{type(e).__name__}: {e}"
        if self.r is None:
            return None
        self.r.draw(f, still=True)
        fb = self.r.img
        raw = fb.read(components=1, attachment=-1, dtype="f4")
        d = np.frombuffer(raw, dtype="f4").reshape(fb.height, fb.width)        # row 0 = bottom of the image
        z = 2 * NEAR * FAR / (FAR + NEAR - (2 * d.astype(float) - 1) * (FAR - NEAR))
        self.depth_cache[f] = z
        return z

    def visible(self, f, p_ndc, z_point, tol):
        z = self.depth(f)
        if z is None:
            return None, "no depth buffer: " + (self.err or "?")
        H, W = z.shape
        col = (p_ndc[0] * 0.5 + 0.5) * W
        row = (p_ndc[1] * 0.5 + 0.5) * H
        hits, near = 0, []
        for dr in (-2, 0, 2):
            for dc in (-2, 0, 2):
                rr, cc = int(round(row)) + dr, int(round(col)) + dc
                if 0 <= rr < H and 0 <= cc < W:
                    near.append(float(z[rr, cc]))
                    hits += z[rr, cc] >= z_point - tol
        return hits >= 5, f"{hits}/9 px at or behind the point (point {z_point:.3f} m, buffer {min(near) if near else float('nan'):.3f}-{max(near) if near else float('nan'):.3f} m)"

    def close(self):
        if self.r is not None:
            self.r.ctx.release()


def pose_row(log, who):
    rows = [r for r in log if r.get("kind") == "pose" and r.get("actor") == who]
    return rows[-1] if rows else None


def check_contact(F, a, actions_by_id):
    out, ok_all = [], True
    side_i = (a["side"] + 1) // 2
    for t in a["times"]:
        f = round(t * F.scene.fps)
        g = F.geo(f)
        row = pose_row(g["log"], a["who"])
        res = dict(t=round(f / F.scene.fps, 4), frame=f, shot=g["shot"])
        if row is None:
            res.update(passed=False, why=f"{a['who']} not drawn at this frame")
            out.append(res); ok_all = False; continue
        hand = np.array(row["hands"][side_i])
        head = np.array(row["head"])
        o = np.array(row["o"])
        fwd = np.array([math.sin(row["yaw"]), 0, math.cos(row["yaw"])])
        checks = {}
        if a["mode"] == "surface":
            S = a["surface"]
            P, n = np.array(S["point"]), np.array(S["normal"])
            gap = float(np.dot(hand - P, n)) - 0.083
            checks["gap"] = dict(value_m=round(gap, 4), limit_m=GAP, passed=abs(gap) <= GAP)
            if S.get("size"):
                c = hand - n * np.dot(hand - P, n)
                along = np.cross(n, [0, 1, 0]); along = along / np.linalg.norm(along)
                u, v = float(np.dot(c - P, along)), float(c[1] - P[1])
                checks["on_target"] = dict(along_m=round(u, 3), height_m=round(v, 3), size=S["size"],
                                           passed=abs(u) <= S["size"][0] / 2 and 0 <= v <= S["size"][1])
            want = -n
            hc = float(np.dot(head - P, n))
            checks["no_clip"] = dict(head_to_surface_m=round(hc, 3), limit_m=0.52, passed=hc >= 0.52)
        elif a["mode"] == "point":
            gp = np.array(a["grip"][str(t)])
            dist = float(np.linalg.norm(hand - gp))
            checks["gap"] = dict(value_m=round(dist, 4), limit_m=GAP, passed=dist <= GAP)
            want = gp - o
        else:  # aim: the arm (shoulder -> hand) points at the target
            tp = np.array(a["target"][str(t)])
            y = row["yaw"]
            sh = o + np.array([math.cos(y) * 0.331 * a["side"], 2.23, -math.sin(y) * 0.331 * a["side"]])
            u, w = hand - sh, tp - sh
            err = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(u, w) / max(1e-9, np.linalg.norm(u) * np.linalg.norm(w)))))))
            checks["aim"] = dict(error_deg=round(err, 2), limit_deg=10.0, passed=err <= 10.0)
            want = tp - o
        want = np.array([want[0], 0, want[2]])
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(fwd, want) / max(1e-9, np.linalg.norm(want)))))))
        checks["facing"] = dict(yaw_error_deg=round(ang, 2), limit_deg=YAW, passed=ang <= YAW)
        eye = g["eye"]
        pf = hand + (eye - hand) / np.linalg.norm(eye - hand) * 0.083 * 0.9
        q = ndc(g["vp"], hand)
        inside = q is not None and abs(q[0]) <= SAFE and abs(q[1]) <= SAFE
        checks["in_frame"] = dict(ndc=None if q is None else [round(float(q[0]), 3), round(float(q[1]), 3)], limit=SAFE, passed=bool(inside))
        body = [(head, 0.5)] + [(o + np.array([0, 1.36 + h, 0]), 0.36) for h in (0.25, 0.55, 0.85, 1.05)]
        blocked = [i for i, (c, r) in enumerate(body) if seg_hits_sphere(eye, pf, c, r)]
        qf = ndc(g["vp"], pf)
        # tolerance: 4 cm + the glove's own half thickness when the hand GRIPS the point (a hold hides its own grip
        # point; v3 round 1: the rounder, finer glove covered the knob point by 4.2 cm and failed as "not visible")
        tol_v = 0.04 + (0.05 * 1.3 if a.get("do") == "grab" else 0.0)
        vis, how = (F.visible(f, qf, view_z(eye, g["B"], pf), tol_v) if qf is not None else (False, "behind the camera"))
        checks["visible"] = dict(depth=how, body_in_the_way=bool(blocked), passed=bool(vis) and not blocked)
        res["hand"] = [round(float(x), 4) for x in hand]
        res["checks"] = checks
        res["passed"] = all(c["passed"] for c in checks.values())
        ok_all &= res["passed"]
        out.append(res)
    return ok_all, out


def check_walk(F, a):
    t0 = a["t_arrive"] + 0.4
    f0, f1 = math.ceil(t0 * F.scene.fps), min(len(F.scene.frames()) - 1, round((t0 + 1.0) * F.scene.fps))
    ref, rows, ok = None, [], True
    yaw = a["yaw"]
    head = np.array([math.sin(yaw), 0, math.cos(yaw)])
    for f in range(f0, f1 + 1):
        g = F.geo(f)
        r = [x for x in g["log"] if x.get("kind") == "pose" and x.get("walk") == a["id"]]
        if not r:
            rows.append(dict(frame=f, passed=False, why="not drawn")); ok = False; continue
        feet = r[-1]["feet"]
        pos = np.array([x[0] for x in feet]); ids = [x[1] for x in feet]
        if ref is None:
            ref = (pos, ids)
        moved = float(np.max(np.linalg.norm(pos - ref[0], axis=1)))
        apart = float(abs(np.dot(pos[0] - pos[1], head)))
        good = all(i is not None for i in ids) and ids == ref[1] and moved < 1e-4 and apart < 0.12
        if not good or f in (f0, f1):
            rows.append(dict(frame=f, t=round(f / F.scene.fps, 3), plant_ids=ids, moved_m=round(moved, 6), apart_along_heading_m=round(apart, 4), passed=good))
        ok &= good
    return ok, dict(window=[round(f0 / F.scene.fps, 3), round(f1 / F.scene.fps, 3)], frames=f1 - f0 + 1, samples=rows)


def check_event(F, a):
    f = round(a["times"][0] * F.scene.fps)
    g = F.geo(f)
    pts = [x["p"] for x in g["log"] if x.get("kind") == "event" and x.get("name") == a["name"]]
    if not pts:
        return False, dict(frame=f, passed=False, why=f"event {a['name']!r} not logged at this frame")
    p = np.array(pts[-1])
    q = ndc(g["vp"], p)
    inside = q is not None and abs(q[0]) <= SAFE and abs(q[1]) <= SAFE
    vis, how = F.visible(f, q, view_z(g["eye"], g["B"], p), a["radius"] + 0.05) if q is not None else (False, "behind the camera")
    res = dict(frame=f, t=round(f / F.scene.fps, 4), shot=g["shot"], point=[round(float(x), 3) for x in p],
               ndc=None if q is None else [round(float(q[0]), 3), round(float(q[1]), 3)], in_frame=bool(inside), visible=vis, depth=how)
    res["passed"] = bool(inside) and bool(vis)
    return res["passed"], res


def check_gesture(F, a, obj):
    """gesture: at its middle the drawn hand sits where the gesture puts it (weight 1, within 0.03 m) and is in frame"""
    rows, ok = [], True
    for t in a["times"][1:2]:
        f = round(t * F.scene.fps)
        g = F.geo(f)
        r = pose_row(g["log"], a["who"])
        if r is None:
            rows.append(dict(t=t, passed=False, why="actor not drawn")); ok = False; continue
        side, p, w = obj.hand(f / F.scene.fps, obj.actor, np.array(r["o"]))
        hand = np.array(r["hands"][(side + 1) // 2])
        gap = float(np.linalg.norm(hand - p)) if p is not None else 9.0
        q = ndc(g["vp"], hand)
        inside = q is not None and abs(q[0]) <= SAFE and abs(q[1]) <= SAFE
        good = w > 0.99 and gap < GAP and inside
        rows.append(dict(t=round(t, 3), weight=round(float(w), 3), hand_gap_m=round(gap, 4), ndc=None if q is None else [round(float(q[0]), 3), round(float(q[1]), 3)],
                         in_frame=bool(inside), passed=bool(good)))
        ok &= bool(good)
    return ok, rows


def _prop_track(F, name, f0, f1):
    pts, logs = [], []
    for f in range(max(0, f0), min(len(F.scene.frames()), f1 + 1)):
        g = F.geo(f)
        r = [x for x in g["log"] if x.get("kind") == "prop" and x.get("name") == name]
        pts.append((f, np.array(r[-1]["p"]) if r else None, g))
    return pts


def check_handoff(F, a):
    """hand-off: the prop never jumps (each frame's move <= 2.5x its neighbours' + 1 cm) from 0.7 s before to 0.7 s
    after, and at the contact frame both the giver's and the receiver's hand are on it (<= 0.06 m); also no jump at any
    of the prop's other attach / detach keys"""
    fps = F.scene.fps
    fc = round(a["times"][0] * fps)
    out, ok = dict(), True
    windows = [(fc - 21, fc + 21)] + [(round(k * fps) - 3, round(k * fps) + 3) for k in a.get("keys", [])]
    worst = 0.0
    for w0, w1 in windows:
        tr = _prop_track(F, a["prop"], w0, w1)
        if any(p is None for _, p, _ in tr):
            return False, dict(why=f"prop {a['prop']!r} not logged around frames {w0}-{w1}")
        d = [0.0] + [float(np.linalg.norm(tr[i][1] - tr[i - 1][1])) for i in range(1, len(tr))]
        for i in range(2, len(d) - 1):
            lim = 2.5 * max(d[i - 1], d[i + 1]) + 0.01
            if d[i] > lim:
                ok = False
                out.setdefault("jumps", []).append(dict(frame=tr[i][0], move_m=round(d[i], 4), limit_m=round(lim, 4)))
        worst = max(worst, max(d))
    g = F.geo(fc)
    pp = [x for x in g["log"] if x.get("kind") == "prop" and x.get("name") == a["prop"]][-1]
    p = np.array(pp["p"])
    hands, hp = {}, {}
    for who in (a["giver"], a["receiver"]):
        r = pose_row(g["log"], who)
        if r is None:
            hands[who] = None
            continue
        best = min(r["hands"], key=lambda h: float(np.linalg.norm(np.array(h) - p)))
        hands[who] = round(float(np.linalg.norm(np.array(best) - p)), 4)
        hp[who] = np.array(best)
    tol = 0.06 + float(a.get("size", 0.0)) / 2          # a hand holds the prop somewhere on it (a box by its ends)
    touch = all(v is not None and v <= tol for v in hands.values())
    # the two hands must hold different parts of the prop (not both balled on one point)
    apart = None
    if len(hp) == 2:
        apart = round(float(np.linalg.norm(hp[a["giver"]] - hp[a["receiver"]])), 4)
        out["hands_apart_m"] = apart
        need = max(0.1, 0.25 * float(a.get("size", 0.0)))
        out["hands_apart_min_m"] = round(need, 3)
        if apart < need:
            ok = False
            out["why"] = f"giver and receiver hands only {apart:.3f} m apart (< {need:.2f}): both on one point"
    q = ndc(g["vp"], p)
    out.update(frame=fc, t=round(fc / fps, 3), hand_to_prop_m=hands, tolerance_m=round(tol, 3), both_hands_on=touch, max_frame_move_m=round(worst, 4),
               ndc=None if q is None else [round(float(q[0]), 3), round(float(q[1]), 3)])
    ok &= touch
    out["passed"] = bool(ok)
    return ok, out


def check_beats(F, beats):
    """storyboard: each beat's emotions are really on the faces (the drawn dominant expression, at 40, 70 and 90 % of
    the beat: any sample passes)"""
    rows, ok = [], True
    for b in beats:
        for who, want in (b.get("emotion") or {}).items():
            got = []
            for u in (0.4, 0.7, 0.9):
                f = round((b["t0"] + (b["t1"] - b["t0"]) * u) * F.scene.fps)
                g = F.geo(min(f, len(F.scene.frames()) - 1))
                r = [x for x in g["log"] if x.get("kind") == "face" and x.get("actor") == who]
                got.append(r[-1]["expr"] if r else None)
            good = want in got
            rows.append(dict(beat=b["i"], title=b.get("title"), who=who, want=want, drawn=got, passed=good))
            ok &= good
    return ok, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="")
    ap.add_argument("--out", default=str(ae.BUILD / "action_check.json"))
    ap.add_argument("--width", type=int, default=540)
    a = ap.parse_args()
    plan = json.load(open(ae.BUILD / "plan.json"))
    style = a.style or plan["styles"][0]
    story = ae.BUILD / f"story-{style}"
    scene = ae.load_scene(story)
    words = json.load(open(story / "words.json", encoding="utf-8-sig"))
    script = json.load(open(story / "actions.json")) if (story / "actions.json").exists() else []
    acts = list(getattr(scene, "stiick_actions", []) or [])
    specs = [x.spec_dict() for x in acts]
    objs = {x.id: x for x in acts}
    by_id = {s["id"]: s for s in specs}
    report = dict(project=plan["name"], style=style, width=a.width, rules=dict(gap_m=GAP, safe_ndc=SAFE, yaw_deg=YAW, settle_s=0.4), actions=[])
    ok = True
    for s in script:
        if s.get("id") not in by_id:
            report["actions"].append(dict(id=s.get("id"), do=s.get("do"), passed=False, why="in project.json actions but the scene does not implement it (scene.stiick_actions)"))
            ok = False
        elif by_id[s["id"]]["do"] not in (s.get("do"), "stand" if s.get("do") == "walk" else None):
            report["actions"].append(dict(id=s["id"], do=s.get("do"), passed=False, why=f"scene implements it as {by_id[s['id']]['do']!r}"))
            ok = False
    F = Frames(scene, style, words, a.width)
    try:
        for s in specs:
            if s["do"] in ("knock", "push", "grab", "point"):
                good, rows = check_contact(F, s, by_id)
                entry = dict(id=s["id"], do=s["do"], who=s["who"], side=s["side"], times=s["times"], passed=good, hits=rows)
                if "surface" in s:
                    entry["surface"] = s["surface"]["name"]
            elif s["do"] == "walk":
                good, rows = check_walk(F, s)
                entry = dict(id=s["id"], do="walk", who=s["who"], t_arrive=s["t_arrive"], t_settled=s["t_settled"], steps=s["steps"],
                             stride=round(s["stride"], 3), cadence=round(s["cadence"], 3), passed=good, standing=rows)
            elif s["do"] == "stand":
                good, entry = True, dict(id=s["id"], do="stand", passed=True)
            elif s["do"] == "gesture":
                good, rows = check_gesture(F, s, objs[s["id"]])
                entry = dict(id=s["id"], do="gesture", who=s["who"], name=s["name"], side=s["side"], passed=good, at=rows)
            elif s["do"] == "handoff":
                good, rows = check_handoff(F, s)
                entry = dict(id=s["id"], do="handoff", prop=s["prop"], giver=s["giver"], receiver=s["receiver"], passed=good, at=rows)
            elif s["do"] == "event":
                good, rows = check_event(F, s)
                entry = dict(id=s["id"], do="event", name=s["name"], passed=good, at=rows)
            else:
                good, entry = False, dict(id=s["id"], do=s["do"], passed=False, why="unknown action kind")
            ok &= good
            report["actions"].append(entry)
        beats = getattr(scene, "stiick_beats", None) or []
        if beats:
            good, rows = check_beats(F, beats)
            report["beats"] = dict(passed=good, faces=rows)
            ok &= good
    finally:
        F.close()
    if not specs and not script:
        report["note"] = "no scripted actions"
    report["passed"] = bool(ok)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=1, default=float))
    for e in report["actions"]:
        line = f"action  {e['id']:<16} {e['do']:<6} {'PASS' if e['passed'] else 'FAIL'}"
        if e.get("hits"):
            line += "  " + " | ".join(
                f"t {h['t']:.3f}: " + (", ".join(f"{k} {'ok' if v['passed'] else 'MISS'}" + (f" {v['value_m']:+.3f}m" if k == "gap" else "") + (f" {v['ndc']}" if k == "in_frame" else "") for k, v in h.get("checks", {}).items()) or h.get("why", ""))
                for h in e["hits"])
        if e.get("why"):
            line += "  " + e["why"]
        if e["do"] == "walk":
            line += f"  standing from {e['standing']['window'][0]} s for {e['standing']['frames']} frames"
        if e["do"] == "event":
            line += f"  ndc {e['at'].get('ndc')} visible {e['at'].get('visible')} ({e['at'].get('depth', e['at'].get('why'))})"
        print(line)
    if report.get("beats"):
        bad = [r for r in report["beats"]["faces"] if not r["passed"]]
        print(f"beats   {len(report['beats']['faces'])} storyboard emotions on the faces: " + ("PASS" if not bad else "FAIL " + "; ".join(f"beat {r['beat']} {r['who']} wants {r['want']} drew {r['drawn']}" for r in bad)))
    print("ACTION CHECK", "PASS" if ok else "FAIL", a.out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
