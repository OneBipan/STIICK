#!/usr/bin/env python3
"""Top-down review maps from tools/continuity.mjs output (map_data.json). North is up on every map.
  python3 tools/maps.py <continuity_out_dir>
Writes, per location: map_<loc>_site.png (lot, yard, neighbours, street, every exterior item footprint, cameras) and
map_<loc>_plan.png (house floor plan: rooms, walls, windows with their view direction, doors, furniture footprints,
cast positions + facing, camera positions + field of view); and map_world.png (town grid, lots, streets, school stub,
compass, sun direction per time of day, cameras). Footprints are the real bounding boxes of the built 3D items."""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1]
D = json.load(open(os.path.join(OUT, "map_data.json")))

def font(sz):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"]:
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    try: return ImageFont.load_default(size=sz)
    except TypeError: return ImageFont.load_default()
F = {s: font(s) for s in (11, 13, 15, 18, 24, 30)}

COL = {"bg": (247, 244, 236), "grid": (226, 222, 210), "lawn": (214, 236, 196), "street": (190, 190, 196), "house": (246, 214, 130), "wall": (60, 52, 70),
       "window": (40, 140, 230), "door": (210, 70, 50), "tree": (90, 160, 80), "item": (150, 120, 90), "room": (252, 246, 232), "cam": (220, 40, 120),
       "cast": (40, 40, 160), "zone": (160, 160, 160), "text": (30, 30, 40), "sun": (240, 170, 20), "building": (200, 180, 200)}

class Map:
    def __init__(self, x0, x1, z0, z1, ppm, title, sub=""):
        self.x0, self.z0, self.ppm = x0, z0, ppm
        self.W, self.H = int((x1 - x0) * ppm), int((z1 - z0) * ppm)
        self.im = Image.new("RGB", (self.W, self.H + 90), COL["bg"]); self.d = ImageDraw.Draw(self.im)
        self.title, self.sub = title, sub
    def P(self, x, z): return ((x - self.x0) * self.ppm, (z - self.z0) * self.ppm + 90)
    def rect(self, b, fill=None, outline=None, w=1):
        a, c = self.P(b[0], b[2]), self.P(b[1], b[3]); self.d.rectangle([min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])], fill=fill, outline=outline, width=w)
    def line(self, pts, col, w=2): self.d.line([self.P(*p) for p in pts], fill=col, width=w)
    def circle(self, x, z, r, fill=None, outline=None, w=1):
        cx, cy = self.P(x, z); rr = r * self.ppm; self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fill, outline=outline, width=w)
    def text(self, x, z, s, sz=13, col=None, anchor="mm"):
        px, py = self.P(x, z); bb = self.d.textbbox((px, py), s, font=F[sz], anchor=anchor)   # keep labels inside the image
        dx = (4 - bb[0]) if bb[0] < 4 else ((self.W - 4 - bb[2]) if bb[2] > self.W - 4 else 0)
        dy = (94 - bb[1]) if bb[1] < 94 else ((self.H + 86 - bb[3]) if bb[3] > self.H + 86 else 0)
        self.d.text((px + dx, py + dy), s, fill=col or COL["text"], font=F[sz], anchor=anchor)
    def grid(self, step):
        x = math.ceil(self.x0 / step) * step
        while x <= self.x0 + self.W / self.ppm: self.line([(x, self.z0), (x, self.z0 + self.H / self.ppm)], COL["grid"], 1); x += step
        z = math.ceil(self.z0 / step) * step
        while z <= self.z0 + self.H / self.ppm: self.line([(self.x0, z), (self.x0 + self.W / self.ppm, z)], COL["grid"], 1); z += step
    def chrome(self, scale_m):
        d = self.d; d.rectangle([0, 0, self.W, 88], fill=(255, 255, 255)); d.line([0, 88, self.W, 88], fill=COL["grid"], width=2)
        d.text((16, 14), self.title, fill=COL["text"], font=F[24]); d.text((16, 52), self.sub, fill=(90, 90, 100), font=F[13])
        # north arrow
        cx, cy = self.W - 50, 44; d.polygon([(cx, cy - 32), (cx - 12, cy + 4), (cx, cy - 4), (cx + 12, cy + 4)], fill=COL["text"]); d.text((cx, cy + 22), "N", fill=COL["text"], font=F[18], anchor="mm")
        # scale bar
        L = scale_m * self.ppm; x0, y0 = self.W - 110 - L, 60; d.rectangle([x0, y0, x0 + L, y0 + 8], fill=COL["text"]); d.text((x0 + L / 2, y0 - 10), f"{scale_m} m", fill=COL["text"], font=F[13], anchor="mm")
    def camera(self, c, label=True, r=None):
        x, _, z = c["pos"]; tx, _, tz = c["target"]; yaw = math.atan2(tz - z, tx - x)
        hf = 2 * math.atan(math.tan(math.radians(c["fov"]) / 2) * c.get("aspect", 0.5625)); R = r or 3.0
        pts = [(x, z), (x + R * math.cos(yaw - hf / 2), z + R * math.sin(yaw - hf / 2)), (x + R * math.cos(yaw + hf / 2), z + R * math.sin(yaw + hf / 2))]
        self.d.polygon([self.P(*p) for p in pts], fill=(240, 120, 180), outline=COL["cam"])
        self.line([(x, z), (x + R * 1.15 * math.cos(yaw), z + R * 1.15 * math.sin(yaw))], COL["cam"], 2)
        self.circle(x, z, 0.12 if self.ppm > 40 else 0.5, fill=COL["cam"])
        if label: self.text(x, z + (0.35 if self.ppm > 40 else 1.6), c["shot"], 13, COL["cam"])
    def save(self, name, scale_m):
        self.chrome(scale_m); p = os.path.join(OUT, name); self.im.save(p); print("wrote", p, self.im.size)

def draw_trees_items(m, L, zones_ok=None, labels=False, min_label=0):
    for f in L["footprints"]:
        if f.get("room"): continue
        k = f["kind"]
        if k in ("slab", "hills", "tree_line", "cloud", "far_hill", "grass_clumps", "lawn_flowers", "path_lights", "stepping_stones"): continue
        if k == "tree":
            x, _, z = f["pos"]; r = max(0.6, (f["b"][1] - f["b"][0]) / 2 * 0.55)
            m.circle(x, z, r, fill=(150, 200, 130), outline=COL["tree"], w=2); m.circle(x, z, 0.18, fill=(110, 80, 50))
            if labels: m.text(x, z, f["id"], 11)
            continue
        if k == "neighbour_house" or k == "shed": m.rect(f["b"], fill=COL["building"], outline=COL["wall"], w=2); m.text((f["b"][0] + f["b"][1]) / 2, (f["b"][2] + f["b"][3]) / 2, f["id"], 13); continue
        m.rect(f["b"], fill=(225, 210, 190), outline=COL["item"], w=1)
        if labels and (f["b"][1] - f["b"][0]) * m.ppm > min_label: m.text((f["b"][0] + f["b"][1]) / 2, (f["b"][2] + f["b"][3]) / 2, f["id"], 11)

def draw_house(m, L, detail=False):
    H = L["house"]; fp = H["footprint"]
    m.rect(fp, fill=COL["house"] if not detail else (238, 232, 220), outline=COL["wall"], w=3)
    P = H["porch"]; m.rect([P["x"] - P["half_w"], P["x"] + P["half_w"], fp[3], fp[3] + P["depth"]], fill=(222, 190, 150), outline=COL["wall"], w=2)
    m.text(P["x"], fp[3] + P["depth"] / 2, "porch", 13)
    d = H["door"]; m.line([(d["x"] - d["w"] / 2, fp[3]), (d["x"] + d["w"] / 2, fp[3])], COL["door"], 6)
    for r in L["rooms"].values():
        cs = r["corners"]; m.d.polygon([m.P(*c) for c in cs], fill=COL["room"] if not r["stub"] else (240, 236, 228), outline=COL["wall"])
        cx = sum(c[0] for c in cs) / 4; cz = sum(c[1] for c in cs) / 4
        m.text(cx, cz, r["name"].split("(")[0].strip() + (" (stub)" if r["stub"] else ""), 15 if detail else 11)
        for w in r["walls"]:
            for op in w["openings"]:
                a, b = op["ends"]; col = COL["window"] if op["type"] == "window" else COL["door"]
                m.line([tuple(a), tuple(b)], col, 6 if detail else 4)
                if op["type"] == "window" and op.get("view"):
                    mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; nx, nz = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[op["view"]["faces"]]
                    L2 = 2.2 if detail else 3.5
                    m.line([(mx, mz), (mx + nx * L2, mz + nz * L2)], COL["window"], 2)
                    if detail: m.text(mx + nx * (L2 + 0.4), mz + nz * (L2 + 0.4), f"{op['id']} -> {', '.join(op['view']['zones'])}", 11, COL["window"])
    for op in L["openings"]:
        if op["source"] != "facade": continue
        f = op["facing"]; u = op["x"]; w = op["width"] / 2
        if f in ("south", "north"): z = fp[3] if f == "south" else fp[2]; m.line([(u - w, z), (u + w, z)], COL["window"], 6 if detail else 4)
        else: x = fp[1] if f == "east" else fp[0]; m.line([(x, u - w), (x, u + w)], COL["window"], 6 if detail else 4)

def draw_cast(m, L, shot=None, R=0.35):
    for c in L["cast"]:
        if shot and c["shot"] != shot: continue
        x, _, z = c["pos"]; a = math.radians(c["rot_deg"])     # character faces +Z rotated by rot_deg about Y
        fx, fz = math.sin(a), math.cos(a)
        m.circle(x, z, R * 0.5, fill=COL["cast"]); m.line([(x, z), (x + fx * R * 1.4, z + fz * R * 1.4)], COL["cast"], 3)
        m.text(x, z - R * 1.1, c["id"], 13, COL["cast"])

for lid, L in D["locations"].items():
    # ---- site plan
    m = Map(-27, 27, -20, 31, 28, f"{lid}: site plan (top-down, north up)", f"{L['name']}  |  frame: {L['frame']}")
    m.grid(5)
    m.rect([-27, 27, -20, 12.6], fill=COL["lawn"]); m.rect([-27, 27, 12.6, 14.15], fill=(230, 226, 214)); m.rect([-27, 27, 14.15, 30], fill=COL["street"]); m.text(0, 22, "Maple Street", 18, (250, 250, 250))
    for zid, z in L["zones"].items():
        b = z.get("bounds")
        if not b or zid in ("north_backdrop", "street"): continue
        m.rect([max(b[0], -27), min(b[1], 27), max(b[2], -20), min(b[3], 31)], outline=COL["zone"], w=1); m.text(max(b[0], -27) + 0.3, max(b[2], -20) + 0.6, zid, 11, (120, 120, 120), "lm")
    for f in L["footprints"]:
        if f["kind"] == "slab" and f["id"] in ("front_walk", "driveway"): m.rect(f["b"], fill=(225, 220, 205), outline=(180, 175, 160))
        if f["kind"] == "picket_fence": m.rect(f["b"], fill=(255, 255, 255), outline=(150, 150, 150))
    draw_house(m, L); draw_trees_items(m, L, labels=False)
    for c in L["cameras"]:
        if c["area"] in ("porch", "exterior"): m.camera(c, r=6)
        else: m.camera(c, r=2)
    draw_cast(m, L, R=0.6)
    m.save(f"map_{lid}_site.png", 5)
    # ---- house plan
    fp = L["house"]["footprint"]
    m = Map(fp[0] - 4.0, fp[1] + 1.5, fp[2] - 3.2, fp[3] + 3.4, 90, f"{lid}: ground-floor plan (top-down, north up)", "rooms, walls, windows (blue, arrow = what the window looks onto), doors (red), item footprints from the 3D build, cast + cameras of the shots")
    m.grid(1); draw_house(m, L, detail=True)
    for f in L["footprints"]:
        if not f.get("room"): continue
        if f["kind"] in ("slab", "beams", "wainscot", "framed_picture", "wall_clock", "curtain", "bottle", "potted_plant", "spice_shelf", "plate_rack", "door_shelf", "oven_mitt", "pendant", "pot_rack"):
            continue
        m.rect(f["b"], fill=(228, 214, 196), outline=COL["item"])
        if (f["b"][1] - f["b"][0]) * m.ppm > 55: m.text((f["b"][0] + f["b"][1]) / 2, (f["b"][2] + f["b"][3]) / 2, f["id"], 11)
    for c in L["cameras"]:
        if c["area"] not in ("porch", "exterior"): m.camera(c, r=2.2)
    draw_cast(m, L, shot=next((c["shot"] for c in L["cameras"] if c["area"] not in ("porch", "exterior")), None))
    m.save(f"map_{lid}_plan.png", 1)

# ---- world map
Wd = D["world"]
m = Map(-125, 265, -380, 75, 3, "world map: Maple Grove (north up)", f"lat {Wd['latitude_deg']} N, {Wd['date']['month']}/{Wd['date']['day']}; sun arrows point TOWARD the sun for each time_of_day; school is a stub (position fixed)")
m.grid(20)
for s in Wd["streets"]:
    (x0, z0), (x1, z1) = s["from"], s["to"]; m.line([(x0, z0), (x1, z1)], COL["street"], max(2, int(s["width"] * m.ppm)))
    m.text((max(x0, -60) + min(x1, 260)) / 2 if z0 == z1 else x0 + 4, z0 - 9 if z0 == z1 else (max(z0, -380) + min(z1, 60)) / 2, s["name"], 13, anchor="mm")
for lot in Wd["lots"]:
    b = lot["bounds"]; m.rect(b, fill=(250, 230, 160) if lot["id"] == "lot_max" else ((210, 200, 230) if lot.get("stub") else (225, 235, 215)), outline=COL["wall"], w=2)
    small = (b[1] - b[0]) < 40
    m.text((b[0] + b[1]) / 2, (b[2] - 6) if not small else (b[2] - 6 - 8 * (lot["origin"][0] > 5) + 0), (lot["id"] if small else f"{lot['id']} ({lot['address']})"), 11)
L = D["locations"].get("max_house")
if L:
    m.rect(L["house"]["footprint"], fill=COL["house"], outline=COL["wall"])
    for c in L["cameras"]: m.circle(c["pos"][0], c["pos"][2], 1.2, fill=COL["cam"])
lm = next((l for l in Wd.get("landmarks", []) if l["id"] == "school"), None)
if lm:
    sl = next(l for l in Wd["lots"] if l["id"] == lm["lot"]); ox, _, oz = sl["origin"]
    m.line([(0, 0), (ox, oz)], (120, 120, 200), 2); m.text(ox / 2 + 18, oz / 2, f"school: {lm['direction_from_max_house']}, {lm['distance_m']} m", 13, (80, 80, 170))
    m.text(ox, oz, "SCHOOL (stub)", 15, (80, 80, 170))
# sun arrows from Max's house
for tod, s in D["sun"].items():
    dx, dz = s["dir_world"][0], s["dir_world"][2]; n = math.hypot(dx, dz) or 1; Lg = 45
    ex, ez = dx / n * Lg, dz / n * Lg; m.line([(0, 0), (ex, ez)], COL["sun"], 3); m.circle(ex, ez, 2.2, fill=COL["sun"])
    m.text(ex + dx / n * 8, ez + dz / n * 8, f"{tod} {s['solar_time']} (az {s['azimuth_deg']:.0f}, el {s['elevation_deg']:.0f})", 11, (160, 110, 0))
m.save("map_world.png", 50)
