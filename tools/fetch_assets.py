#!/usr/bin/env python3
"""Fetch the upstream image assets listed in assets/upstream.json (pinned commit, SHA-256 checked)
into public/upstream/<path>. Files already present with the right hash are kept (the workflow caches them).
  python tools/fetch_assets.py
"""
import hashlib, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open(os.path.join(ROOT, "assets/upstream.json")))
DEST = os.path.join(ROOT, "public", "upstream")
ok = 0
for f in M["files"]:
    p = os.path.join(DEST, f["path"])
    if os.path.isfile(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() == f["sha256"]:
        ok += 1; continue
    url = f"https://raw.githubusercontent.com/{M['repo']}/{M['sha']}/{M['base']}/{f['path']}"
    for i in range(4):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "stiick"}), timeout=60).read()
            break
        except Exception as e:
            if i == 3:
                sys.exit(f"could not fetch {url}: {e}")
            time.sleep(5 * (i + 1))
    if hashlib.sha256(data).hexdigest() != f["sha256"]:
        sys.exit(f"sha256 mismatch for {f['path']} from {url}")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(data); ok += 1
print(f"upstream assets: {ok}/{len(M['files'])} ready in public/upstream (from {M['repo']}@{M['sha'][:12]})")
