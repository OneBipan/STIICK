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
    featureless_dof=0.5,   # toi-v2: the same where the background is deliberately blurred (DOF on)
    luma=0.42, sat=0.28, contrast=0.16,
    haze_dark=0.55, haze_sat=0.22,   # background dark channel high AND saturation low = milky haze
    yaw=70.0,              # camera view yaw rate cap, deg/s
    # toi-v2 (2026-12-26, references/deep_study_2026-12-26/lighting.md: TOI faces 250 luma, outline 1.1-1.5 % of the short
    # side on close / medium and ~0.35 % on wides, cast shadow / lit 0.44)
    face_luma=240 / 255,   # median of the light part of every face (pixels > 0.55 luma) at least this
    outline_min=0.0020, outline_max=0.020,   # ink outline width round a head, share of the short side
    shadow_lo=0.35, shadow_hi=0.55,          # character / set cast shadow luma over the same surface lit nearby
    dof_skip=0.15,         # background-sharpness check only where the toi DOF strength is below this (wides)
)
INK_RGB = (42, 15, 102)    # #2A0F66


def _norm(im, cv):
    h, w = im.shape[:2]
    s = 540.0 / min(h, w)
    return cv.resize(im, (round(w * s), round(h * s)), interpolation=cv.INTER_AREA), s


def sharp720(frame_bgr):
    """median Laplacian variance of 8x8 tiles at 720 px short side (the deep study's sharpness number: TOI 178, v3 80)"""
    import cv2 as cv
    h, w = frame_bgr.shape[:2]
    s = 720.0 / min(h, w)
    a = cv.resize(frame_bgr, (int(w * s), int(h * s)), interpolation=cv.INTER_LINEAR).astype(np.float32)
    L = 0.2126 * a[..., 2] + 0.7152 * a[..., 1] + 0.0722 * a[..., 0]
    lap = cv.Laplacian(L, cv.CV_32F, ksize=1)
    H, W = L.shape
    v = [float(lap[i * H // 8:(i + 1) * H // 8, j * W // 8:(j + 1) * W // 8].var()) for i in range(8) for j in range(8)]
    return round(float(np.median(v)), 1)


def outline_px(frame_bgr, ids, head_id):
    """ink outline width (px) round one head: the 90th percentile distance from the character silhouette of the
    indigo ink pixels in a ring outside it"""
    import cv2 as cv
    H, W = ids.shape
    chars = ids > 0
    head = ids == head_id
    ink = np.linalg.norm(frame_bgr[..., ::-1].astype(np.float32) - np.array(INK_RGB, np.float32), axis=2) < 32
    ink &= ~chars
    R = max(3, int(0.03 * min(H, W)))
    ring = cv.dilate(head.astype(np.uint8), cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * R + 1, 2 * R + 1))) > 0
    dt = cv.distanceTransform((~chars).astype(np.uint8), cv.DIST_L2, 3)
    v = dt[ink & ring & (dt <= R)]
    if len(v) < 40:
        return None
    return float(np.percentile(v, 90))


def shadow_ratio(Y, trace, band=None):
    """cast shadow / lit luma on floors: per surface kind, the median luma of fully shadowed floor pixels (sun
    visibility < 0.2, eroded off the penumbra) over the median luma of fully lit pixels of the same kind within ~60 px"""
    import cv2 as cv
    ids, vis, kind, floor = trace[..., 0], trace[..., 1] / 255.0, trace[..., 2], trace[..., 3] > 200
    env = (ids == 0) & (kind > 0) & floor
    if band is not None:            # DOF on: only the in-focus depth band (a blurred shadow edge mixes lit and shadow)
        env &= band
    sh = env & (vis < 0.2)
    lit = env & (vis > 0.97)
    sh = cv.erode(sh.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    out, wsum = [], 0
    for k in [int(x) for x in np.unique(kind[sh])]:
        S = sh & (kind == k)
        if S.sum() < 300:
            continue
        near = (cv.dilate(S.astype(np.uint8), np.ones((121, 121), np.uint8)) > 0) & lit & (kind == k)
        near = cv.erode(near.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        if near.sum() < 300:
            continue
        r = float(np.median(Y[S]) / max(1e-3, np.median(Y[near])))
        out.append((r, int(S.sum()), k))
    if not out:
        return None, []
    rs = sorted(out)
    tot = sum(n for _, n, _ in rs)
    acc = 0
    for r, n, _ in rs:
        acc += n
        if acc >= tot / 2:
            return round(r, 3), [dict(kind=k, ratio=round(r_, 3), px=n) for r_, n, k in out]
    return round(rs[-1][0], 3), []


def measure(frame_bgr, depth=None, ids=None, focus=None, cast=(), insert=False, trace=None, lens=None):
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
    # toi-v2 measurements
    try:
        import engine.characters as _EC
        toi = bool(getattr(_EC, "SPHERE_HEAD", False))
    except Exception:  # noqa: BLE001
        toi = False
    out["toi"] = toi
    out["sharp720"] = sharp720(frame_bgr)
    if toi and ids is not None:     # TOI faces are flat white: judge the grade's saturation on the world, not the heads
        hm = cv.resize(((ids > 0) & (ids < 100)).astype(np.uint8), (hsv.shape[1], hsv.shape[0]), interpolation=cv.INTER_NEAREST) == 0
        out["world_sat"] = round(float(hsv[..., 1][hm].mean()), 3) if hm.any() else out["sat"]
    if focus and lens:
        FH = 2.0 * float(focus) * float(lens)
        out["frame_height_world"] = round(FH, 2)
        x = min(1.0, max(0.0, (FH - 3.8) / (5.0 - 3.8)))        # = patch_toi.py toiFinish dofS
        out["dof"] = round(1.0 - x * x * (3 - 2 * x), 3) if toi else 0.0
    if toi and ids is not None:
        short = min(H, W)
        for f in faces:
            v = next((int(x) for x in np.unique(ids) if 0 < x < 100 and (cast[int(x) - 1].name if 0 < x <= len(cast) else f"id{x}") == f["who"]), None)
            if v is None:
                continue
            ys = Y[ids == v]
            light = ys[ys > 0.55]
            if len(light) > 50:
                f["luma"] = round(float(np.median(light)), 3)
            w = outline_px(frame_bgr, ids, v)
            if w is not None:
                f["outline_px"] = round(w, 1)
                f["outline_frac"] = round(w / short, 4)
    if toi and trace is not None:
        band = None
        if (out.get("dof") or 0) >= T["dof_skip"] and depth is not None and focus:
            band = (depth > 0.7 * float(focus)) & (depth < 1.4 * float(focus))
        r, rows = shadow_ratio(Y, trace, band)
        out["shadow_ratio"] = r
        out["shadow_rows"] = rows
    return out


def verdict(q):
    """the list of failed checks for one still's metrics"""
    bad = []
    if q.get("toi"):
        for f in q.get("faces", []):
            if f["share"] < T["face_min_share"]:
                continue
            if f.get("luma") is not None and f["luma"] < T["face_luma"]:
                bad.append(f"{f['who']}: face not TOI white (luma {f['luma'] * 255:.0f} < {T['face_luma'] * 255:.0f})")
            if f.get("outline_frac") is not None and not (T["outline_min"] <= f["outline_frac"] <= T["outline_max"]):
                bad.append(f"{f['who']}: outline {f['outline_frac'] * 100:.2f} % of the short side (bounds {T['outline_min'] * 100:.2f}-{T['outline_max'] * 100:.1f} %)")
        if q.get("shadow_ratio") is not None and not (T["shadow_lo"] <= q["shadow_ratio"] <= T["shadow_hi"]):
            bad.append(f"cast shadow / lit {q['shadow_ratio']} outside {T['shadow_lo']}-{T['shadow_hi']}")
    dof_on = q.get("toi") and (q.get("dof") or 0) >= T["dof_skip"]
    if not dof_on and q.get("bg_sharp") is not None and q.get("bg_share", 0) >= T["bg_min_share"] and q["bg_sharp"] < T["bg_sharp"]:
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
        fl = T["featureless_dof"] if dof_on else T["featureless"]
        if q.get("featureless", 0) > fl:
            bad.append(f"mostly empty / featureless frame ({q['featureless']:.2f} > {fl})")
        if q["luma"] < T["luma"]:
            bad.append(f"too dark overall (luma {q['luma']} < {T['luma']})")
        sat = q.get("world_sat", q["sat"]) if q.get("toi") else q["sat"]
        if sat < T["sat"]:
            bad.append(f"washed out (saturation {sat} < {T['sat']})")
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
    md.append("| t | luma | sat | contrast | bg sharp | sharp720 | dof | shadow | featureless | faces (rel / even / dark / face luma / outline %) | problems |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        q = r["metrics"]
        fc = "; ".join(f"{f['who']} {f.get('rel')}/{f.get('even')}/{f['dark']}/{round(f['luma'] * 255) if f.get('luma') else '-'}/"
                       f"{round(f['outline_frac'] * 100, 2) if f.get('outline_frac') else '-'}" for f in q["faces"] if f["share"] >= T["face_min_share"])
        md.append(f"| {q.get('t')} | {q['luma']} | {q['sat']} | {q['contrast']} | {q.get('bg_sharp')} | {q.get('sharp720')} | {q.get('dof')} | "
                  f"{q.get('shadow_ratio')} | {q['featureless']} | {fc} | "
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
