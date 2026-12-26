// STIICK three.js renderer page. Driven by render.mjs through window.STIICK:
//   await STIICK.setup(shot)  -> builds the set, cast, lights, post chain; returns info (GL renderer, timings)
//   STIICK.renderFrame(f)     -> poses the frame for time f / fps and renders it synchronously (fixed timestep;
//                                no requestAnimationFrame, no clock), returns {ms}
// Look: image-based light from a CC0 Poly Haven HDRI, one neutral sun with soft PCF shadow maps, GTAO ambient
// occlusion, ACES filmic tone mapping, light bokeh DOF on close/medium shots, 4x MSAA, mild vignette.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { setAniso, inkMaterial, preToneColor, INK_SRGB } from './lib/look.js';
import { buildPorch, buildKitchen } from './lib/sets.js';
import { Character, CAST, TALK } from './lib/characters.js';
import { loadedModels } from './lib/models.js';

const S = { ready: false };
window.STIICK = S;
const log = (...a) => console.log('[stiick]', ...a);

const VignetteShader = {
  uniforms: { tDiffuse: { value: null }, strength: { value: 0.12 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float strength; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); vec2 d = (vUv - 0.5) * vec2(1.0, 1.4);
      float v = 1.0 - strength * smoothstep(0.25, 0.95, dot(d, d) * 2.0); gl_FragColor = vec4(c.rgb * v, c.a); }`,
};

const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => t * t * (3 - 2 * t);
const v3 = a => new THREE.Vector3(...a);

S.setup = async function (shot) {
  const t0 = performance.now();
  const [W, H] = shot.size || [1080, 1920];
  const look = shot.look || {};
  const manifest = await (await fetch('/assets.json')).json();
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance', stencil: false });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = look.exposure ?? 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const gl = renderer.getContext();
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  const info = {
    renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    vendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    webgl2: renderer.capabilities.isWebGL2, maxSamples: renderer.capabilities.maxSamples,
    maxTexture: renderer.capabilities.maxTextureSize, aniso: renderer.capabilities.getMaxAnisotropy(),
  };
  setAniso(info.aniso);
  log('gl', JSON.stringify(info));

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(shot.camera.fov ?? 40, W / H, 0.05, 400);

  // image-based light + sky background (CC0 HDRI)
  const hdr = await new RGBELoader().loadAsync('/assets/hdri/sky.hdr');
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromEquirectangular(hdr).texture;
  scene.environment = envTex; scene.background = hdr;
  scene.environmentIntensity = look.env?.intensity ?? 0.6;
  scene.backgroundIntensity = look.env?.background ?? 1.0;
  const er = (look.env?.rotation ?? 0) * Math.PI / 180;
  scene.environmentRotation.set(0, er, 0); scene.backgroundRotation.set(0, er, 0);
  const tEnv = performance.now();

  // one neutral sun with soft shadows
  const sunC = look.sun || {};
  const sun = new THREE.DirectionalLight(new THREE.Color(sunC.color ?? 0xffffff), sunC.intensity ?? 3.0);
  const st = v3(sunC.target || [0, 0, 0]);
  sun.position.copy(st).add(v3(sunC.dir || [-0.5, 1, 0.7]).normalize().multiplyScalar(40));
  sun.target.position.copy(st);
  sun.castShadow = true;
  const sb = sunC.box || [-10, 10, -10, 10];
  Object.assign(sun.shadow.camera, { left: sb[0], right: sb[1], bottom: sb[2], top: sb[3], near: 1, far: 90 });
  sun.shadow.mapSize.set(sunC.map ?? 2048, sunC.map ?? 2048);
  sun.shadow.bias = sunC.bias ?? -0.0003; sun.shadow.normalBias = sunC.normalBias ?? 0.025;
  scene.add(sun, sun.target);

  // set
  let set;
  if (shot.set === 'porch') set = await buildPorch(scene, manifest);
  else if (shot.set === 'kitchen') set = await buildKitchen(scene, manifest);
  else throw new Error('unknown set ' + shot.set);
  for (const p of (set.lights || [])) {
    const L = new THREE.PointLight(new THREE.Color(look.practical?.color ?? 0xfff6ec), look.practical?.intensity ?? 4, 0, 2);
    L.position.set(...p); scene.add(L);
  }
  scene.traverse(o => {                                              // practical bulbs glow
    if (o.isMesh && /globe|bulb/i.test(o.material?.name || '')) { o.material = o.material.clone(); o.material.emissive = new THREE.Color(0xfff6ec); o.material.emissiveIntensity = 3; }
  });
  const tSet = performance.now();

  // cast
  const inkCol = preToneColor(INK_SRGB, renderer.toneMappingExposure);
  const inkMat = inkMaterial(inkCol, look.ink_px ?? 3.0, new THREE.Vector2(W, H));
  const cast = {};
  for (const c of shot.cast || []) {
    const spec = { ...CAST[c.name], ...(c.spec || {}) };
    const ch = new Character(c.name, spec, {});
    ch.root.position.set(c.pos[0], c.pos.length > 2 ? c.pos[1] : 0, c.pos.length > 2 ? c.pos[2] : c.pos[1]);
    ch.root.rotation.y = (c.rotY ?? 0) * Math.PI / 180;
    scene.add(ch.root);
    ch.root.updateMatrixWorld(true);
    ch.pose(c.pose || {});
    ch.applyInk(inkMat);
    ch.base = c;
    ch.setFace({ expr: c.expr, mouth: c.mouth, gaze: c.gaze });
    cast[c.name] = ch;
  }
  const tCast = performance.now();

  // post: MSAA HDR target -> GTAO -> (bokeh DOF) -> ACES + sRGB -> vignette
  const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: Math.min(look.msaa ?? 4, info.maxSamples || 0) });
  const composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(1); composer.setSize(W, H);
  composer.addPass(new RenderPass(scene, camera));
  if ((look.ao?.intensity ?? 1) > 0) {
    const ao = new GTAOPass(scene, camera, W, H);
    ao.output = GTAOPass.OUTPUT.Default;
    ao.blendIntensity = look.ao?.intensity ?? 1.0;
    ao.updateGtaoMaterial({ radius: look.ao?.radius ?? 0.35, distanceExponent: 1.5, thickness: look.ao?.thickness ?? 1.0, scale: 1.0, samples: look.ao?.samples ?? 16 });
    ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
    composer.addPass(ao);
  }
  let bokeh = null;
  if (shot.dof) {
    bokeh = new BokehPass(scene, camera, { focus: shot.dof.focus ?? 4, aperture: shot.dof.aperture ?? 0.002, maxblur: shot.dof.maxblur ?? 0.006 });
    composer.addPass(bokeh);
  }
  composer.addPass(new OutputPass());
  const vig = new ShaderPass(VignetteShader); vig.uniforms.strength.value = look.vignette ?? 0.12; composer.addPass(vig);

  Object.assign(S, { renderer, composer, scene, camera, cast, shot, bokeh, gl, W, H });
  S.renderFrame(shot.frames?.[0] ?? 0, true);                       // compile + warm
  const tWarm = performance.now();
  info.loaded = { models: loadedModels.length, list: loadedModels };
  info.ms = { env: Math.round(tEnv - t0), set: Math.round(tSet - tEnv), cast: Math.round(tCast - tSet), warm: Math.round(tWarm - tCast), total: Math.round(tWarm - t0) };
  let tris = 0; scene.traverse(o => { if (o.isMesh && o.geometry?.index) tris += o.geometry.index.count / 3 * (o.isInstancedMesh ? o.count : 1); else if (o.isMesh) tris += (o.geometry.attributes.position.count / 3); });
  info.triangles = Math.round(tris);
  S.ready = true;
  log('setup', JSON.stringify(info.ms), 'tris', info.triangles);
  return info;
};

// deterministic per-frame state
function hash(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; }

S.renderFrame = function (f, warm = false) {
  const { shot, camera, cast, composer, gl, bokeh } = S;
  const fps = shot.fps ?? 30, t = f / fps;
  // camera: locked off, or a slow push between two framings over [t0, t1]
  const c = shot.camera;
  let pos = v3(c.pos), tgt = v3(c.target), fov = c.fov ?? 40;
  if (c.push) {
    const u = ease(Math.min(1, Math.max(0, (t - (c.push.t0 ?? 0)) / ((c.push.t1 ?? 2) - (c.push.t0 ?? 0)))));
    pos.lerp(v3(c.push.pos ?? c.pos), u); tgt.lerp(v3(c.push.target ?? c.target), u); fov = lerp(fov, c.push.fov ?? fov, u);
  }
  camera.position.copy(pos); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(tgt);
  if (bokeh && shot.dof.focusOn) {
    const ch = cast[shot.dof.focusOn];
    if (ch) { const hp = new THREE.Vector3(); ch.head.getWorldPosition(hp); bokeh.uniforms.focus.value = hp.distanceTo(camera.position); }
  }
  // mouths: open/close ~15x/s on that character's lines (shape every 2 frames), closed on narration
  for (const [name, ch] of Object.entries(cast)) {
    const line = (shot.lines || []).find(l => l.who === name && t >= l.t0 && t < l.t1);
    let mouth = ch.base.mouth;
    if (line) mouth = TALK[(Math.floor(f / 2) + (hash(name) % 7)) % TALK.length];
    const blink = (shot.blinks || []).some(b => b.who === name && f >= Math.round(b.t * fps) && f < Math.round(b.t * fps) + 4);
    ch.setFace({ expr: ch.base.expr, mouth, blink, gaze: ch.base.gaze });
  }
  const a = performance.now();
  composer.render(1 / fps);
  const px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);   // wait for the GPU (software) to finish
  return { ms: Math.round(performance.now() - a), warm };
};
