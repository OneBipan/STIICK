// STIICK cartoon kit: one three.js world for any short, built from the project file's `world` block and posed per
// frame from the story timeline. Derived from the bridge short's world.ts (mromidev/claude-animated-shorts
// templates/bridge/world.ts, MIT): the sky shader (5 stops, tone-map-inverted), camera-relative sun frozen per shot,
// two-tone light rig and shadow fit, sun disc + halo for golden light, painted clouds, fog = horizon colour, the river
// shader, chimney smoke, foreground framing props and the sight-line culling of anything that blocks a lens are all
// upstream's. The bridge itself is replaced by generic set pieces: ground, paving, water, house rows (upstream
// house()), Kenney props and cartoon trees (upstream prop()), and "parts" (boxes, cylinders, rings of columns, Kenney
// models) that can move on keys, which is how a new story gets its own machine, tower, boat or bed.
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { staticFile } from "remotion";
import { Batch, boxGeo, V, lam, Kit, Ray, kitClone, house, prop, setSight } from "./build";
import { beam, bed, rep, ctex, rng, planksHD, beamHD, stoneHD, cobbleHD, grassHD, roofHD, brick, waterNear, waterFar, cloudHD } from "./paint";
import { Pen } from "./toon";
import { LIGHTS, LOOK, LightPreset } from "./lights";
import { TONE, CHAR, LFB, twoTone, untone } from "./shade";
import { NOINK } from "./ink";
import { Pool, Actor, Fx, stage } from "./cast";
import { FPS, SHOTS, camAt, FOREGROUND, ShotDef, V3 } from "./story";
import { S } from "./motion";
import type { Part, PartKey, Rect } from "./spec";
import { shown } from "./motion";

const KENNEY = ["tree_oak", "tree_default", "tree_detailed", "tree_fat", "tree_cone", "tree-high-round", "tree", "plant_bushLarge", "plant_bushDetailed",
  "plant_bush", "hedge", "flower_redA", "flower_yellowA", "flower_purpleA", "grass_large", "grass", "lily_large", "lantern", "cart", "stall-red",
  "stall-green", "stall-bench", "banner-red", "banner-green", "windmill", "canoe"];
let kitP: Promise<Kit> | null = null;
export const loadKit = () => {
  if (!kitP) {
    const loader = new GLTFLoader();
    kitP = Promise.all(KENNEY.map((n) => loader.loadAsync(staticFile(`bridge/kenney/${n}.glb`)).then((g) => [n, g.scene] as const).catch(() => [n, null] as const)))
      .then((list) => Object.fromEntries(list.filter((e) => e[1]).map(([n, s]) => [n, s!])) as Kit);
  }
  return kitP;
};

// ---------------- upstream helpers (world.ts) ----------------
const discTex = () => ctex("sunDisc", 128, 128, (g) => {
  const gr = g.createRadialGradient(64, 64, 58, 64, 64, 64); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
});
const haloTex = () => ctex("sunHalo", 256, 256, (g) => {
  const im = g.createImageData(256, 256);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
    const u = Math.hypot(x - 127.5, y - 127.5) / 128;
    const a = (0.55 * Math.exp(-((u / 0.25) ** 2)) + 0.35 * Math.exp(-((u / 0.6) ** 2))) * (1 - Math.min(1, Math.max(0, (u - 0.8) / 0.2)));
    const i = (y * 256 + x) * 4; im.data[i] = im.data[i + 1] = im.data[i + 2] = 255; im.data[i + 3] = Math.round(255 * Math.min(1, a));
  }
  g.putImageData(im, 0, 0);
});
const smokeTex = () => ctex("smoke", 256, 256, (g) => {
  const p = new Pen(g);
  for (const [x, y, r, c] of [[90, 150, 60, "#8f8d96"], [150, 120, 70, "#a3a1aa"], [170, 165, 55, "#8f8d96"], [120, 100, 50, "#b4b2ba"]] as const) p.ell(x, y, r, r * 0.85, c, 0);
});
/** every lens position of the film looking at its subject: centre, sides and top of frame (houses there are left out) */
const sightLines = (): Ray[] => {
  const out: Ray[] = [];
  for (const s of SHOTS) for (let f = s.a - 8; f < s.b + 8; f += 2) {
    const c = camAt(s.id, Math.max(0, Math.min(S.total - 1, f))), o = V(...c.pos), look = V(...c.look);
    const fw = look.clone().sub(o), len = fw.length();
    fw.normalize();
    const rt = fw.clone().cross(V(0, 1, 0)).normalize(), up = rt.clone().cross(fw);
    const ty = Math.tan((c.fov * Math.PI) / 360), tx = ty * (9 / 16);
    for (const [sx, sy] of [[0, 0], [-0.6, 0], [0.6, 0], [0, 0.6], [0, -0.4]])
      out.push({ o, d: fw.clone().addScaledVector(rt, sx * tx).addScaledVector(up, sy * ty), len, core: sx === 0 && sy === 0 });
  }
  return out;
};

// ---------------- materials by name (upstream painted textures + two-tone shading) ----------------
const STONES: Record<string, [string[], string]> = {
  marble: [["#f3efe6", "#ebe5d9", "#f6f3ec", "#e4ddcf"], "#c4baa8"],
  stone: [["#c9bcaa", "#bfb19f", "#d1c5b4", "#b8aa97"], "#958776"],
  cream: [["#e6dccd", "#ddd3c3", "#ece4d6", "#d6cbba"], "#aea293"],
};
export const matOf = (name = "stone", tile = 1): THREE.Material => {
  const [kind, col] = name.includes(":") ? (name.split(":") as [string, string]) : [name, ""];
  switch (kind) {
    case "marble": case "stone": case "cream": { const [c, m] = STONES[kind]; return lam(`${kind}HD`, () => ({ map: stoneHD(`${kind}HD`, c, m) })); }
    case "wood": return lam("wood", () => ({ map: beam() }));
    case "beam": return lam("beamHD", () => ({ map: beamHD() }));
    case "planks": return lam("planksHD", () => ({ map: planksHD() }));
    case "brick": return lam("brickT", () => ({ map: rep(brick(), tile, tile) }));
    case "cobble": return lam("cobbleHD", () => ({ map: cobbleHD() }));
    case "grass": return lam("grassHD", () => ({ map: grassHD() }));
    case "bed": return lam("bed", () => ({ map: bed() }));
    case "sand": return lam("sand", () => ({ color: "#e2c992" }));
    case "mud": return lam("mud", () => ({ color: "#7a5a3c" }));
    case "dirt": return lam("dirt", () => ({ color: "#9a7650" }));
    case "iron": return twoTone(new THREE.MeshPhongMaterial({ color: col || "#3d414c", specular: "#8a8a8a", shininess: 60 }), 0.15);
    case "steel": return twoTone(new THREE.MeshPhongMaterial({ color: col || "#7d8088", specular: "#b0b0b0", shininess: 45 }), 0.15);
    case "roof": return lam("roof" + col, () => ({ map: roofHD(col || "#c9775a", false), side: THREE.DoubleSide }));
    case "slate": return lam("roofS" + col, () => ({ map: roofHD(col || "#8f97a8", true), side: THREE.DoubleSide }));
    case "cloth": return lam("cloth" + col, () => ({ color: col || "#d23b3b", side: THREE.DoubleSide }));
    case "unlit": return new THREE.MeshBasicMaterial({ color: col || "#ffffff" });
    case "paint": default: return lam("paint" + (col || kind), () => ({ color: col || (kind.startsWith("#") ? kind : "#cccccc") }));
  }
};

/** painted textures repeat every `tile` metres on curved shapes too */
const uvs = (g: THREE.BufferGeometry, su: number, sv: number) => {
  const uv = g.attributes.uv as THREE.BufferAttribute;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * Math.max(1, Math.round(su)), uv.getY(i) * Math.max(0.25, sv));
  return g;
};
const geoOf = (p: Part): THREE.BufferGeometry | null => {
  const z = p.size ?? [], tl = p.tile ?? 2;
  switch (p.shape) {
    case "box": { const [w = 1, h = 1, d = 1] = z; return boxGeo(V(-w / 2, 0, -d / 2), V(w / 2, h, d / 2), p.tile ?? 2, true); }
    case "cyl": { const [rt = 0.5, rb = rt, h = 1, n = 20] = z; return uvs(new THREE.CylinderGeometry(rt, rb, h, n).translate(0, h / 2, 0), (2 * Math.PI * Math.max(rt, rb)) / tl, h / tl); }
    case "cone": { const [r = 1, h = 1, n = 20] = z; return uvs(new THREE.ConeGeometry(r, h, n).translate(0, h / 2, 0), (2 * Math.PI * r) / tl, Math.hypot(r, h) / tl); }
    case "sphere": return uvs(new THREE.SphereGeometry(z[0] ?? 1, 28, 18), (2 * Math.PI * (z[0] ?? 1)) / tl, (Math.PI * (z[0] ?? 1)) / tl);
    case "dome": return uvs(new THREE.SphereGeometry(z[0] ?? 1, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2), (2 * Math.PI * (z[0] ?? 1)) / tl, (Math.PI * (z[0] ?? 1)) / (2 * tl));
    case "torus": return new THREE.TorusGeometry(z[0] ?? 1, z[1] ?? 0.1, 10, 36).rotateX(Math.PI / 2);
    case "plane": return new THREE.PlaneGeometry(z[0] ?? 1, z[1] ?? 1).rotateX(-Math.PI / 2);
    case "disc": return new THREE.CircleGeometry(z[0] ?? 1, 48).rotateX(-Math.PI / 2);
    default: return null;
  }
};
const D2R = Math.PI / 180;
const ease = (k: PartKey["ease"], u: number) => {
  const x = Math.max(0, Math.min(1, u));
  return k === "lin" ? x : k === "in" ? x * x : k === "out" ? 1 - (1 - x) * (1 - x) : k === "smooth" ? x * x * (3 - 2 * x) : x * x * x * (x * (6 * x - 15) + 10);
};
const sv = (s: Part["scale"]): V3 => (s === undefined ? [1, 1, 1] : typeof s === "number" ? [s, s, s] : s);
type Live = { o: THREE.Object3D; p: Part };

// ---------------- the river shader (upstream) ----------------
const WATER_DECL = `#include <common>
varying vec3 vWP;
uniform vec3 wNearC, wMidC, wFarC, wCrest, wTrough, wGlint, wShade;
uniform sampler2D wNearTex, wFarTex;
uniform float wTime;`;
const WATER_COL = `
  vec3 wV = vWP - cameraPosition;
  float wd = length(wV);
  float wDep = asin(clamp(-wV.y / wd, 0.0, 1.0));
  float wf = 1.0 - smoothstep(0.0, 0.42, wDep);
  vec3 wc = mix(mix(wNearC, wMidC, smoothstep(0.0, 0.55, wf)), wFarC, smoothstep(0.55, 1.0, wf));
  vec2 wp = vWP.xz + vec2(0.35 * wTime, 0.0);
  vec4 mk = mix(texture2D(wNearTex, wp / 8.0), texture2D(wFarTex, wp / 40.0 + 0.37), smoothstep(25.0, 90.0, wd));
  wc = mix(wc, wTrough, mk.g * 0.6);
  wc = mix(wc, wCrest, mk.r * 0.7);
  wc = mix(wc, wGlint, mk.b * (0.3 + 0.5 * wf));
  diffuseColor.rgb = wc;`;
/** horizontal quad facing up at y covering x0..x1, z0..z1, uv repeat (u, v) */
const quadUp = (x0: number, x1: number, z0: number, z1: number, u: number, v: number, y: number) => {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([x0, y, z1, x1, y, z1, x1, y, z0, x0, y, z1, x1, y, z0, x0, y, z0], 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, u, 0, u, v, 0, 0, u, v, 0, v], 2));
  return g;
};
/** vertical wall quad from (ax, az) to (bx, bz) between y0 and y1, normal to the left of a->b */
const wallQuad = (ax: number, az: number, bx: number, bz: number, y0: number, y1: number) => {
  const g = new THREE.BufferGeometry(), L = Math.hypot(bx - ax, bz - az) || 1, nx = -(bz - az) / L, nz = (bx - ax) / L;
  g.setAttribute("position", new THREE.Float32BufferAttribute([ax, y0, az, bx, y0, bz, bx, y1, bz, ax, y0, az, bx, y1, bz, ax, y1, az], 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(Array(6).fill([nx, 0, nz]).flat(), 3));
  const u = L / 4, v = (y1 - y0) / 4;
  g.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, u, 0, u, v, 0, 0, u, v, 0, v], 2));
  return g;
};
/** the big ground minus the water rectangles, as axis-aligned cells */
const groundCells = (holes: Rect[], R = 900): Rect[] => {
  const xs = [-R, R, ...holes.flatMap((h) => [h[0], h[2]])].sort((a, b) => a - b), zs = [-R, R, ...holes.flatMap((h) => [h[1], h[3]])].sort((a, b) => a - b);
  const out: Rect[] = [];
  for (let i = 0; i + 1 < xs.length; i++) for (let j = 0; j + 1 < zs.length; j++) {
    const [x0, x1, z0, z1] = [xs[i], xs[i + 1], zs[j], zs[j + 1]];
    if (x1 - x0 < 1e-3 || z1 - z0 < 1e-3) continue;
    const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
    if (!holes.some((h) => cx > h[0] && cx < h[2] && cz > h[1] && cz < h[3])) out.push([x0, z0, x1, z1]);
  }
  return out;
};
const HILLS: [number, number, number, number, number][] = [[-360, 250, 190, 52, 120], [140, 380, 240, 64, 140], [430, 150, 170, 48, 130], [-440, -130, 190, 44, 150],
  [-90, -390, 250, 58, 140], [320, -330, 210, 54, 130], [520, -60, 160, 40, 120], [-560, 60, 200, 46, 140]];
const SUN_TARGET = new THREE.Vector3();

export class World {
  root = new THREE.Group();
  private pool = new Pool();
  private actors: Actor[] = [];
  private fxs: Fx[] = [];
  private hemi: THREE.HemisphereLight; private sun: THREE.DirectionalLight; private fill: THREE.DirectionalLight;
  private sky: THREE.Mesh; private skyMat: THREE.ShaderMaterial;
  private fog = new THREE.Fog("#bccbec", 25, 420);
  private WU: Record<string, THREE.IUniform>;
  private sunDisc: THREE.Sprite; private sunHalo: THREE.Sprite;
  private sunCache = new Map<number, THREE.Vector3>();
  private cloudMaps: Record<"day" | "golden", THREE.Texture[]>;
  private fgs: { o: THREE.Object3D; a: number; b: number }[] = [];
  private parts: Live[] = [];
  private smoke: { m: THREE.Mesh; mat: THREE.MeshLambertMaterial; top: V3; k: number }[] = [];
  private clouds: THREE.Mesh[] = [];
  private frustum = new THREE.Frustum();
  private m4 = new THREE.Matrix4(); private v = new THREE.Vector3(); private sph = new THREE.Sphere();

  constructor(kit: Kit) {
    const R = this.root, W = S.world;
    // ---- sky + light (upstream) ----
    this.skyMat = new THREE.ShaderMaterial({
      uniforms: { c0: { value: new THREE.Color() }, c1: { value: new THREE.Color() }, c2: { value: new THREE.Color() },
        c3: { value: new THREE.Color() }, c4: { value: new THREE.Color() }, e: { value: new THREE.Vector4() } },
      vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: `uniform vec3 c0, c1, c2, c3, c4; uniform vec4 e; varying vec3 vP;
        void main(){ float el = asin(clamp(normalize(vP).y, -1.0, 1.0));
          vec3 c = mix(c0, c1, smoothstep(0.0, e.x, el));
          c = mix(c, c2, smoothstep(e.x, e.y, el));
          c = mix(c, c3, smoothstep(e.y, e.z, el));
          c = mix(c, c4, smoothstep(e.z, e.w, el));
          gl_FragColor = vec4(c, 1.0); }`,
      side: THREE.BackSide, depthWrite: false, fog: false,
    });
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(1100, 48, 24), this.skyMat);
    this.sky.renderOrder = -1; this.sky.frustumCulled = false; this.sky.layers.set(NOINK);
    R.add(this.sky);
    this.sunDisc = new THREE.Sprite(new THREE.SpriteMaterial({ map: discTex(), color: new THREE.Color(6.0, 4.4, 2.4), fog: false, depthWrite: false }));
    this.sunHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex(), color: new THREE.Color(1, 1, 1), fog: false, depthWrite: false, depthTest: true,
      transparent: true, blending: THREE.AdditiveBlending }));
    this.sunDisc.renderOrder = -0.5; this.sunHalo.renderOrder = 5;
    for (const m of [this.sunDisc, this.sunHalo]) { m.frustumCulled = false; m.layers.set(NOINK); R.add(m); }
    this.hemi = new THREE.HemisphereLight("#cfe6ff", "#6c5c8c", 1.1);
    this.sun = new THREE.DirectionalLight("#fff0d6", 2.6);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.fill = new THREE.DirectionalLight("#9fb8ff", 0.35);
    R.add(this.hemi, this.sun, this.sun.target, this.fill, this.fill.target);
    this.cloudMaps = { day: [0, 1, 2, 3].map((k) => cloudHD(k, LOOK.day.cloud)), golden: [0, 1, 2, 3].map((k) => cloudHD(k, LOOK.golden.cloud)) };
    if (W.clouds !== false) for (let i = 0; i < 9; i++) {
      const a = (i / 9) * Math.PI * 2 + 0.3, d = 620 + (i % 3) * 60;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: this.cloudMaps.day[i % 4], color: new THREE.Color(1.1, 1.1, 1.1), transparent: true, depthWrite: false, fog: false }));
      const w = 130 + (i % 4) * 30;
      m.position.set(Math.cos(a) * d, 120 + (i % 4) * 38, Math.sin(a) * d); m.scale.set(w, w / 2, 1);
      m.layers.set(NOINK);
      this.clouds.push(m); R.add(m);
    }

    // ---- ground, paving, water, hills (static batch) ----
    const b = new Batch(), gy = W.ground?.y ?? 0;
    const waters = W.water ?? [];
    const gm = matOf(W.ground?.mat ?? "grass");
    for (const [x0, z0, x1, z1] of groundCells(waters.map((w) => w.rect))) b.add(quadUp(x0, x1, z0, z1, (x1 - x0) / 4, (z1 - z0) / 4, gy), gm);
    for (const p of W.paving ?? []) {
      const m = matOf(p.mat), y = gy + (p.y ?? 0.012), t = p.tile ?? 4;
      if (p.rect) { const [x0, z0, x1, z1] = p.rect; b.add(quadUp(x0, x1, z0, z1, (x1 - x0) / t, (z1 - z0) / t, y), m); }
      if (p.disc) {
        const [x, z, r] = p.disc, g = new THREE.CircleGeometry(r, 48).rotateX(-Math.PI / 2);
        const uv = g.attributes.uv as THREE.BufferAttribute;
        for (let i = 0; i < uv.count; i++) uv.setXY(i, (uv.getX(i) * 2 * r) / t, (uv.getY(i) * 2 * r) / t);
        b.add(g, m, new THREE.Matrix4().makeTranslation(x, y, z));
      }
    }
    const wall = matOf("stone"), cope = matOf("cream");
    for (const w of waters) {
      const [x0, z0, x1, z1] = w.rect, bedY = w.bed ?? w.level - 0.8;
      b.add(quadUp(x0, x1, z0, z1, (x1 - x0) / 4, (z1 - z0) / 4, bedY), matOf("bed"));
      if (w.walls !== false) {
        b.add(wallQuad(x0, z0, x1, z0, bedY, gy), wall); b.add(wallQuad(x1, z1, x0, z1, bedY, gy), wall);
        b.add(wallQuad(x1, z0, x1, z1, bedY, gy), wall); b.add(wallQuad(x0, z1, x0, z0, bedY, gy), wall);
        for (const [a0, a1, c0, c1] of [[x0 - 0.5, x1 + 0.5, z0 - 0.5, z0], [x0 - 0.5, x1 + 0.5, z1, z1 + 0.5]] as const)
          b.add(boxGeo(V(a0, gy - 0.05, c0), V(a1, gy + 0.06, c1), 2), cope);
      }
    }
    const hm = [lam("hillA", () => ({ color: "#78b257" })), lam("hillB", () => ({ color: "#6aa24e" })), lam("hillC", () => ({ color: "#8bbf63" }))];
    const hills = W.hills === false ? [] : Array.isArray(W.hills) ? W.hills : HILLS;
    const hill = new THREE.SphereGeometry(1, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2);
    hills.forEach(([x, z, sx, sy, sz], i) => b.add(hill, hm[i % 3], new THREE.Matrix4().compose(V(x, gy - 2, z), new THREE.Quaternion(), V(sx, sy, sz))));
    b.build(R);

    // ---- town: houses, props, trees, with upstream's sight-line culling ----
    setSight(sightLines());
    const t = new Batch(), r = rng(W.seed ?? 11), pick = <T,>(a: T[]) => a[Math.floor(r() * a.length) % a.length];
    for (const h of W.houses ?? []) house(t, h.x, h.z, h.yaw * D2R, h.w ?? 8, h.d ?? 8, h.h ?? 8.4, h.style ?? Math.floor(r() * 8), h.y ?? gy);
    for (const row of W.rows ?? []) {
      const dx = Math.cos(row.dir * D2R), dz = Math.sin(row.dir * D2R), rr = rng(row.seed ?? Math.floor(r() * 1000));
      let s = 0;
      while (s < row.len) {
        const w = [7, 9][Math.floor(rr() * 2)], h = [7, 8.4, 9.8][Math.floor(rr() * 3) % 3], c = s + w / 2;
        if (!(row.skip && rr() < row.skip)) house(t, row.x + dx * c, row.z + dz * c, row.yaw * D2R, w, row.depth ?? 8, h, Math.floor(rr() * 8), row.y ?? gy);
        s += w + (row.gap ?? (rr() < 0.25 ? 2.5 : 0.25));
      }
    }
    for (const p of W.props ?? []) prop(t, kit, p.kit, p.x, p.y ?? gy, p.z, p.h, (p.yaw ?? 0) * D2R);
    for (const sc of W.scatter ?? []) {
      const rr = rng(sc.seed ?? 5);
      const [x0, z0, x1, z1] = sc.area;
      for (let i = 0; i < sc.count; i++) {
        const x = x0 + (x1 - x0) * rr(), z = z0 + (z1 - z0) * rr(), h = sc.h[0] + (sc.h[1] - sc.h[0]) * rr(), k = sc.kinds[Math.floor(rr() * sc.kinds.length) % sc.kinds.length];
        if ((sc.avoid ?? []).some(([ax, az, ar]) => Math.hypot(x - ax, z - az) < ar)) continue;
        if (waters.some((w) => x > w.rect[0] - 2 && x < w.rect[2] + 2 && z > w.rect[1] - 2 && z < w.rect[3] + 2)) continue;
        prop(t, kit, k, x, sc.y ?? gy, z, h, rr() * 6);
      }
    }
    void pick;
    t.build(R);
    setSight([]);

    // ---- water surfaces (upstream river material) ----
    const wNear = waterNear(), wFar = waterFar();
    for (const tx of [wNear, wFar]) { tx.colorSpace = THREE.NoColorSpace; tx.anisotropy = 16; tx.needsUpdate = true; }
    this.WU = {
      wNearC: { value: new THREE.Color() }, wMidC: { value: new THREE.Color() }, wFarC: { value: new THREE.Color() },
      wCrest: { value: new THREE.Color() }, wTrough: { value: new THREE.Color() }, wGlint: { value: new THREE.Color() },
      wShade: { value: new THREE.Vector3(0.5, 0.56, 0.72) }, wNearTex: { value: wNear }, wFarTex: { value: wFar }, wTime: { value: 0 },
    };
    if (waters.length) {
      const waterM = new THREE.MeshLambertMaterial({ color: 0xffffff });
      waterM.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, this.WU);
        sh.vertexShader = sh.vertexShader
          .replace("#include <common>", "#include <common>\nvarying vec3 vWP;")
          .replace("#include <project_vertex>", "#include <project_vertex>\nvWP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
        sh.fragmentShader = sh.fragmentShader
          .replace("#include <common>", WATER_DECL)
          .replace("#include <map_fragment>", WATER_COL)
          .replace("#include <lights_fragment_begin>", "float sunVis = 1.0;\n" + LFB)
          .replace("#include <lights_fragment_end>", "#include <lights_fragment_end>\n  reflectedLight.directDiffuse = diffuseColor.rgb * mix(wShade, vec3(1.0), sunVis);\n  reflectedLight.indirectDiffuse = vec3(0.0);");
      };
      waterM.customProgramCacheKey = () => "river1";
      for (const w of waters) {
        const [x0, z0, x1, z1] = w.rect, wm = new THREE.Mesh(quadUp(x0, x1, z0, z1, 1, 1, w.level), waterM);
        wm.receiveShadow = true; R.add(wm);
      }
    }

    // ---- parts: the story's own set pieces, optionally moving on keys ----
    const byId = new Map<string, THREE.Object3D>();
    for (const p of W.parts ?? []) {
      const node = new THREE.Group();
      const g = geoOf(p);
      if (g || p.shape === "kit") {
        const pb = new Batch(), m = matOf(p.mat, p.tile ?? 1);
        const copies: THREE.Matrix4[] = [];
        if (p.ring) for (let i = 0; i < p.ring.n; i++) { const a = (p.ring.a0 ?? 0) * D2R + (i / p.ring.n) * Math.PI * 2; copies.push(new THREE.Matrix4().makeTranslation(Math.cos(a) * p.ring.r, 0, Math.sin(a) * p.ring.r)); }
        else if (p.row) for (let i = 0; i < p.row.n; i++) copies.push(new THREE.Matrix4().makeTranslation(p.row.step[0] * i, p.row.step[1] * i, p.row.step[2] * i));
        else copies.push(new THREE.Matrix4());
        if (g) for (const c of copies) pb.add(g, m, c);
        else for (const c of copies) { const o = kitClone(kit, p.kit ?? "cart", (p.size ?? [1])[0]); if (o) { o.applyMatrix4(c); node.add(o); } }
        pb.build(node, p.cast !== false);
        if (p.ink === false) node.traverse((o) => o.layers.set(NOINK));
      }
      node.position.set(...(p.pos ?? [0, 0, 0]));
      const rt = p.rot ?? [0, 0, 0]; node.rotation.set(rt[0] * D2R, rt[1] * D2R, rt[2] * D2R);
      node.scale.set(...sv(p.scale));
      (p.parent && byId.get(p.parent) ? byId.get(p.parent)! : R).add(node);
      if (p.id) byId.set(p.id, node);
      if (p.keys?.length || p.show) this.parts.push({ o: node, p });
    }

    // ---- chimney smoke (upstream) ----
    const smokeT = smokeTex();
    for (const top of W.smoke ?? [])
      for (let k = 0; k < 6; k++) {
        const mat = new THREE.MeshLambertMaterial({ map: smokeT, transparent: true, depthWrite: false });
        const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
        m.layers.set(NOINK);
        this.smoke.push({ m, mat, top, k: k / 6 }); R.add(m);
      }
    // ---- foreground framing objects (upstream): built once outside the sight-line test, toggled per frame ----
    for (const fg of FOREGROUND) {
      const o = kitClone(kit, fg.kit, fg.s ?? 1);
      if (!o) continue;
      o.position.set(...fg.pos); o.rotation.y = fg.yaw ?? 0; o.visible = false;
      this.fgs.push({ o, a: fg.a, b: fg.b }); R.add(o);
    }
  }

  /** camera-relative sun, frozen per shot (upstream shotSun) */
  private shotSun(id: number, s: ShotDef, L: LightPreset) {
    let v = this.sunCache.get(id);
    if (v) return v;
    let fx = 0, fz = 0;
    for (let f = s.a; f < s.b; f += 3) {
      const c = camAt(id, f), x = c.look[0] - c.pos[0], z = c.look[2] - c.pos[2], n = Math.hypot(x, z) || 1;
      fx += x / n; fz += z / n;
    }
    const n = Math.hypot(fx, fz) || 1; fx /= n; fz /= n;
    const az = THREE.MathUtils.degToRad(s.sunAz ?? L.az), el = THREE.MathUtils.degToRad(s.sunEl ?? L.el);
    const hx = fx * Math.cos(az) - fz * Math.sin(az), hz = fz * Math.cos(az) + fx * Math.sin(az);
    v = new THREE.Vector3(hx * Math.cos(el), Math.sin(el), hz * Math.cos(el)).normalize();
    this.sunCache.set(id, v);
    return v;
  }
  private actor(i: number) { while (this.actors.length <= i) this.actors.push(new Actor(this.root)); return this.actors[i]; }
  private fx(i: number) { while (this.fxs.length <= i) this.fxs.push(new Fx(this.root)); return this.fxs[i]; }

  private poseParts(t: number) {
    for (const { o, p } of this.parts) {
      if (p.show) o.visible = shown(p.show, t);
      if (!p.keys?.length) continue;
      let pos = [...(p.pos ?? [0, 0, 0])] as V3, rot = [...(p.rot ?? [0, 0, 0])] as V3, scl = sv(p.scale);
      for (const k of p.keys) {
        if (t < k.t) break;
        const u = ease(k.ease, (t - k.t) / Math.max(1e-3, k.dur ?? 0.5));
        if (k.pos) pos = pos.map((v, i) => v + (k.pos![i] - v) * u) as V3;
        if (k.rot) rot = rot.map((v, i) => v + (k.rot![i] - v) * u) as V3;
        if (k.scale !== undefined) { const ks = sv(k.scale); scl = scl.map((v, i) => v + (ks[i] - v) * u) as V3; }
      }
      o.position.set(...pos); o.rotation.set(rot[0] * D2R, rot[1] * D2R, rot[2] * D2R); o.scale.set(...scl);
    }
  }

  update(id: number, f: number, cam: THREE.PerspectiveCamera, scene: THREE.Scene) {
    const t = f / FPS, s = SHOTS[id - 1], L = LIGHTS[s.light];
    // ---- camera ----
    const c = camAt(id, f);
    cam.position.set(...c.pos); cam.up.set(0, 1, 0); cam.lookAt(...c.look); cam.rotateZ(c.roll);
    cam.fov = c.fov; cam.near = 0.2; cam.far = 1500; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    const focus = V(...c.look), dist = cam.position.distanceTo(focus);
    cam.layers.enable(NOINK);
    // ---- light rig (upstream) ----
    const K = LOOK[s.light], sunDir = this.shotSun(id, s, L);
    this.hemi.color.set(L.sky); this.hemi.groundColor.set(L.ground); this.hemi.intensity = L.hemiI;
    this.sun.color.set(L.sunCol); this.sun.intensity = L.sunI;
    let Rr = THREE.MathUtils.clamp(dist * 1.15 + 7, 12, 95);
    if (s.light === "golden") Rr = Math.max(Rr, 30);
    this.sun.position.copy(focus).addScaledVector(sunDir, 220); this.sun.target.position.copy(focus);
    const sc = this.sun.shadow.camera;
    sc.left = -Rr; sc.right = Rr; sc.top = Rr; sc.bottom = -Rr; sc.near = 20; sc.far = 480; sc.updateProjectionMatrix();
    this.sun.shadow.bias = L.bias; this.sun.shadow.normalBias = L.normalBias * (Rr / 12);
    this.fill.intensity = 0;
    TONE.uLitCol.value.set(...L.lit); TONE.uShadeCol.value.set(...L.shade); TONE.uShadeLift.value.set(...L.lift);
    TONE.uLambert.value = L.lambert; TONE.uSideK.value = L.sideK; TONE.uTerm.value = L.term; TONE.uBounce.value.set(...LOOK[s.light].bounce); TONE.uSat.value = LOOK[s.light].sat;
    CHAR.uCharTint.value.set(...L.charTint); CHAR.uCharShade.value = L.charShade; CHAR.uGrad.value = L.charGrad;
    CHAR.uBodyGrad.value = L.bodyGrad; CHAR.uSideTint.value.set(...L.sideTint);
    // ---- sky, fog, sun disc + halo, clouds (upstream) ----
    const su = this.skyMat.uniforms;
    K.sky.c.forEach((h, i) => untone(h, su["c" + i].value));
    const e = K.sky.e.map((deg) => THREE.MathUtils.degToRad(deg));
    su.e.value.set(e[1], e[2], e[3], e[4]);
    this.sky.position.copy(cam.position);
    untone(L.fog, this.fog.color); this.fog.near = L.fogNear; this.fog.far = L.fogFar;
    scene.fog = this.fog; scene.background = null;
    const showSun = s.light === "golden";
    this.sunDisc.visible = this.sunHalo.visible = showSun;
    if (showSun) {
      this.sunDisc.position.copy(cam.position).addScaledVector(sunDir, 900);
      this.sunDisc.scale.setScalar(2 * 900 * Math.tan(THREE.MathUtils.degToRad(1.7)));
      this.sunHalo.position.copy(this.sunDisc.position); this.sunHalo.scale.setScalar(2 * 900 * Math.tan(THREE.MathUtils.degToRad(24)));
      (this.sunHalo.material as THREE.SpriteMaterial).color.set(L.sunDisc).multiplyScalar(1.3);
    }
    for (let i = 0; i < this.clouds.length; i++) {
      const m = this.clouds[i], mat = m.material as THREE.MeshBasicMaterial;
      m.lookAt(cam.position.x, m.position.y, cam.position.z);
      mat.map = this.cloudMaps[s.light][i % 4];
    }
    const Wu = this.WU, wc = K.water;
    untone(wc.near, Wu.wNearC.value); untone(wc.mid, Wu.wMidC.value); untone(wc.far, Wu.wFarC.value);
    untone(wc.crest, Wu.wCrest.value); untone(wc.trough, Wu.wTrough.value); untone(wc.glint, Wu.wGlint.value);
    Wu.wShade.value.set(...wc.shade); Wu.wTime.value = t;
    for (const g of this.fgs) g.o.visible = f >= g.a && f < g.b && g.a < s.b && g.b > s.a;
    // ---- the story's moving set pieces ----
    this.poseParts(t);
    for (const sm of this.smoke) {
      const u = (t * 0.11 + sm.k) % 1, sz = 3 + u * 9;
      sm.m.position.set(sm.top[0] - u * 18, sm.top[1] + u * 13 + u * u * 4, sm.top[2] + u * 3);
      sm.m.scale.set(sz, sz, 1); sm.m.quaternion.copy(cam.quaternion);
      sm.mat.opacity = 0.85 * (1 - u) ** 1.2;
    }
    // ---- cast + effects ----
    const right = V(0, 0, 0).setFromMatrixColumn(cam.matrixWorld, 0);
    const st = stage(id, t, s.light, { pos: cam.position, right, sun: SUN_TARGET.copy(sunDir) });
    this.frustum.setFromProjectionMatrix(this.m4.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    let ai = 0;
    const used: Actor[] = [];
    for (const p of st.places) {
      const sc2 = p.scale ?? 1;
      if (!this.frustum.intersectsSphere(this.sph.set(this.v.set(p.x, p.y + 1.1 * sc2, p.z), 3.5))) continue;
      const a = this.actor(ai++);
      const [w, h, k] = p.size ?? [300, 500, 0.5];
      a.r = this.pool.req(p.key, w, h, k, p.draw);
      a.mesh.visible = true;
      a.mesh.position.set(p.x, p.y, p.z);
      a.mesh.rotation.set(0, p.yaw ?? Math.atan2(cam.position.x - p.x, cam.position.z - p.z), p.roll ?? 0);
      a.mesh.scale.set(p.mirror ? -sc2 : sc2, sc2, sc2);
      a.mesh.castShadow = L.actorShadow;
      used.push(a);
    }
    for (let i = ai; i < this.actors.length; i++) this.actors[i].mesh.visible = false;
    let fi = 0;
    const fused: Fx[] = [];
    for (const p of st.fx) {
      if (!this.frustum.intersectsSphere(this.sph.set(this.v.set(p.x, p.y, p.z), Math.max(p.w, p.h)))) continue;
      const ef = this.fx(fi++);
      ef.r = this.pool.req(p.key, p.cw, p.ch, 1, p.draw);
      ef.use(!!p.soft);
      ef.mesh.visible = true;
      ef.mesh.position.set(p.x, p.y, p.z);
      if (p.flat) ef.mesh.rotation.set(-Math.PI / 2, 0, p.rot ?? 0);
      else { ef.mesh.quaternion.copy(cam.quaternion); ef.mesh.rotateZ(p.rot ?? 0); }
      ef.mesh.scale.set(p.w, p.h, 1);
      fused.push(ef);
    }
    for (let i = fi; i < this.fxs.length; i++) this.fxs[i].mesh.visible = false;
    this.pool.flush();
    for (const a of used) a.bind();
    for (const ef of fused) ef.bind();
    return focus;
  }
}
