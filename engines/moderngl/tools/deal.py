#!/usr/bin/env python3
"""Card-dealing merge (produce final job, before the shot segments / range clip are made).

The render matrix dealt the frames like cards (cache.py split --deal on): machine i of J drew frames[i], frames[i+J],
frames[i+2J] ... of build/deal-<S>.json into parts/d_<S>_<ii>.mkv (lossless libx264rgb, ae.py render --deal-file).
This deals them back: it decodes all J parts at once, takes the frames in film order (frame p of the list comes from
machine p mod J) and re-encodes them into the same shot-bounded contiguous chunks a block split would have produced,
parts/c_<a>_<b>.mp4, with ae.py render's exact H.264 settings. Everything downstream (cache.py assemble / upload, the
shot cache, pipeline/final.sh, clip.sh) then works unchanged. Every part and every chunk is frame-counted.

  python3 engines/moderngl/tools/deal.py merge --style H
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BUILD, PARTS = ROOT / "build", ROOT / "parts"
ENC = ["-c:v", "libx264", "-preset", "fast", "-threads", "4", "-crf", "14",
       "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-movflags", "+faststart"]


def count(p):
    return int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                                        "stream=nb_read_packets", "-of", "default=nw=1:nk=1", str(p)], text=True).strip())


def merge(a):
    t0 = time.monotonic()
    d = json.load(open(BUILD / f"deal-{a.style}.json"))
    plan = json.load(open(BUILD / "plan.json"))
    w, h = (int(x) for x in plan["size"].split("x"))
    fps = int(plan.get("fps", 30))
    frames, J = d["frames"], d["jobs"]
    bounds = set(d["bounds"])
    parts = {}
    for i in range(J):
        p = PARTS / f"d_{a.style}_{i:02d}.mkv"
        if not p.exists():
            sys.exit(f"deal: part {p.name} missing (machine {i} of {J})")
        want, got = len(frames[i::J]), count(p)
        if got != want:
            sys.exit(f"deal: part {p.name} has {got} frames, want {want}")
        parts[i] = p
    # contiguous, shot-bounded chunks of the dealt frame list
    chunks, s0 = [], 0
    for k in range(len(frames)):
        nxt = frames[k + 1] if k + 1 < len(frames) else None
        if nxt is None or nxt != frames[k] + 1 or nxt in bounds:
            chunks.append((s0, k + 1))
            s0 = k + 1
    dec = {i: subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
           for i, p in parts.items()}
    nbytes = w * h * 3
    made = []
    for x, y in chunks:
        a_, b_ = frames[x], frames[y - 1] + 1
        out = PARTS / f"c_{a_:05d}_{b_:05d}.mp4"
        enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pixel_format", "bgr24", "-s", f"{w}x{h}",
                                "-r", str(fps), "-i", "-", *ENC, str(out)], stdin=subprocess.PIPE)
        for k in range(x, y):
            buf = dec[k % J].stdout.read(nbytes)
            if len(buf) != nbytes:
                sys.exit(f"deal: machine {k % J} ran out of frames at film frame {frames[k]}")
            enc.stdin.write(buf)
        enc.stdin.close()
        if enc.wait():
            sys.exit(f"deal: encode of {out.name} failed")
        got = count(out)
        if got != b_ - a_:
            sys.exit(f"deal: chunk {out.name} has {got} frames, want {b_ - a_}")
        made.append(dict(chunk=out.name, frames=got))
        print(f"deal: {out.name} {got} frames", flush=True)
    for i, p in dec.items():
        rest = p.stdout.read()
        p.wait()
        if rest:
            sys.exit(f"deal: machine {i} has {len(rest) // nbytes} frames left over")
    total = sum(m["frames"] for m in made)
    if total != len(frames):
        sys.exit(f"deal: chunks hold {total} frames, want {len(frames)}")
    for p in parts.values():
        p.unlink()
    rep = dict(style=a.style, machines=J, frames=total, chunks=made, seconds=round(time.monotonic() - t0, 1))
    (BUILD / f"deal-merge-{a.style}.json").write_text(json.dumps(rep, indent=1))
    print(f"deal: {J} dealt parts -> {len(made)} chunks, {total} frames in film order ({rep['seconds']} s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("merge"); p.add_argument("--style", default="H")
    a = ap.parse_args()
    merge(a)
