#!/usr/bin/env python3
"""STIICK quality gate (docs/QUALITY_GATE.md): automated art-director checks on preview stills. A preview FAILS when a
check fails (projects with "quality_gate": true in project.json; the house default for new toon projects).

ae.py still calls measure() for every still it renders (it has the frame, the renderer's depth and the head ids) and
writes out/qa-NNNNN.json; `check` reads those + camera.json and writes the verdict.

  python3 engines/moderngl/tools/quality_gate.py check --stills stills/H --camera build/story-H/camera.json \
      --out stills/quality_gate-H.json [--enforce]

Thresholds were calibrated 2026-12-24 on the TOI reference frames (references/f_*.jpg: background sharpness 200-617,
mean luma 0.50-0.71, saturation 0.26-0.52, featureless share 0.02-0.10) against the rejected us-test stills (sharpness
15-290 with blurred walls, mean luma 0.35-0.45, featureless share 0.12-0.44).
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

T = dict(
    bg_sharp=110.0,        # mean Laplacian variance (x1e3) of the sharpest 30 % of background tiles, at 540 px short side
    bg_min_share=0.15,     # background must cover this share of the frame for the sharpness check to apply
    face_rel=0.78,         # median lit-skin luma / the character's own skin luma
    face_even=0.70,        # p20 / p80 of the skin luma (a half-dark face fails)
    face_dark=0.30,        # share of head pixels darker than 0.30 (ink decal + rim are ~10-20 %)
    face_min_share=0.004,  # a head this big (share of the frame) is checked
    subject_share=0.0025,  # at least one head this big in every still (inserts excepted) ...
    body_share=0.012,      # ... or one character (head + body / hair, e.g. seen from behind) this big
    featureless=0.35,      # share of 1 %-cells with no structure (empty wall) outside the heads
    luma=0.42, sat=0.28, contrast=0.16,
    haze_dark=0.55, haze_sat=0.22,   # background dark channel high AND saturation low = milky haze
    yaw=70.0,              # camera view yaw rate cap, deg/s
)


def _norm(im, cv):
    h, w = im.shape[:2]
    s = 540.0 / min(h, w)
    return cv.resize(im, (round(w * s), round(h * s)), interpolation=cv.INTER_AREA), s


def measure(frame_bgr, depth=None, ids=None, focus=None, cast=(), insert=False):
    """frame (BGR u8), depth (per-pixel eye distance, same size), ids (head id per pixel: cast index + 1, 0 = none),
    focus (camera focus distance), cast (CharacterSpec list, for skin colours). Returns a dict of metrics."""
    import cv2 as cv
    H, W = frame_bgr.shape[:2]
    out = dict(insert=bool(insert))
    rgb = frame_bgr[..., ::-1].astype(np.float32) / 255
    Y = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    head = ((ids > 0) & (ids < 100)) if ids is not None else np.zeros((H, W), bool)
    chars = (ids > 0) if ids is not None else np.zeros((H, W), bool)    # heads (id 1..) + bodies (id 100+)
    bg = np.ones((H, W), bool)
    if depth is not None and focus:
        bg = (depth > float(focus) * 1.35) & (depth < 300) & ~chars
    out["bg_share"] = round(float(bg.mean()), 3)
    # background sharpness (tile Laplacian variance at 540 px short side)
    small, s = _norm(frame_bgr, cv)
    g = cv.cvtColor(small, cv.COLOR_BGR2GRAY).astype(np.float32) / 255
    lap = cv.Laplacian(g, cv.CV_32F, ksize=3)
    bgs = cv.resize(bg.astype(np.uint8), (g.shape[1], g.shape[0]), interpolation=cv.INTER_NEAREST) > 0
    Tt, vs = 27, []
    for y in range(0, g.shape[0] - Tt + 1, Tt):
        for x in range(0, g.shape[1] - Tt + 1, Tt):
            if bgs[y:y + Tt, x:x + Tt].mean() > 0.8:
                vs.append(float(lap[y:y + Tt, x:x + Tt].var()))
    vs = np.sort(np.array(vs))[::-1]
    out["bg_sharp"] = round(float(np.mean(vs[:max(1, len(vs) * 3 // 10)])) * 1e3, 1) if len(vs) else None
    # grade
    hsv = cv.cvtColor(small, cv.COLOR_BGR2HSV).astype(np.float32) / 255
    out["luma"] = round(float(g.mean()), 3)
    out["sat"] = round(float(hsv[..., 1].mean()), 3)
    out["contrast"] = round(float(g.std()), 3)
    dark = cv.erode(small.min(axis=2), np.ones((15, 15), np.uint8)).astype(np.float32) / 255
    out["bg_dark_channel"] = round(float(dark[bgs].mean()), 3) if bgs.any() else None
    out["bg_sat"] = round(float(hsv[..., 1][bgs].mean()), 3) if bgs.any() else None
    # featureless share (empty wall): structure at ~1 % cells, heads excluded
    s2 = 96.0 / max(H, W)
    sm = cv.resize(frame_bgr, (round(W * s2), round(H * s2)), interpolation=cv.INTER_AREA).astype(np.float32) / 255
    lab = cv.cvtColor(sm, cv.COLOR_BGR2Lab)
    gm = np.sqrt((cv.Sobel(lab, cv.CV_32F, 1, 0) ** 2 + cv.Sobel(lab, cv.CV_32F, 0, 1) ** 2).sum(2))
    hm = cv.resize(chars.astype(np.uint8), (sm.shape[1], sm.shape[0]), interpolation=cv.INTER_NEAREST) > 0
    keep = ~hm
    out["featureless"] = round(float(np.mean(gm[keep] < 6)) if keep.any() else 0.0, 3)
    # faces
    faces = []
    if ids is not None:
        for v in [int(x) for x in np.unique(ids) if 0 < x < 100]:
            mk = ids == v
            share = float(mk.mean())
            name = cast[v - 1].name if 0 < v <= len(cast) else f"id{v}"
            skin = None
            if 0 < v <= len(cast):
                hx = cast[v - 1].skin.lstrip("#")
                c = [int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4)]
                skin = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            ys = Y[mk]
            lit = ys[ys > 0.3]
            row = dict(who=name, share=round(share, 4), dark=round(float(np.mean(ys < 0.3)), 3))
            if len(lit) > 50:
                med = float(np.median(lit))
                row.update(median=round(med, 3), rel=round(med / skin, 3) if skin else None,
                           even=round(float(np.percentile(lit, 20) / max(1e-3, np.percentile(lit, 80))), 3))
            faces.append(row)
    out["faces"] = faces
    out["subject_share"] = round(max([f["share"] for f in faces] or [0.0]), 4)
    out["character_share"] = 0.0
    if ids is not None:
        ch = [float(((ids == v) | (ids == v + 100)).mean()) for v in range(1, 100) if (ids == v).any() or (ids == v + 100).any()]
        out["character_share"] = round(max(ch or [0.0]), 4)
    return out


def verdict(q):
    """the list of failed checks for one still's metrics"""
    bad = []
    if q.get("bg_sharp") is not None and q.get("bg_share", 0) >= T["bg_min_share"] and q["bg_sharp"] < T["bg_sharp"]:
        bad.append(f"background soft (sharpness {q['bg_sharp']} < {T['bg_sharp']})")
    for f in q.get("faces", []):
        if f["share"] < T["face_min_share"] or f.get("median") is None:
            continue
        if f.get("rel") is not None and f["rel"] < T["face_rel"]:
            bad.append(f"{f['who']}: face too dark (lit skin {f['rel']:.2f} of its colour < {T['face_rel']})")
        if f.get("even", 1) < T["face_even"]:
            bad.append(f"{f['who']}: face half in shadow (p20/p80 {f['even']:.2f} < {T['face_even']})")
        if f["dark"] > T["face_dark"]:
            bad.append(f"{f['who']}: dark patch on the face ({f['dark']:.2f} of the head < 0.3 luma)")
    if not q.get("insert"):
        if q.get("subject_share", 0) < T["subject_share"] and q.get("character_share", 0) < T["body_share"]:
            bad.append("no character in frame (largest head %.4f, character %.4f of the frame)" % (q.get("subject_share", 0), q.get("character_share", 0)))
        if q.get("featureless", 0) > T["featureless"]:
            bad.append(f"mostly empty / featureless frame ({q['featureless']:.2f} > {T['featureless']})")
        if q["luma"] < T["luma"]:
            bad.append(f"too dark overall (luma {q['luma']} < {T['luma']})")
        if q["sat"] < T["sat"]:
            bad.append(f"washed out (saturation {q['sat']} < {T['sat']})")
        if q["contrast"] < T["contrast"]:
            bad.append(f"flat (contrast {q['contrast']} < {T['contrast']})")
        if q.get("bg_dark_channel") is not None and q["bg_dark_channel"] > T["haze_dark"] and (q.get("bg_sat") or 0) < T["haze_sat"]:
            bad.append(f"hazy background (dark channel {q['bg_dark_channel']}, saturation {q['bg_sat']})")
    return bad


def check(a):
    rows, fails = [], 0
    for p in sorted(glob.glob(os.path.join(a.stills, "qa-*.json"))):
        q = json.load(open(p))
        bad = verdict(q)
        fails += bool(bad)
        rows.append(dict(frame=q.get("frame"), t=q.get("t"), problems=bad, metrics=q))
    cam = {}
    if a.camera and os.path.exists(a.camera):
        c = json.load(open(a.camera))
        ymax = c.get("max_yaw_rate_deg_s", (c.get("fastest") or {}).get("yaw_rate_deg_s"))
        cam = dict(max_yaw_rate_deg_s=ymax, at=c.get("max_yaw_rate_t"), camera_check=c.get("passed"),
                   problems=([f"camera turns {ymax} deg/s > {T['yaw']}"] if ymax is not None and ymax > T["yaw"] else [])
                   + ([f"no subject framed for {c.get('empty_frames_longest_s')} s (> {c.get('max_empty_s')} s): "
                       + ", ".join(f"{x['t']} s ({x['s']} s)" for x in c.get("empty_stretches", []) if x["s"] > (c.get("max_empty_s") or 0))]
                      if c.get("max_empty_s") is not None and (c.get("empty_frames_longest_s") or 0) > c["max_empty_s"] else [])
                   + ([] if c.get("passed", True) else ["camera check failed (solids / movers / lens / yaw / empty frames)"])
                   + ([] if "empty_frames_longest_s" in c else ["camera report has no per-frame subject check (onetake.check(subjects=, max_empty=))"]))
        fails += bool(cam["problems"])
    rep = dict(thresholds=T, stills=rows, camera=cam, failed_stills=sum(bool(r["problems"]) for r in rows),
               n_stills=len(rows), passed=fails == 0 and len(rows) > 0)
    json.dump(rep, open(a.out, "w"), indent=1)
    md = [f"# quality gate: {'PASS' if rep['passed'] else 'FAIL'} ({rep['failed_stills']} of {len(rows)} stills fail)", ""]
    md.append("| t | luma | sat | contrast | bg sharp | featureless | faces (rel / even / dark) | problems |")
    md.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        q = r["metrics"]
        fc = "; ".join(f"{f['who']} {f.get('rel')}/{f.get('even')}/{f['dark']}" for f in q["faces"] if f["share"] >= T["face_min_share"])
        md.append(f"| {q.get('t')} | {q['luma']} | {q['sat']} | {q['contrast']} | {q.get('bg_sharp')} | {q['featureless']} | {fc} | "
                  f"{'; '.join(r['problems']) or 'ok'} |")
    if cam:
        md += ["", f"camera: max yaw {cam['max_yaw_rate_deg_s']} deg/s at {cam['at']} s; " + ("; ".join(cam["problems"]) or "ok")]
    open(os.path.splitext(a.out)[0] + ".md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    if not rows:
        print("::error::quality gate: no qa-*.json measurements found")
    if a.enforce and not rep["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--stills", required=True)
    p.add_argument("--camera", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--enforce", action="store_true")
    a = ap.parse_args()
    check(a)
