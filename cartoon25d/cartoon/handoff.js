// The Blender light: hand every picture to Blender, and take Blender's light back.
// Loaded by make.mjs only when asked (--handoff or --lit); a normal cartoon never needs it.
import * as THREE from 'three';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {EXRLoader} from 'three/addons/loaders/EXRLoader.js';

const C = () => window.CARTOON;
const put = (name, body) => fetch('/save/' + name, {method: 'PUT', body}).then(r => { if (!r.ok) throw new Error('could not save ' + name); });

// Everything Blender can light becomes a plain standard material; rain, dust and painted contact shadows stay behind.
async function handOver(name) {
  const {scene, camera, look, AIR} = C();
  const undo = [], lights = [], solid = new Map();
  scene.updateMatrixWorld(true); camera.updateMatrixWorld(true);
  scene.traverse(o => {
    const own = o.userData; o.userData = {}; undo.push(() => { o.userData = own; });   // notes for the browser only, and different every run
    const at = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);
    if (o.isLight && o.visible) {
      const l = {type: o.type, colour: o.color.toArray(), intensity: o.intensity, at: at.toArray()};
      if (o.isPointLight) l.decay = o.decay;
      if (o.isHemisphereLight) l.ground = o.groundColor.toArray();
      if (o.isDirectionalLight) l.to = new THREE.Vector3().setFromMatrixPosition(o.target.matrixWorld).toArray();
      lights.push(l);
    }
    if (!(o.isMesh || o.isPoints || o.isLine)) return;
    const m = o.material;
    if (!o.isMesh || o.layers.mask === (1 << AIR) || (m.transparent && !m.depthWrite)) { if (o.visible) { o.visible = false; undo.push(() => { o.visible = true; }); } return; }
    if (!m.isMeshStandardMaterial) {
      if (!solid.has(m)) {
        const strength = m.isMeshBasicMaterial ? Math.max(m.color.r, m.color.g, m.color.b, 1e-4) : m.emissiveIntensity ?? 0;
        solid.set(m, m.isMeshBasicMaterial
          ? new THREE.MeshStandardMaterial({color: 0x000000, emissive: m.color.clone().multiplyScalar(1 / strength), emissiveMap: m.map, emissiveIntensity: strength, roughness: 1, side: m.side})
          : new THREE.MeshStandardMaterial({color: m.color, map: m.map, emissive: m.emissive, emissiveMap: m.emissiveMap, emissiveIntensity: strength, alphaTest: m.alphaTest, roughness: 1, metalness: 0, side: m.side}));
      }
      o.material = solid.get(m); undo.push(() => { o.material = m; });
    }
  });
  const glb = await new GLTFExporter().parseAsync(scene, {binary: true, onlyVisible: true, maxTextureSize: 2048});
  undo.forEach(f => f());
  await put(name + '.glb', glb);
  await put(name + '.json', JSON.stringify({width: look.W, height: look.H, fov: camera.fov, matrix: camera.matrixWorld.toArray(), sky: new THREE.Color(look.bg).toArray(), lights}));
}

// Blender's picture (straight light values, no look applied) takes the place of the browser's own light.
let last = null;
async function useLight(name) {
  const t = await new EXRLoader().loadAsync('/lit/' + name + '.exr');
  t.minFilter = t.magFilter = THREE.LinearFilter; t.generateMipmaps = false; t.needsUpdate = true;
  C().setLight(t); last?.dispose(); last = t;
}

// make.mjs switches one of these on; look.js calls it for every picture it draws (two for a frame inside a cross-fade)
export function start(job) {
  const work = {handoff: handOver, lit: useLight}[job];
  window.PASS = (frame, pass) => work(String(frame).padStart(4, '0') + '-' + pass);
}
