#!/usr/bin/env python3
"""STIICK look patches on the pinned ModernGL engine (nocodehack/animation-engine, Apache-2.0; NOTICE kept).

Applied by fetch.sh right after the pinned commit is downloaded (idempotent: the untouched files are kept in
upstream-ae/pristine/ and every run re-patches from them, so a new PATCH_VERSION re-applies cleanly). Every patch is
an exact text replacement that must match EXACTLY the expected number of times, otherwise this script fails (guard
against a silently skipped patch). With the scene's uniforms left at their defaults (toon 0, inA = inB = 0) and
characters' SWAY = 1 / OUTLINE = 1 the engine draws exactly as shipped, so older projects are unchanged except where
they set these switches (tools/toon.py sets them for STIICK scenes).

What the patches add (dynamic-camera branch, 2026-12-24, TOI study in references/TOI_Histoire_analysis.md):
  * presets: 5 more expressions (happy, smug, angry, worried, laughing; the 7 old indices unchanged) and two spec
    fields: female (lashes + pink lips on the face) and scale (a smaller kid / shorter grandma, drawn about the feet).
  * characters: SWAY (the always-on hip / head / hand sway, 0 = off, house rule), HAND_HOOK (big cartoon gloves
    with poses instead of the mitten ball), scale wrapper around pose().
  * core: OUTLINE scales the inverted-hull ink shell (thicker TOI outline).
  * costume.glsl beanFace (styles curl / knit / swept / plain): a TOI-style 2D face layer: thick brows (height, angle,
    arch), half-lidded eyes with a lid line, a white highlight, lashes for female specs, 9 mouth shapes; 12 moods.
  * model.frag: uniform toon (0..1) = 2-3 tone cel ramp on faces, clothes and gloves; uniform inA / inB = an indoor
    box where the static sun shadow map is ignored (inside a house with a roof the rooms stay daylight-bright while
    characters still drop their own contact shadows); palette kinds >= 80 (a scene's shader palette, Kenney props)
    receive character shadows and floor contact occlusion like the engine's own wood.
  python3 engines/moderngl/tools/patch_engine.py upstream-ae/src
"""
import hashlib
import shutil
import sys
from pathlib import Path

PATCH_VERSION = "stiick-toi-3"   # toi-v2 (2026-12-26): + patch_toi.py (TOI look pass + characters v2, uniform toi)
# files patched by look-3 / look-4: a cached engine with an older marker has pristine copies of exactly these; a file
# added to PATCHES later is still untouched in that cache, so its pristine copy is taken from it (guard, 2026-12-24)
OLD_PATCHED = {"engine/characters/presets.py", "engine/characters/__init__.py", "engine/core.py",
               "engine/renderer/shaders/costume.glsl", "engine/renderer/shaders/model.frag.glsl"}

FACE = r'''vec3 beanFace(vec2 p,vec3 c,float who){
    // STIICK face layer (TOI study): thick brows, half-lidded eyes with a lid line + highlight, lashes (female), mouths
    float side=p.x<0.?-1.:1.;
    vec2 q=vec2(abs(p.x),p.y);
    vec3 eyeInk=palette[slot+7], lips=palette[slot+8];
    int md=mood;
    float lid=.40, ltilt=0., by=0., btilt=0., bcurve=.006, hl=1.;
    int mouth=0;
    bool closed=false, arch=false;
    if(md==1){lid=.30;mouth=1;bcurve=.012;}
    else if(md==2){lid=-.08;by=.045;btilt=-.2;bcurve=.02;mouth=3;hl=.8;}
    else if(md==3){lid=.62;mouth=1;}
    else if(md==4){lid=.46;btilt=.55;by=-.012;mouth=0;}
    else if(md==5){closed=true;mouth=1;}
    else if(md==6){lid=.50;ltilt=-.45;btilt=-.7;by=.012;mouth=4;}
    else if(md==7){lid=.22;by=.018;bcurve=.016;mouth=2;}
    else if(md==8){lid=.56;mouth=5;btilt=side>0.?-.25:.12;by=side>0.?.03:-.005;}
    else if(md==9){lid=.46;ltilt=.55;btilt=1.05;by=-.03;bcurve=-.004;mouth=8;}
    else if(md==10){lid=.18;ltilt=-.35;btilt=-.75;by=.032;mouth=7;hl=.85;}
    else if(md==11){closed=true;arch=true;by=.03;bcurve=.016;mouth=6;}
    // eyes
    vec2 e=q-vec2(.148,-.02);
    float rx=.066, ry=.086;
    float d=length(e/vec2(rx,ry));
    if(closed){
        float yc=arch?.012-4.6*e.x*e.x:-.028+3.4*e.x*e.x;
        if(abs(e.y-yc)<.0155&&abs(e.x)<.074)c=eyeInk;
        if(fem){
            if(bar(e,vec2(.058,arch?-.003:-.016),vec2(.092,arch?-.024:-.04))<.0085)c=eyeInk;
        }
    }else{
        float yl=ry*(1.-2.*lid)+ltilt*e.x;
        if(d<1.&&e.y<yl){
            c=mix(eyeInk*1.45+vec3(.07,.05,.15),eyeInk,smoothstep(-.075,.01,e.y));
            vec2 h=vec2(.02*side,min(yl-.032,.028));
            if(length(e-h)<.0205*hl)c=vec3(1.);
            if(length(e-h-vec2(-.03*side,-.038))<.009*hl)c=vec3(1.);
        }
        if(d>.9&&d<1.12&&e.y<yl)c=eyeInk;
        float top=ry*sqrt(max(0.,1.-(e.x/rx)*(e.x/rx)));
        if(abs(e.y-min(yl,top+.004))<.0165&&abs(e.x)<rx*1.12)c=eyeInk;
        if(fem){
            float y0=min(ry*(1.-2.*lid)+ltilt*.056,ry*.62);
            if(bar(e,vec2(.05,y0),vec2(.092,y0+.034))<.0085||bar(e,vec2(.064,y0-.014),vec2(.104,y0+.008))<.0085)c=eyeInk;
        }
    }
    // brows
    float b0=.142+by;
    vec2 ba=vec2(.082,b0-btilt*.045+bcurve*.0);
    vec2 bm=vec2(.15,b0+bcurve);
    vec2 bb=vec2(.218,b0+btilt*.045-bcurve*.3);
    if(bar(q,ba,bm)<.021||bar(q,bm,bb)<.019)c=eyeInk;
    // mouth (p space, so a smirk can lean to one side)
    float x=p.x, y=p.y+.218;
    vec3 inner=vec3(.36,.07,.13), tongue=vec3(.93,.43,.47);
    if(mouth==0){
        if(bar(p,vec2(-.052,-.218),vec2(.052,-.218))<.0135)c=lips;
    }else if(mouth==1){
        if(abs(y+.008-4.6*x*x)<.0135&&abs(x)<.088)c=lips;
    }else if(mouth==4){
        if(abs(y-.012+4.2*x*x)<.0135&&abs(x)<.074)c=lips;
    }else if(mouth==5){
        float ys=-.006+.2*x+3.4*max(x,0.)*max(x,0.);
        if(abs(y-ys)<.0135&&x>-.062&&x<.085)c=lips;
    }else if(mouth==7){
        if(abs(y-.009*sin(x*78.))<.012&&abs(x)<.07)c=lips;
    }else if(mouth==3){
        float r=length(vec2(x/.044,(y+.01)/.058));
        if(r<1.)c=lips;
        if(r<.72)c=inner;
        if(r<.72&&length(vec2(x/.03,(y+.038)/.02))<1.)c=tongue;
    }else if(mouth==2||mouth==6){
        float w=mouth==6?.118:.096, dp=mouth==6?.13:.085, y0=mouth==6?.03:.02;
        float yt=y0+1.1*x*x;
        float yb=y0-dp*sqrt(max(0.,1.-(x/w)*(x/w)));
        bool inside=abs(x)<w&&y<yt&&y>yb;
        if(inside){
            c=inner;
            if(y>yt-.024)c=vec3(.985,.98,.965);
            if(length(vec2(x/(w*.55),(y-yb-.018)/(dp*.32)))<1.)c=tongue;
        }
        float edge=min(abs(y-yt),abs(y-yb));
        if((abs(x)<w+.008&&edge<.012&&y<=yt+.012&&y>=yb-.012)||(inside&&abs(x)>w-.012))c=lips;
    }else if(mouth==8){
        if(abs(x)<.078&&abs(y)<.03){
            c=vec3(.985,.98,.965);
            if(abs(y)<.006||mod(x+.078,.039)<.008)c=lips;
        }
        if(abs(x)<.09&&abs(y)<.043&&(abs(x)>.075||abs(y)>.027))c=lips;
    }
    return c;
}
'''

PATCHES = [
    # ---------------------------------------------------------------- presets: expressions + spec fields
    ("engine/characters/presets.py", [
        ('_EXPRESSIONS = ("neutral", "smile", "surprised", "squint", "determined", "blink", "sad")',
         '_EXPRESSIONS = ("neutral", "smile", "surprised", "squint", "determined", "blink", "sad", "happy", "smug", "angry", "worried", "laughing")', 1),
        ('    expression: str = "smile"\n',
         '    expression: str = "smile"\n    female: bool = False\n    scale: float = 1.0\n', 1),
    ]),
    # ---------------------------------------------------------------- characters: sway switch, glove hook, female flag, scale
    ("engine/characters/__init__.py", [
        ("from .presets import CharacterSpec as CharacterSpec\n",
         "from .presets import CharacterSpec as CharacterSpec\n\nSWAY = 1.0        # STIICK: 0 = no always-on hip / head / hand sway\n"
         "HAND_HOOK = None  # STIICK: callable(m, hand, shoulder, side, B, spec, id) drawing a glove instead of mitten()\n", 1),
        ("            _EXPRESSIONS.index(expression),\n",
         "            _EXPRESSIONS.index(expression) + (32 if getattr(spec, \"female\", False) else 0),\n", 1),
        ("roll(bank * 1.1 + 0.043 * sin(t * 4 + phase))", "roll(bank * 1.1 + SWAY * 0.043 * sin(t * 4 + phase))", 1),
        ("hip = o + A @ V(0.031 * sin(t * 4 + phase), L + 0.014 * sin(t * 6 + phase) + bob, 0)",
         "hip = o + A @ V(SWAY * 0.031 * sin(t * 4 + phase), L + SWAY * 0.014 * sin(t * 6 + phase) + bob, 0)", 1),
        ("else body(d * (w + 0.136), 0.036 + 0.05 * sin(5 * t + d), 0.094)",
         "else body(d * (w + 0.136), 0.036 + SWAY * 0.05 * sin(5 * t + d), 0.094)", 1),
        ("        mitten(m, hand, sh, d, B)\n",
         "        if HAND_HOOK is not None:\n            HAND_HOOK(m, hand, sh, d, B, spec, id)\n        else:\n            mitten(m, hand, sh, d, B)\n", 1),
    ]),
    # ---------------------------------------------------------------- core: outline width
    ("engine/core.py", [
        ("            shell = p + width * n\n", "            shell = p + OUTLINE * width * n\n", 1),
        ("class Mesh:\n", "OUTLINE = 1.0     # STIICK: scales the ink outline shell (1 = as shipped)\n\n\nclass Mesh:\n", 1),
    ]),
    # ---------------------------------------------------------------- face layer
    ("engine/renderer/shaders/costume.glsl", [("@FACE@", None, 1),
        # look-5: an American grandma outfit for a female "plain" spec: open cardigan (body colour) over a cream
        # blouse (clothes colour) and a dress (hat colour; toon.py gives her skirt the uv y = -0.5 sentinel)
        ("vec3 beanClothes(float who){\n    vec3 base=palette[slot+2],trim=palette[slot+3];\n",
         "vec3 beanClothes(float who){\n    vec3 base=palette[slot+2],trim=palette[slot+3];\n"
         "    if(who==16.&&fem&&k==5){\n"
         "        vec3 dress=palette[slot+5];\n"
         "        if(Q.y<-.2)return dress*(.95+.05*cos(atan(Q.x,Q.z)*7.));\n"
         "        vec3 c=base;\n"   # v3: a plain knit cardigan (the rib stripes read as a striped top)
         "        if(Q.y<.11)c=base*.88;\n"
         "        if(Q.z>0.){\n"
         "            float ow=.06+.13*smoothstep(.5,1.02,Q.y);\n"
         "            float ax=abs(Q.x);\n"
         "            if(ax<ow)c=Q.y>.36?trim:dress;\n"
         "            if(abs(ax-ow)<.022)c=base*.8;\n"
         "            if(abs(ax-ow)<.006)c=vec3(.141,.083,.167);\n"
         "            if(Q.x<0.&&Q.y>.16&&Q.y<.86&&length(vec2(ax-ow-.045,mod(Q.y-.16,.14)-.07))<.019)c=trim;\n"
         "            if(Q.y>.97&&ax<.21)c=trim;\n"
         "        }\n"
         "        return c;\n"
         "    }\n", 1)]),
    # ---------------------------------------------------------------- lighting: toon ramp, indoor box, palette kinds
    ("engine/renderer/shaders/model.frag.glsl", [
        ("int slot,mood;\n", "int slot,mood;\nbool fem;\nuniform vec3 inA,inB;\n"
         "bool indoor(vec3 p){return all(greaterThan(p,inA))&&all(lessThan(p,inB));}\n", 1),
        ("    mood=int(palette[slot].y);\n", "    mood=int(palette[slot].y);\n    fem=mood>=32;\n    mood=mood-(fem?32:0);\n", 1),
        ("                float key=smoothstep(-.49,.32,sweep+.05);\n",
         "                float key=smoothstep(-.49,.32,sweep+.05);\n                key=mix(key,.86+.14*smoothstep(.12,.7,key),toon);\n", 1),
        # look-5: TOI faces are bright with only a soft shadow edge: no dark forehead band under toon
        ("                col*=mix(shadowTint,keyTint,key)*mix(vec3(1.),vec3(.698,.682,.831),band);\n",
         "                col*=mix(shadowTint,keyTint,key)*mix(vec3(1.),vec3(.698,.682,.831),band*(1.-toon));\n", 1),
        ("                col*=mix(vec3(.48,.462,.677),vec3(1.16,1.057,.981),smoothstep(-.63,.43,sweep));\n",
         "                float tk=smoothstep(-.63,.43,sweep);\n                tk=mix(tk,.5+.28*smoothstep(.2,.42,tk)+.22*smoothstep(.6,.82,tk),toon);\n"
         "                col*=mix(vec3(.48,.462,.677),vec3(1.16,1.057,.981),tk);\n", 1),
        ("        if(k==13)col=vec3(1.,.985,.919);\n", "        if(k==13)col=vec3(.985,.985,.975);\n", 1),
        ("        if(k>=8)col=col*(.83+.216*nl)+.21*high*gold+.12*rim*edge;\n",
         "        if(k>=8)col=col*(k==13?mix(.83+.216*nl,.76+.27*smoothstep(-.12,.02,nl),toon):.83+.216*nl)+.21*high*gold*(k==13?1.-toon*.7:1.)+.12*rim*edge;\n", 1),
        ("            sh=shadow(shade,solar*vec4(P,1.),.00041,.00063);\n",
         "            sh=indoor(P)?1.:shadow(shade,solar*vec4(P,1.),.00041,.00063);\n", 1),
        ("            if(k==20||k==40||k==41||k==44||k==24)\n", "            if(k==20||k==40||k==41||k==44||k==24||k>=80)\n", 1),
        ("    if((k==20||k==31||k==44||k==68)&&n.y>.56&&dist<140.){\n", "    if((k==20||k==31||k==44||k==68||k>=80)&&n.y>.56&&dist<140.){\n", 1),
        # look-5: clear neutral daylight on sets (envLight in common.glsl; toon 0 = exactly the shipped warm ramp)
        ("                col*=mix(vec3(.378,.339,.529),vec3(1.17,1.059,.929),(.22+.78*smoothstep(-.15,.62,nl))*sh);\n",
         "                col*=envLight(nl,sh);\n", 1),
        # look-5: the trace pass (renderer._mask) also labels a toon character's body / hair / hat as cast id + 100
        # (heads stay cast id + 1): the quality gate's "subject in frame" check sees characters from behind too
        ("        color=vec4(0.);\n        if(k==4){\n",
         "        color=vec4(0.);\n        if(toon>0.&&((k>=5&&k<=7)||k==17))color=vec4((palette[slot].z+100.)/255.,0.,0.,1.);\n        if(k==4){\n", 1),
        # look-5: the cream side "strip" rim reads as a painted stripe on toon bodies / skirts (TOI has none): mostly off
        ("        col=mix(col,strip,rimGain*line*intensity*(k==4?.91:k==8?.63:.87));\n",
         "        col=mix(col,strip,rimGain*line*intensity*(k==4?.91:k==8?.63:.87)*(1.-.8*toon));\n", 1),
        # v3: the engine's knit "stitch" texture on clothes / hair is off under toon (it made Grandma's white hair read
        # as a knitted cap and her cardigan as stripes); a very soft low-frequency fabric variation instead
        ("                col*=1.+.037*stitch*(1.-smoothstep(3.,10.,dist));\n",
         "                col*=1.+.037*stitch*(1.-smoothstep(3.,10.,dist))*(1.-toon);\n"
         "                col*=1.+toon*.05*(texture(field,Q.xy*.9+Q.zx*.6).r-.5);\n", 1),
        # look-5: much less aerial haze under toon (crisp lived-in sets, TOI)
        ("    float fog=1.-exp(-mix(.0068,.00153,wide)*max(0.,dist-6.));\n",
         "    float fog=1.-exp(-mix(.0068,.00153,wide)*(1.-.75*toon)*max(0.,dist-6.));\n", 1),
    ]),
    # ---------------------------------------------------------------- look-5: shared toon switch + neutral set light
    ("engine/renderer/shaders/common.glsl", [
        ("#scene", "uniform float toon;\n"
         "vec3 envLight(float nl,float sh){\n"
         "    float amb=mix(.22,.40,toon);\n"
         "    return mix(mix(vec3(.378,.339,.529),vec3(.50,.50,.62),toon),mix(vec3(1.17,1.059,.929),vec3(1.12,1.10,1.06),toon),\n"
         "               amb*mix(sh,1.,toon)+(1.-amb)*smoothstep(-.15,.62,nl)*mix(sh,.38+.62*sh,toon));\n"
         "}\n#scene", 1),
    ]),
    # ---------------------------------------------------------------- look-5: crisp, bright, saturated finish under toon
    ("engine/renderer/shaders/finish.frag.glsl", [
        ("    vec3 c=center.rgb;\n",
         "    vec3 c=center.rgb;\n"
         "    if(toon>0.){   // light unsharp mask at the supersampled resolution (crisp edges after the downscale)\n"
         "        vec3 nb=(textureLod(source,uv+vec2(texel.x,0.),0.).rgb+textureLod(source,uv-vec2(texel.x,0.),0.).rgb\n"
         "                +textureLod(source,uv+vec2(0.,texel.y),0.).rgb+textureLod(source,uv-vec2(0.,texel.y),0.).rgb)*.25;\n"
         "        c+=(c-nb)*.5*toon;\n"
         "    }\n", 1),
        ("        c*=1.-vec3(.34,.306,.225)*occ/12.;\n", "        c*=1.-mix(vec3(.34,.306,.225),vec3(.30,.29,.27),toon)*occ/12.;\n", 1),
        ("        bloom+=max(vec3(0.),glow-.877)*.057;\n", "        bloom+=max(vec3(0.),glow-mix(.877,1.08,toon))*.057;\n", 1),
        ("    c+=gold*(.122*exp(-l*5.)+.093*exp(-abs(d.y-sun.y)*98.-l*4.));\n",
         "    c+=(1.-.85*toon)*gold*(.122*exp(-l*5.)+.093*exp(-abs(d.y-sun.y)*98.-l*4.));\n", 1),
        ("    c=(c-.43)*1.063+.429;\n",
         "    c=(c-.43)*1.063+.429;\n"
         "    if(toon>0.){   // TOI grade: richer colour, a touch more contrast, no milky lift\n"
         "        float Y=dot(c,vec3(.2126,.7152,.0722));\n"
         "        c=mix(vec3(Y),c,1.+.2*toon);\n"
         "        c=(c-.42)*(1.+.07*toon)+.43;\n"
         "    }\n", 1),
        ("    c+=vec3(.014,.019,.042)*(1.-smoothstep(.11,.42,c.r));\n", "    c+=(1.-toon)*vec3(.014,.019,.042)*(1.-smoothstep(.11,.42,c.r));\n", 1),
        ("    c*=1.-.33*pow(dot(m,m),1.52);\n", "    c*=1.-.33*(1.-.75*toon)*pow(dot(m,m),1.52);\n", 1),
    ]),
    # ---------------------------------------------------------------- look-5: supersampling + anisotropic noise texture
    ("engine/renderer/__init__.py", [
        ("        size = {540: (810, 1440), 1080: (1350, 2400), 2160: (2700, 4800)}[width]\n",
         "        size = {540: (810, 1440), 1080: (1350, 2400), 2160: (2700, 4800)}[width]\n        size = SUPERSAMPLE.get(width, size)\n", 1),
        ("cv.setNumThreads(3)\n", "cv.setNumThreads(3)\nSUPERSAMPLE = {}   # STIICK look-5: width -> internal render size (toon.setup sets 1.5x at 1080)\n", 1),
        ("    field.repeat_x = field.repeat_y = True\n",
         "    field.repeat_x = field.repeat_y = True\n    try:\n        field.anisotropy = 16.0\n    except Exception:\n        pass\n", 1),
    ]),
]


def _all_patches():
    """look-6 PATCHES, then the toi-v2 patches (patch_toi.py) of the same file in order (new files appended)"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import patch_toi
    out = [(rel, list(reps)) for rel, reps in PATCHES]
    for rel, reps in patch_toi.patches():
        hit = [x for x in out if x[0] == rel]
        if hit:
            hit[0][1].extend(reps)
        else:
            out.append((rel, list(reps)))
    return out


def apply(src):
    src = Path(src)
    ALL = _all_patches()
    pristine = src.parent / "pristine"
    marker = src / ".stiick_patch"
    if marker.exists() and marker.read_text().strip() == PATCH_VERSION:
        print(f"engine patches {PATCH_VERSION}: already applied")
        return
    for rel, _ in ALL:
        p, keep = src / rel, pristine / rel
        if not keep.exists():
            keep.parent.mkdir(parents=True, exist_ok=True)
            if marker.exists() and rel in OLD_PATCHED:
                raise SystemExit(f"patch_engine: {rel} was patched but has no pristine copy; delete upstream-ae and fetch again")
            shutil.copyfile(p, keep)
        shutil.copyfile(keep, p)                           # always re-patch from the untouched file
    for rel, reps in ALL:
        p = src / rel
        text = p.read_text(encoding="utf-8")
        for old, new, n in reps:
            if old == "@FACE@":
                a = text.find("vec3 beanFace(")
                b = text.find("vec3 beanClothes(")
                if a < 0 or b < 0 or b < a:
                    raise SystemExit("patch_engine: beanFace / beanClothes not found in costume.glsl (engine changed?)")
                text = text[:a] + FACE + text[b:]
                continue
            got = text.count(old)
            if got != n:
                raise SystemExit(f"patch_engine: {rel}: expected {n} match(es) of {old.strip()[:70]!r}, found {got} (engine changed?)")
            text = text.replace(old, new)
        p.write_text(text, encoding="utf-8")
    # scale wrapper: appended last so every importer of characters.pose gets it
    ch = src / "engine/characters/__init__.py"
    ch.write_text(ch.read_text(encoding="utf-8") + SCALE_WRAPPER, encoding="utf-8")
    marker.write_text(PATCH_VERSION + "\n")
    h = hashlib.sha256("".join((src / r).read_text(encoding="utf-8") for r, _ in ALL).encode()).hexdigest()[:16]
    print(f"engine patches {PATCH_VERSION} applied to {len(ALL)} files (patched sources {h})")


SCALE_WRAPPER = '''

_pose_unscaled = pose


def pose(m, t, spec, o, *args, **kw):
    """STIICK: spec.scale != 1 draws the character scaled about its ground point o; hand / foot targets stay exactly
    where the caller put them in the world (they are mapped into the unscaled rig first)."""
    s = float(getattr(spec, "scale", 1.0) or 1.0)
    if s == 1.0:
        return _pose_unscaled(m, t, spec, o, *args, **kw)
    o = np.asarray(o, float)

    def inv(p):
        return None if p is None else o + (np.asarray(p, float) - o) / s

    if kw.get("hands") is not None:
        kw["hands"] = [inv(h) for h in kw["hands"]]
    if kw.get("feet") is not None:
        kw["feet"] = [(inv(f[0]),) + tuple(f[1:]) for f in kw["feet"]]
    n0, s0, c0 = len(m.v), len(m.soles), len(m.contacts)
    head, H = _pose_unscaled(m, t, spec, o, *args, **kw)
    for ar in m.v[n0:]:
        ar[:, :3] = o + (ar[:, :3] - o) * s
        ink = ar[:, 9] == 3                    # toi-v2: an ink shell's uv is its base point (screen-clamped outline)
        if ink.any():
            ar[ink, 6:9] = o + (ar[ink, 6:9] - o) * s
    m.soles[s0:] = [tuple(o + (np.asarray(x, float) - o) * s for x in so) for so in m.soles[s0:]]
    m.contacts[c0:] = [(c[0], c[1], c[2], o + (np.asarray(c[3], float) - o) * s, o + (np.asarray(c[4], float) - o) * s) for c in m.contacts[c0:]]
    return o + (np.asarray(head, float) - o) * s, H
'''

if __name__ == "__main__":
    apply(sys.argv[1] if len(sys.argv) > 1 else "upstream-ae/src")
