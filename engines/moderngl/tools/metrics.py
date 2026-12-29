#!/usr/bin/env python3
"""Learning log: every mgl-bench / produce run appends rows to runs/metrics.jsonl on branch moderngl-v2.

One row per measured thing (a bench variant, a produce render): date (UTC), run id, workflow, kind, commit, CPU,
variant / render mode, s/frame, runner-minutes of the whole run so far (sum of its jobs' wall time, the current job
counted up to now), plus details. The rows are committed with the Contents API (GITHUB_TOKEN, contents: write) only
when the run is on moderngl-v2; on any other ref, or when the commit fails, they are only written next to the run's
artifact (<out>/metrics_rows.jsonl) and the job prints a warning. Commits made with GITHUB_TOKEN start no workflow.

  python3 engines/moderngl/tools/metrics.py bench   --timing bench/timing.json --out bench
  python3 engines/moderngl/tools/metrics.py produce --style H --out final
"""
import argparse, base64, glob, json, os, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BRANCH = "moderngl-v2"
FILE = "runs/metrics.jsonl"


def api(method, path, body=None):
    repo = os.environ.get("GITHUB_REPOSITORY", "OneBipan/STIICK")
    r = urllib.request.Request(f"https://api.github.com/repos/{repo}{path}", method=method,
                               data=json.dumps(body).encode() if body is not None else None,
                               headers={"Authorization": f"Bearer {os.environ.get('GITHUB_TOKEN', '')}", "Accept": "application/vnd.github+json",
                                        "User-Agent": "stiick-metrics", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.loads(f.read() or b"{}")


def ts(x):
    return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) if x else None


def runner_minutes():
    rid = os.environ.get("GITHUB_RUN_ID")
    if not rid:
        return None, None
    now = datetime.now(timezone.utc)
    try:
        jobs = api("GET", f"/actions/runs/{rid}/jobs?per_page=100").get("jobs", [])
        run = api("GET", f"/actions/runs/{rid}")
    except Exception as e:  # noqa: BLE001
        print(f"::warning::metrics: jobs API failed: {e}")
        return None, None
    tot = 0.0
    for j in jobs:
        s = ts(j.get("started_at"))
        if not s or j.get("conclusion") == "skipped":
            continue
        e = ts(j.get("completed_at")) or now
        tot += max(0.0, (e - s).total_seconds())
    start = ts(run.get("run_started_at") or run.get("created_at"))
    wall = (now - start).total_seconds() / 60 if start else None
    return round(tot / 60, 2), (round(wall, 2) if wall is not None else None)


def base_row(kind):
    return dict(date_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), run_id=os.environ.get("GITHUB_RUN_ID"),
                workflow=os.environ.get("GITHUB_WORKFLOW"), kind=kind, sha=(os.environ.get("GITHUB_SHA") or "")[:7],
                ref=os.environ.get("GITHUB_REF_NAME"))


def commit(rows, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    (out / "metrics_rows.jsonl").write_text(text)
    print(text, end="")
    if os.environ.get("GITHUB_REF_NAME") != BRANCH:
        print(f"metrics: ref {os.environ.get('GITHUB_REF_NAME')} is not {BRANCH}: rows kept in the artifact only")
        return False
    for attempt in range(6):
        try:
            try:
                cur = api("GET", f"/contents/{FILE}?ref={BRANCH}")
                old, sha = base64.b64decode(cur["content"]).decode(), cur["sha"]
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                old, sha = "", None
            body = dict(message=f"metrics: run {os.environ.get('GITHUB_RUN_ID')} ({rows[0]['kind']}, {len(rows)} rows) [skip ci]",
                        content=base64.b64encode((old + text).encode()).decode(), branch=BRANCH,
                        committer=dict(name="stiick-metrics", email="41898282+github-actions[bot]@users.noreply.github.com"))
            if sha:
                body["sha"] = sha
            r = api("PUT", f"/contents/{FILE}", body)
            print(f"metrics: committed {len(rows)} rows to {BRANCH}:{FILE} ({r['commit']['sha'][:7]})")
            return True
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:200]
            print(f"metrics: commit attempt {attempt + 1} -> {e.code} {msg}")
            if e.code in (409, 422, 500, 502, 503):
                time.sleep(3 + 4 * attempt)
                continue
            break
        except Exception as e:  # noqa: BLE001
            print(f"metrics: commit attempt {attempt + 1} failed: {e}")
            time.sleep(3)
    print("::warning::metrics: could not commit runs/metrics.jsonl; rows are in the artifact (metrics_rows.jsonl)")
    return False


def cmd_bench(a):
    d = json.load(open(a.timing))
    i = d["info"]
    rmin, wall = runner_minutes()
    rows = []
    for v in d["variants"]:
        rows.append(dict(base_row("bench"), cpu=i["cpu"], nproc=i.get("nproc"), variant=v["variant"], label=v.get("label"),
                         target="x".join(map(str, v["target"])), s_per_frame=v["s_per_frame"], split=v["split_mean_s"], frames=i["frames"],
                         project=os.environ.get("PROJECT"), runner_min=rmin, run_wall_min=wall))
    commit(rows, a.out)


def cmd_produce(a):
    tim = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "parts" / "timing" / f"r_{a.style}_*.json")))]
    mt = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "parts" / "timing" / f"m_{a.style}_*.json")))]
    rmin, wall = runner_minutes()
    spf = [t["s_per_frame_steady"] for t in tim if t.get("frames")]
    cpus = sorted({t.get("cpu") or "?" for t in (tim or mt)})
    frames = sum(t.get("frames", 0) for t in (tim or mt))
    row = dict(base_row("produce"), project=os.environ.get("PROJECT"), style=a.style, range=os.environ.get("STIICK_RANGE") or None,
               variant=(tim[0]["mode"] if tim else os.environ.get("STIICK_RENDER_MODE") or "Q"), deal=bool(tim and tim[0].get("deal") is not None),
               machines=len(tim or mt), frames=frames, cpu=", ".join(cpus),
               s_per_frame=round(sum(spf) / len(spf), 3) if spf else None, s_per_frame_min=min(spf) if spf else None,
               s_per_frame_max=max(spf) if spf else None, runner_min=rmin, run_wall_min=wall,
               per_machine=[dict(m=t["out"], cpu=t.get("cpu"), frames=t["frames"], spf=t["s_per_frame_steady"], setup_s=t.get("setup_s")) for t in tim])
    commit([row], a.out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("bench"); p.add_argument("--timing", required=True); p.add_argument("--out", default="bench")
    p = sub.add_parser("produce"); p.add_argument("--style", default="H"); p.add_argument("--out", default="final")
    a = ap.parse_args()
    {"bench": cmd_bench, "produce": cmd_produce}[a.cmd](a)
