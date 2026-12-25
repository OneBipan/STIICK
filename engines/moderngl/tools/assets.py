#!/usr/bin/env python3
"""Free CC0 3D prop packs for the ModernGL sets, fetched at run time and pinned by sha256 (locks/assets.json).

  python3 engines/moderngl/tools/assets.py build <project.json> <out.npz>   (ae.py prepare runs it)
      downloads each pack the project lists (cached in upstream-assets/, sha256 checked, a mismatch fails the run),
      reads only the listed OBJ models + their MTL colours and writes one compact npz into the story folder
      (flat-shaded triangles, a material index per triangle, the material names + Kd colours). The render machines
      get it with the plan artifact, so they never download anything.
  project.json: "assets": {"kenney-furniture": ["kitchenFridge", ...], "kenney-nature": ["tree_oak", ...]}

Nothing from the packs is committed to the repository (CREDITS.md lists them; all are CC0 1.0).
"""
import hashlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "upstream-assets"


def lock():
    return json.load(open(ROOT / "locks" / "assets.json", encoding="utf-8"))["packs"]


def fetch(name):
    P = lock()[name]
    CACHE.mkdir(exist_ok=True)
    dst = CACHE / f"{name}.zip"
    if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == P["sha256"]:
        return dst
    last = None
    for url in [P["url"]] + P.get("mirrors", []):
        for i in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (STIICK asset fetch)"})
                data = urllib.request.urlopen(req, timeout=120).read()
                h = hashlib.sha256(data).hexdigest()
                if h != P["sha256"]:
                    raise SystemExit(f"asset pack {name}: sha256 {h} != pinned {P['sha256']} ({url}); refusing to use it")
                dst.write_bytes(data)
                print(f"asset pack {name}: {len(data) / 2**20:.1f} MB from {url} (sha256 ok)")
                return dst
            except SystemExit:
                raise
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(5 * (i + 1))
    raise SystemExit(f"asset pack {name}: download failed ({last})")


def parse_mtl(text):
    mats, cur = {}, None
    for line in text.splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "newmtl":
            cur = p[1]
            mats[cur] = [0.8, 0.8, 0.8]
        elif p[0] == "Kd" and cur:
            mats[cur] = [float(x) for x in p[1:4]]
    return mats


def parse_obj(text):
    """-> triangles (T, 3, 3), vertex normals (T, 3, 3) (the file's own; face normal if missing), material per triangle"""
    vs, ns, tris, tn, names, cur = [], [], [], [], [], "_defaultMat"
    for line in text.splitlines():
        if line.startswith("v "):
            vs.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("vn "):
            ns.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("usemtl"):
            cur = line.split()[1]
        elif line.startswith("f "):
            parts = [x.split("/") for x in line.split()[1:]]
            idx = [int(x[0]) for x in parts]
            idx = [i - 1 if i > 0 else len(vs) + i for i in idx]
            nid = [(int(x[2]) - 1 if int(x[2]) > 0 else len(ns) + int(x[2])) if len(x) > 2 and x[2] else -1 for x in parts]
            for k in range(1, len(idx) - 1):
                tris.append((idx[0], idx[k], idx[k + 1]))
                tn.append((nid[0], nid[k], nid[k + 1]))
                names.append(cur)
    V = np.asarray(vs, np.float32)
    T = V[np.asarray(tris, np.int64)]
    fnorm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    fnorm /= np.maximum(np.linalg.norm(fnorm, axis=1, keepdims=True), 1e-9)
    N = np.repeat(fnorm[:, None, :], 3, axis=1).astype(np.float32)
    if ns:
        NS = np.asarray(ns, np.float32)
        ti = np.asarray(tn, np.int64)
        ok = ti >= 0
        N[ok] = NS[ti[ok]]
        # the file's normals win; a triangle whose winding disagrees with them keeps them (lighting follows the file)
    return T, N, names


def smooth_normals(T, crease_deg=38.0):
    """v3: per-corner normals averaged over the faces that share the corner's position and bend less than `crease_deg`
    from it (area weighted): rounded cushions, lamp shades, bevelled edges shade smoothly while box corners stay crisp"""
    F = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]).astype(np.float64)
    A = np.linalg.norm(F, axis=1)
    Fn = F / np.maximum(A[:, None], 1e-12)
    P = T.reshape(-1, 3).astype(np.float64)
    key = np.round(P / 1e-4).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    tri_of = np.repeat(np.arange(len(T)), 3)
    order = np.argsort(inv, kind="stable")
    bounds = np.flatnonzero(np.diff(inv[order])) + 1
    out = np.repeat(Fn[:, None, :], 3, axis=1).reshape(-1, 3)
    cth = np.cos(np.radians(crease_deg))
    for grp in np.split(order, bounds):
        if len(grp) < 2:
            continue
        fn = Fn[tri_of[grp]]
        w = (A[tri_of[grp]])[:, None] * fn
        close = (fn @ fn.T) > cth
        acc = close.astype(np.float64) @ w
        nrm = np.linalg.norm(acc, axis=1, keepdims=True)
        out[grp] = np.where(nrm > 1e-12, acc / np.maximum(nrm, 1e-12), fn)
    return out.reshape(-1, 3, 3).astype(np.float32)


def build(project_json, out):
    P = json.load(open(project_json, encoding="utf-8"))
    want = P.get("assets") or {}
    packs = lock()
    tris, norms, names, mats, info = {}, {}, {}, {}, {}
    for pack, models in want.items():
        if pack not in packs:
            raise SystemExit(f"assets: unknown pack {pack!r} (locks/assets.json has {', '.join(packs)})")
        z = zipfile.ZipFile(io.BytesIO(fetch(pack).read_bytes()))
        zn = set(z.namelist())
        sub = packs[pack]["obj_dir"]
        for mname in models:
            objp, mtlp = f"{sub}/{mname}.obj", f"{sub}/{mname}.mtl"
            if objp not in zn:
                raise SystemExit(f"assets: {pack} has no {objp}")
            tri, nrm, mn = parse_obj(z.read(objp).decode("utf-8", "replace"))
            if packs[pack].get("smooth", True):
                sm = smooth_normals(tri)
                ok = np.linalg.norm(sm, axis=-1, keepdims=True) > 0.5          # degenerate triangles keep the file's
                sm = np.where(np.sum(sm * nrm, axis=-1, keepdims=True) < 0, -sm, sm)   # a flipped winding follows the file
                nrm = np.where(ok, sm, nrm).astype(np.float32)
            kd = parse_mtl(z.read(mtlp).decode("utf-8", "replace")) if mtlp in zn else {}
            for n in set(mn):
                mats.setdefault(f"{pack}:{n}", kd.get(n, [0.8, 0.8, 0.8]))
            key = f"{pack}/{mname}"
            tris[key], norms[key], names[key] = tri, nrm, [f"{pack}:{n}" for n in mn]
            lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
            info[key] = dict(tris=int(len(tri)), min=[round(float(x), 3) for x in lo], max=[round(float(x), 3) for x in hi])
    keys = sorted(mats)
    final = {}
    for key in tris:
        final[key + "/tri"] = tris[key]
        final[key + "/nrm"] = norms[key].astype(np.float16)
        final[key + "/mat"] = np.asarray([keys.index(n) for n in names[key]], np.int32)
    final["_materials"] = np.asarray(json.dumps(dict(names=keys, kd=[mats[k] for k in keys], models=info)))
    np.savez_compressed(out, **final)
    print(f"assets: {len(info)} models, {len(keys)} materials -> {out} ({Path(out).stat().st_size / 1024:.0f} KB)")
    for k, v in info.items():
        print(f"  {k}: {v['tris']} tris, bounds {v['min']} .. {v['max']}")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "build":
        build(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
