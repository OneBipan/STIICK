// STIICK three.js look kit: PBR texture sets (CC0 Poly Haven), world-scale box UVs, the ink colour that survives
// ACES, character rim light, seeded random. Everything here is deterministic (no Math.random, no clock).
import * as THREE from 'three';

export const INK_SRGB = 0x2a0f66;

// ---------- seeded random (mulberry32) ----------
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------- three.js ACESFilmicToneMapping replicated on the CPU, and its inverse ----------
const IN = [[0.59719, 0.35458, 0.04823], [0.07600, 0.90834, 0.01566], [0.02840, 0.13383, 0.83777]];
const OUT = [[1.60475, -0.53108, -0.07367], [-0.10208, 1.10813, -0.00605], [-0.00327, -0.07276, 1.07602]];
const mul = (M, v) => M.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
export function aces(c, exposure = 1) {
  const v = mul(IN, c.map(x => x * exposure / 0.6));
  const f = v.map(x => (x * (x + 0.0245786) - 0.000090537) / (x * (0.983729 * x + 0.4329510) + 0.238081));
  return mul(OUT, f).map(x => Math.min(1, Math.max(0, x)));
}
const s2l = x => (x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4));
// three.js NeutralToneMapping (Khronos PBR Neutral) on the CPU
export function neutral(c, exposure = 1) {
  c = c.map(x => x * exposure);
  const SC = 0.8 - 0.04, DS = 0.15;
  const x = Math.min(...c); const off = x < 0.08 ? x - 6.25 * x * x : 0.04; c = c.map(v => v - off);
  const peak = Math.max(...c); if (peak < SC) return c.map(v => Math.min(1, Math.max(0, v)));
  const d = 1 - SC; const np = 1 - d * d / (peak + d - SC); c = c.map(v => v * np / peak);
  const g = 1 - 1 / (DS * (peak - np) + 1); return c.map(v => Math.min(1, Math.max(0, v * (1 - g) + np * g)));
}
// linear scene colour that comes out of the tone map + sRGB as exactly `hex`
export function preToneColor(hex, exposure = 1, tone = 'aces') {
  const t = [(hex >> 16) & 255, (hex >> 8) & 255, hex & 255].map(v => s2l(v / 255));
  let x = t.slice();
  for (let i = 0; i < 400; i++) {
    const y = tone === 'neutral' ? neutral(x, exposure) : aces(x, exposure);
    x = x.map((v, k) => Math.max(0, v + (t[k] - y[k]) * 0.8));
  }
  return new THREE.Color().setRGB(x[0], x[1], x[2], THREE.LinearSRGBColorSpace);
}

// ---------- textures ----------
const texCache = new Map();
let maxAniso = 4;
export function setAniso(n) { maxAniso = Math.min(8, n || 1); }
const loader = new THREE.TextureLoader();
export function loadTex(url, srgb) {
  const k = url + (srgb ? '#s' : '');
  if (texCache.has(k)) return texCache.get(k);
  const p = new Promise((res) => {
    loader.load(url, t => {
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = maxAniso;
      res(t);
    }, undefined, () => { console.warn('texture missing ' + url); res(null); });
  });
  texCache.set(k, p);
  return p;
}

// PBR material from a Poly Haven texture set in /assets/tex/<key>/ (diff, nor, arm = AO/rough/metal)
// opts: tint (hex), rough (multiplier), normalScale, color override, side
export async function pbr(key, opts = {}) {
  const base = `/assets/tex/${key}/`;
  const [map, nor, arm] = await Promise.all([loadTex(base + 'diff.jpg', true), loadTex(base + 'nor.jpg', false), loadTex(base + 'arm.jpg', false)]);
  const m = new THREE.MeshStandardMaterial({
    map, normalMap: nor, roughnessMap: arm, aoMap: arm,
    color: new THREE.Color(opts.tint ?? 0xffffff),
    roughness: opts.rough ?? 1.0, metalness: 0,
    normalScale: new THREE.Vector2(opts.normalScale ?? 1, opts.normalScale ?? 1),
    aoMapIntensity: opts.ao ?? 1.0,
    envMapIntensity: opts.env ?? 1.0,
    side: opts.side ?? THREE.FrontSide,
  });
  m.userData.uvScale = opts.scale ?? 1.0;   // metres per texture tile
  m.userData.rot = opts.rot ?? 0;
  return m;
}

export function paint(hex, rough = 0.6, opts = {}) {
  return new THREE.MeshStandardMaterial({ color: new THREE.Color(hex), roughness: rough, metalness: opts.metal ?? 0, envMapIntensity: opts.env ?? 1.0, ...(opts.extra || {}) });
}

// world-scale box mapping: uv from the vertex position on the two axes perpendicular to the dominant normal
// (so every wall/board shares one texel density and seams line up). Call after the geometry is in final local shape.
export function worldUV(geo, scale = 1, rot = 0, offset = [0, 0]) {
  const p = geo.attributes.position, n = geo.attributes.normal;
  const uv = new Float32Array(p.count * 2);
  const c = Math.cos(rot), s = Math.sin(rot);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i));
    let u, v;
    if (ay >= ax && ay >= az) { u = x; v = z; }
    else if (ax >= az) { u = z * Math.sign(n.getX(i) || 1); v = y; }
    else { u = -x * Math.sign(n.getZ(i) || 1) * -1; v = y; }
    const ur = u * c - v * s, vr = u * s + v * c;
    uv[i * 2] = ur / scale + offset[0]; uv[i * 2 + 1] = vr / scale + offset[1];
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return geo;
}

// mesh helper: box with world UVs in a given material, positioned by its min corner or centre
export function box(mat, w, h, d, x, y, z, o = {}) {
  let g;
  if (o.round) {
    g = o.RoundedBoxGeometry ? new o.RoundedBoxGeometry(w, h, d, 2, o.round) : new THREE.BoxGeometry(w, h, d);
  } else g = new THREE.BoxGeometry(w, h, d);
  // shift so uv world coordinates follow the placed position (seamless neighbours)
  g.translate(x, y, z);
  worldUV(g, mat.userData?.uvScale ?? 1, mat.userData?.rot ?? 0);
  g.translate(-x, -y, -z);
  const m = new THREE.Mesh(g, mat);
  m.position.set(x, y, z);
  if (o.ry) m.rotation.y = o.ry;
  m.castShadow = o.cast ?? true; m.receiveShadow = true;
  return m;
}

// ---------- character shading: bright white but lit, rim light from the scene, ink outline ----------
// adds a fresnel rim (multiplied by albedo so drawn face features stay dark) on top of normal PBR lighting
export function addRim(mat, strength = 0.6, color = 0xdfe8ff) {
  mat.userData.rim = { value: strength };
  mat.userData.rimColor = { value: new THREE.Color(color) };
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.rimStrength = mat.userData.rim;
    sh.uniforms.rimColor = mat.userData.rimColor;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float rimStrength;\nuniform vec3 rimColor;')
      .replace('#include <opaque_fragment>',
        'float rimF = pow(1.0 - clamp(dot(normalize(normal), normalize(vViewPosition)), 0.0, 1.0), 3.0);\n' +
        'outgoingLight += rimColor * diffuseColor.rgb * rimF * rimStrength;\n#include <opaque_fragment>');
  };
  mat.customProgramCacheKey = () => 'rim';
  return mat;
}

// inverted hull: back faces pushed out along the normal by a constant number of screen pixels
export function inkMaterial(color, px, resolution) {
  const mat = new THREE.ShaderMaterial({
    uniforms: { inkColor: { value: color }, px: { value: px }, res: { value: resolution } },
    vertexShader: `
      uniform float px; uniform vec2 res;
      #include <common>
      #include <skinning_pars_vertex>
      void main(){
        vec4 mv = modelViewMatrix * vec4(position,1.0);
        vec3 nv = normalize(normalMatrix * normal);
        vec4 clip = projectionMatrix * mv;
        vec2 dir = normalize((projectionMatrix * vec4(nv,0.0)).xy + 1e-6);
        clip.xy += dir * px * 2.0 / res * clip.w;
        gl_Position = clip;
      }`,
    fragmentShader: `uniform vec3 inkColor; void main(){ gl_FragColor = vec4(inkColor,1.0); }`,
    side: THREE.BackSide,
  });
  return mat;
}
