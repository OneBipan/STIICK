// Sets, built in code with CC0 PBR textures and CC0 glTF props: an American front porch / yard and an American
// kitchen. Both keep their roofs and ceilings. Units: metres, +Y up. Houses face +Z (towards the street).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { pbr, paint, box, worldUV } from './look.js';
import { place } from './models.js';

const RB = { RoundedBoxGeometry };
const rbox = (mat, w, h, d, x, y, z, r = 0.01, o = {}) => box(mat, w, h, d, x, y, z, { ...o, round: r, ...RB });
// box by min/max corners
const bb = (mat, x0, x1, y0, y1, z0, z1, o = {}) => box(mat, x1 - x0, y1 - y0, z1 - z0, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, o);

function glass() {
  return new THREE.MeshPhysicalMaterial({ color: 0x1b222b, roughness: 0.04, metalness: 0.0, reflectivity: 0.6, envMapIntensity: 1.3, clearcoat: 1, clearcoatRoughness: 0.02 });
}

// a double-hung window with white trim, muntins, sill and (optionally) shutters, on a wall facing +Z at z = zf
function windowZ(g, M, x, y0, w, h, zf, o = {}) {
  const t = 0.09;
  g.add(bb(M.glass, x - w / 2, x + w / 2, y0, y0 + h, zf - 0.01, zf + 0.012, { cast: false }));
  g.add(bb(M.trim, x - w / 2 - t, x - w / 2, y0 - 0.02, y0 + h + t, zf, zf + 0.06));
  g.add(bb(M.trim, x + w / 2, x + w / 2 + t, y0 - 0.02, y0 + h + t, zf, zf + 0.06));
  g.add(bb(M.trim, x - w / 2 - t - 0.04, x + w / 2 + t + 0.04, y0 + h, y0 + h + t + 0.02, zf, zf + 0.08));
  g.add(bb(M.trim, x - w / 2 - t - 0.06, x + w / 2 + t + 0.06, y0 - 0.06, y0, zf, zf + 0.12));
  // sashes: meeting rail + muntin grid (6 over 6)
  const m = 0.022;
  g.add(bb(M.trim, x - w / 2, x + w / 2, y0 + h / 2 - 0.025, y0 + h / 2 + 0.025, zf, zf + 0.04));
  for (const fx of [-1 / 6, 1 / 6]) g.add(bb(M.trim, x + fx * w - m / 2, x + fx * w + m / 2, y0, y0 + h, zf, zf + 0.03, { cast: false }));
  for (const fy of [0.25, 0.75]) g.add(bb(M.trim, x - w / 2, x + w / 2, y0 + fy * h - m / 2, y0 + fy * h + m / 2, zf, zf + 0.03, { cast: false }));
  if (o.shutters) {
    for (const s of [-1, 1]) {
      const cx = x + s * (w / 2 + t + 0.05 + w * 0.23);
      g.add(rbox(M.shutter, w * 0.44, h + 0.06, 0.035, cx, y0 + h / 2, zf + 0.02, 0.008));
      for (let i = 0; i < 2; i++) g.add(rbox(M.shutter, w * 0.32, h * 0.38, 0.02, cx, y0 + h * (0.27 + i * 0.47), zf + 0.045, 0.006));
    }
  }
}

// ============================== EXTERIOR: house, porch, lawn, street ==============================
export async function buildPorch(scene, manifest) {
  const g = new THREE.Group(); scene.add(g);
  const M = {
    siding: await pbr('siding', { tint: 0xb9cad8, scale: 2.0 }),
    roof: await pbr('roof', { tint: 0x8a8d94, scale: 1.6, rot: 0 }),
    lawn: await pbr('lawn', { tint: 0xc4e08e, scale: 2.5 }),
    deck: await pbr('deck', { tint: 0x9a9a9a, scale: 1.4 }),
    pave: await pbr('pavement', { tint: 0xe2ddd5, scale: 1.5 }),
    asphalt: await pbr('asphalt', { tint: 0x8a8a8a, scale: 3.0 }),
    conc: await pbr('concrete', { tint: 0xd8d4cc, scale: 1.2 }),
    brick: await pbr('brick', { scale: 1.2 }),
    trim: paint(0xf3f1ec, 0.5),
    door: paint(0x8c1f28, 0.35),
    shutter: paint(0x27384c, 0.55),
    haint: paint(0xb9dde0, 0.7),
    mulch: paint(0x3d2a1e, 1.0),
    black: paint(0x17181b, 0.4, { metal: 0.6 }),
    brass: paint(0xc9a24a, 0.25, { metal: 1 }),
    glass: glass(),
  };
  // ground
  g.add(bb(M.lawn, -40, 40, -0.2, 0, -30, 12.4, { cast: false }));
  g.add(bb(M.lawn, -40, 40, -0.2, 0, 12.4, 13.4, { cast: false }));
  g.add(bb(M.pave, -40, 40, -0.2, 0.035, 11.2, 12.4, { cast: false }));
  g.add(bb(M.conc, -40, 40, -0.2, 0.05, 13.4, 13.56, { cast: false }));           // curb
  g.add(bb(M.asphalt, -40, 40, -0.3, -0.1, 13.56, 30, { cast: false }));
  g.add(bb(M.pave, -0.65, 0.65, -0.2, 0.025, 3.4, 11.2, { cast: false }));         // front walk
  g.add(bb(M.pave, 6.2, 9.2, -0.2, 0.03, -2, 13.4, { cast: false }));             // driveway

  // house shell
  const W = 5.6, D = 8.5, H0 = 0.55, H1 = 5.75;
  g.add(bb(M.conc, -W, W, 0, H0, -D, 0));                                          // foundation
  g.add(bb(M.siding, -W, W, H0, H1, -D, 0));
  for (const sx of [-1, 1]) g.add(bb(M.trim, sx * W - 0.08, sx * W + 0.08, H0, H1, -0.08, 0.06));   // corner boards
  g.add(bb(M.trim, -W - 0.05, W + 0.05, H1 - 0.22, H1, -0.05, 0.07));             // frieze
  // gable roof (ridge along X at z = -D/2), 35 degree pitch, overhangs
  const pitch = 35 * Math.PI / 180, oh = 0.5, run = D / 2 + oh, len = run / Math.cos(pitch);
  const ridgeY = H1 + (D / 2) * Math.tan(pitch) + 0.12;
  for (const s of [1, -1]) {
    const slab = box(M.roof, 2 * W + 0.8, 0.12, len, 0, 0, 0);
    slab.rotation.x = s * pitch;
    const zc = -D / 2 + s * run / 2, yc = ridgeY - (run / 2) * Math.tan(pitch);
    slab.position.set(0, yc, zc); g.add(slab);
    const fascia = bb(M.trim, -W - 0.42, W + 0.42, 0, 0.2, 0, 0.05);
    fascia.position.set(0, ridgeY - run * Math.tan(pitch) - 0.12, -D / 2 + s * (run + 0.02)); g.add(fascia);
  }
  for (const sx of [-1, 1]) {                                                      // gable triangles
    const sh = new THREE.Shape(); sh.moveTo(-D / 2, 0); sh.lineTo(D / 2, 0); sh.lineTo(0, ridgeY - H1 - 0.1); sh.closePath();
    const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.1, bevelEnabled: false });
    geo.rotateY(Math.PI / 2); geo.translate(sx * W - 0.05, H1, -D / 2);
    worldUV(geo, 2.0);
    const m = new THREE.Mesh(geo, M.siding); m.castShadow = m.receiveShadow = true; g.add(m);
  }
  g.add(bb(M.brick, 3.4, 4.3, 4.0, ridgeY + 1.0, -6.2, -5.4));                      // chimney
  g.add(bb(M.conc, 3.33, 4.37, ridgeY + 1.0, ridgeY + 1.12, -6.27, -5.33));

  // windows: 3 up, 2 down; front door with transom
  for (const x of [-3.5, 0, 3.5]) windowZ(g, M, x, 3.75, 0.95, 1.4, 0.0, { shutters: true });
  for (const x of [-3.5, 3.5]) windowZ(g, M, x, 1.15, 1.0, 1.55, 0.0, { shutters: true });
  const dW = 0.98, dH = 2.1;
  g.add(bb(M.door, -dW / 2, dW / 2, H0, H0 + dH, -0.02, 0.05));
  for (const [px, py, ph] of [[-0.2, 0.3, 0.55], [0.2, 0.3, 0.55], [-0.2, 1.05, 0.85], [0.2, 1.05, 0.85]])
    g.add(rbox(M.door, 0.3, ph, 0.03, px, H0 + py + ph / 2, 0.06, 0.008));
  g.add(bb(M.trim, -dW / 2 - 0.13, -dW / 2, H0, H0 + dH + 0.12, 0, 0.07));
  g.add(bb(M.trim, dW / 2, dW / 2 + 0.13, H0, H0 + dH + 0.12, 0, 0.07));
  g.add(bb(M.trim, -dW / 2 - 0.2, dW / 2 + 0.2, H0 + dH + 0.42, H0 + dH + 0.56, 0, 0.09));
  g.add(bb(M.glass, -dW / 2, dW / 2, H0 + dH + 0.12, H0 + dH + 0.42, -0.01, 0.01, { cast: false }));   // transom
  g.add(bb(M.trim, -dW / 2, dW / 2, H0 + dH, H0 + dH + 0.12, 0, 0.07));
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.03, 16, 12), M.brass); knob.position.set(0.36, H0 + 1.0, 0.1); knob.castShadow = true; g.add(knob);
  g.add(rbox(M.brass, 0.05, 0.2, 0.015, 0.36, H0 + 1.02, 0.055, 0.005));
  // porch lantern + house number
  const lan = new THREE.Group(); lan.position.set(0.82, H0 + 1.75, 0.1);
  lan.add(rbox(M.black, 0.16, 0.3, 0.16, 0, 0, 0.04, 0.01));
  lan.add(bb(paint(0xfff3dc, 0.3, { extra: { emissive: new THREE.Color(0xfff3dc), emissiveIntensity: 0.8 } }), -0.06, 0.06, -0.11, 0.11, 0.115, 0.125, { cast: false }));
  g.add(lan);
  g.add(rbox(M.black, 0.32, 0.12, 0.02, -0.85, H0 + 1.85, 0.02, 0.01));

  // porch: deck, haint-blue ceiling, columns, beam, railings, steps
  const PX = 3.9, PZ = 2.65, PY = H0;
  g.add(bb(M.deck, -PX, PX, PY - 0.08, PY, 0, PZ));
  g.add(bb(M.trim, -PX - 0.03, PX + 0.03, 0.05, PY - 0.06, PZ - 0.04, PZ + 0.02));   // skirt
  for (const sx of [-1, 1]) g.add(bb(M.trim, sx * PX - 0.03, sx * PX + 0.03, 0.05, PY - 0.06, 0, PZ));
  const roofBack = 3.45, roofFront = 3.05;
  const pr = box(M.roof, 2 * PX + 0.5, 0.1, Math.hypot(PZ + 0.4, roofBack - roofFront), 0, 0, 0);
  pr.rotation.x = Math.atan2(roofBack - roofFront, PZ + 0.4); pr.position.set(0, (roofBack + roofFront) / 2 + 0.12, (PZ + 0.4) / 2 - 0.05); g.add(pr);
  const ceil = bb(M.haint, -PX, PX, 0, 0.03, 0, PZ); ceil.position.y = roofFront - 0.05; g.add(ceil);
  g.add(bb(M.trim, -PX - 0.1, PX + 0.1, roofFront - 0.22, roofFront + 0.02, PZ - 0.15, PZ + 0.1));   // beam
  const colX = [-PX + 0.12, -1.25, 1.25, PX - 0.12];
  for (const x of colX) {
    g.add(bb(M.trim, x - 0.1, x + 0.1, PY, roofFront - 0.2, PZ - 0.2, PZ));
    g.add(bb(M.trim, x - 0.14, x + 0.14, PY, PY + 0.22, PZ - 0.24, PZ + 0.04));
    g.add(bb(M.trim, x - 0.14, x + 0.14, roofFront - 0.32, roofFront - 0.2, PZ - 0.24, PZ + 0.04));
  }
  // railings between outer and inner columns (entrance gap in the middle)
  const balGeo = new THREE.BoxGeometry(0.045, 0.78, 0.045);
  const spans = [[colX[0], colX[1]], [colX[2], colX[3]]];
  const balCount = spans.reduce((n, [a, b]) => n + Math.floor((b - a - 0.24) / 0.13), 0) + 40;
  const bal = new THREE.InstancedMesh(balGeo, M.trim, balCount); let bi = 0;
  const mtx = new THREE.Matrix4();
  for (const [a, b] of spans) {
    g.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.86, PY + 0.92, PZ - 0.14, PZ - 0.04));
    g.add(bb(M.trim, a + 0.1, b - 0.1, PY + 0.06, PY + 0.11, PZ - 0.13, PZ - 0.05));
    for (let x = a + 0.22; x < b - 0.15; x += 0.13) { mtx.makeTranslation(x, PY + 0.48, PZ - 0.09); bal.setMatrixAt(bi++, mtx); }
  }
  // side railings
  for (const sx of [-1, 1]) {
    g.add(bb(M.trim, sx * PX - 0.04, sx * PX + 0.04, PY + 0.86, PY + 0.92, 0.1, PZ - 0.1));
    for (let z = 0.25; z < PZ - 0.2; z += 0.13) { mtx.makeTranslation(sx * (PX - 0.05), PY + 0.48, z); if (bi < balCount) bal.setMatrixAt(bi++, mtx); }
  }
  bal.count = bi; bal.castShadow = true; bal.receiveShadow = true; g.add(bal);
  // steps
  const nSteps = 3, rise = PY / nSteps;
  for (let i = 0; i < nSteps; i++) {
    const top = PY - (i + 1) * rise + rise, z0 = PZ + i * 0.3, z1 = PZ + (i + 1) * 0.3;
    g.add(bb(M.deck, -1.05, 1.05, 0, top - rise * 0 , z0, z1 + 0.02));
  }
  // beds + shrubs along the porch front and the house corners
  g.add(bb(M.mulch, -PX, -1.2, 0, 0.05, PZ + 0.02, PZ + 0.95, { cast: false }));
  g.add(bb(M.mulch, 1.2, PX, 0, 0.05, PZ + 0.02, PZ + 0.95, { cast: false }));
  g.add(bb(M.mulch, -W, -PX, 0, 0.05, 0.02, 1.0, { cast: false }));
  g.add(bb(M.mulch, PX, W, 0, 0.05, 0.02, 1.0, { cast: false }));
  const shrubSpots = [[-3.4, PZ + 0.5], [-2.6, PZ + 0.45], [-1.8, PZ + 0.5], [1.8, PZ + 0.5], [2.6, PZ + 0.45], [3.4, PZ + 0.5], [-4.7, 0.5], [4.7, 0.5]];
  for (let i = 0; i < shrubSpots.length; i++) {
    const [x, z] = shrubSpots[i];
    await place(g, manifest, 'shrubs', { pos: [x, 0.04, z], height: 0.85 + (i % 3) * 0.12, rotY: i * 1.7 });
  }
  // porch furniture and props
  await place(g, manifest, 'rocking_chair', { pos: [-2.55, PY, 1.0], rotY: 0.5 });
  await place(g, manifest, 'planter_big', { pos: [-1.0, PY, PZ - 0.45], height: 1.05 });
  await place(g, manifest, 'planter_big', { pos: [1.0, PY, PZ - 0.45], height: 1.05, rotY: 2.1 });
  await place(g, manifest, 'planter_leafy', { pos: [-3.45, PY, 0.45], height: 0.75 });
  await place(g, manifest, 'watering_can', { pos: [2.9, PY, 0.7], rotY: -0.6 });
  await place(g, manifest, 'hose', { pos: [4.9, H0 + 0.1, 0.02] });
  await place(g, manifest, 'hydrant', { pos: [-3.2, 0, 12.9], rotY: 0.4 });
  g.add(bb(paint(0x6f5a46, 0.9), -0.45, 0.45, PY, PY + 0.02, 0.15, 0.7, { cast: false }));   // door mat

  // curbside mailbox on a post
  const mb = new THREE.Group(); mb.position.set(1.55, 0, 12.85);
  mb.add(bb(M.trim, -0.05, 0.05, 0, 1.05, -0.05, 0.05));
  mb.add(bb(M.trim, -0.06, 0.06, 0.98, 1.04, -0.32, 0.12));
  const mbBody = new THREE.Mesh(new RoundedBoxGeometry(0.2, 0.17, 0.5, 3, 0.02), M.black); mbBody.position.set(0, 1.125, -0.1); mbBody.castShadow = true; mb.add(mbBody);
  const mbTop = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.5, 24, 1, false, -Math.PI / 2, Math.PI), M.black);
  mbTop.rotation.x = Math.PI / 2; mbTop.position.set(0, 1.21, -0.1); mbTop.castShadow = true; mb.add(mbTop);
  mb.add(bb(paint(0xc8242b, 0.5), 0.1, 0.115, 1.1, 1.36, -0.2, -0.16));
  mb.add(bb(paint(0xc8242b, 0.5), 0.1, 0.115, 1.3, 1.36, -0.2, -0.06));
  g.add(mb);

  // two neighbour houses beyond the side yards (seen on the frame edges and in reflections)
  for (const [x, tint, door] of [[-15, 0xe6dcc4, 0x2b4a3a], [15.5, 0xcfd8c6, 0x30425a]]) {
    const hs = new THREE.Group(); hs.position.x = x;
    hs.add(bb(M.conc, -4.5, 4.5, 0, 0.5, -8, 0));
    hs.add(bb(await pbr('siding', { tint, scale: 2.0 }), -4.5, 4.5, 0.5, 5.2, -8, 0));
    for (const s of [1, -1]) {
      const slab = box(M.roof, 9.8, 0.12, 4.9 / Math.cos(pitch), 0, 0, 0); slab.rotation.x = s * pitch;
      slab.position.set(0, 5.2 + 4 * Math.tan(pitch) - (4.9 / 2) * Math.tan(pitch) + 0.12, -4 + s * 4.9 / 2); hs.add(slab);
    }
    for (const wx of [-2.6, 2.6]) { windowZ(hs, M, wx, 1.1, 1.0, 1.5, 0); windowZ(hs, M, wx, 3.4, 0.9, 1.3, 0); }
    hs.add(bb(paint(door, 0.4), -0.48, 0.48, 0.5, 2.6, -0.02, 0.05));
    g.add(hs);
  }
  return { group: g, ground: 0 };
}

// ============================== INTERIOR: American kitchen ==============================
export async function buildKitchen(scene, manifest) {
  const g = new THREE.Group(); scene.add(g);
  const M = {
    floor: await pbr('floor', { scale: 2.2, rot: Math.PI / 2 }),
    wall: await pbr('plaster', { tint: 0xfff2dc, scale: 2.5, normalScale: 0.5 }),
    ceil: paint(0xf4f2ed, 0.92),
    tile: await pbr('subway', { scale: 0.9, rot: Math.PI / 2, rough: 0.6 }),
    butcher: await pbr('butcher', { tint: 0xe0b98c, scale: 1.2 }),
    lawn: await pbr('lawn', { tint: 0x9fc07a, scale: 2.5 }),
    fence: await pbr('deck', { tint: 0xc9b9a2, scale: 1.4, rot: Math.PI / 2 }),
    siding: await pbr('siding', { tint: 0xe6dcc4, scale: 2.0 }),
    lower: paint(0x7f9c86, 0.45),
    upper: paint(0xf1eee6, 0.42),
    island: paint(0x2e4462, 0.45),
    quartz: paint(0xeceae5, 0.22, { extra: {} }),
    trim: paint(0xf4f2ec, 0.45),
    steel: paint(0xc9ccd1, 0.32, { metal: 0.9 }),
    darksteel: paint(0x55585e, 0.35, { metal: 0.9 }),
    brass: paint(0xc9a24a, 0.28, { metal: 1 }),
    chrome: paint(0xe6e8ec, 0.12, { metal: 1 }),
    shelf: paint(0x9a6b42, 0.6),
    glass: glass(),
  };
  const X0 = -2.8, X1 = 2.8, Z0 = -3.0, Z1 = 3.0, HH = 2.7, T = 0.15;
  // floor, ceiling, walls (back wall with a window over the sink, right wall with the big window)
  g.add(bb(M.floor, X0, X1, -0.1, 0, Z0, Z1, { cast: false }));
  g.add(bb(M.ceil, X0 - T, X1 + T, HH, HH + 0.12, Z0 - T, Z1 + T));
  const wb = [-1.2, -0.05, 1.05, 2.15];       // back window x0, x1, y0, y1
  g.add(bb(M.wall, X0 - T, wb[0], 0, HH, Z0 - T, Z0));
  g.add(bb(M.wall, wb[1], X1 + T, 0, HH, Z0 - T, Z0));
  g.add(bb(M.wall, wb[0], wb[1], 0, wb[2], Z0 - T, Z0));
  g.add(bb(M.wall, wb[0], wb[1], wb[3], HH, Z0 - T, Z0));
  const rw = [-1.95, -0.45, 0.95, 2.25];      // right window z0, z1, y0, y1
  g.add(bb(M.wall, X1, X1 + T, 0, HH, Z0, rw[0]));
  g.add(bb(M.wall, X1, X1 + T, 0, HH, rw[1], Z1));
  g.add(bb(M.wall, X1, X1 + T, 0, rw[2], rw[0], rw[1]));
  g.add(bb(M.wall, X1, X1 + T, rw[3], HH, rw[0], rw[1]));
  g.add(bb(M.wall, X0 - T, X0, 0, HH, Z0, Z1));
  g.add(bb(M.wall, X0, X1, 0, HH, Z1, Z1 + T));
  // baseboards + crown
  g.add(bb(M.trim, X0, X1, 0, 0.11, Z1 - 0.02, Z1));
  g.add(bb(M.trim, X0, X0 + 0.02, 0, 0.11, Z0, Z1));
  g.add(bb(M.trim, X1 - 0.02, X1, 0, 0.11, Z0, Z1));
  for (const [a, b, c, d] of [[X0, X1, Z0, Z0 + 0.06], [X0, X0 + 0.06, Z0, Z1], [X1 - 0.06, X1, Z0, Z1]]) g.add(bb(M.trim, a, b, HH - 0.09, HH, c, d));
  // window trims (back)
  for (const [a, b, c, d] of [[wb[0] - 0.08, wb[0], wb[2] - 0.08, wb[3] + 0.08], [wb[1], wb[1] + 0.08, wb[2] - 0.08, wb[3] + 0.08], [wb[0], wb[1], wb[3], wb[3] + 0.08]])
    g.add(bb(M.trim, a, b, c, d, Z0, Z0 + 0.03));
  g.add(bb(M.trim, wb[0] - 0.02, wb[1] + 0.02, wb[2] - 0.02, wb[2] + 0.03, Z0 - 0.1, Z0 + 0.05));
  g.add(bb(M.trim, (wb[0] + wb[1]) / 2 - 0.02, (wb[0] + wb[1]) / 2 + 0.02, wb[2], wb[3], Z0 - 0.09, Z0 - 0.06));
  // right window: trim, sill, mullion
  for (const [a, b, c, d] of [[rw[0] - 0.08, rw[0], rw[2] - 0.08, rw[3] + 0.08], [rw[1], rw[1] + 0.08, rw[2] - 0.08, rw[3] + 0.08], [rw[0], rw[1], rw[3], rw[3] + 0.08]])
    g.add(bb(M.trim, X1 - 0.03, X1, c, d, a, b));
  g.add(bb(M.trim, X1 - 0.16, X1 + 0.05, rw[2] - 0.03, rw[2] + 0.02, rw[0] - 0.04, rw[1] + 0.04));
  g.add(bb(M.trim, X1 + 0.06, X1 + 0.09, rw[2], rw[3], (rw[0] + rw[1]) / 2 - 0.02, (rw[0] + rw[1]) / 2 + 0.02));
  g.add(bb(M.trim, X1 + 0.06, X1 + 0.09, (rw[2] + rw[3]) / 2 - 0.02, (rw[2] + rw[3]) / 2 + 0.02, rw[0], rw[1]));

  // outside: lawn, a fence and the neighbour's house (seen through the windows)
  g.add(bb(M.lawn, -20, 20, -0.4, -0.3, -25, -3.2, { cast: false }));
  g.add(bb(M.lawn, 3.0, 25, -0.4, -0.3, -25, 15, { cast: false }));
  g.add(bb(M.fence, -20, 20, -0.3, 0.9, -9.0, -8.9));
  g.add(bb(M.fence, 9.0, 9.1, -0.3, 0.9, -9, 10));
  g.add(bb(M.siding, -6, 6, -0.3, 3.6, -30, -29.8));
  for (const wx of [-3, 3]) windowZ(g, { glass: glass(), trim: M.trim }, wx, 0.9, 1.0, 1.4, -29.8);
  g.add(bb(M.siding, 14, 14.2, -0.3, 6, -8, 8));

  // base cabinets along the back wall, a gap for the range, fridge in the corner
  const cz0 = Z0, cz1 = Z0 + 0.62, ch = 0.88;
  const runs = [[X0, 0.55], [1.12, 1.85]];
  for (const [a, b] of runs) {
    g.add(bb(M.lower, a, b, 0.1, ch, cz0, cz1 - 0.02));
    g.add(bb(M.darksteel, a, b, 0, 0.1, cz0, cz1 - 0.08));
    const n = Math.max(1, Math.round((b - a) / 0.5)), w = (b - a) / n;
    for (let i = 0; i < n; i++) {
      const x = a + w * (i + 0.5);
      g.add(rbox(M.lower, w - 0.03, 0.17, 0.025, x, ch - 0.1, cz1, 0.006));          // drawer
      g.add(rbox(M.lower, w - 0.03, ch - 0.33, 0.025, x, 0.1 + (ch - 0.33) / 2 + 0.02, cz1, 0.006));   // door
      g.add(rbox(M.lower, w - 0.15, ch - 0.47, 0.012, x, 0.1 + (ch - 0.33) / 2 + 0.02, cz1 + 0.016, 0.004));  // shaker panel
      g.add(rbox(M.brass, 0.12, 0.014, 0.02, x, ch - 0.1, cz1 + 0.03, 0.006));
      g.add(rbox(M.brass, 0.014, 0.12, 0.02, x + (i % 2 ? -1 : 1) * (w / 2 - 0.07), 0.6, cz1 + 0.03, 0.006));
    }
    g.add(rbox(M.quartz, b - a + 0.02, 0.04, 0.66, (a + b) / 2, ch + 0.02, Z0 + 0.33, 0.008));
  }
  // sink basin (under the window) + faucet
  const sx = (wb[0] + wb[1]) / 2;
  g.add(bb(M.darksteel, sx - 0.36, sx + 0.36, ch + 0.0, ch + 0.045, Z0 + 0.13, Z0 + 0.53, { cast: false }));
  const fc = new THREE.CatmullRomCurve3([new THREE.Vector3(sx, ch + 0.04, Z0 + 0.08), new THREE.Vector3(sx, ch + 0.32, Z0 + 0.09), new THREE.Vector3(sx, ch + 0.38, Z0 + 0.2), new THREE.Vector3(sx, ch + 0.3, Z0 + 0.3)]);
  const fm = new THREE.Mesh(new THREE.TubeGeometry(fc, 24, 0.014, 10), M.chrome); fm.castShadow = true; g.add(fm);
  // backsplash tiles
  g.add(bb(M.tile, X0, wb[0], ch + 0.04, 1.48, Z0, Z0 + 0.012, { cast: false }));
  g.add(bb(M.tile, wb[1], 1.85, ch + 0.04, 1.48, Z0, Z0 + 0.012, { cast: false }));
  g.add(bb(M.tile, wb[0], wb[1], ch + 0.04, wb[2] - 0.02, Z0, Z0 + 0.012, { cast: false }));
  // range (CC0 model) + hood
  await place(g, manifest, 'stove', { pos: [0.835, 0, Z0 + 0.32] });
  g.add(bb(M.steel, 0.5, 1.17, 1.72, 1.86, Z0, Z0 + 0.5));
  const hood = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.42, 0.42, 4, 1), M.steel); hood.rotation.y = Math.PI / 4; hood.scale.set(1.15, 1, 0.75); hood.position.set(0.835, 2.08, Z0 + 0.22); hood.castShadow = true; g.add(hood);
  g.add(bb(M.steel, 0.66, 1.01, 2.29, HH, Z0, Z0 + 0.25));
  // upper cabinets (left) + open shelves (right of the window)
  const uy0 = 1.5, uy1 = 2.4, ud = 0.36;
  for (const [a, b] of [[X0, wb[0] - 0.12], [1.2, 1.85]]) {
    g.add(bb(M.upper, a, b, uy0, uy1, Z0, Z0 + ud));
    const n = Math.max(1, Math.round((b - a) / 0.45)), w = (b - a) / n;
    for (let i = 0; i < n; i++) {
      const x = a + w * (i + 0.5);
      g.add(rbox(M.upper, w - 0.03, uy1 - uy0 - 0.04, 0.025, x, (uy0 + uy1) / 2, Z0 + ud + 0.012, 0.006));
      g.add(rbox(M.upper, w - 0.14, uy1 - uy0 - 0.17, 0.012, x, (uy0 + uy1) / 2, Z0 + ud + 0.028, 0.004));
      g.add(rbox(M.brass, 0.014, 0.1, 0.02, x + (i % 2 ? 1 : -1) * (w / 2 - 0.06), uy0 + 0.12, Z0 + ud + 0.04, 0.006));
    }
    g.add(bb(M.trim, a - 0.02, b + 0.02, uy1, uy1 + 0.06, Z0, Z0 + ud + 0.05));
  }
  for (const y of [1.62, 2.0]) g.add(bb(M.shelf, wb[1] + 0.12, 0.45, y, y + 0.035, Z0, Z0 + 0.26));
  // fridge (stainless, French doors)
  const fx0 = 1.9, fx1 = 2.78, fz1 = Z0 + 0.76, fh = 1.82;
  g.add(rbox(M.steel, fx1 - fx0, fh, fz1 - Z0, (fx0 + fx1) / 2, fh / 2, (Z0 + fz1) / 2, 0.02));
  g.add(bb(M.darksteel, (fx0 + fx1) / 2 - 0.004, (fx0 + fx1) / 2 + 0.004, 0.62, fh - 0.02, fz1 - 0.01, fz1 + 0.002, { cast: false }));
  g.add(bb(M.darksteel, fx0 + 0.01, fx1 - 0.01, 0.6, 0.612, fz1 - 0.01, fz1 + 0.002, { cast: false }));
  for (const hx of [(fx0 + fx1) / 2 - 0.05, (fx0 + fx1) / 2 + 0.05]) g.add(rbox(M.chrome, 0.022, 0.62, 0.03, hx, 1.2, fz1 + 0.04, 0.01));
  g.add(rbox(M.chrome, 0.5, 0.022, 0.03, (fx0 + fx1) / 2, 0.5, fz1 + 0.04, 0.01));
  g.add(bb(M.upper, fx0, X1, fh + 0.05, uy1 + 0.06, Z0, Z0 + 0.62));

  // island: navy base, butcher-block top, stools
  const ix0 = -0.95, ix1 = 0.95, iz0 = -1.38, iz1 = -0.48, ih = 0.9;
  g.add(bb(M.island, ix0, ix1, 0.1, ih - 0.04, iz0, iz1));
  g.add(bb(M.darksteel, ix0 + 0.04, ix1 - 0.04, 0, 0.1, iz0 + 0.06, iz1 - 0.06));
  for (let i = 0; i < 3; i++) {
    const x = ix0 + (ix1 - ix0) * (i + 0.5) / 3;
    g.add(rbox(M.island, 0.56, ih - 0.24, 0.02, x, 0.1 + (ih - 0.2) / 2, iz1 + 0.01, 0.006));
    g.add(rbox(M.island, 0.42, ih - 0.4, 0.012, x, 0.1 + (ih - 0.2) / 2, iz1 + 0.024, 0.004));
  }
  g.add(rbox(M.butcher, ix1 - ix0 + 0.12, 0.055, iz1 - iz0 + 0.24, 0, ih, (iz0 + iz1) / 2 + 0.05, 0.01));
  await place(g, manifest, 'stool', { pos: [0.0, 0, iz1 + 0.42], rotY: 0.3 });
  await place(g, manifest, 'stool', { pos: [0.62, 0, iz1 + 0.4], rotY: -0.4 });
  // pendants over the island
  for (const x of [0.05, 0.85]) await place(g, manifest, 'pendant', { pos: [x, HH - 1.17 * 0.75 + 0.2, (iz0 + iz1) / 2], scale: 0.75 });
  // props
  const top = ih + 0.028, ct = ch + 0.04;
  await place(g, manifest, 'bowl', { pos: [-0.45, top, -0.8], scale: 0.85 });
  await place(g, manifest, 'apple', { pos: [-0.47, top + 0.035, -0.82] });
  await place(g, manifest, 'apple', { pos: [-0.38, top + 0.03, -0.76], rotY: 1.3 });
  await place(g, manifest, 'lemon', { pos: [-0.52, top + 0.03, -0.73], rotZ: 1.4 });
  await place(g, manifest, 'bananas', { pos: [0.55, top, -0.72], rotY: 0.8 });
  await place(g, manifest, 'cutting_board', { pos: [-1.6, ct, Z0 + 0.06], rotX: -1.35, rotY: 0.0 });
  await place(g, manifest, 'kettle', { pos: [1.45, ct, Z0 + 0.32], rotY: -0.5 });
  await place(g, manifest, 'jug', { pos: [-2.1, ct, Z0 + 0.3], rotY: 0.6 });
  await place(g, manifest, 'succulent', { pos: [X1 - 0.08, rw[2] + 0.02, -1.2], scale: 1.0 });
  await place(g, manifest, 'vase', { pos: [0.2, 2.035, Z0 + 0.13], height: 0.3 });
  await place(g, manifest, 'bowl', { pos: [0.2, 1.655, Z0 + 0.13], scale: 0.6 });
  const clock = await place(g, manifest, 'clock', { pos: [sx, 2.27, Z0 + 0.005], height: 0.3 });
  clock?.traverse(o => {                       // four o'clock (the story's 'every afternoon at four')
    if (o.name === 'wall_clock_hours_hand') o.rotation.z += 150 * Math.PI / 180;
    if (o.name === 'wall_clock_minute_hand') o.rotation.z += 90 * Math.PI / 180;
  });
  return { group: g, ground: 0, lights: [[0.05, HH - 0.52, (iz0 + iz1) / 2], [0.85, HH - 0.52, (iz0 + iz1) / 2]] };
}
