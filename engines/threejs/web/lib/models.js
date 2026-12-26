// glTF props (CC0 Poly Haven, real-world metre scale) from /assets/models/<key>/<id>.gltf
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { satBoost } from './stylize.js';

const loader = new GLTFLoader();
const cache = new Map();
export const loadedModels = [];

export function loadModel(key, spec) {
  if (cache.has(key)) return cache.get(key);
  const p = new Promise((res) => {
    loader.load(`/assets/models/${key}/${spec.id}.gltf`, (g) => {
      const root = g.scene;
      // keep only wanted top-level nodes (packs hold several variants side by side)
      if (spec.include || spec.exclude) {
        const inc = spec.include ? new RegExp(spec.include) : null, exc = spec.exclude ? new RegExp(spec.exclude) : null;
        for (const c of [...root.children]) {
          const keep = (!inc || inc.test(c.name)) && (!exc || !exc.test(c.name));
          if (!keep) root.remove(c);
        }
      }
      root.traverse(o => {
        if (!o.isMesh) return;
        o.castShadow = true; o.receiveShadow = true;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          // no translucency anywhere: blended leaves become alpha-tested cut-outs, glass becomes opaque
          if (m.transparent || m.alphaMode === 'BLEND') { m.transparent = false; m.depthWrite = true; if (m.map) m.alphaTest = 0.5; else m.opacity = 1; }
          if (m.alphaTest > 0) { m.side = THREE.DoubleSide; }
          if (m.map) m.map.anisotropy = 8;
          if (m.transmission) m.transmission = 0;
        }
      });
      // recentre: origin at the bottom centre of what was kept
      const box = new THREE.Box3().setFromObject(root);
      const c = box.getCenter(new THREE.Vector3());
      const wrap = new THREE.Group(); wrap.add(root);
      root.position.set(-c.x, -box.min.y, -c.z);
      wrap.userData.size = box.getSize(new THREE.Vector3());
      loadedModels.push({ key, id: spec.id, size: wrap.userData.size.toArray().map(v => +v.toFixed(3)) });
      res(wrap);
    }, undefined, (e) => { console.warn(`model ${key} failed: ${e?.message || e}`); res(null); });
  });
  cache.set(key, p);
  return p;
}

// place a copy: o = {pos:[x,y,z], rotY, scale, height (normalise the bbox height to metres)}
export async function place(parent, manifest, key, o = {}) {
  const spec = manifest.models[key];
  if (!spec) { console.warn('no model ' + key); return null; }
  const src = await loadModel(key, spec);
  if (!src) return null;
  const m = src.clone(true);
  let s = o.scale ?? 1;
  if (o.height) s = o.height / src.userData.size.y;
  m.scale.setScalar(s);
  if (o.scaleXYZ) m.scale.set(...o.scaleXYZ.map(v => v * s));
  m.position.set(...(o.pos || [0, 0, 0]));
  m.rotation.set(o.rotX ?? 0, o.rotY ?? 0, o.rotZ ?? 0);
  if (o.sat) {                                   // stylise the photo-scanned albedo: saturate (+ optional tint), per copy
    m.traverse(x => { if (x.isMesh) { x.material = Array.isArray(x.material) ? x.material.map(mm => satBoost(mm.clone(), o.sat, o.tint)) : satBoost(x.material.clone(), o.sat, o.tint); } });
  }
  if (o.tag) m.userData.prop = o.tag;
  parent.add(m);
  return m;
}
