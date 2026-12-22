#!/usr/bin/env python3
"""Run report (final job, last step): what this produce run did, how long each stage took and the limits in force.
Reads the run's jobs from the GitHub API (actions: read), the per-machine timings (parts/timing/*.json) and the clip
cache plan (build/cache-<S>.json). Writes final/run_report.json, final/run_report.md and final/runs_row.md (one table
row for projects/<name>/runs.md).
  python3 engines/moderngl/tools/run_report.py --style H --kind auto
"""
import argparse, glob, json, math, os, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KTM = timezone(timedelta(hours=5, minutes=45))
ROOT = Path(__file__).resolve().parents[3]
LIMITS = dict(max_parallel_jobs=20, plan_timeout_min=60, render_timeout_min=300, final_timeout_min=60, github_job_cap_h=6,
              billing="public repository: GitHub-hosted runner minutes are free (no quota); a free account runs 20 jobs at once")


def api(path):
    r = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
                               headers={"Authorization": f"Bearer {os.environ.get('GITHUB_TOKEN', '')}", "Accept": "application/vnd.github+json",
                                        "User-Agent": "stiick-report"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.loads(f.read())


def ts(x):
    return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) if x else None


def fmt(d):
    return {"utc": d.strftime("%Y-%m-%d %H:%M:%S UTC"), "kathmandu": d.astimezone(KTM).strftime("%Y-%m-%d %H:%M:%S +0545")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="H")
    ap.add_argument("--out", default="final")
    a = ap.parse_args()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    rid = os.environ.get("GITHUB_RUN_ID")
    run = api(f"/actions/runs/{rid}") if rid else {}
    jobs = api(f"/actions/runs/{rid}/jobs?per_page=100").get("jobs", []) if rid else []
    start = ts(run.get("run_started_at") or run.get("created_at")) or now

    def dur(j):
        s, e = ts(j.get("started_at")), ts(j.get("completed_at")) or now
        return (e - s).total_seconds() if s else 0.0
    plan = [j for j in jobs if j["name"].startswith("plan")]
    rend = [j for j in jobs if j["name"].startswith("render") and j.get("conclusion") != "skipped"]
    fin = [j for j in jobs if j["name"].startswith("final")]
    rd = [dur(j) for j in rend if j.get("started_at")]
    timing = [json.load(open(f)) for f in glob.glob(str(ROOT / "parts" / "timing" / f"m_{a.style}_*.json"))]
    c = json.load(open(ROOT / "build" / f"cache-{a.style}.json")) if (ROOT / "build" / f"cache-{a.style}.json").exists() else {}
    rng = os.environ.get("STIICK_RANGE", "")
    rendered = c.get("render_frames", sum(t["frames"] for t in timing))
    reused = c.get("cached_frames", 0)
    kind = "range" if rng else ("audio-only" if rendered == 0 else "full" if c.get("mode") == "all" else "edit")
    rsec = sum(t["seconds"] for t in timing)
    rfr = sum(t["frames"] for t in timing)
    mins = [max(0.0, dur(j)) / 60 for j in jobs if j.get("started_at") and j.get("conclusion") != "skipped"]
    rep = dict(
        run_id=rid, run_url=run.get("html_url"), kind=kind, project=os.environ.get("PROJECT"), style=a.style, commit=os.environ.get("GITHUB_SHA"),
        shots_input=os.environ.get("STIICK_SHOTS", ""), features_input=os.environ.get("STIICK_FEATURES", ""), range=rng or None,
        start=fmt(start), end=fmt(now), wall_s=round((now - start).total_seconds()), wall_min=round((now - start).total_seconds() / 60, 1),
        stages=dict(plan_s=round(sum(dur(j) for j in plan)), final_s=round(sum(dur(j) for j in fin)),
                    render=dict(machines=len(rend), min_s=round(min(rd)) if rd else 0, max_s=round(max(rd)) if rd else 0,
                                avg_s=round(sum(rd) / len(rd)) if rd else 0,
                                render_loop_s=dict(min=min((t["seconds"] for t in timing), default=0), max=max((t["seconds"] for t in timing), default=0)))),
        frames=dict(total=c.get("frames"), rendered=rendered, reused_from_cache=reused,
                    shots_rendered=[s["name"] for s in c.get("shots", []) if s["action"] == "render"],
                    shots_cached=[s["name"] for s in c.get("shots", []) if s["action"] == "cached"]),
        s_per_frame=round(rsec / rfr, 2) if rfr else None,
        runner_minutes=dict(sum=round(sum(mins), 1), billed_rounded_up=sum(math.ceil(x) for x in mins), jobs=len(mins),
                            note="final job counted up to this step"),
        limits=LIMITS)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    (out / "run_report.json").write_text(json.dumps(rep, indent=1))
    r = rep["stages"]["render"]
    md = [f"# run {rid} ({kind})", "", f"- {rep['run_url']}", f"- start {rep['start']['kathmandu']} ({rep['start']['utc']}), end {rep['end']['kathmandu']} ({rep['end']['utc']})",
          f"- wall time {rep['wall_min']} min; plan {rep['stages']['plan_s']} s; render {r['machines']} machines, job min/avg/max {r['min_s']}/{r['avg_s']}/{r['max_s']} s; final {rep['stages']['final_s']} s (to this step)",
          f"- frames: {rendered} rendered, {reused} reused from the clip cache (total {rep['frames']['total']}); {rep['s_per_frame']} s/frame per machine",
          f"- shots rendered: {', '.join(rep['frames']['shots_rendered']) or 'none'}; from cache: {', '.join(rep['frames']['shots_cached']) or 'none'}",
          f"- runner minutes {rep['runner_minutes']['sum']} ({rep['runner_minutes']['billed_rounded_up']} rounded up per job, {len(mins)} jobs)",
          f"- limits: {LIMITS['max_parallel_jobs']} parallel jobs; timeouts plan {LIMITS['plan_timeout_min']} / render {LIMITS['render_timeout_min']} / final {LIMITS['final_timeout_min']} min; GitHub job cap {LIMITS['github_job_cap_h']} h; {LIMITS['billing']}"]
    (out / "run_report.md").write_text("\n".join(md) + "\n")
    row = (f"| {rid} | {kind} | {rep['start']['kathmandu']} | {rep['end']['kathmandu']} | {rep['wall_min']} | {rep['stages']['plan_s']} | "
           f"{r['min_s']}/{r['avg_s']}/{r['max_s']} | {rep['stages']['final_s']} | {r['machines']} | {rendered} | {reused} | {rep['s_per_frame']} | "
           f"{rep['runner_minutes']['sum']} |")
    (out / "runs_row.md").write_text(row + "\n")
    print("\n".join(md)); print(row)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
