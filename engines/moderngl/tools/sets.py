"""STIICK set kit (copied into each story folder as stiick_sets.py by ae.py prepare): lived-in sets on the pinned
ModernGL engine that keep the Dec 22 look (the engine's own textured wood 44, painted walls 47 and its lighting) and
add:
  Palette      named colours for the scene shader's paint() hook. A palette colour keeps the ENGINE's lighting
               exactly (sun, sky tint, static + character shadow, AO, fog): paint() divides the engine's own shaded
               result for an unknown kind back to its light factor and re-applies it to the colour, so palette props
               sit in the same light as the Dec 22 wood and walls. Patterns: siding, shingles, grass, tile, concrete,
               asphalt, screen (self-lit), plain. Signs 50 / 51 are recoloured into a phone-game UI when asked.
  Library      the CC0 Kenney prop packs (stiick_assets.npz written by assets.py at prepare): place(m, model, at,
               face=yaw, size=...) drops a model in the world with its own MTL colours (wood -> the engine's
               textured wood) and returns its world box (for the camera's solid check).
  Solids       axis-aligned boxes the one-take camera must never enter (walls, roof, furniture).
"""
import json
from math import atan2, cos, pi, sin
from pathlib import Path

import numpy as np

from engine.core import V, rot, roll, tilt, unit

PAT = {"plain": 0, "siding": 1, "shingles": 2, "grass": 3, "tile": 4, "concrete": 5, "asphalt": 6, "screen": 7, "trim": 8, "plaster": 9,
       "wallpaper": 10, "beadboard": 11, "fabric": 12, "brick": 13, "stripes": 14, "leaves": 15, "weave": 16, "metal": 17,
       "painted": 18, "granite": 19}
BASE = 80


def _rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


class Palette:
    def __init__(self):
        self.names, self.cols, self.pats = [], [], []
        self.frozen = False
        self.ui = None
        self.blobs = []          # contact shadows on floors: (x, z, half x, half z, strength)

    def color(self, name, hexv, pattern="plain"):
        if name in self.names:
            return BASE + self.names.index(name)
        if self.frozen:
            raise RuntimeError(f"palette colour {name!r} added after the shader was built")
        self.names.append(name)
        self.cols.append(_rgb(hexv) if isinstance(hexv, str) else list(hexv))
        self.pats.append(PAT[pattern])
        return BASE + len(self.names) - 1

    def contact(self, x, z, hx, hz, k=0.45):
        """a soft contact shadow on the floor under a piece of furniture / prop (centre x, z, half sizes); sets have no
        static sun shadow indoors, so without these heavy furniture looks like it floats"""
        if self.frozen:
            raise RuntimeError("contact shadow added after the shader was built")
        self.blobs.append((float(x), float(z), float(hx), float(hz), float(k)))

    def K(self, name):
        return BASE + self.names.index(name)

    def game_ui(self, bg50="#6b3df2", tx50="#ffffff", bg51="#ffc21a", tx51="#2b1a4a"):
        """recolour the engine's sign kinds 50 / 51 (scene signs 2 and 3) as a bright self-lit phone UI"""
        self.ui = [_rgb(bg50), _rgb(tx50), _rgb(bg51), _rgb(tx51)]

    def shader(self):
        self.frozen = True
        n = max(1, len(self.names))
        cols = self.cols or [[1.0, 0.0, 1.0]]
        pats = self.pats or [0]
        c = ",".join("vec3(%.4f,%.4f,%.4f)" % tuple(x) for x in cols)
        p = ",".join(str(int(x)) for x in pats)
        ui = ""
        if self.ui:
            b0, t0, b1, t1 = ("vec3(%.4f,%.4f,%.4f)" % tuple(x) for x in self.ui)
            ui = f"""
    if(k==50||k==51){{
        vec3 S=envLight(nl,1.);
        vec3 base=(col-.067*grit)/S;
        float bg=k==50?.022:.132;
        float tx=clamp((base.g-bg)/(.94-bg),0.,1.);
        col=k==50?mix({b0},{t0},tx):mix({b1},{t1},tx);
        return;
    }}"""
        nb = max(1, len(self.blobs))
        bl = ",".join("vec4(%.3f,%.3f,%.3f,%.3f)" % b[:4] for b in self.blobs) or "vec4(0.,0.,-1.,-1.)"
        bk = ",".join("%.3f" % b[4] for b in self.blobs) or "0."
        return f"""
const vec4 BLOB[{nb}]=vec4[{nb}]({bl});
const float BLOBK[{nb}]=float[{nb}]({bk});
float contactShade(vec3 p){{
    float o=0.;
    for(int i=0;i<{nb};i++){{
        vec2 d=abs(p.xz-BLOB[i].xy)-BLOB[i].zw;
        float e=length(max(d,0.))+min(max(d.x,d.y),0.);
        o=max(o,BLOBK[i]*(1.-smoothstep(-.25,.45,e)));
    }}
    return o;
}}
const vec3 SP[{n}]=vec3[{n}]({c});
const int SPAT[{n}]=int[{n}]({p});
void deform(inout vec3 p,inout vec3 n){{}}
void paint(inout vec3 col,int k,vec3 p,vec3 n,float nl,float a,float grit){{{ui}
    if(n.y>.7&&p.y<.16&&(k==44||k>={BASE}))col*=1.-contactShade(p);
    if(k>={BASE}&&k<{BASE + n}){{
        int j=k-{BASE};
        vec3 S=(col-.067*grit)/vec3(.141,.083,.167);
        vec3 b=SP[j];
        int t=SPAT[j];
        if(t==1){{
            float f=fract(p.y*1.55);
            b*=1.-.2*smoothstep(.84,.97,f)+.06*smoothstep(0.,.6,f);
        }}else if(t==2){{
            float r=p.y*2.3;
            float row=floor(r);
            float u=(p.x+p.z*.2)*1.25+.5*row;
            float h=fract(sin(row*12.9898+floor(u)*78.233)*43758.5453);
            b*=(.8+.2*smoothstep(0.,.8,fract(r)))*(1.-.22*smoothstep(.9,.98,fract(u)))*(.9+.16*h);
        }}else if(t==3){{
            b*=.82+.36*a+.16*grit;
        }}else if(t==4){{
            vec2 g=p.xz*.95;
            vec2 f=fract(g);
            b*=mod(floor(g.x)+floor(g.y),2.)<.5?1.:.93;
            b*=1.-.3*(1.-smoothstep(0.,.035,min(min(f.x,f.y),min(1.-f.x,1.-f.y))));
        }}else if(t==5){{
            vec2 f=fract(p.xz*.36);
            b*=(.93+.12*a)*(1.-.2*(1.-smoothstep(0.,.018,min(f.x,f.y))));
        }}else if(t==6){{
            b*=.9+.18*a+.1*grit;
        }}else if(t==9){{
            b*=.95+.08*a+.025*sin(p.y*14.+3.*a);
        }}else if(t==10){{
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            vec2 g=vec2(u*1.6,p.y*1.6);
            vec2 f=fract(g)-.5;
            b*=.955+.045*step(.5,fract(u*.8));
            float dm=abs(f.x)+abs(f.y);
            if(dm<.11)b*=.8;                    // v3: a little more contrast in the motif (crisp walls behind close-ups)
            if(dm<.05)b*=1.12;
            if(abs(dm-.3)<.018)b*=.9;
            if(abs(fract(u*3.2)-.5)<.03)b*=.95; // fine pinstripe
        }}else if(t==11){{
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            float f=fract(u*2.6);
            b*=(1.-.2*(1.-smoothstep(0.,.06,f)))*(.97+.04*a);
        }}else if(t==12){{
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            b*=.8+.2*(.5+.5*sin(u*16.+.6*sin(p.y*2.)))+.04*a;
        }}else if(t==13){{
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            vec2 g=vec2(u*2.4,p.y*4.8);
            g.x+=.5*mod(floor(g.y),2.);
            vec2 f=fract(g);
            float h=fract(sin(dot(floor(g),vec2(12.9898,78.233)))*43758.5453);
            b*=(.86+.2*h)*(1.-.45*(1.-smoothstep(0.,.07,min(f.x,f.y))));
        }}else if(t==14){{
            b*=step(.5,fract(p.y*13.7))>.5?1.:.12;
            b+=step(.5,fract(p.y*13.7))>.5?vec3(0.):vec3(.86);
        }}else if(t==16){{
            // v3: upholstery / rugs: soft woven nap (low-frequency field noise, no fine stripes that alias)
            b*=.86+.24*a+.07*grit;
            b*=1.-.08*smoothstep(.55,.95,texture(field,p.xz*.9+p.yy*.6).g);
        }}else if(t==17){{
            // v3: brushed metal: streaks along the dominant horizontal axis + a soft sheen band
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            b*=.86+.16*texture(field,vec2(u*.15,p.y*3.)).r+.1*smoothstep(.3,.9,n.y);
        }}else if(t==18){{
            // v3: painted wood (cabinets): faint vertical grain under the paint + panel shading
            float u=abs(n.x)>abs(n.z)?p.z:p.x;
            b*=.93+.07*sin(u*11.+4.*texture(field,vec2(u*.4,p.y*.08)).r)+.05*a;
        }}else if(t==19){{
            // v3: speckled stone counter tops (a flat white top read as an empty plane)
            vec2 g=(abs(n.y)>.7?p.xz:vec2(p.x+p.z,p.y))*7.;
            float h=fract(sin(dot(floor(g),vec2(12.9898,78.233)))*43758.5453);
            b*=.93+.07*a-.1*step(.86,h)+.05*step(h,.08);
        }}else if(t==15){{
            float h=fract(sin(dot(floor(p.xz*3.+p.y*2.),vec2(12.9898,78.233)))*43758.5453);
            b*=.78+.3*h+.15*a;
        }}
        if(t==7){{
            col=b;
        }}else{{
            col=b*S*(t==8?1.04:.97+.06*a)+.02*grit;
        }}
    }}
}}
"""


# ----------------------------------------------------------------------------------------------- props (Kenney CC0)
DEFAULT_MAT = {
    "wood": ("wood", 0.62), "woodDark": ("wood", 0.32), "woodBark": "#8a5a3c", "woodBarkDark": "#6b4430",
    "leafsGreen": "#58b947", "leafsDark": "#3f9a3a", "grass": "#63bb45", "plant": "#4fae4c", "colorRed": "#e2463c",
    "colorYellow": "#f6c63a", "colorPurple": "#9a5ad6", "metal": "#c7d0d6", "metalDark": "#454b55", "metalLight": "#eef2f4",
    "metalMedium": "#8f99a3", "glass": "#bfe0ee", "lamp": "#fff4dc", "carpet": "#c95b4b", "carpetDarker": "#a94a3e",
    "carpetWhite": "#f2efe8", "_defaultMat": "#ece6da", "stone": "#9fa4a8", "dirt": "#9a7150",
}


class Library:
    def __init__(self, path, palette):
        self.d = np.load(path)
        meta = json.loads(str(self.d["_materials"]))
        self.mats, self.kd, self.models = meta["names"], meta["kd"], meta["models"]
        self.P = palette
        # pre-register every material colour (the palette must be complete before the shader is built)
        for name, kd in zip(self.mats, self.kd):
            short = name.split(":", 1)[1]
            v = DEFAULT_MAT.get(short)
            if v is None:
                v = "#%02x%02x%02x" % tuple(int(255 * min(1, x)) for x in kd)
            if isinstance(v, str):
                self.P.color("mat:" + short, v, self.pattern(short))

    @staticmethod
    def pattern(short):
        """v3: a surface pattern per Kenney material name (the pack's flat colours read as low-poly plastic)"""
        s = short.lower()
        if s.startswith("carpet") or "fabric" in s or "cloth" in s:
            return "weave"
        if s.startswith("metal"):
            return "metal"
        if s.startswith(("leaf", "plant", "grass")):
            return "leaves"
        if s.startswith("woodbark") or s.startswith("dirt") or s.startswith("stone"):
            return "fabric"
        return "plain"

    def kind(self, mat_index, colors):
        """material -> (engine kind, variation): ("wood", c) = the engine's textured wood 44; ("engine", k, c) = any
        engine kind; a palette colour name; else the material's own registered colour"""
        short = self.mats[mat_index].split(":", 1)[1]
        v = colors.get(short, DEFAULT_MAT.get(short))
        if isinstance(v, tuple) and v[0] == "wood":
            return 44, float(v[1])
        if isinstance(v, tuple) and v[0] == "engine":
            return int(v[1]), float(v[2]) if len(v) > 2 else 0.0
        if isinstance(v, str) and v in self.P.names:
            return self.P.K(v), 0.0
        return self.P.K("mat:" + short), 0.0

    def bounds(self, model):
        i = self.models[model]
        return np.array(i["min"]), np.array(i["max"])

    def place(self, m, model, at, face=0.0, size=None, scale=None, colors=None, anchor="base", front=-1):
        """put `model` ("pack/name") with its base centre at `at`, its front (Kenney furniture: -z, front=-1;
        nature props: no front) turned to world yaw `face` (0 = +z, the engine's convention), scaled by `scale`
        or to a height `size`. Returns the world AABB (centre, size) for the camera's solid list."""
        tri = self.d[model + "/tri"].astype(np.float64)
        nrm = self.d[model + "/nrm"].astype(np.float64)
        mat = self.d[model + "/mat"]
        lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
        c0 = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
        if anchor == "origin":
            c0 = np.zeros(3)
        s = scale if scale is not None else (size / max(1e-6, hi[1] - lo[1]) if size else 1.0)
        R = rot(face + (pi if front == -1 else 0.0))
        P = ((tri - c0) * s) @ R.T + np.asarray(at, float)
        N = nrm @ R.T
        colors = colors or {}
        T = len(tri)
        ar = np.empty((T * 3, 11), "f4")
        ar[:, 0:3] = P.reshape(-1, 3)
        ar[:, 3:6] = N.reshape(-1, 3)
        ar[:, 6:9] = P.reshape(-1, 3)
        ks = {}
        kk = np.empty(T, "f4")
        cc = np.empty(T, "f4")
        for j in np.unique(mat):
            ks[int(j)] = self.kind(int(j), colors)
        for j, (k, c) in ks.items():
            kk[mat == j] = k
            cc[mat == j] = c
        ar[:, 9] = np.repeat(kk, 3)
        ar[:, 10] = np.repeat(cc, 3)
        m.v.append(ar)
        m.i.append(np.arange(T * 3, dtype="i4") + m.count)
        m.count += T * 3
        wl, wh = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
        return ((wl + wh) / 2, wh - wl)


# ----------------------------------------------------------------------------------------------- simple builders
def gable(m, x0, x1, z_front, z_back, y0, y_ridge, k, c=0.0):
    """the two triangular gable ends of a roof running along x (walls at x0 and x1)"""
    zm = (z_front + z_back) / 2
    for x in (x0, x1):
        q = np.array([[[x, y0, z_front], [x, y0, z_back]], [[x, y_ridge, zm], [x, y_ridge, zm + 1e-4]]], float)
        n = np.zeros_like(q)
        n[..., 0] = 1.0 if x == x1 else -1.0
        m.add(q, k, c, n, q)


def roof(m, x0, x1, z_front, z_back, y0, y_ridge, k, over=0.8, thick=0.28, c=0.0):
    """two sloped roof slabs (boxes) meeting at the ridge along x, with overhang `over`; returns solids"""
    zm = (z_front + z_back) / 2
    out = []
    for zf in (z_front, z_back):
        run = abs(zf - zm) + over
        rise = (y_ridge - y0) * run / abs(zf - zm)
        L = (run ** 2 + rise ** 2) ** 0.5
        ang = atan2(rise, run)
        sgn = 1 if zf > zm else -1
        cen = V((x0 + x1) / 2, y_ridge - rise / 2 + thick * 0.5, zm + sgn * run / 2)
        R = tilt(sgn * ang)
        m.box(cen, V(x1 - x0 + 2 * over, thick, L + 0.05), k, c, R)
        out.append((cen, V(x1 - x0 + 2 * over, rise + thick, run)))
    return out


def window(m, P, centre, w, h, normal, frame="trim_white", glass="window_glass", shutters=None):
    """a window on a wall face: glass, white frame + cross bars, optional shutters; normal = the wall's outward axis"""
    cx, cy, cz = centre
    nx, nz = normal
    along = V(abs(nz), 0, abs(nx))
    off = V(nx, 0, nz) * 0.06
    c = V(cx, cy, cz) + off
    thick = V(0.06 + 0.0 * nx, 0, 0) if nx else V(0, 0, 0.06)
    size_g = along * w + V(0, h, 0) + (V(0.04, 0, 0) if nx else V(0, 0, 0.04))
    m.box(c, size_g, P.K(glass))
    fr = P.K(frame)
    t = 0.16
    for s in (-1, 1):
        m.box(c + along * s * (w / 2 + t / 2) + off * 0.5, along * t + V(0, h + 2 * t, 0) + thick * 2, fr)
        m.box(c + V(0, s * (h / 2 + t / 2), 0) + off * 0.5, along * (w + 2 * t) + V(0, t, 0) + thick * 2, fr)
    m.box(c + off * 0.7, along * 0.07 + V(0, h, 0) + thick, fr)
    m.box(c + off * 0.7, along * w + V(0, 0.07, 0) + thick, fr)
    m.box(c + V(0, -h / 2 - 0.22, 0) + off * 2.0, along * (w + 0.5) + V(0, 0.12, 0) + thick * 4, fr)
    if shutters:
        for s in (-1, 1):
            m.box(c + along * s * (w / 2 + 0.62) + off * 0.4, along * 0.78 + V(0, h + 0.2, 0) + thick, P.K(shutters))
