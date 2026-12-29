#!/usr/bin/env python3
"""STIICK clip cache: every produce run keeps each shot as its own video segment, content-addressed by the shot's hash
(ae.py hashes), in a GitHub Release of this repo per project (tag "cache-<project>"; artifacts expire, releases do not).
An edit run then renders only the shots that changed and takes the rest from the cache.

  python3 engines/moderngl/tools/cache.py plan     --style H --shots "" | auto | "crack,react" | "3,5"
      reads build/manifest-<S>.json (ae.py hashes) + the release, writes build/cache-<S>.json: per shot render | cached
  python3 engines/moderngl/tools/cache.py split    --jobs 20 [--min 6]     -> GitHub output lines (matrix, todo, ...)
  python3 engines/moderngl/tools/cache.py assemble --style H              parts/c_*.mp4 + cached segments -> segments/
  python3 engines/moderngl/tools/cache.py upload   --style H              new segments + manifest -> the release
  python3 engines/moderngl/tools/cache.py voice-get | voice-put            the narration (voice.wav + words.json)

Segment assets: <S>-<quality>-<hash>.mp4 (H.264, the parts' exact encoder settings, so they join with the ffmpeg
concat demuxer by stream copy). manifest-<S>.json is the latest manifest; manifest-<S>-prev.json the one before.
Old segments that neither manifest names are deleted. Auth: GITHUB_TOKEN (contents: write) in Actions.
"""
import argparse, hashlib, json, os, subprocess, sys, tarfile, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "build"
REPO = os.environ.get("GITHUB_REPOSITORY", "OneBipan/STIICK")
API = f"https://api.github.com/repos/{REPO}"
UPLOADS = f"https://uploads.github.com/repos/{REPO}"


def log(*a):
    print(*a, flush=True)


def req(method, url, body=None, data=None, ctype="application/json", accept="application/vnd.github+json", tries=4, ok404=False):
    hdr = {"User-Agent": "stiick-cache", "Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        hdr["Authorization"] = f"Bearer {tok}"
    if body is not None:
        data = json.dumps(body).encode()
    if data is not None:
        hdr["Content-Type"] = ctype
    for i in range(tries):
        r = urllib.request.Request(url, data=data, method=method, headers=hdr)
        try:
            with urllib.request.urlopen(r, timeout=300) as f:
                raw = f.read()
                if accept.startswith("application/vnd.github") and raw:
                    return json.loads(raw)
                return raw
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            if e.code == 404 and ok404:
                return None
            if e.code in (500, 502, 503, 504) and i < tries - 1:
                time.sleep(4 * (i + 1)); continue
            raise SystemExit(f"cache: {method} {url} -> HTTP {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if i < tries - 1:
                time.sleep(4 * (i + 1)); continue
            raise SystemExit(f"cache: {method} {url} failed: {e}")


def project():
    return json.load(open(BUILD / "plan.json"))["name"] if (BUILD / "plan.json").exists() else os.environ["PROJECT"]


def tag(name):
    return f"cache-{name}"


def release(name, create=False):
    r = req("GET", f"{API}/releases/tags/{tag(name)}", ok404=True)
    if r is None and create:
        log(f"cache: creating release {tag(name)}")
        r = req("POST", f"{API}/releases", dict(tag_name=tag(name), target_commitish=os.environ.get("GITHUB_SHA", "main"),
                                                  name=f"clip cache: {name}", prerelease=True,
                                                  body=f"STIICK per-shot render cache for projects/{name} (segments addressed by content hash; "
                                                       "managed by engines/moderngl/tools/cache.py, safe to delete: the next produce run renders everything again)."))
    return r


def assets(rel):
    if not rel:
        return {}
    out, page = {}, 1
    while True:
        lst = req("GET", f"{API}/releases/{rel['id']}/assets?per_page=100&page={page}")
        for x in lst:
            out[x["name"]] = x
        if len(lst) < 100:
            return out
        page += 1


def download(asset, dest):
    raw = req("GET", f"{API}/releases/assets/{asset['id']}", accept="application/octet-stream")
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    Path(dest).write_bytes(raw)
    return len(raw)


def upload(rel, path, name, have):
    if name in have:
        req("DELETE", f"{API}/releases/assets/{have[name]['id']}")
    data = Path(path).read_bytes()
    ctype = "video/mp4" if name.endswith(".mp4") else "application/json" if name.endswith(".json") else "application/gzip"
    req("POST", f"{UPLOADS}/releases/{rel['id']}/assets?name={urllib.parse.quote(name)}", data=data, ctype=ctype)
    return len(data)


def seg_name(style, man, sh):
    return f"{style}-{man['quality']}-{sh['hash']}.mp4"


def frames_of(path):
    return int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                               "stream=nb_read_packets", "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True).stdout.strip() or 0)


# ------------------------------------------------------------------------------------------------ plan
def cmd_plan(a):
    man = json.load(open(BUILD / f"manifest-{a.style}.json"))
    name = man["project"]
    rel = release(name)
    have = assets(rel)
    prev = None
    if f"manifest-{a.style}.json" in have:
        prev = json.loads(download(have[f"manifest-{a.style}.json"], BUILD / f"cached-manifest-{a.style}.json") and
                          (BUILD / f"cached-manifest-{a.style}.json").read_text())
    prev_by = {s["name"]: s for s in (prev or {}).get("shots", [])}
    want = a.shots.strip()
    mode = "all" if want in ("", "all", "*") else "auto" if want.lower() == "auto" else "list"
    listed = set()
    if mode == "list":
        for x in want.replace(" ", "").split(","):
            hit = [s for s in man["shots"] if s["name"] == x or str(s["id"]) == x]
            if not hit:
                sys.exit(f"cache: shots input names {x!r}, not a shot of {name} ({', '.join(s['name'] for s in man['shots'])})")
            listed |= {s["id"] for s in hit}
    rows = []
    for s in man["shots"]:
        nm = seg_name(a.style, man, s)
        cached = nm in have
        old = prev_by.get(s["name"])
        if mode == "all":
            act, why = "render", "full run (shots input blank): every shot is rendered and cached"
        elif s["id"] in listed:
            act, why = "render", "named in the shots input"
        elif cached:
            act, why = "cached", f"hash {s['hash'][:12]} unchanged, segment {nm} in release {tag(name)}"
        else:
            act = "render"
            why = ("hash changed: " + (f"{old['hash'][:12]} -> {s['hash'][:12]}" if old else f"no cached segment for {s['hash'][:12]}")) + \
                  (" (not named in the shots input, but its picture changed, so it is rendered too)" if mode == "list" else "")
        rows.append(dict(s, action=act, why=why, asset=nm, prev_hash=old["hash"] if old else None))
    out = dict(project=name, style=a.style, mode=mode, shots_input=want, release=tag(name), release_id=rel["id"] if rel else None,
               quality=man["quality"], frames=man["frames"], shots=rows,
               render_frames=sum(r["frames"] for r in rows if r["action"] == "render"),
               cached_frames=sum(r["frames"] for r in rows if r["action"] == "cached"))
    (BUILD / f"cache-{a.style}.json").write_text(json.dumps(out, indent=1))
    log(f"clip cache plan ({a.style}, mode {mode}, release {tag(name)}: {'found' if rel else 'none yet'}, {len(have)} assets):")
    for r in rows:
        log(f"  shot {r['id']:2d} {r['name']:<12} frames {r['a']:5d}-{r['b'] - 1:5d}  {r['action'].upper():6}  {r['why']}")
    log(f"  -> render {out['render_frames']} frames, reuse {out['cached_frames']} frames from the cache")


# ------------------------------------------------------------------------------------------------ split
def cmd_split(a):
    """the render matrix. Full run: the film's frames split EVENLY over `jobs` machines; edit run: the frames of the
    shots to render split evenly over min(jobs, frames / min) machines. Each machine's range is cut at shot boundaries
    into chunks, so no part file ever spans two shots (a shot's segment = its chunks joined by stream copy)."""
    styles = [x for x in a.styles.split(",") if x]
    plan = json.load(open(BUILD / "plan.json"))
    n = plan["frames"]
    shots = json.load(open(BUILD / "shots.json"))["shots"]
    bounds = sorted({s["a"] for s in shots} | {n})
    per_style = {}
    for st in styles:
        if a.range:
            lo, hi = (float(x) for x in a.range.split("-", 1))
            ra, rb = max(0, round(lo * 30)), min(n, round(hi * 30) + 1)
            spans = [(ra, rb)]
        elif (BUILD / f"cache-{st}.json").exists():
            c = json.load(open(BUILD / f"cache-{st}.json"))
            spans = [(r["a"], r["b"]) for r in c["shots"] if r["action"] == "render"]
        else:
            spans = [(0, n)]
        # merge touching spans
        merged = []
        for x, y in sorted(spans):
            if merged and merged[-1][1] == x:
                merged[-1] = (merged[-1][0], y)
            else:
                merged.append((x, y))
        per_style[st] = merged
    total = {st: sum(y - x for x, y in sp) for st, sp in per_style.items()}
    cap = max(1, a.jobs // max(1, len(styles)))
    mat, info = [], {}
    for st, spans in per_style.items():
        m = total[st]
        if m == 0:
            info[st] = dict(machines=0, frames=0)
            continue
        j = max(1, min(cap, m // a.min))
        frames = [f for x, y in spans for f in range(x, y)]
        if a.deal == "on":
            # card-dealing: machine i draws frames[i], frames[i + j], frames[i + 2j] ... so every machine gets the same
            # mix of easy and hard shots (contiguous blocks put a whole slow shot on one machine); the final job deals
            # them back into film order (deal.py merge) and cuts the same shot-bounded chunks a block split makes
            (BUILD / f"deal-{st}.json").write_text(json.dumps(dict(style=st, jobs=j, frames=frames, bounds=bounds, spans=spans)))
            for i in range(j):
                mat.append(dict(style=st, i=i, chunks="", deal=str(i), frames=len(frames[i::j])))
            info[st] = dict(machines=j, frames=m, deal=True, per_machine=[x["frames"] for x in mat if x["style"] == st])
            continue
        for i in range(j):
            fr = frames[i * m // j: (i + 1) * m // j]
            if not fr:
                continue
            chunks, s0 = [], fr[0]
            for p, q in zip(fr, fr[1:] + [None]):
                if q is None or q != p + 1 or q in bounds:
                    chunks.append(f"{s0}-{p + 1}")
                    s0 = q
            mat.append(dict(style=st, i=i, chunks=" ".join(chunks), deal="", frames=len(fr)))
        info[st] = dict(machines=j, frames=m, per_machine=[x["frames"] for x in mat if x["style"] == st])
    print("matrix=" + json.dumps({"include": mat}))
    print("todo=%d" % len(mat))
    print("jobs=%d" % max([v["machines"] for v in info.values()] + [0]))
    print("split=" + json.dumps(info))


# ------------------------------------------------------------------------------------------------ assemble
def cmd_assemble(a):
    c = json.load(open(BUILD / f"cache-{a.style}.json"))
    have = None
    seg = ROOT / "segments"
    seg.mkdir(exist_ok=True)
    parts = sorted((ROOT / "parts").glob("c_*.mp4")) if (ROOT / "parts").exists() else []
    chunks = []
    for p in parts:
        _, x, y = p.stem.split("_")
        chunks.append((int(x), int(y), p))
    lines, rep = [], []
    for r in c["shots"]:
        out = seg / f"shot{r['id']:02d}.mp4"
        t0 = time.monotonic()
        if r["action"] == "render":
            mine = sorted(ch for ch in chunks if r["a"] <= ch[0] and ch[1] <= r["b"])
            cover = sum(y - x for x, y, _ in mine)
            if cover != r["frames"] or (mine and (mine[0][0] != r["a"] or mine[-1][1] != r["b"])):
                sys.exit(f"cache: shot {r['id']} {r['name']}: rendered chunks cover {cover} of its {r['frames']} frames ({[(x, y) for x, y, _ in mine]})")
            lst = seg / f"shot{r['id']:02d}.txt"
            lst.write_text("".join(f"file '{p}'\n" for _, _, p in mine))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)
            src = f"rendered now ({len(mine)} chunk{'s' if len(mine) > 1 else ''})"
        else:
            if have is None:
                have = assets(release(c["project"]))
            if r["asset"] not in have:
                sys.exit(f"cache: segment {r['asset']} for shot {r['id']} vanished from the release")
            size = download(have[r["asset"]], out)
            src = f"from cache {r['asset']} ({size / 1e6:.1f} MB)"
        got = frames_of(out)
        if got != r["frames"]:
            sys.exit(f"cache: shot {r['id']} {r['name']} segment has {got} frames, want {r['frames']} ({src})")
        log(f"segment shot {r['id']:2d} {r['name']:<12} {got:4d} frames  {r['action'].upper():6} {src}  [{time.monotonic() - t0:.1f} s]")
        lines.append(f"file '{out}'\n")
        rep.append(dict(id=r["id"], name=r["name"], frames=got, action=r["action"], source=src))
    (BUILD / f"segments-{a.style}.txt").write_text("".join(lines))
    (BUILD / f"segments-{a.style}.json").write_text(json.dumps(rep, indent=1))
    log(f"assembled {len(lines)} segments: {sum(1 for x in rep if x['action'] == 'render')} rendered, {sum(1 for x in rep if x['action'] == 'cached')} from the cache")


# ------------------------------------------------------------------------------------------------ upload
def cmd_upload(a):
    c = json.load(open(BUILD / f"cache-{a.style}.json"))
    man = json.load(open(BUILD / f"manifest-{a.style}.json"))
    rel = release(c["project"], create=True)
    have = assets(rel)
    up = 0
    for r in c["shots"]:
        if r["asset"] in have:
            continue
        p = ROOT / "segments" / f"shot{r['id']:02d}.mp4"
        up += upload(rel, p, r["asset"], have)
        log(f"cache: uploaded shot {r['id']} {r['name']} -> {r['asset']}")
    prev = None
    if f"manifest-{a.style}.json" in have:
        prevp = BUILD / f"cached-manifest-{a.style}.json"
        if not prevp.exists():
            download(have[f"manifest-{a.style}.json"], prevp)
        prev = json.loads(prevp.read_text())
        if prev.get("shots") != man.get("shots"):
            upload(rel, prevp, f"manifest-{a.style}-prev.json", have)
    man = dict(man, run=os.environ.get("GITHUB_RUN_ID"), commit=os.environ.get("GITHUB_SHA"))
    mp = BUILD / f"manifest-{a.style}-final.json"
    mp.write_text(json.dumps(man, indent=1))
    upload(rel, mp, f"manifest-{a.style}.json", have)
    keep = {seg_name(a.style, man, s) for s in man["shots"]} | {seg_name(a.style, prev, s) for s in (prev or {}).get("shots", []) if prev.get("quality")}
    have = assets(rel)
    for nm, x in have.items():
        if nm.startswith(f"{a.style}-") and nm.endswith(".mp4") and nm not in keep:
            req("DELETE", f"{API}/releases/assets/{x['id']}")
            log(f"cache: pruned {nm}")
    log(f"cache: release {tag(c['project'])} up to date ({up / 1e6:.1f} MB uploaded)")


# ------------------------------------------------------------------------------------------------ voice
def voice_key(name):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ae
    return ae.voice_key(json.load(open(ROOT / "projects" / name / "project.json", encoding="utf-8")))


def cmd_voice_get(a):
    name = a.project
    key = voice_key(name)
    rel = release(name)
    have = assets(rel)
    nm = f"voice-{key}.tar.gz"
    if nm not in have:
        log(f"voice cache: no narration {key} yet (it is made and cached this run)")
        return
    vd = BUILD / "voice"
    vd.mkdir(parents=True, exist_ok=True)
    download(have[nm], BUILD / nm)
    with tarfile.open(BUILD / nm) as tf:
        tf.extractall(vd)
    (vd / "key.txt").write_text(key + "\n")
    (vd / "from_cache.txt").write_text(nm + "\n")
    log(f"voice cache: narration {key} from release {tag(name)} (identical word times)")


def cmd_voice_put(a):
    name = a.project
    vd = BUILD / "voice"
    if (vd / "from_cache.txt").exists() or not (vd / "key.txt").exists():
        return
    key = (vd / "key.txt").read_text().strip()
    rel = release(name, create=True)
    have = assets(rel)
    nm = f"voice-{key}.tar.gz"
    if nm in have:
        return
    with tarfile.open(BUILD / nm, "w:gz") as tf:
        for f in ("voice.wav", "words.json", "fit.json"):
            if (vd / f).exists():
                tf.add(vd / f, arcname=f)
    upload(rel, BUILD / nm, nm, have)
    log(f"voice cache: stored narration {key} in release {tag(name)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("--style", default="H"); p.add_argument("--shots", default="")
    p = sub.add_parser("split"); p.add_argument("--jobs", type=int, default=20); p.add_argument("--min", type=int, default=6)
    p.add_argument("--styles", default="H"); p.add_argument("--range", default="")
    p.add_argument("--deal", default=os.environ.get("STIICK_DEAL", "on") or "on", choices=["on", "off"],
                   help="on = card-dealing (machine i draws every J-th frame), off = contiguous shot-bounded blocks")
    p = sub.add_parser("assemble"); p.add_argument("--style", default="H")
    p = sub.add_parser("upload"); p.add_argument("--style", default="H")
    p = sub.add_parser("voice-get"); p.add_argument("project")
    p = sub.add_parser("voice-put"); p.add_argument("project")
    a = ap.parse_args()
    {"plan": cmd_plan, "split": cmd_split, "assemble": cmd_assemble, "upload": cmd_upload, "voice-get": cmd_voice_get,
     "voice-put": cmd_voice_put}[a.cmd.replace("_", "-")](a)
