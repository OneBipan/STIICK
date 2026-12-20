// Example: a baker at 2 a.m., a night bakery; blue night with one warm accent (the oven). No Blender.
// Make it:  python3 run.py cartoon cartoon/examples/night-baker.js --stills 0.6,2.2   |   --video   (a 3.4 s clip)
import {makeLook} from '/cartoon/look.js';

const L = makeLook({bg: '#141a33', fog: '#1d2546', fogDensity: 0.05, focus: 2.3, blur: 7.0, seed: 11});
const {THREE, scene, camera, rnd, tex, line, brush, shade, paint, add, box, INK, mix, smooth} = L;
camera.position.set(0.2, 1.12, 3.15);

const bricks = (base, mortar) => tex(1024, 1024, (g, w, h) => {
  g.fillStyle = mortar; g.fillRect(0, 0, w, h);
  const rows = 12, bh = h / rows, bw = w / 5;
  for (let r = 0; r < rows; r++) for (let k = -1; k < 6; k++) {
    const x = k * bw + (r % 2) * bw / 2, y = r * bh;
    g.fillStyle = shade(base, (rnd() - 0.5) * 0.08); g.fillRect(x + 5, y + 5, bw - 10, bh - 10);
    g.fillStyle = 'rgba(255,240,220,0.12)'; g.fillRect(x + 8, y + 7, bw - 18, 7);              // a lighter top lip
    if (rnd() < 0.25) { g.fillStyle = 'rgba(60,30,20,0.18)'; g.beginPath(); g.arc(x + rnd() * bw, y + rnd() * bh, 6 + rnd() * 10, 0, 7); g.fill(); }
  }
  for (let r = 0; r <= rows; r++) line(g, 0, r * bh, w, r * bh, 5);
  for (let r = 0; r < rows; r++) for (let k = -1; k < 6; k++) { const x = k * bw + (r % 2) * bw / 2; line(g, x, r * bh, x, (r + 1) * bh, 4.5); }
});
const plaster = tex(1024, 1024, (g, w, h) => {
  g.fillStyle = '#8e98a6'; g.fillRect(0, 0, w, h);
  brush(g, w, h, '#a3adb8', 140, 60, 0.35); brush(g, w, h, '#76808f', 90, 50, 0.25);
  // a patch of bare brick and a few cracks, drawn
  for (let r = 0; r < 3; r++) for (let k = 0; k < 3; k++) {
    const x = 640 + k * 90 + (r % 2) * 45, y = 140 + r * 42;
    g.fillStyle = shade('#a8573b', 0); g.fillRect(x, y, 84, 36); line(g, x, y, x + 84, y, 3); line(g, x, y + 36, x + 84, y + 36, 3); line(g, x, y, x, y + 36, 3);
  }
  line(g, 120, 700, 180, 760, 3); line(g, 180, 760, 170, 830, 2.5); line(g, 180, 760, 240, 790, 2.5);
}, [2, 1]);
const tiles = tex(1024, 1024, (g, w, h) => {
  const n = 6, t = w / n;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    g.fillStyle = shade((i + j) % 2 ? '#a24e34' : '#b9643f', (rnd() - 0.5) * 0.06); g.fillRect(i * t, j * t, t, t);
    brush(g, 0, 0, '#000', 0, 1, 0);
  }
  brush(g, w, h, '#d9b08a', 60, 40, 0.12);
  for (let i = 0; i <= n; i++) { line(g, i * t, 0, i * t, h, 6); line(g, 0, i * t, w, i * t, 6); }
}, [5, 5]);
const wood = (base) => tex(512, 512, (g, w, h) => {
  g.fillStyle = base; g.fillRect(0, 0, w, h);
  const planks = 4, p = h / planks;
  for (let i = 0; i < planks; i++) {
    g.fillStyle = shade(base, (rnd() - 0.5) * 0.08); g.fillRect(0, i * p, w, p);
    for (let k = 0; k < 5; k++) { const y = i * p + 10 + rnd() * (p - 20); line(g, rnd() * 80, y, w - rnd() * 80, y + (rnd() - 0.5) * 14, 2, 'rgba(67,41,28,0.45)'); }
    line(g, 0, i * p, w, i * p, 5);
  }
});
const fire = tex(512, 512, (g, w, h) => {
  const grd = g.createRadialGradient(w / 2, h * 0.8, 10, w / 2, h * 0.7, w * 0.7);
  grd.addColorStop(0, '#fff3b0'); grd.addColorStop(0.35, '#ffb43a'); grd.addColorStop(0.7, '#e0521c'); grd.addColorStop(1, '#3a0e08');
  g.fillStyle = grd; g.fillRect(0, 0, w, h);
  // painted flame tongues with brown-red lines
  for (let i = 0; i < 7; i++) {
    const x = 60 + i * 65, top = 140 + rnd() * 120;
    g.beginPath(); g.moveTo(x - 40, h); g.quadraticCurveTo(x - 30, top + 80, x, top); g.quadraticCurveTo(x + 30, top + 80, x + 40, h);
    g.fillStyle = i % 2 ? 'rgba(255,214,90,0.75)' : 'rgba(255,140,40,0.7)'; g.fill();
  }
  g.fillStyle = '#2b130c'; for (let i = 0; i < 6; i++) { g.save(); g.translate(80 + i * 70, h - 40); g.rotate((rnd() - 0.5) * 0.6); g.fillRect(-55, -14, 110, 28); g.restore(); }   // logs
});
const night = tex(512, 768, (g, w, h) => {
  const grd = g.createLinearGradient(0, 0, 0, h); grd.addColorStop(0, '#0f1a44'); grd.addColorStop(1, '#2d4a8a');
  g.fillStyle = grd; g.fillRect(0, 0, w, h);
  g.fillStyle = '#fff6d6'; g.beginPath(); g.arc(w * 0.7, h * 0.22, 46, 0, 7); g.fill();            // the moon
  g.fillStyle = '#2d4a8a'; g.beginPath(); g.arc(w * 0.7 + 22, h * 0.22 - 10, 40, 0, 7); g.fill();
  g.fillStyle = '#ffffff'; for (let i = 0; i < 40; i++) { g.globalAlpha = 0.4 + rnd() * 0.6; g.fillRect(rnd() * w, rnd() * h * 0.6, 3, 3); }
  g.globalAlpha = 1;
  // rooftops across the street, painted flat with lines
  g.fillStyle = '#0b1230'; g.beginPath(); g.moveTo(0, h * 0.72);
  for (const [x, y] of [[90, 0.66], [180, 0.7], [260, 0.6], [360, 0.66], [440, 0.62], [512, 0.68]]) g.lineTo(x, h * y);
  g.lineTo(w, h); g.lineTo(0, h); g.fill();
  g.fillStyle = '#ffcf7a'; for (const [x, y] of [[120, 0.78], [300, 0.74], [400, 0.8]]) g.fillRect(x, h * y, 22, 30);
});
const clockFace = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#f3ead6'; g.beginPath(); g.arc(256, 256, 250, 0, 7); g.fill();
  for (let i = 0; i < 12; i++) { const a = i / 12 * Math.PI * 2; line(g, 256 + Math.sin(a) * 200, 256 - Math.cos(a) * 200, 256 + Math.sin(a) * 228, 256 - Math.cos(a) * 228, i % 3 ? 7 : 14); }
  const hand = (a, len, wd) => line(g, 256, 256, 256 + Math.sin(a) * len, 256 - Math.cos(a) * len, wd);
  hand(2 / 12 * Math.PI * 2, 120, 22); hand(0, 185, 14);                                            // two o'clock
  g.fillStyle = INK; g.beginPath(); g.arc(256, 256, 18, 0, 7); g.fill();
});
const sign = tex(1024, 320, (g, w, h) => {
  g.fillStyle = '#2f4a3a'; g.fillRect(0, 0, w, h);
  brush(g, w, h, '#3c5a47', 40, 60, 0.4);
  g.fillStyle = '#f3e2b8'; g.font = '900 120px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('OPEN 6 AM', w / 2, h / 2 + 6);
  line(g, 10, 10, w - 10, 10, 10); line(g, w - 10, 10, w - 10, h - 10, 12); line(g, w - 10, h - 10, 10, h - 10, 12); line(g, 10, h - 10, 10, 10, 9);
});
const sack = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#e2d2b0'; g.fillRect(0, 0, w, h); brush(g, w, h, '#cdb88f', 60, 40, 0.35);
  g.fillStyle = '#8a3a2a'; g.font = '900 96px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.textAlign = 'center'; g.fillText('FLOUR', w / 2, h * 0.58);
});

// ---------- materials: flat paint that still takes the scene's light ----------
const M = {
  wall: paint({map: plaster}), floor: paint({map: tiles}),
  oven: paint({map: bricks('#b5583a', '#7a4a36')}),
  ovenTrim: paint({map: bricks('#9b4a31', '#6d4030')}),
  table: paint({map: wood('#9a6a40')}), shelf: paint({map: wood('#7d5332')}),
  frame: paint({color: '#6b4a32'}), fire: new THREE.MeshBasicMaterial({map: fire, toneMapped: false}),
  night: new THREE.MeshBasicMaterial({map: night}), clock: paint({map: clockFace}),
  brass: paint({color: '#d9a441', metalness: 0.35, roughness: 0.45}),
  copper: paint({color: '#c4703f', metalness: 0.35, roughness: 0.5}),
  bread: paint({color: '#c98a3f', roughness: 0.75}), breadTop: paint({color: '#e2ad5c', roughness: 0.7}),
  dough: paint({color: '#f2e6cf', roughness: 0.85}), sign: paint({map: sign}), sack: paint({map: sack}),
  jar: [paint({color: '#4f8a7a', roughness: 0.35}), paint({color: '#c7553e', roughness: 0.35}), paint({color: '#e0b84a', roughness: 0.35}), paint({color: '#6f5fa0', roughness: 0.35})],
  dark: paint({color: '#24150f'}), shadeLamp: paint({color: '#2f5248', side: THREE.DoubleSide}),
  bulb: new THREE.MeshBasicMaterial({color: '#ffe2a8', toneMapped: false}),
};
M.fire.color.setScalar(2.2); M.bulb.color.multiplyScalar(1.8);


// ---------- the room ----------
add(new THREE.PlaneGeometry(14, 14), M.floor, [0, 0, 0], [-Math.PI / 2, 0, 0], false);
box(7, 3.4, 0.2, M.wall, [0, 1.7, -3.1], 0.01);
box(0.2, 3.4, 8, M.wall, [-2.4, 1.7, 0], 0.01);
box(0.2, 3.4, 8, M.wall, [2.4, 1.7, 0], 0.01);
box(7, 0.2, 8, M.shelf, [0, 3.4, 0], 0.01);
for (let i = 0; i < 6; i++) box(0.16, 0.2, 8, M.frame, [-2.2 + i * 0.9, 3.22, 0], 0.02);   // ceiling beams
// skirting
box(7, 0.14, 0.06, M.frame, [0, 0.07, -2.98], 0.01);

// the oven: a big brick block with an arched mouth full of fire, a copper hood above
const ovenX = 1.05, ovenZ = -2.45;
box(1.9, 1.9, 1.1, M.oven, [ovenX, 0.95, ovenZ], 0.04);
const arch = new THREE.Shape(); arch.moveTo(-0.42, 0); arch.lineTo(-0.42, 0.38); arch.absarc(0, 0.38, 0.42, Math.PI, 0, true); arch.lineTo(0.42, 0); arch.lineTo(-0.42, 0);
add(new THREE.ShapeGeometry(arch, 24), M.fire, [ovenX - 0.1, 0.55, ovenZ + 0.56], [0, 0, 0], false);
const rim = new THREE.Shape(); rim.absarc(0, 0, 0.56, 0, Math.PI, false); rim.lineTo(-0.42, 0); rim.absarc(0, 0, 0.42, Math.PI, 0, true); rim.lineTo(0.56, 0);
add(new THREE.ExtrudeGeometry(rim, {depth: 0.08, bevelEnabled: false, curveSegments: 24}), M.ovenTrim, [ovenX - 0.1, 0.93, ovenZ + 0.52]);
box(0.12, 0.38, 0.08, M.ovenTrim, [ovenX - 0.59, 0.74, ovenZ + 0.56], 0.01); box(0.12, 0.38, 0.08, M.ovenTrim, [ovenX + 0.39, 0.74, ovenZ + 0.56], 0.01);
box(1.3, 0.1, 0.5, M.ovenTrim, [ovenX - 0.1, 0.5, ovenZ + 0.72], 0.02);                 // the hearth ledge
const hood = new THREE.CylinderGeometry(0.28, 0.95, 0.7, 4, 1, true); hood.rotateY(Math.PI / 4);
add(hood, M.copper, [ovenX, 2.3, ovenZ + 0.05]);
box(0.5, 1.0, 0.5, M.copper, [ovenX, 3.0, ovenZ - 0.05], 0.02);
// a bread peel leaning on the oven, brass handle
box(0.07, 1.5, 0.04, M.table, [ovenX + 0.75, 0.78, ovenZ + 0.66], 0.015, [0, 0, -0.18]);
box(0.36, 0.42, 0.03, M.table, [ovenX + 0.88, 0.2, ovenZ + 0.66], 0.03, [0, 0, -0.18]);

// the window on the back wall: deep blue night, the moon, rooftops
const winX = -1.25;
add(new THREE.PlaneGeometry(1.0, 1.3), M.night, [winX, 1.75, -2.99], [0, 0, 0], false);
box(1.14, 0.08, 0.14, M.frame, [winX, 2.43, -2.95]); box(1.14, 0.1, 0.2, M.frame, [winX, 1.06, -2.93]);
box(0.08, 1.4, 0.14, M.frame, [winX - 0.54, 1.75, -2.95]); box(0.08, 1.4, 0.14, M.frame, [winX + 0.54, 1.75, -2.95]);
box(0.05, 1.3, 0.08, M.frame, [winX, 1.75, -2.95], 0.01); box(1.0, 0.05, 0.08, M.frame, [winX, 1.78, -2.95], 0.01);
add(new THREE.CylinderGeometry(0.09, 0.07, 0.16, 16), M.jar[1], [winX - 0.3, 1.19, -2.88]);   // a pot plant on the sill
add(new THREE.SphereGeometry(0.13, 12, 10), paint({color: '#4e7d3f'}), [winX - 0.3, 1.35, -2.88]);

// the clock above, at two o'clock, and the sign: "OPEN 6 AM"
add(new THREE.CylinderGeometry(0.27, 0.27, 0.05, 40), M.frame, [-0.12, 2.62, -2.99], [Math.PI / 2, 0, 0]);
add(new THREE.CircleGeometry(0.26, 48), M.clock, [-0.12, 2.62, -2.96], [0, 0, 0], false);
add(new THREE.TorusGeometry(0.27, 0.035, 10, 40), M.brass, [-0.12, 2.62, -2.94]);
box(1.0, 0.31, 0.04, M.sign, [-0.2, 2.15, -2.98], 0.01);

// a shelf of jars on the left wall area
box(1.0, 0.05, 0.28, M.shelf, [-1.25, 2.72, -2.85]);
for (let i = 0; i < 5; i++) add(new THREE.CylinderGeometry(0.07, 0.07, 0.2 + (i % 2) * 0.06, 18), M.jar[i % 4], [-1.65 + i * 0.2, 2.86 + (i % 2) * 0.03, -2.84]);

// the work table with dough, loaves, a flour sack and a scale
const tX = -0.85, tZ = -1.1;
box(1.5, 0.08, 0.85, M.table, [tX, 0.88, tZ], 0.02);
for (const [dx, dz] of [[-0.68, -0.36], [0.68, -0.36], [-0.68, 0.36], [0.68, 0.36]]) box(0.08, 0.84, 0.08, M.table, [tX + dx, 0.42, tZ + dz], 0.01);
box(1.4, 0.05, 0.75, M.table, [tX, 0.22, tZ], 0.01);
const loaf = (at, rot) => {
  const g = new THREE.CapsuleGeometry(0.075, 0.18, 6, 16); g.rotateZ(Math.PI / 2); g.scale(1, 0.8, 1);
  const m = add(g, M.bread, at, rot); return m;
};
for (const [dx, dz, r] of [[0.2, -0.15, 0.2], [0.42, -0.05, -0.3], [0.3, 0.18, 0.1], [0.55, 0.22, 0.5]]) loaf([tX + dx, 0.98, tZ + dz], [0, r, 0]);
add(new THREE.SphereGeometry(0.16, 24, 16).scale(1.2, 0.55, 1), M.dough, [tX - 0.3, 0.97, tZ + 0.05]);
add(new THREE.CylinderGeometry(0.18, 0.2, 0.36, 20), M.sack, [tX - 0.55, 1.1, tZ - 0.2]);
// flour sacks on the floor
for (const [x, z, r] of [[-1.85, -1.6, 0.3], [-1.6, -2.1, -0.2]]) {
  const g = new THREE.SphereGeometry(0.3, 24, 16); g.scale(1, 1.35, 0.8);
  add(g, M.sack, [x, 0.38, z], [0, r, 0]);
}
// a hanging lamp over the table
add(new THREE.CylinderGeometry(0.006, 0.006, 1.1, 6), M.dark, [tX + 0.1, 2.85, tZ], [0, 0, 0], false);
add(new THREE.ConeGeometry(0.22, 0.2, 24, 1, true), M.shadeLamp, [tX + 0.1, 2.22, tZ]);
add(new THREE.SphereGeometry(0.06, 12, 10), M.bulb, [tX + 0.1, 2.12, tZ], [0, 0, 0], false);

// the foreground: the corner of a counter with a basket of bread, close to the lens (it goes soft)
box(0.9, 0.9, 0.7, M.table, [-1.05, 0.45, 2.1], 0.03);
const basket = new THREE.CylinderGeometry(0.3, 0.24, 0.18, 24, 1, true);
add(basket, paint({color: '#b0793d', side: THREE.DoubleSide}), [-0.82, 0.99, 2.05]);
for (const [dx, dz, r] of [[-0.08, 0, 0.6], [0.08, 0.05, -0.4], [0, -0.1, 1.2]]) loaf([-0.82 + dx, 1.08, 2.05 + dz], [0.3, r, 0.2]);

// ---------- light: blue night with one warm accent ----------
scene.add(new THREE.HemisphereLight('#5a72c4', '#2a1b2e', 1.5));
const moon = new THREE.DirectionalLight('#8fa8ff', 1.6); moon.position.set(-2.5, 3.5, -5); moon.target.position.set(0, 0.5, 1); scene.add(moon, moon.target);
const ovenLight = new THREE.PointLight('#ff8a3c', 7, 5.5, 1.8); ovenLight.position.set(ovenX - 0.15, 0.9, ovenZ + 1.1);
ovenLight.castShadow = true; ovenLight.shadow.mapSize.set(2048, 2048); ovenLight.shadow.bias = -0.002; ovenLight.shadow.radius = 6; scene.add(ovenLight);
const ovenFill = new THREE.PointLight('#ff6a28', 3.5, 6, 1.8); ovenFill.position.set(ovenX - 0.1, 0.75, ovenZ + 0.45); scene.add(ovenFill);
const lamp = new THREE.PointLight('#ffd59a', 2.2, 4, 1.8); lamp.position.set(tX + 0.1, 2.05, tZ); lamp.castShadow = true;
lamp.shadow.mapSize.set(1024, 1024); lamp.shadow.radius = 8; scene.add(lamp);

// ---------- the baker (glow 0.42: at night the white face needs more of its own light) ----------
const baker = L.person({seed: 5}, [-0.05, 0, 0.85], 1.78, 0.42);
const air = L.dust(45, [0.4, 0.5, -1.9], [1.7, 1.9, -0.3]);

L.play({
  seconds: 3.4,
  captions: [[0.1, 1.4, 'at 2 a.m.'], [1.8, 3.4, 'every night.']],
  shots: [
    {from: 0, to: 1.7, zoom: {punches: [[0, 0.2], [0.9, 0.1]]}, focusOn: () => baker.position.toArray(),
     camera(t, k) {
       camera.position.set(...mix([0.2, 1.12, 3.15], [0.15, 1.12, 3.0], smooth(k))); camera.lookAt(0.05, 1.18, -1);
       L.face(baker);
       L.act(baker, {tilt: -4 + 6 * k, blink: t > 1.1 && t < 1.17});
     }},
    {from: 1.7, to: 3.4, zoom: {start: 1.35, punches: [[1.6, -0.3, 0.6]]}, focusOn: () => baker.position.toArray(),
     camera(t, k) {                                                     // a pull-back from the other side: the baker in front of the fire
       camera.position.set(...mix([-0.35, 1.32, 2.25], [-0.38, 1.34, 2.4], smooth(k))); camera.lookAt(0.55, 0.98, -1.4);
       L.face(baker);
       L.act(baker, {face: 'tired', tilt: 5, lean: -2});
     }},
  ],
  world(t) { air.position.y = t * 0.04; air.rotation.y = t * 0.03; },
});
