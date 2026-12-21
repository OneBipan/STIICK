#!/usr/bin/env python3
"""Download a Kenney CC0 kit zip: python3 kenney.py <slug> <out.zip>"""
import http.cookiejar, json, sys, urllib.request
slug, out = sys.argv[1], sys.argv[2]
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
H = {"User-Agent": "Mozilla/5.0", "Referer": f"https://kenney.nl/assets/{slug}", "Origin": "https://kenney.nl"}
op.open(urllib.request.Request(f"https://kenney.nl/assets/{slug}", headers=H), timeout=60).read()
url = json.loads(op.open(urllib.request.Request("https://kenney.nl/download-link/" + f"assets/{slug}".encode().hex(), headers=H), timeout=60).read())["url"]
open(out, "wb").write(op.open(urllib.request.Request(url, headers=H), timeout=300).read())
