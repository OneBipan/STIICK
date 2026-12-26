#!/usr/bin/env python3
"""Download the CC0 Poly Haven assets listed in assets.json into assets_cache/ (idempotent; skips files already there
with the right size). Writes assets_cache/CREDITS.json (id, kind, name, authors, page, licence). No token needed.
  python3 fetch_assets.py [--manifest assets.json] [--out assets_cache]
Layout: hdri/<key>.hdr, tex/<key>/{diff,nor,arm}.jpg, models/<key>/<id>.gltf (+ its .bin and textures/)."""
import json, os, sys, time, urllib.request, concurrent.futures as cf

API = "https://api.polyhaven.com"
UA = {"User-Agent": "STIICK-threejs/1.0 (github.com/OneBipan/STIICK)"}


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa
            if i == tries - 1:
                raise SystemExit(f"download failed {url}: {e}")
            time.sleep(3 * (i + 1))


def fetch(url, dest, size=None):
    if os.path.exists(dest) and (size is None or os.path.getsize(dest) == size):
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = get(url)
    with open(dest + ".part", "wb") as f:
        f.write(data)
    os.replace(dest + ".part", dest)
    return dest


def main():
    a = sys.argv
    man = a[a.index("--manifest") + 1] if "--manifest" in a else os.path.join(os.path.dirname(__file__) or ".", "assets.json")
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(os.path.dirname(man) or ".", "assets_cache")
    m = json.load(open(man))
    jobs, credits = [], []

    def info(aid):
        return json.loads(get(f"{API}/info/{aid}"))

    for key, spec in m.get("hdri", {}).items():
        files = json.loads(get(f"{API}/files/{spec['id']}"))
        f = files["hdri"][spec.get("res", "2k")]["hdr"]
        jobs.append((f["url"], f"{out}/hdri/{key}.hdr", f.get("size")))
        credits.append(("hdri", key, spec["id"]))
    for key, spec in m.get("textures", {}).items():
        files = json.loads(get(f"{API}/files/{spec['id']}"))
        res = spec.get("res", "1k")
        for src, name in (("Diffuse", "diff"), ("nor_gl", "nor"), ("arm", "arm")):
            if src in files:
                f = files[src][res]["jpg"]
                jobs.append((f["url"], f"{out}/tex/{key}/{name}.jpg", f.get("size")))
        credits.append(("texture", key, spec["id"]))
    for key, spec in m.get("models", {}).items():
        files = json.loads(get(f"{API}/files/{spec['id']}"))
        g = files["gltf"][spec.get("res", "1k")]["gltf"]
        base = f"{out}/models/{key}"
        jobs.append((g["url"], f"{base}/{spec['id']}.gltf", g.get("size")))
        for rel, f in g.get("include", {}).items():
            jobs.append((f["url"], f"{base}/{rel}", f.get("size")))
        credits.append(("model", key, spec["id"]))

    t0 = time.time()
    with cf.ThreadPoolExecutor(12) as ex:
        list(ex.map(lambda j: fetch(*j), jobs))
    with cf.ThreadPoolExecutor(8) as ex:
        infos = list(ex.map(lambda c: info(c[2]), credits))
    cred = []
    for (kind, key, aid), d in zip(credits, infos):
        cred.append({"kind": kind, "key": key, "id": aid, "name": d.get("name"), "authors": d.get("authors"),
                     "polycount": d.get("polycount"), "page": f"https://polyhaven.com/a/{aid}",
                     "licence": "CC0 1.0 (https://polyhaven.com/license)"})
    json.dump(cred, open(f"{out}/CREDITS.json", "w"), indent=1)
    tot = sum(os.path.getsize(j[1]) for j in jobs)
    print(f"assets: {len(jobs)} files, {tot/1e6:.1f} MB, {len(cred)} assets, {time.time()-t0:.1f} s -> {out}")


if __name__ == "__main__":
    main()
