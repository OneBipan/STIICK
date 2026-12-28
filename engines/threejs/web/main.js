// STIICK three.js renderer page. Driven by render.mjs through window.STIICK:
//   await STIICK.setup(shot)  -> shot is RESOLVED by lib/world.js in node (location record + area, lighting preset with
//                                the sun from the world clock, character records); builds the area, cast, lights, post
//                                chain; returns info (GL renderer, timings). Nothing about looks or layout comes from
//                                the shot itself.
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
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { setAniso, inkMaterial, preToneColor, INK_SRGB } from './lib/look.js';
import { tex as KT } from './lib/stylize.js';
import { LOOK as CHAR_LOOK } from './lib/characters.js';
import { buildArea } from './lib/location.js';
import { Character, TALK } from './lib/characters.js';
import { loadedModels } from './lib/models.js';
import { fingerprintCharacter, fingerprintItems } from './lib/fingerprint.js';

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

// colour grade in display space (after tone mapping + sRGB): saturation around Rec.709 luma, then contrast about mid grey
const GradeShader = {
  uniforms: { tDiffuse: { value: null }, sat: { value: 1.0 }, contrast: { value: 1.0 }, lift: { value: 0.0 }, white: { value: 1.0 }, knee: { value: 1.0 }, xmax: { value: 1.0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
  // white < 1: soft highlight shoulder per channel (C1 at the knee, flat at the brightest possible input), so no
  // surface clips to pure white (faces, window frames, curtains, lamp glare); knee = 2 * white - xmax
  fragmentShader: `uniform sampler2D tDiffuse; uniform float sat, contrast, lift, white, knee, xmax; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); float l = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
      vec3 x = mix(vec3(l), c.rgb, sat); x = (x - 0.5) * contrast + 0.5 + lift;
      if (white < 0.999) { vec3 t = clamp((x - knee) / max(xmax - knee, 1e-4), 0.0, 1.0); vec3 sh = knee + (white - knee) * (1.0 - (1.0 - t) * (1.0 - t)); x = mix(x, sh, step(knee, x)); }
      gl_FragColor = vec4(clamp(x, 0.0, 1.0), c.a); }`,
};
// inverse of the grade on one sRGB colour (so the ink lands on #2A0F66 after the grade)
function ungrade(hex, g) {
  let c = [(hex >> 16) & 255, (hex >> 8) & 255, hex & 255].map(v => v / 255);
  c = c.map(v => (v - 0.5 - (g.lift ?? 0)) / (g.contrast ?? 1) + 0.5);
  const l = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  c = c.map(v => Math.min(1, Math.max(0, l + (v - l) / (g.sat ?? 1))));
  return (Math.round(c[0] * 255) << 16) | (Math.round(c[1] * 255) << 8) | Math.round(c[2] * 255);
}

// visible-prop census: every object tagged userData.prop whose sample points project into the frame and are not hidden
function countProps(scene, camera) {
  scene.updateMatrixWorld(true); camera.updateMatrixWorld(true);
  const occ = []; scene.traverse(o => { if (o.isMesh && !o.userData.isHull && !o.userData.noOcclude && o.visible) occ.push(o); });
  const tagged = []; scene.traverse(o => { if (o.userData?.prop) tagged.push(o); });
  const rc = new THREE.Raycaster(); const box = new THREE.Box3(); const ctr = new THREE.Vector3(); const p = new THREE.Vector3(); const ndc = new THREE.Vector3();
  const seen = {}; let n = 0;
  const owns = (hit, o) => { for (let x = hit; x; x = x.parent) if (x === o) return true; return false; };
  for (const o of tagged) {
    box.setFromObject(o); if (box.isEmpty()) continue; box.getCenter(ctr);
    const pts = [ctr.clone()];
    for (let i = 0; i < 8; i++) pts.push(new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).lerp(ctr, 0.35));
    let vis = false;
    for (const q of pts) {
      ndc.copy(q).project(camera); if (Math.abs(ndc.x) > 1 || Math.abs(ndc.y) > 1 || ndc.z > 1 || ndc.z < -1) continue;
      const d = q.distanceTo(camera.position); rc.set(camera.position, p.copy(q).sub(camera.position).normalize()); rc.far = d + 0.05;
      const hits = rc.intersectObjects(occ, false);
      if (!hits.length || owns(hits[0].object, o) || hits[0].distance > d - 0.03) { vis = true; break; }
    }
    if (vis) { n++; seen[o.userData.prop] = (seen[o.userData.prop] || 0) + 1; }
  }
  return { visible: n, byKind: seen, tagged: tagged.length };
}

const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => t * t * (3 - 2 * t);
const v3 = a => new THREE.Vector3(...a);

S.setup = async function (shot) {
  const t0 = performance.now();
  const [W, H] = shot.size || [1080, 1920];
  const look = shot.lighting || {};
  const manifest = await (await fetch('/assets.json')).json();
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance', stencil: false });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = look.tone === 'aces' ? THREE.ACESFilmicToneMapping : THREE.NeutralToneMapping; renderer.toneMappingExposure = look.exposure ?? 1.0;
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
  scene.environment = envTex; scene.background = look.sky ? KT.sky(...look.sky) : hdr;
  if (look.fog) scene.fog = new THREE.Fog(new THREE.Color(look.fog.color ?? '#bcdcf2'), look.fog.near ?? 30, look.fog.far ?? 260);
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
  if (look.rim) {                                                    // cool back light (no shadows) for rim / separation
    const rim = new THREE.DirectionalLight(new THREE.Color(look.rim.color ?? 0xeaf2ff), look.rim.intensity ?? 1.0);
    rim.position.copy(st).add(v3(look.rim.dir || [0.4, 0.6, -1]).normalize().multiplyScalar(40)); rim.target.position.copy(st); scene.add(rim, rim.target);
  }
  if (look.fill) {                                                   // soft key-side fill / bounce from behind the camera (no shadows)
    const fl = new THREE.DirectionalLight(new THREE.Color(look.fill.color ?? 0xfff3e6), look.fill.intensity ?? 0.8);
    const cp = v3(shot.camera.pos), ct = v3(shot.camera.target);
    fl.position.copy(cp).add(cp.clone().sub(ct).normalize().multiplyScalar(10)).add(v3(look.fill.offset || [1.5, 3, 0])); fl.target.position.copy(ct); scene.add(fl, fl.target);
  }
  if (look.hemi) scene.add(new THREE.HemisphereLight(new THREE.Color(look.hemi.sky ?? '#dfeeff'), new THREE.Color(look.hemi.ground ?? '#e8c9a0'), look.hemi.intensity ?? 0.4));

  // set: the location's area, built from world/locations/<id>.json
  const set = await buildArea(scene, manifest, shot.location, shot.area);
  info.built = set.built; info.sun = shot.sun;
  for (const p of (set.lights || [])) {
    const L = new THREE.PointLight(new THREE.Color(look.practical?.color ?? 0xfff6ec), look.practical?.intensity ?? 4, 0, 2);
    L.position.set(...p); scene.add(L);
  }
  scene.traverse(o => {                                              // practical bulbs glow
    if (o.isMesh && /globe|bulb/i.test(o.material?.name || '')) { o.material = o.material.clone(); o.material.emissive = new THREE.Color(0xfff6ec); o.material.emissiveIntensity = 3; }
  });
  const tSet = performance.now();

  // cast
  // cast: every character from its world/characters record (spec resolved by world.js); outline colour + width per character
  const inkMats = {};
  const inkFor = (o) => { const key = (o.color || '#2A0F66') + '|' + (o.px ?? 8); if (!inkMats[key]) { const hex = parseInt((o.color || '#2A0F66').slice(1), 16); const inkCol = preToneColor(ungrade(hex, look.grade || {}), renderer.toneMappingExposure, renderer.toneMapping === THREE.NeutralToneMapping ? 'neutral' : 'aces'); inkMats[key] = inkMaterial(inkCol, o.px ?? 8, new THREE.Vector2(W, H)); } return inkMats[key]; };
  const cast = {};
  for (const c of shot.cast || []) {
    const spec = c.spec;
    const ch = new Character(c.id, spec, {});
    ch.root.position.set(c.pos[0], c.pos.length > 2 ? c.pos[1] : 0, c.pos.length > 2 ? c.pos[2] : c.pos[1]);
    ch.root.rotation.y = (c.rotY ?? 0) * Math.PI / 180;
    scene.add(ch.root);
    ch.root.updateMatrixWorld(true);
    const pose = JSON.parse(JSON.stringify(c.pose || {}));
    ch.upper.rotation.set(pose.lean ?? 0, pose.twist ?? 0, pose.tilt ?? 0); ch.root.updateMatrixWorld(true);
    for (const k of ['armR', 'armL', 'legR', 'legL']) {            // world-space targets (handW / poleW / footW) -> character frame
      const a = pose[k]; if (!a) continue;                          // arm targets live in the (leaning) upper-body frame
      const toLocal = k.startsWith('arm') ? (w => ch.upper.worldToLocal(v3(w)).add(new THREE.Vector3(0, ch.rig.hipY, 0))) : (w => ch.root.worldToLocal(v3(w)));
      for (const [w, l] of [['handW', 'hand'], ['poleW', 'pole'], ['footW', 'foot']]) if (a[w]) { a[l] = toLocal(a[w]).toArray(); }
    }
    ch.pose(pose);
    ch.applyInk(inkFor(spec.outline || {}));
    ch.base = c;
    ch.setFace({ expr: c.expr, mouth: c.mouth, gaze: c.gaze });
    cast[c.id] = ch;
  }
  const tCast = performance.now();

  // post: MSAA HDR target -> GTAO -> (bokeh DOF) -> ACES + sRGB -> vignette
  const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: Math.min(look.msaa ?? 4, info.maxSamples || 0) });
  const composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(1); composer.setSize(W, H);
  composer.addPass(new RenderPass(scene, camera));
  if ((look.ao?.intensity ?? 1) > 0) {
    const aoScale = look.ao?.scale ?? 0.5;                          // AO at half resolution (cost), upsampled by the pass
    const ao = new GTAOPass(scene, camera, Math.round(W * aoScale), Math.round(H * aoScale));
    ao.output = GTAOPass.OUTPUT.Default;
    ao.blendIntensity = look.ao?.intensity ?? 1.0;
    ao.updateGtaoMaterial({ radius: look.ao?.radius ?? 0.35, distanceExponent: look.ao?.exponent ?? 1.5, thickness: look.ao?.thickness ?? 1.0, scale: 1.0, samples: look.ao?.samples ?? 16 });
    ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
    composer.addPass(ao);
    if (aoScale !== 1) ao.setSize(Math.round(W * aoScale), Math.round(H * aoScale));   // addPass resets the size
  }
  let bokeh = null;
  if (shot.dof) {
    bokeh = new BokehPass(scene, camera, { focus: shot.dof.focus ?? 4, aperture: shot.dof.aperture ?? 0.002, maxblur: shot.dof.maxblur ?? 0.006 });
    // separate strengths in front of / behind the focus plane: foreground props go soft, the set behind stays readable
    const bg = (shot.dof.bgScale ?? 1).toFixed(4), bgMax = (shot.dof.bgMax ?? shot.dof.maxblur ?? 0.006).toFixed(5);
    const fs = bokeh.materialBokeh.fragmentShader;
    const line = 'vec2 dofblur = vec2 ( clamp( factor * aperture, -maxblur, maxblur ) );';
    if (fs.includes(line)) { bokeh.materialBokeh.fragmentShader = fs.replace(line, `float fb = factor > 0.0 ? clamp(factor * aperture, 0.0, maxblur) : -min(-factor * aperture * ${bg}, ${bgMax}); vec2 dofblur = vec2(fb);`); bokeh.materialBokeh.needsUpdate = true; }
    else log('bokeh shader patch not applied');
    composer.addPass(bokeh);
  }
  if (look.bloom) composer.addPass(new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), look.bloom.strength ?? 0.25, look.bloom.radius ?? 0.5, look.bloom.threshold ?? 0.95));
  composer.addPass(new OutputPass());
  if (look.grade) { const gp = new ShaderPass(GradeShader); gp.uniforms.sat.value = look.grade.sat ?? 1; gp.uniforms.contrast.value = look.grade.contrast ?? 1; gp.uniforms.lift.value = look.grade.lift ?? 0;
    const wh = look.grade.white ?? 1, xm = 0.5 + 0.5 * (look.grade.contrast ?? 1) + (look.grade.lift ?? 0); gp.uniforms.white.value = wh; gp.uniforms.xmax.value = xm; gp.uniforms.knee.value = Math.min(wh, 2 * wh - xm); composer.addPass(gp); }
  const vig = new ShaderPass(VignetteShader); vig.uniforms.strength.value = look.vignette ?? 0.12; composer.addPass(vig);

  const charKey = look.char_key ? v3(look.char_key).normalize() : sun.position.clone().sub(sun.target.position).normalize();   // key light the head shading follows
  Object.assign(S, { renderer, composer, scene, camera, cast, shot, bokeh, gl, W, H, charKey });
  S.renderFrame(shot.frames?.[0] ?? 0, true);                       // compile + warm
  // metered exposure (lighting preset "meter"): like a camera operator setting the iris once per shot, the exposure is
  // nudged so the shot's frame `meter.frame` (default 0: the same for every shard of a shot) averages `target` luma,
  // within +-max_stops of the preset exposure. Measured once at setup and then FIXED for the whole shot (no pumping).
  if (look.meter) {
    const m = look.meter, target = m.target ?? 145, maxSt = m.max_stops ?? 0.5, str = m.strength ?? 1, e0 = renderer.toneMappingExposure;
    const buf = new Uint8Array(W * H * 4);
    const meter = () => { renderer.setRenderTarget(null); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf); let s = 0, n = 0; for (let i = 0; i < buf.length; i += 16) { s += 0.2126 * buf[i] + 0.7152 * buf[i + 1] + 0.0722 * buf[i + 2]; n++; } return s / n; };
    const setExp = (e) => { renderer.toneMappingExposure = e; for (const [key, mat] of Object.entries(inkMats)) { const hex = parseInt(key.split('|')[0].slice(1), 16); mat.uniforms.inkColor.value = preToneColor(ungrade(hex, look.grade || {}), e, renderer.toneMapping === THREE.NeutralToneMapping ? 'neutral' : 'aces'); } };
    const mf = m.frame ?? 0; if (mf !== (shot.frames?.[0] ?? 0)) S.renderFrame(mf, true);
    let L = meter(); const hist = [{ exposure: +e0.toFixed(4), luma: +L.toFixed(1) }];
    for (let it = 0; it < (m.iterations ?? 2) && Math.abs(L - target) > (m.tolerance ?? 1.5); it++) {
      let e = renderer.toneMappingExposure * Math.pow(target / L, 2.0 * str);           // display luma ~ exposure^0.5 here
      e = Math.min(e0 * 2 ** maxSt, Math.max(e0 * 2 ** -maxSt, e)); if (Math.abs(e - renderer.toneMappingExposure) < 1e-4) break;
      setExp(e); S.renderFrame(mf, true); L = meter(); hist.push({ exposure: +e.toFixed(4), luma: +L.toFixed(1) });
    }
    info.meter = { target, preset_exposure: e0, exposure: +renderer.toneMappingExposure.toFixed(4), stops: +Math.log2(renderer.toneMappingExposure / e0).toFixed(3), steps: hist };
    log('meter', JSON.stringify(info.meter));
    if (mf !== (shot.frames?.[0] ?? 0)) S.renderFrame(shot.frames?.[0] ?? 0, true);
  }
  const tWarm = performance.now();
  info.loaded = { models: loadedModels.length, list: loadedModels };
  info.ms = { env: Math.round(tEnv - t0), set: Math.round(tSet - tEnv), cast: Math.round(tCast - tSet), warm: Math.round(tWarm - tCast), total: Math.round(tWarm - t0) };
  let tris = 0; scene.traverse(o => { if (o.isMesh && o.geometry?.index) tris += o.geometry.index.count / 3 * (o.isInstancedMesh ? o.count : 1); else if (o.isMesh) tris += (o.geometry.attributes.position.count / 3); });
  info.triangles = Math.round(tris);
  if (shot.countProps !== false) { const tc = performance.now(); info.props = countProps(scene, camera); info.props.ms = Math.round(performance.now() - tc); log('props', JSON.stringify(info.props)); }
  // continuity: fingerprints of what this shot actually built (compared with world/fingerprints.lock.json in CI)
  info.fingerprints = { characters: Object.fromEntries(Object.entries(cast).map(([id, ch]) => [id, fingerprintCharacter(ch)])), items: fingerprintItems(set.root) };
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
  camera.updateMatrixWorld(true); CHAR_LOOK.keyView.value.copy(S.charKey).transformDirection(camera.matrixWorldInverse);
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
