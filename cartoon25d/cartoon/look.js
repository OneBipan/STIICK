// The cartoon look with no Blender: three.js in a browser, drawn to look like a painted cartoon.
// Real 3D sets with flat painted colours and smooth dark-brown lines on every edge, glow, haze and depth blur;
// flat 2D people standing in the world as cut-outs; a camera that always zooms; captions swapped word by word.
// A scene file (see examples/) builds the set with the helpers below, places people, and lists its shots:
//   import {makeLook} from '/cartoon/look.js';
//   const L = makeLook({...});  ...build...;  L.play({seconds, shots, captions, world});
import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {ShaderPass} from 'three/addons/postprocessing/ShaderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {INK, drawPerson} from '/cartoon/person.js';

export function makeLook(o = {}) {
  o = Object.assign({W: 1080, H: 1920, fov: 50, bg: '#141a33', fog: '#1d2546', fogDensity: 0.05, exposure: 1.05,
                     focus: 2.3, blur: 7.0, bloom: [0.55, 0.55, 0.82], lineWidth: 2.6, seed: 11, near: 0.05, far: 80}, o);
  const {W, H} = o;
  const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
  renderer.setPixelRatio(1); renderer.setSize(W, H);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = o.exposure;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(o.bg);
  if (o.fogDensity) scene.fog = new THREE.FogExp2(o.fog, o.fogDensity);
  const camera = new THREE.PerspectiveCamera(o.fov, W / H, o.near, o.far);   // near/far: options (big outdoor sets need a farther far plane)
  const PEOPLE = 1, AIR = 2;   // layers: the flat people (they carry their own drawn lines) and floating dust
  const ease = x => x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;   // slow, fast, slow
  const smooth = x => x * x * (3 - 2 * x);
  const at = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));           // 0 to 1 as t goes from a to b
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);                   // between two [x, y, z]

// ---------- painted textures, drawn on canvases with brown freehand lines ----------
let s = o.seed; const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
function tex(w, h, draw, repeat = [1, 1]) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); t.anisotropy = 8;
  return t;
}
function line(g, x1, y1, x2, y2, w, colour = INK) {   // a freehand line: wobbles and swells a little
  // a clean stroke, thicker in the middle and thinner at the ends, like a brush pen
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, k = 0.85 + rnd() * 0.3;
  g.beginPath(); const steps = 12, a = [], b = [];
  for (let i = 0; i <= steps; i++) { const t = i / steps, ww = w * k * (0.55 + 0.45 * Math.sin(Math.PI * t)) / 2;
    a.push([x1 + dx * t + nx * ww, y1 + dy * t + ny * ww]); b.push([x1 + dx * t - nx * ww, y1 + dy * t - ny * ww]); }
  g.moveTo(...a[0]); for (const q of a.slice(1)) g.lineTo(...q); for (const q of b.reverse()) g.lineTo(...q); g.closePath();
  g.fillStyle = colour; g.fill();
  g.beginPath(); g.arc(x1, y1, w * k * 0.27, 0, 7); g.arc(x2, y2, w * k * 0.27, 0, 7); g.fill();
}
function brush(g, w, h, colour, n, size, alpha) {      // soft painted variation, like a brush on a flat colour
  g.globalAlpha = alpha;
  for (let i = 0; i < n; i++) { g.fillStyle = colour; g.beginPath(); g.ellipse(rnd() * w, rnd() * h, size * (0.5 + rnd()), size * (0.2 + rnd() * 0.3), rnd() * 3, 0, 7); g.fill(); }
  g.globalAlpha = 1;
}
const shade = (hex, k) => { const c = new THREE.Color(hex); c.offsetHSL((rnd() - 0.5) * 0.015, (rnd() - 0.5) * 0.06, k); return '#' + c.getHexString(); };


  const paint = (p) => new THREE.MeshStandardMaterial(Object.assign({roughness: 0.92, metalness: 0}, p));
  const add = (geo, mat, at, rot = [0, 0, 0], shadow = true) => {
    const m = new THREE.Mesh(geo, mat); m.position.set(...at); m.rotation.set(...rot);
    m.castShadow = shadow; m.receiveShadow = true; scene.add(m); return m;
  };
  const box = (w, h, d, mat, at, r = 0.02, rot) => add(new RoundedBoxGeometry(w, h, d, 3, r), mat, at, rot);

  // ---------- flat people: a drawn canvas on a plane turned to the camera, a soft contact shadow ----------
  const people = [];
  const contact = tex(256, 128, (g, w, h) => { const r = g.createRadialGradient(w / 2, h / 2, 4, w / 2, h / 2, w / 2); r.addColorStop(0, 'rgba(20,10,10,0.6)'); r.addColorStop(1, 'rgba(20,10,10,0)'); g.fillStyle = r; g.fillRect(0, 0, w, h); });
  function texture(canvas) { const t = new THREE.CanvasTexture(canvas); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
  // swap a person's drawing (a blink, a new face, an arm pose): every material that reads the picture follows
  function use(m, t) {
    if (m.material.map === t) return;
    m.userData.lit.map = t; m.userData.lit.emissiveMap = t;
    m.customDepthMaterial.map = t; m.userData.depthMat.uniforms.map.value = t;
  }
  // person(looks, at, height, glow): looks are drawPerson options (see person.js), at is [x, ground y, z] in metres
  function person(looks, at, height = 1.74, glow = 0.24) {
    const canvas = looks instanceof HTMLCanvasElement ? looks : drawPerson(looks);
    const t = texture(canvas);
    height = height * canvas.height / 2000;                    // height means the figure's 2000 drawing units
    const wide = height * canvas.width / canvas.height;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(wide, height),
      new THREE.MeshLambertMaterial({map: t, alphaTest: 0.5, emissive: '#ffffff', emissiveMap: t, emissiveIntensity: glow, side: THREE.DoubleSide}));
    m.position.set(at[0], height / 2 + (at[1] || 0), at[2]);
    m.castShadow = true;
    m.customDepthMaterial = new THREE.MeshDepthMaterial({depthPacking: THREE.RGBADepthPacking, map: t, alphaTest: 0.5});
    m.layers.set(PEOPLE); scene.add(m);
    m.userData.lit = m.material; m.userData.canvas = canvas; m.userData.tex = t;
    m.userData.looks = looks instanceof HTMLCanvasElement ? null : looks;
    m.userData.depthMat = new THREE.ShaderMaterial({uniforms: {map: {value: t}},
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform sampler2D map; varying vec2 vUv; void main(){ if (texture2D(map, vUv).a < 0.5) discard; gl_FragColor = vec4(0.5, 0.5, 1.0, 1.0); }',
      side: THREE.DoubleSide});
    add(new THREE.PlaneGeometry(wide * 0.85, 0.3), new THREE.MeshBasicMaterial({map: contact, transparent: true, depthWrite: false}), [at[0], (at[1] || 0) + 0.005, at[2] + 0.02], [-Math.PI / 2, 0, 0], false);
    people.push(m); return m;
  }
  const dot = tex(64, 64, (g) => { const r = g.createRadialGradient(32, 32, 2, 32, 32, 30); r.addColorStop(0, 'rgba(255,240,215,1)'); r.addColorStop(1, 'rgba(255,240,215,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); });
  // rain({count, from, to, length, speed, colour, opacity}): streaks falling in a box between two corners; play() moves them
  const tickers = [];
  function rain({count = 900, from = [-4, 0, -6], to = [4, 4, 3], length = 0.28, speed = 9, colour = '#cfe0ff', opacity = 0.55} = {}) {
    const pos = new Float32Array(count * 6), base = [];
    for (let i = 0; i < count; i++) base.push([0, 1, 2].map(k => from[k] + rnd() * (to[k] - from[k])));
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const lines = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({color: colour, transparent: true, opacity, depthWrite: false}));
    lines.layers.set(AIR); lines.frustumCulled = false; scene.add(lines);
    const span = to[1] - from[1];
    tickers.push(t => {
      base.forEach(([x, y, z], i) => {
        const yy = from[1] + (((y - from[1] - t * speed) % span) + span) % span;
        const near = Math.hypot(x - camera.position.x, z - camera.position.z) < dof.uniforms.focus.value;    // in front of whoever is in focus, a streak reads as a scratch
        pos.set(near ? [x, yy, z, x, yy, z] : [x, yy, z, x - 0.02, yy + length, z], i * 6);
      });
      geo.attributes.position.needsUpdate = true;
    });
    return lines;
  }
  function dust(n, from, to, colour = '#ffd9a0', size = 0.025, opacity = 0.6) {
    const geo = new THREE.BufferGeometry(); const p = [];
    for (let i = 0; i < n; i++) p.push(...[0, 1, 2].map(k => from[k] + rnd() * (to[k] - from[k])));
    geo.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    const pts = new THREE.Points(geo, new THREE.PointsMaterial({map: dot, size, transparent: true, depthWrite: false, opacity, color: colour}));
    pts.layers.set(AIR); scene.add(pts); return pts;
  }

  // ---------- wet ground: the scene drawn a second time from under the ground, then laid on it like a reflection ----------
  // wet(material, height, {...}): for a level surface whose top is at that height; call it once per ground material
  //   puddles 0..1 (how much is standing water), size (metres across), shine (how strong), ripple (how broken up)
  // To film how the trick works, set window.WET_SHOW before the frame is drawn: 1 = dry ground (no copy), 2 = the upside-down
  // copy over the whole ground, 3 = the copy only where the puddles are; 0 or unset = normal
  const wetList = [], mirrorCam = new THREE.PerspectiveCamera(); 
  const toScreen = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
  function wet(material, height, {puddles = 0.5, size = 0.9, shine = 1, ripple = 1} = {}) {
    const target = new THREE.WebGLRenderTarget(W / 2, H / 2, {type: THREE.HalfFloatType});
    const u = {wetMap: {value: target.texture}, wetMatrix: {value: new THREE.Matrix4()}, wetTime: {value: 0}, wetShow: {value: 0},
               wetSet: {value: new THREE.Vector4(puddles, 1 / size, shine, ripple)}};
    material.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, u);
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 wetMatrix; varying vec4 vWet; varying vec3 vWetAt, vWetUp;')
        .replace('#include <project_vertex>', `#include <project_vertex>
          vec4 wetAt = modelMatrix * vec4(transformed, 1.0); vWetAt = wetAt.xyz; vWet = wetMatrix * wetAt; vWetUp = mat3(modelMatrix) * objectNormal;`);
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
        uniform sampler2D wetMap; uniform vec4 wetSet; uniform float wetTime, wetShow; varying vec4 vWet; varying vec3 vWetAt, vWetUp;
        float wetHash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float wetNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
          return mix(mix(wetHash(i), wetHash(i + vec2(1, 0)), f.x), mix(wetHash(i + vec2(0, 1)), wetHash(i + vec2(1, 1)), f.x), f.y); }`)
        .replace('#include <opaque_fragment>', `
          if (vWetUp.y > 0.5) {
            vec2 at = vWetAt.xz;
            float n = wetNoise(at * wetSet.y) * 0.65 + wetNoise(at * wetSet.y * 2.3 + 7.0) * 0.35;
            float pool = smoothstep(0.56, 0.44, n + 0.5 - wetSet.x);                    // 1 = standing water, 0 = damp stone
            vec2 wave = (vec2(wetNoise(at * 11.0 + wetTime * 1.5), wetNoise(at * 11.0 + 40.0 - wetTime * 1.5)) - 0.5) * 0.007 * wetSet.w;
            vec2 uv = vWet.xy / vWet.w + wave; float far = mix(0.06, 0.013, pool);      // damp stone smears the picture, mostly downwards
            vec3 seen = vec3(0.0); float all = 0.0;
            for (int i = 0; i < 24; i++) { float r = sqrt((float(i) + 0.5) / 24.0), a = float(i) * 2.39996;
              float w = 1.0 - 0.6 * r; seen += min(texture2D(wetMap, uv + vec2(cos(a) * 0.35, sin(a)) * r * far).rgb, 4.0) * w; all += w; }
            float graze = pow(1.0 - abs(dot(normalize(cameraPosition - vWetAt), vec3(0, 1, 0))), 2.0);
            float k = clamp(wetSet.z * mix(0.16, 0.5, pool) * (0.35 + 1.1 * graze), 0.0, 0.9);
            if (wetShow > 2.5) outgoingLight = mix(outgoingLight * 0.35, texture2D(wetMap, uv).rgb, pool);
            else if (wetShow > 1.5) outgoingLight = texture2D(wetMap, vWet.xy / vWet.w).rgb;
            else if (wetShow < 0.5) outgoingLight = mix(outgoingLight * mix(0.95, 0.75, pool), seen / all, k);
          }
          #include <opaque_fragment>`);
    };
    material.userData.wet = true;                             // light.py makes the same ground wet in Blender
    material.needsUpdate = true; wetList.push({material, height, target, u});
  }
  function drawMirrors() {
    if (!wetList.length) return;
    const at = new THREE.Vector3(), to = new THREE.Vector3(), up = new THREE.Vector3(), turn = new THREE.Matrix4();
    camera.updateMatrixWorld(true); at.setFromMatrixPosition(camera.matrixWorld);
    const clips = renderer.clippingPlanes; wetList.forEach(w => { w.material.visible = false; });
    for (const w of wetList) {
      const flip = v => { v.y = 2 * w.height - v.y; return v; };
      turn.extractRotation(camera.matrixWorld);
      to.set(0, 0, -1).applyMatrix4(turn).add(at); up.set(0, 1, 0).applyMatrix4(turn); up.y = -up.y;
      mirrorCam.position.copy(flip(at.clone())); mirrorCam.up.copy(up); mirrorCam.lookAt(flip(to));
      mirrorCam.near = camera.near; mirrorCam.far = camera.far; mirrorCam.updateMatrixWorld(true);
      mirrorCam.projectionMatrix.copy(camera.projectionMatrix); mirrorCam.projectionMatrixInverse.copy(camera.projectionMatrixInverse);
      w.u.wetMatrix.value.copy(toScreen).multiply(mirrorCam.projectionMatrix).multiply(mirrorCam.matrixWorldInverse);
      mirrorCam.layers.set(0); mirrorCam.layers.enable(PEOPLE);
      renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, 1, 0), -w.height - 0.012)];
      renderer.setRenderTarget(w.target); renderer.clear(); renderer.render(scene, mirrorCam);
    }
    renderer.clippingPlanes = clips; renderer.setRenderTarget(null); wetList.forEach(w => { w.material.visible = true; });
  }

// ---------- the ink: brown hand-drawn lines on every edge of the set ----------
// The set is drawn a second time as normals and depth; where either jumps, a brown line is laid down. Its width
// swells and thins along the screen with a slow noise, and the samples wobble a little, so it reads as drawn by hand.
const edgeTarget = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType});
edgeTarget.depthTexture = new THREE.DepthTexture(W, H);
const normalMat = new THREE.MeshNormalMaterial();
const EdgeShader = {
  uniforms: {tDiffuse: {value: null}, tNormal: {value: edgeTarget.texture}, tDepth: {value: edgeTarget.depthTexture},
             res: {value: new THREE.Vector2(W, H)}, near: {value: camera.near}, far: {value: camera.far},
             ink: {value: new THREE.Color(INK)}, width: {value: o.lineWidth}},
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `
    uniform sampler2D tDiffuse, tNormal, tDepth; uniform vec2 res; uniform float near, far, width; uniform vec3 ink; varying vec2 vUv;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
      return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
    float lin(vec2 uv){ float z = texture2D(tDepth, uv).x * 2.0 - 1.0; return 2.0 * near * far / (far + near - z * (far - near)); }
    void main(){
      vec4 col = texture2D(tDiffuse, vUv);
      vec2 px = 1.0 / res;
      // freehand: the width swells and thins (slow noise) and the line wobbles (a smaller, faster noise)
      // smooth: the width swells gently over long stretches (a slow noise), the line itself never wobbles
      float w = width * (0.8 + 0.4 * noise(vUv * vec2(2.5, 4.0)));
      vec2 uv = vUv;
      float d0 = lin(uv); vec3 n0 = texture2D(tNormal, uv).xyz;
      float e = 0.0;
      for (int ring = 0; ring < 3; ring++) {
        float r = w * (0.45 + 0.35 * float(ring));                 // three rings: a soft, anti-aliased edge
        for (int i = 0; i < 12; i++) {
          float a = float(i) * 0.5235988 + float(ring) * 0.26;
          vec2 o = vec2(cos(a), sin(a)) * px * r;
          float d = lin(uv + o); vec3 n = texture2D(tNormal, uv + o).xyz;
          float hit = max(smoothstep(0.012 * d0 + 0.003, 0.024 * d0 + 0.006, abs(d - d0)),   // a jump in depth: an outline
                          smoothstep(0.2, 0.34, length(n - n0)));                             // a jump in surface direction: a fold
          e = max(e, hit * (1.0 - 0.28 * float(ring)));
        }
      }
      if (d0 > far * 0.98) e = 0.0;
      // farther lines fade a little into the haze
      e *= mix(1.0, 0.7, smoothstep(2.0, 7.0, d0));
      gl_FragColor = vec4(mix(col.rgb, ink * (0.5 + 0.5 * col.rgb), e), col.a);
    }`,
};

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
// Blender's light, when there is one (handoff.js): its picture, the same haze, and the rain and dust drawn over it.
const airTarget = new THREE.WebGLRenderTarget(W, H, {type: THREE.HalfFloatType});
const lit = new ShaderPass({
  uniforms: {tDiffuse: {value: null}, tLit: {value: null}, tAir: {value: null}, tDepth: {value: null}, near: {value: camera.near}, far: {value: camera.far},
             fog: {value: new THREE.Color(o.fog)}, density: {value: o.fogDensity}},
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `
    uniform sampler2D tLit, tAir, tDepth; uniform float near, far, density; uniform vec3 fog; varying vec2 vUv;
    void main(){
      float z = texture2D(tDepth, vUv).x * 2.0 - 1.0, d = 2.0 * near * far / (far + near - z * (far - near));
      vec3 c = d > far * 0.98 ? texture2D(tLit, vUv).rgb : mix(texture2D(tLit, vUv).rgb, fog, 1.0 - exp(-density * density * d * d));
      vec4 air = texture2D(tAir, vUv);
      gl_FragColor = vec4(c * (1.0 - air.a) + air.rgb, 1.0);
    }`,
});
lit.enabled = false; composer.addPass(lit);
const setLight = t => { lit.uniforms.tLit.value = t; lit.uniforms.tAir.value = airTarget.texture; lit.uniforms.tDepth.value = edgeTarget.depthTexture; lit.enabled = !!t; };
function drawAir() {                                        // only the rain and dust, hidden where the set is in front
  const all = new Set(); scene.traverse(m => { if (m.material && m.layers.mask !== (1 << AIR)) all.add(m.material); });
  const bg = scene.background; scene.background = null;
  renderer.setRenderTarget(airTarget); renderer.setClearColor(0x000000, 0); renderer.clear();
  all.forEach(m => { m.colorWrite = false; }); renderer.autoClear = false;
  camera.layers.set(0); camera.layers.enable(PEOPLE); camera.layers.enable(AIR); renderer.render(scene, camera);
  all.forEach(m => { m.colorWrite = true; }); renderer.autoClear = true; scene.background = bg; renderer.setRenderTarget(null);
}
const edges = new ShaderPass(EdgeShader); edges.uniforms.tNormal.value = edgeTarget.texture; edges.uniforms.tDepth.value = edgeTarget.depthTexture;
composer.addPass(edges);
// depth blur that knows the cut-out's real outline (a stock blur would see the cut-out as a rectangle)
const DofShader = {
  uniforms: {tDiffuse: {value: null}, tDepth: {value: edgeTarget.depthTexture}, res: {value: new THREE.Vector2(W, H)},
             near: {value: camera.near}, far: {value: camera.far}, focus: {value: o.focus}, amount: {value: o.blur}},
  vertexShader: EdgeShader.vertexShader,
  fragmentShader: `
    uniform sampler2D tDiffuse, tDepth; uniform vec2 res; uniform float near, far, focus, amount; varying vec2 vUv;
    float lin(vec2 uv){ float z = texture2D(tDepth, uv).x * 2.0 - 1.0; return 2.0 * near * far / (far + near - z * (far - near)); }
    float coc(float d){ return clamp(abs(d - focus) / d * amount, 0.0, 14.0); }
    void main(){
      float c0 = coc(lin(vUv));
      vec3 sum = texture2D(tDiffuse, vUv).rgb; float wsum = 1.0;
      for (int i = 0; i < 48; i++) {
        float r = sqrt((float(i) + 0.5) / 48.0), a = float(i) * 2.39996;
        vec2 o = vec2(cos(a), sin(a)) * r * c0 / res;
        float cs = coc(lin(vUv + o));
        float w = smoothstep(0.0, 1.0, cs / max(c0 * r, 0.5));      // a sharp thing in front does not smear onto the blur behind it
        sum += texture2D(tDiffuse, vUv + o).rgb * w; wsum += w;
      }
      gl_FragColor = vec4(sum / wsum, 1.0);
    }`,
};
const dof = new ShaderPass(DofShader); dof.uniforms.tDepth.value = edgeTarget.depthTexture; composer.addPass(dof);
composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), ...o.bloom));
composer.addPass(new OutputPass());

// ---------- the caption: white heavy rounded letters, thin dark outline, soft shadow, 70% of the way down ----------
const out = document.createElement('canvas'); out.id = 'frame'; window.FRAME = out; out.width = W; out.height = H;
const og = out.getContext('2d');
function caption(text) {
  og.font = '900 92px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; og.textAlign = 'center'; og.textBaseline = 'middle';
  const x = W / 2, y = H * 0.7;
  og.shadowColor = 'rgba(0,0,0,0.55)'; og.shadowBlur = 18; og.shadowOffsetY = 6;
  og.lineWidth = 12; og.strokeStyle = '#141414'; og.lineJoin = 'round'; og.strokeText(text, x, y);
  og.shadowColor = 'transparent'; og.fillStyle = '#ffffff'; og.fillText(text, x, y);
}


  let passes = 0;                                             // a cross-fade draws two pictures for one frame
  async function render(text) {
    camera.layers.enable(PEOPLE); camera.layers.enable(AIR);
    for (const m of people) if (!m.userData.turned) { m.lookAt(camera.position.x, m.position.y, camera.position.z); m.userData.turned = true; }
    if (window.PASS) await window.PASS(window.FRAME_NOW, passes++);      // Blender's turn (handoff.js): take this picture's set, or bring its light
    const fogWas = scene.fog, bg = scene.background; scene.fog = null; scene.background = null;
    renderer.setRenderTarget(edgeTarget); renderer.setClearColor(0x000000, 1); renderer.clear();
    camera.layers.set(0); scene.overrideMaterial = normalMat; renderer.render(scene, camera);
    scene.overrideMaterial = null; renderer.autoClear = false;
    const mats = people.map(m => m.material); people.forEach(m => { m.material = m.userData.depthMat; });
    camera.layers.set(PEOPLE); renderer.render(scene, camera);
    people.forEach((m, i) => { m.material = mats[i]; }); renderer.autoClear = true;
    scene.fog = fogWas; scene.background = bg; renderer.setRenderTarget(null);
    camera.layers.set(0); camera.layers.enable(PEOPLE); camera.layers.enable(AIR);
    if (lit.enabled) drawAir(); else drawMirrors();
    composer.render();
    og.drawImage(renderer.domElement, 0, 0);
    if (text) caption(text);
  }
  const setFocus = d => { dof.uniforms.focus.value = d; };
  // zoom: the camera's lens, 1 = normal, 1.5 = half again closer (shots mix a slow creep with quick punch-ins)
  const lensMM = o.fov;
  const setZoom = z => { camera.fov = 2 * Math.atan(Math.tan(lensMM / 2 * Math.PI / 180) / z) * 180 / Math.PI; camera.updateProjectionMatrix(); };
  // turn a person to face the camera where it is now (call once per shot, so nobody spins mid-shot)
  const face = m => { m.lookAt(camera.position.x, m.position.y, camera.position.z); m.userData.turned = true; };
  // redraw a person in place (a pose a frame): draw(canvas) repaints the same canvas, the picture is sent again
  // window.DEMO = {stillPeople: true} keeps everyone in their first pose (to show what acting adds)
  function redraw(m, draw) { if (globalThis.DEMO?.stillPeople && m.userData.posed) return; m.userData.posed = true; draw(m.userData.canvas); m.userData.tex.needsUpdate = true; use(m, m.userData.tex); }
  // where a place in the world lands on a person's canvas, seen from the camera
  function onCanvas(m, place) {
    m.updateMatrixWorld(true);
    const eye = m.worldToLocal(camera.position.clone()), p = m.worldToLocal(new THREE.Vector3(...place));
    p.lerp(eye, p.z / (p.z - eye.z));                                           // slide along the line of sight onto the paper
    const {width, height} = m.geometry.parameters;
    return [(p.x / width + 0.5) * 1400, (0.5 - p.y / height) * 2100];
  }
  // hands(): your own two hands, for a shot through someone's eyes; in that shot's camera() call .hold([x, y, z], [x, y, z])
  const povs = [];
  function hands(colour = INK) {
    const mat = paint({color: colour, roughness: 1}), parts = [0, 1].map(() => [add(new THREE.SphereGeometry(0.022, 24, 16), mat, [0, 0, 0]), add(new THREE.CylinderGeometry(0.008, 0.008, 1, 12), mat, [0, 0, 0])]);
    const pov = {show(on) { parts.flat().forEach(p => { p.visible = on; }); },
      hold(one, other) {
        camera.updateMatrixWorld(true);
        const across = p => camera.worldToLocal(new THREE.Vector3(...p)).x;                    // the left hand is the one on the left of the picture
        [one, other].sort((a, b) => across(a) - across(b)).forEach((place, i) => {
          const [ball, arm] = parts[i], at = new THREE.Vector3(...place), from = camera.localToWorld(new THREE.Vector3(i ? 0.28 : -0.28, -0.5, -0.1));
          ball.visible = arm.visible = true; ball.position.copy(at);
          arm.position.copy(at).lerp(from, 0.5); arm.scale.y = at.distanceTo(from);
          arm.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), from.sub(at).normalize());
        });
      }};
    pov.show(false); povs.push(pov); return pov;
  }
  // act(m, pose): redraw a person this frame with a pose on top of their looks, for example
  //   {face: 'happy'|'smirk'|'tired', blink: true, lean: deg, tilt: deg, bob: units, walk: phase, wave: deg, armL: units,
  //    reach: [x, y, z], reachL: [x, y, z]}  a hand goes to that place in the world, as this shot's camera sees it
  function act(m, pose = {}) {
    const set = Object.fromEntries(Object.entries(pose).filter(([, v]) => v !== undefined));   // a blank value keeps the look
    for (const arm of ['reach', 'reachL']) if (set[arm]) set[arm] = onCanvas(m, set[arm]);
    redraw(m, c => drawPerson({...m.userData.looks, ...set, into: c}));
  }
  // a cross-fade: the picture from shot A, then shot B over it (k: 0 = all A, 1 = all B)
  const tmp = document.createElement('canvas'); tmp.width = W; tmp.height = H; const tg = tmp.getContext('2d');
  async function renderMix(a, b, k, text) {
    if (k <= 0) { a(); return render(text); }
    if (k >= 1) { b(); return render(text); }
    a(); await render(null); tg.drawImage(out, 0, 0);
    b(); await render(null);
    og.globalAlpha = 1 - k; og.drawImage(tmp, 0, 0); og.globalAlpha = 1;
    if (text) caption(text);
  }

  // ---------- the clip: shots, cross-fades, zooms and captions ----------
  // play({seconds, fps, fade, shots, captions, world}):
  //   shots: [{from, to, camera(t, k) {...}, zoom: {start, punches: [[time, amount, over]]}, focusOn: () => [x, y, z]}]
  //     camera(t, k) places the camera and poses the people for time t (k runs 0 to 1 through the shot)
  //     every shot creeps in by 0.18 over its length; each punch adds a quick eased push-in (negative pulls back)
  //   captions: [[from, to, 'one to three words'], ...]   world(t): things that always move (signs, dust, water)
  // The last 'fade' seconds of a shot cross-fade into the next, which is already moving; fade: 0 on a shot makes a hard cut.
  function play({seconds, fps = 30, fade = 0.2, shots, captions = [], world = () => {}}) {
    const out3 = x => 1 - Math.pow(1 - x, 3);
    const run = (shot, t) => {
      const k = at(t, shot.from, shot.to);
      povs.forEach(p => p.show(false));
      shot.camera(t, k);
      const zz = shot.zoom || {};
      let z = (zz.start || 1) + (zz.creep ?? 0.18) * k;
      for (const [when, amount, over = 0.3] of zz.punches || []) z += amount * out3(at(t, when, when + over));
      if (globalThis.DEMO?.noZoom) z = zz.start || 1;          // window.DEMO = {noZoom: true}: no creep, no punch-ins (to show what the zoom adds)
      setZoom(z);
      const f = shot.focusOn ? shot.focusOn(t) : null;
      if (f) setFocus(camera.position.distanceTo(new THREE.Vector3(...f)));
      tickers.forEach(tick => tick(t));
    };
    window.FPS = fps; window.FRAMES = Math.round(fps * seconds); window.SECONDS = seconds;
    window.renderFrame = async (f = 0) => {
      const t = f / fps; passes = 0; window.FRAME_NOW = f; world(t); wetList.forEach(w => { w.u.wetTime.value = t; w.u.wetShow.value = window.WET_SHOW || 0; });
      const cap = captions.find(([a, b]) => t >= a && t < b);
      let i = shots.findIndex(s => t < s.to); if (i < 0) i = shots.length - 1;
      const shot = shots[i], next = shots[i + 1];
      const kk = next ? at(t, shot.to - (shot.fade ?? fade), shot.to) : 0;
      return renderMix(() => run(shot, t), () => next && run(next, t), kk, cap ? cap[2] : null);
    };
    document.fonts.ready.then(() => { window.READY = true; });
  }
  window.CARTOON = {scene, camera, look: o, AIR, setLight};
  return {THREE, scene, camera, renderer, dof, rnd, tex, line, brush, shade, paint, add, box, person, texture, use, dust, render, renderMix, redraw, setFocus, setZoom, face, act, hands, play, rain, wet, INK, ease, smooth, at, mix, PEOPLE, AIR};
}
