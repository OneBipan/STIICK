"""STIICK toi-v2 engine patches (TOI look pass + characters v2), applied by patch_engine.py after the look-6 patches.

Everything here is switched by the uniform `toi` (0 = the engine exactly as look-6 draws it) and by module flags in
engine.characters that only engines/moderngl/tools/toon.py setup(toi=True) turns on, so older projects are unchanged.

Blueprint references/deep_study_2026-12-26/00_blueprint.md steps 1 + 2 (lighting.md section 4, characters.md section 4):
  * characters UNLIT: flat fill, no N.L / rim / fog / tonemap; a 7 % two-tone band on clothes only. The character pass
    writes its eye distance NEGATED into the HDR alpha so finish.frag knows which pixels are characters.
  * indigo #2A0F66 inverted-hull outline whose SCREEN width is the world shell clamped to 0.25 .. 1.4 % of the short
    side (model.vert; the shell's base point rides in uv3).
  * sun light in linear terms: warm-neutral sun + blue sky fill (0.23 x sun), 12-tap Poisson PCF on both shadow maps
    (crisp 1.2-texel penumbra), the blob under the feet reduced to a tight contact darkening.
  * finish (toi): unsharp, background-only depth of field on close / medium shots (chars never blur or bleed), AO on
    the world, bloom 0.1 over 0.88, ACES (Narkowicz) on the world only, vignette 0.12, faint grain.
  * TOI face on a white sphere head, wrapped by longitude / latitude (no sticker stretch): eyes with a thick lid bar,
    half-disc pupils and a highlight, thick rounded brows, the Rhubarb mouth set A-H + X as drawn shapes (no teeth) and
    expression mouths; per-slot face state from uniforms faceA / faceB (toon.py fills them every frame).
  * fat cloth-tube sleeves (kind 18, body colour) and trousers (kind 19, limbCol) with ribbed cuffs (LIMB_HOOK).
"""

TOI_GLSL = r'''
// ---------------------------------------------------------------- STIICK toi-v2: face, limbs, outline colour
uniform vec4 faceA[18],faceB[18];
uniform vec3 limbCol[18];
const vec3 TINK=vec3(.165,.059,.4);
const vec3 TDK=vec3(.30,.07,.20);
const vec3 TTG=vec3(.95,.46,.53);
const vec2 POI[12]=vec2[12](vec2(-.326,-.406),vec2(-.840,-.074),vec2(-.696,.457),vec2(-.203,.621),vec2(.962,-.195),
    vec2(.473,-.480),vec2(.519,.767),vec2(.185,-.893),vec2(.507,.064),vec2(.896,.412),vec2(-.322,-.933),vec2(-.792,-.598));
float shT=1.;
float tcov(float d,float w){float a=max(fwidth(d),1e-4)*.75;return 1.-smoothstep(w-a,w+a,d);}
vec3 tput(vec3 c,vec3 col,float d,float w){return mix(c,col,tcov(d,w));}
float tell(vec2 p,vec2 r){return (length(p/r)-1.)*min(r.x,r.y);}
float tseg(vec2 p,vec2 a,vec2 b){vec2 d=b-a;return length(p-a-d*clamp(dot(p-a,d)/dot(d,d),0.,1.));}
float tarc(vec2 p,float k,float hw){
    if(abs(p.x)>hw)return length(p-vec2(sign(p.x)*hw,k*hw*hw));
    return abs(p.y-k*p.x*p.x)/sqrt(1.+4.*k*k*p.x*p.x);
}
vec3 tmouthEll(vec3 c,vec2 m,vec2 r,int tongue){
    float d=tell(m,r);
    c=tput(c,TDK,d,0.);
    if(tongue==1)c=tput(c,TTG,max(tell(m-vec2(0.,-r.y*.55),vec2(r.x*.62,r.y*.48)),d+.004),0.);
    if(tongue==2)c=tput(c,TTG,max(tell(m-vec2(0.,r.y*.45),vec2(r.x*.5,r.y*.42)),d+.004),0.);
    return tput(c,TINK,abs(d),.0105);
}
vec3 toiFace(vec2 p){
    int j=slot/9;
    vec4 A=faceA[j],B=faceB[j];
    int mouth=int(A.x+.5);
    float lid=A.y,by=A.z,bt=A.w,bc=B.x;
    int em=int(B.y+.5);
    vec2 gz=B.zw;
    vec3 c=vec3(.995);
    float side=p.x<0.?-1.:1.;
    vec2 q=vec2(abs(p.x),p.y);
    if(fem){   // blush (women keep it)
        float b=length((q-vec2(.205,-.118))/vec2(.062,.036));
        c=mix(c,mix(c,palette[slot+6],.6),1.-smoothstep(.55,1.,b));
    }
    // eyes
    vec2 e=q-vec2(.145,-.004);
    float rx=.068,ry=.086;
    if(em==1){
        c=tput(c,TINK,tarc(e-vec2(0.,-.012),2.4,.068),.0135);
        if(fem)c=tput(c,TINK,tseg(e,vec2(.062,-.003),vec2(.092,.014)),.0075);
    }else if(em==2){
        c=tput(c,TINK,tarc(e-vec2(0.,.004),-4.2,.066),.0145);
        if(fem)c=tput(c,TINK,tseg(e,vec2(.058,-.012),vec2(.09,.0)),.0075);
    }else{
        float lt=-bt*.35;
        float yl=ry*(1.-2.*lid)+lt*e.x;
        float ins=tell(e,vec2(rx,ry));
        float below=e.y-yl;
        vec2 pc=vec2(.004*side+gz.x*.028,-.014+gz.y*.022);
        float pr=lid<.08?.046:.06;
        float pd=tell(e-pc,vec2(pr*.94,pr*1.1));
        c=tput(c,TINK,max(max(pd,below),ins),0.);
        // highlight (same world side in both eyes) + a small second one
        vec2 h=pc+vec2(.02*side,.017);
        c=tput(c,vec3(1.),max(length(e-h)-.0165,e.y-yl+.008),0.);
        c=tput(c,vec3(1.),max(length(e-pc-vec2(-.018*side,-.024))-.0075,e.y-yl+.008),0.);
        // eye outline below the lid; wide-open eyes are outlined all round
        c=tput(c,TINK,lid>.06?max(abs(ins),below):abs(ins),.0062);
        if(lid>.06)c=tput(c,TINK,tseg(e,vec2(-rx*1.12,yl-lt*rx*1.12),vec2(rx*1.14,yl+lt*rx*1.14)),.0155);
        if(fem){
            vec2 o=vec2(rx*1.08,yl+lt*rx*1.08);
            c=tput(c,TINK,min(tseg(e,o,o+vec2(.03,.026)),tseg(e,o-vec2(.012,.0),o+vec2(.022,.0))),.0075);
        }
    }
    // brows: thick rounded bars, raise / tilt (inner end) / arch from the face state
    float b0=.158+by;
    vec2 ba=vec2(.074,b0+bt*.032),bm=vec2(.15,b0+bc+bt*.006),bb=vec2(.226,b0-bt*.014);
    c=tput(c,TINK,min(tseg(q,ba,bm),tseg(q,bm,bb)),.0205);
    // mouth: Rhubarb A-H + X and expression mouths, drawn shapes, no teeth
    vec2 m=vec2(p.x,p.y+.2);
    if(mouth==0)c=tput(c,TINK,tarc(m,1.8,.048),.0115);
    else if(mouth==1)c=tput(c,TINK,tseg(m,vec2(-.056,0.),vec2(.056,0.)),.0135);
    else if(mouth==2)c=tmouthEll(c,m,vec2(.054,.016),0);
    else if(mouth==3)c=tmouthEll(c,m,vec2(.058,.034),0);
    else if(mouth==4)c=tmouthEll(c,m+vec2(0.,.01),vec2(.072,.056),1);
    else if(mouth==5)c=tmouthEll(c,m,vec2(.046,.046),1);
    else if(mouth==6)c=tmouthEll(c,m,vec2(.024,.03),0);
    else if(mouth==7){
        float d=max(tell(m-vec2(0.,.008),vec2(.05,.026)),m.y-.008);
        c=tput(c,TDK,d,0.);
        c=tput(c,TINK,min(abs(d),tseg(m,vec2(-.056,.008),vec2(.056,.008))),.0105);
    }else if(mouth==8)c=tmouthEll(c,m,vec2(.054,.042),2);
    else if(mouth==9)c=tput(c,TINK,tarc(m-vec2(0.,-.008),4.3,.074),.0125);
    else if(mouth==10){
        float w=.084,yt=.014+.9*m.x*m.x;
        float yb=.014-.07*sqrt(max(0.,1.-sq(m.x/w)));
        float din=max(abs(m.x)-w,max(m.y-yt,yb-m.y));
        c=tput(c,TDK,din,0.);
        c=tput(c,TTG,max(tell(m-vec2(0.,yb+.016),vec2(w*.5,.02)),din+.003),0.);
        c=tput(c,TINK,abs(din),.011);
    }else if(mouth==11){
        float x=clamp(m.x,-.058,.07);
        float ys=-.004+.22*x+3.6*max(x,0.)*max(x,0.);
        c=tput(c,TINK,length(vec2(m.x-x,(m.y-ys)*.85)),.0125);
    }else if(mouth==12)c=tput(c,TINK,tarc(m-vec2(0.,-.016),-4.,.062),.0125);
    else if(mouth==13){
        float x=clamp(m.x,-.064,.064);
        c=tput(c,TINK,length(vec2(m.x-x,m.y-.009*sin(x*70.))),.0115);
    }else if(mouth==14)c=tmouthEll(c,m+vec2(0.,.012),vec2(.04,.056),1);
    return c;
}
vec3 toiLimb(){
    vec3 c=k==18?palette[slot+2]:limbCol[slot/9];
    if(Q.z>.5){          // ribbed cuff / hem
        c*=.9;
        if(fract(Q.y*26.)<.24)c*=.8;
    }else if(k==18&&abs(Q.x-.5)<.06&&fract(Q.y*2.+.25)<.08)c*=.88;   // a fold mark at the elbow
    return c;
}
'''

# finish.frag: the whole toi post in one function, called first thing in main()
TOI_FINISH = r'''
vec3 acesT(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
vec4 toiFinish(){
    vec4 center=textureLod(source,uv,0.);
    bool chr=center.a<0.;
    float depth=abs(center.a);
    vec3 c=center.rgb;
    vec3 nb=(textureLod(source,uv+vec2(texel.x,0.),0.).rgb+textureLod(source,uv-vec2(texel.x,0.),0.).rgb
            +textureLod(source,uv+vec2(0.,texel.y),0.).rgb+textureLod(source,uv-vec2(0.,texel.y),0.).rgb)*.25;
    c+=(c-nb)*.6;
    vec2 r=vec2(.761,.649);
    // depth of field: background only, close / medium shots only (frame height at the focus < ~4.4 world units;
    // full-figure and wide framings stay sharp like TOI's)
    float FH=2.*focus*lens;
    float dofS=1.-smoothstep(3.8,5.0,FH);
    if(!chr&&dofS>0.&&depth<300.){
        float coc=clamp(2.*abs(1.-focus/max(depth,.02)),0.,1.)*dofS;
        float R=coc*.0068;
        if(R>.00045){
            vec3 acc=c;float sum=1.;
            float lod=max(0.,log2(R/texel.y*.41+.01));
            for(int i=0;i<16;i++){
                r=mat2(-.73737,.67549,-.67549,-.73737)*r;
                vec2 o=r*sqrt((float(i)+.5)/16.)*vec2(1.777778,1.)*R;
                vec4 val=textureLod(source,uv+o,lod);
                if(val.a<0.)continue;
                float w=mix(.05,1.,smoothstep(.6,.95,val.a/depth));
                acc+=val.rgb*w;sum+=w;
            }
            c=acc/sum;
        }
    }
    // short depth-limited AO on the world (characters are flat)
    if(!chr&&depth<68.){
        float occ=0.;
        for(int i=0;i<12;i++){
            r=mat2(-.73737,.67549,-.67549,-.73737)*r;
            vec2 off=r*texel*exp2(mipOffset)*(3.+float(i)*1.47);
            float dz=depth-abs(textureLod(source,uv+off,0.).a);
            float radius=depth*lens*length(off)*2.;
            occ+=smoothstep(.31,1.84,dz/radius)*(1.-smoothstep(.105,.61,dz));
        }
        c*=1.-vec3(.30,.29,.27)*occ/12.;
    }
    if(!chr){
        vec3 bloom=vec3(0.);
        for(int i=3;i<=5;i++)bloom+=max(vec3(0.),textureLod(source,uv,float(i)+mipOffset).rgb-.88);
        c+=.1*bloom;
        // ACES (Narkowicz) on the world only, applied to luminance (hue / saturation kept: per channel it bleached
        // the cream walls and the yellow wallpaper in round 2)
        vec3 lin=pow(max(c,vec3(0.)),vec3(2.2));
        float L=max(dot(lin,vec3(.2126,.7152,.0722)),1e-5);
        lin*=acesT(vec3(L)).x/L;
        c=pow(max(lin,vec3(0.)),vec3(1./2.2));
        float Y=dot(c,vec3(.2126,.7152,.0722));
        c=mix(vec3(Y),c,1.12);     // world saturation: median 0.40 -> ~0.44 (TOI 0.45, lighting.md)
        vec2 dv=uv-.5;
        c*=1.-.12*pow(2.*dot(dv,dv),1.3);                                   // vignette on the world: corners -12 %
    }
    c=clamp(c,0.,1.);
    c+=(hash(gl_FragCoord.xy+fract(tm)*111.)-.5)*.008;
    return vec4(c,1.);
}
'''

ENVLIGHT_TOI = """uniform float toi;
bool envIn=false;
const vec3 TOI_SUN=vec3(1.,.985,.96)*.79;
const vec3 TOI_SKY=vec3(.1835,.265,.51);    // outdoors: blue sky fill (luminance 0.265 = 0.34 x sun)
const vec3 TOI_FILL=vec3(.295,.30,.3125);   // indoors: near-neutral bounce fill (keeps warm walls warm), 0.38 x sun
vec3 envLight(float nl,float sh){
    if(toi>.5){   // linear sun + sky fill (0.3 x sun): cast shadow / lit ~0.44 after ACES + AO, cool shadows outdoors
        float w=envIn?smoothstep(-.7,.45,nl):smoothstep(-.15,.62,nl);
        return pow(TOI_SUN*w*sh+(envIn?TOI_FILL:TOI_SKY),vec3(1./2.2));
    }
"""

OUTLINE_VERT = """    gl_Position=vp*vec4(P,1.);
    if(k==3&&toi>.5){   // STIICK toi: the ink shell's screen width = the world shell clamped to 0.25 .. 1.4 % of the short side
        vec4 cb=vp*vec4(Q,1.);
        vec4 cs=gl_Position;
        if(cb.w>.01&&cs.w>.01){
            vec2 sb=cb.xy/cb.w*.5*viewport,ss=cs.xy/cs.w*.5*viewport;
            vec2 dpx=ss-sb;
            float L=length(dpx);
            if(L>.001){
                float px=clamp(L,.0025*viewport.x,.014*viewport.x);
                vec2 xy=sb+dpx/L*px;
                gl_Position=vec4(xy/(.5*viewport)*cb.w,cs.z/cs.w*cb.w,cb.w);
            }
        }
    }
}"""

CHAR_HEAD = '''
SPHERE_HEAD = False  # STIICK toi: white sphere heads (no jaw / cheek bulge); faces wrap by longitude / latitude
LIMB_HOOK = None     # STIICK toi: callable(m, part, ...) drawing cloth-tube sleeves / trousers / shoes


@lru_cache(None)
def sphere_form():
    a = np.linspace(0, pi, 47)
    q = lathe(0.5 * np.sin(a), -0.5 * np.cos(a), 73)
    return q, q / 0.5, np.zeros(q.shape[:2])


def _face_uniforms(m):
    """per material slot: faceA = (mouth, lid, brow raise, brow tilt), faceB = (brow arch, eye mode, gaze x, gaze y),
    limbCol = trouser colour; filled by toon.py's face hook into m.face_state[(spec name, expression)]"""
    st = getattr(m, "face_state", None)
    if not st:
        return {}
    A = np.zeros((18, 4), "f4"); B = np.zeros((18, 4), "f4"); C = np.zeros((18, 3), "f4")
    A[:, 1] = 0.42
    for j, (spec, expression) in enumerate(m.materials[:18]):
        v = st.get((spec.name, str(expression)))
        if v is not None:
            A[j], B[j], C[j] = v
    return dict(faceA=A, faceB=B, limbCol=C)
'''


def patches():
    """(file, [(old, new, count)]) applied after the look-6 patches of the same file"""
    return [
        ("engine/renderer/shaders/common.glsl", [
            ("uniform float toon;\nvec3 envLight(float nl,float sh){\n", "uniform float toon;\n" + ENVLIGHT_TOI, 1),
        ]),
        ("engine/renderer/shaders/model.vert.glsl", [
            ("    gl_Position=vp*vec4(P,1.);\n}", OUTLINE_VERT, 1),
            ("in vec3 pos,nrm,uv3;\n", "in vec3 pos,nrm,uv3;\nuniform vec2 viewport;\n", 1),
        ]),
        ("engine/renderer/shaders/model.frag.glsl", [
            ("#costume\n", "#costume\n" + TOI_GLSL, 1),
            ("vec3 face(vec3 V,vec3 n,float nv){\n",
             "vec3 face(vec3 V,vec3 n,float nv){\n"
             "    if(toi>.5){vec3 u=normalize(Q);return toiFace(vec2(.5*atan(u.x,u.z),.5*asin(clamp(u.y,-1.,1.))));}\n", 1),
            ("    slot=(k>=4&&k<=7||k==17)?9*int(seedValue):0;\n", "    slot=(k>=4&&k<=7||k==17||k==18||k==19)?9*int(seedValue):0;\n", 1),
            ("        if(k==17)col=palette[slot+4];\n", "        if(k==17)col=palette[slot+4];\n        if(k==18||k==19)col=toiLimb();\n", 1),
            ("        if(k<=7){\n            if(k==4){\n", "        if(k<=7&&toi<.5){\n            if(k==4){\n", 1),
            ("        if(k>=8)col=col*(k==13?", "        if(toi>.5){if(k!=4&&k!=13&&k!=8)col*=1.-.07*(1.-smoothstep(-.08,.08,nl));}\n        else if(k>=8)col=col*(k==13?", 1),
            ("    float fog=1.-exp(", "    vec3 charCol=col;\n    float fog=1.-exp(", 1),
            ("            sh=indoor(P)?1.:shadow(shade,solar*vec4(P,1.),.00041,.00063);\n",
             "            envIn=indoor(P);\n            sh=envIn?1.:shadow(shade,solar*vec4(P,1.),toi>.5?.0003:.00041,.00063);\n", 1),
            ("                sh=min(sh,shadow(actor,localSun*vec4(P,1.),.00156,.00086));\n        }\n",
             "                sh=min(sh,shadow(actor,localSun*vec4(P,1.),toi>.5?.00062:.00156,.00086));\n        }\n        shT=sh;\n", 1),
            ("    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)\n        c+=texture(s,p+vec3(vec2(i,j)*spread,0.));\n    return mix(c/9.,1.,",
             "    float nn=9.;\n    if(toi>.5){nn=12.;for(int i=0;i<12;i++)c+=texture(s,p+vec3(POI[i]*spread,0.));}\n"
             "    else for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)\n        c+=texture(s,p+vec3(vec2(i,j)*spread,0.));\n    return mix(c/nn,1.,", 1),
            ("            occlusion=max(occlusion,.47*exp(-r*71.)+.32*exp(-r*10.));\n",
             "            occlusion=max(occlusion,toi>.5?.32*exp(-r*240.):.47*exp(-r*71.)+.32*exp(-r*10.));\n", 1),
            ("    color=vec4(col,dist);\n    if(trace){\n        color=vec4(0.);\n",
             "    color=vec4(col,dist);\n    if(toi>.5&&k<20)color=vec4(k==3?TINK:charCol,-dist);\n    if(trace){\n        color=vec4(0.);\n"
             "        if(toi>.5&&k>=20)color=vec4(0.,shT,float(min(k,255))/255.,n.y>.7?1.:.5);\n", 1),
            ("((k>=5&&k<=7)||k==17))color=vec4((palette", "((k>=5&&k<=7)||k==17||k==18||k==19))color=vec4((palette", 1),
        ]),
        ("engine/renderer/shaders/finish.frag.glsl", [
            ("void main(){\n", TOI_FINISH + "void main(){\n    if(toi>.5){color=toiFinish()*weight;return;}\n", 1),
        ]),
        ("engine/renderer/__init__.py", [
            ("from ..characters import _material, _palette, _skull\n", "from ..characters import _face_uniforms, _material, _palette, _skull\n", 1),
            ("        _set_uniform(self.model, palette=_palette(m, self.scene.cast), trace=False)\n",
             "        _set_uniform(self.model, palette=_palette(m, self.scene.cast), trace=False, **_face_uniforms(m))\n", 1),
            ("        _set_uniform(self.post, mipOffset=float(scale - 1))\n",
             "        _set_uniform(self.post, mipOffset=float(scale - 1))\n        _set_uniform(self.model, viewport=(float(size[0]), float(size[1])))\n", 1),
            ("    if mips:\n        tex.build_mipmaps()\n",
             "    if mips:\n        tex.build_mipmaps()\n        try:\n            tex.anisotropy = 8.0\n        except Exception:\n            pass\n", 1),
        ]),
        ("engine/core.py", [
            ("            self.add(shell, 3, n=n)\n", "            self.add(shell, 3, n=n, uv=p)\n", 1),
        ]),
        ("engine/characters/__init__.py", [
            ("HAND_HOOK = None  # STIICK: callable(m, hand, shoulder, side, B, spec, id) drawing a glove instead of mitten()\n",
             "HAND_HOOK = None  # STIICK: callable(m, hand, shoulder, side, B, spec, id) drawing a glove instead of mitten()\n" + CHAR_HEAD, 1),
            ("    q, uv, cheek = head_form()\n", "    q, uv, cheek = sphere_form() if SPHERE_HEAD else head_form()\n", 1),
            ("    p = q + bulge[:, :, None] * across\n    p[:, :, 1] += 0.019 * q[:, :, 0] * sin(who * 2 + 0.6)\n",
             "    p = q + (0.0 if SPHERE_HEAD else 1.0) * bulge[:, :, None] * across\n"
             "    p[:, :, 1] += (0.0 if SPHERE_HEAD else 1.0) * 0.019 * q[:, :, 0] * sin(who * 2 + 0.6)\n", 1),
            ("        m.leg(ankle, knee, thigh, d)\n",
             "        if LIMB_HOOK is not None:\n            LIMB_HOOK(m, \"leg\", thigh, knee, ankle, d, spec, slot, B)\n        else:\n            m.leg(ankle, knee, thigh, d)\n", 1),
            ("        else:\n            m.rod(ankle, toe + up * 0.041, 0.041, 8, d)\n",
             "        elif LIMB_HOOK is not None:\n            LIMB_HOOK(m, \"shoe\", ankle, foot, toe, d, spec, slot, footA)\n"
             "        else:\n            m.rod(ankle, toe + up * 0.041, 0.041, 8, d)\n", 1),
            ("        m.leg(sh, (sh + hand) / 2 + B @ bend, hand, d, 0.032)\n",
             "        if LIMB_HOOK is not None:\n            LIMB_HOOK(m, \"arm\", sh, (sh + hand) / 2 + B @ bend, hand, d, spec, slot, B)\n"
             "        else:\n            m.leg(sh, (sh + hand) / 2 + B @ bend, hand, d, 0.032)\n", 1),
        ]),
    ]
