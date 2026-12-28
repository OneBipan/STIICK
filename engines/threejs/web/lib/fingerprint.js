// Continuity fingerprints: a content hash of what a character or a location item BUILDS (geometry buffers, local
// transforms, material parameters), so "same id" can be checked to mean "same model" between runs and between the
// node checker and the browser renderer. Works in node and in the browser (no crypto API: 64-bit FNV-1a over quantised
// numbers, which is plenty for change detection). Canvas texture pixels are not hashed (the node checker has no canvas);
// the data record hash covers every texture parameter instead.
//  - characters: everything except the pose-driven limbs (arms/legs/gloves are re-solved per pose) and the ink hulls;
//    group rotations (lean, head turn) are ignored, so a posed character in a shot hashes like the rest-pose build.
//  - location items: each item in its own frame + its placement; lighting-only changes (self-lit window views, shadow
//    flags) are ignored, so the back yard seen through the kitchen window hashes like the same items outdoors.

const Q = 1e4;
class H {
  constructor() { this.a = 0xcbf29ce4 >>> 0; this.b = 0x84222325 >>> 0; }
  byte(x) { // 64-bit FNV-1a split into two 32-bit lanes (prime 0x100000001b3)
    this.b ^= x & 255;
    const lo = this.b, hi = this.a;
    const pl = 0x1b3, ph = 0x100;
    const l1 = Math.imul(lo, pl) >>> 0;
    const carry = Math.floor(((lo >>> 0) * pl) / 4294967296);
    const h1 = (Math.imul(hi, pl) + Math.imul(lo, ph) + carry) >>> 0;
    this.b = l1; this.a = h1;
  }
  int(v) { v = v | 0; this.byte(v); this.byte(v >> 8); this.byte(v >> 16); this.byte(v >> 24); }
  num(v) { if (!Number.isFinite(v)) { this.int(0x7fffffff); return; } this.int(Math.round(v * Q)); }
  str(s) { s = String(s); this.int(s.length); for (let i = 0; i < s.length; i++) this.int(s.charCodeAt(i)); }
  arr(a, q = Q) { this.int(a.length); for (let i = 0; i < a.length; i++) { const v = a[i]; this.int(Number.isFinite(v) ? Math.round(v * q) : 0x7fffffff); } }
  hex() { return (this.a >>> 0).toString(16).padStart(8, '0') + (this.b >>> 0).toString(16).padStart(8, '0'); }
}

function hashMaterial(h, m) {
  if (Array.isArray(m)) { h.int(m.length); for (const x of m) hashMaterial(h, x); return; }
  if (!m) { h.str('nomat'); return; }
  h.str(m.type);
  for (const k of ['color', 'emissive']) if (m[k]) { h.num(m[k].r); h.num(m[k].g); h.num(m[k].b); }
  for (const k of ['roughness', 'metalness', 'emissiveIntensity', 'opacity', 'alphaTest', 'side', 'envMapIntensity', 'clearcoat']) if (m[k] !== undefined) h.num(+m[k]);
  h.int(m.vertexColors ? 1 : 0); h.int(m.transparent ? 1 : 0);
  if (m.map) { h.str('map'); h.num(m.map.repeat?.x ?? 1); h.num(m.map.repeat?.y ?? 1); h.num(m.map.rotation ?? 0); }
  const u = m.userData || {};
  for (const k of ['uvScale', 'rot', 'satBoost']) if (u[k] !== undefined) h.str(k + ':' + JSON.stringify(u[k]));
  if (u.toon) h.str('toon:' + JSON.stringify(u.toon));
}
function hashGeometry(h, g) {
  if (!g) { h.str('nogeo'); return; }
  const names = Object.keys(g.attributes).sort();
  for (const n of names) { h.str(n); h.arr(g.attributes[n].array); }
  if (g.index) { h.str('index'); h.arr(g.index.array, 1); }
}
function hashObject(h, o, opts, isRoot) {
  if (o.userData?.isHull) return;
  if (opts.skip && opts.skip(o)) return;
  h.str(o.type);
  // local transform: root placement included only when asked; rotations of pose groups ignored for characters
  if (!isRoot || opts.includeRootPlacement) {
    h.num(o.position.x); h.num(o.position.y); h.num(o.position.z);
    if (!(opts.ignoreGroupRotation && !o.isMesh)) { h.num(o.quaternion.x); h.num(o.quaternion.y); h.num(o.quaternion.z); h.num(o.quaternion.w); }
    h.num(o.scale.x); h.num(o.scale.y); h.num(o.scale.z);
  }
  if (o.isMesh) {
    hashGeometry(h, o.geometry); hashMaterial(h, o.material);
    if (o.isInstancedMesh) { h.int(o.count); h.arr(o.instanceMatrix.array.subarray(0, o.count * 16)); if (o.instanceColor) h.arr(o.instanceColor.array.subarray(0, o.count * 3)); }
  }
  if (o.userData?.fpModel) { h.str('model:' + o.userData.fpModel); return; }   // CC0 glTF asset: pinned by its manifest id (node cannot load it)
  const kids = o.children.filter(c => !c.userData?.isHull);
  h.int(kids.length);
  for (const c of kids) hashObject(h, c, opts, false);
}

export function fingerprintCharacter(ch) {
  const h = new H();
  hashObject(h, ch.root, { skip: o => o === ch.limbs, ignoreGroupRotation: true }, true);
  return h.hex();
}
export function fingerprintObject(o, includeRootPlacement = true) {
  const h = new H(); hashObject(h, o, { includeRootPlacement }, true); return h.hex();
}
// every placed item under a root (userData.itemId) -> hash
export function fingerprintItems(root) {
  const out = {};
  root.traverse(o => { if (o.userData?.itemId && !out[o.userData.itemId]) out[o.userData.itemId] = fingerprintObject(o, true); });
  return out;
}
// canonical JSON (sorted keys) + hash, for data records
export function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).sort().map(k => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  return JSON.stringify(v);
}
export function hashString(s) { const h = new H(); h.str(s); return h.hex(); }
