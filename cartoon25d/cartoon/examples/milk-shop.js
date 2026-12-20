// Example: "the milk is always at the very back", a corner shop in the daytime. No Blender.
// Make it:  python3 run.py cartoon cartoon/examples/milk-shop.js --stills 0.5,2.6,4.2,6     (test frames)
//           python3 run.py cartoon cartoon/examples/milk-shop.js --video                   (the 6.8 s Short)
// Busy like the big cartoon channels: shelves packed with products, price tags, signs as props inside the world.
// Colour: warm cream daylight with one cool accent (the milk fridge at the end of the aisle).
import {makeLook} from '/cartoon/look.js';

const L = makeLook({bg: '#e9dcc4', fog: '#eadbc0', fogDensity: 0.012, exposure: 0.92, focus: 2.25, blur: 6.0,
                    bloom: [0.28, 0.45, 0.95], seed: 23});
const {THREE, scene, camera, rnd, tex, line, brush, shade, paint, add, box, at, mix, smooth} = L;
camera.position.set(0.12, 1.3, 3.35);

// ---------- painted textures ----------
const vinyl = tex(1024, 1024, (g, w, h) => {
  const n = 8, t = w / n;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { g.fillStyle = shade((i + j) % 2 ? '#e8dfc8' : '#9fbca5', (rnd() - 0.5) * 0.05); g.fillRect(i * t, j * t, t, t); }
  brush(g, w, h, '#ffffff', 50, 50, 0.08);
  for (let i = 0; i <= n; i++) { line(g, i * t, 0, i * t, h, 4); line(g, 0, i * t, w, i * t, 4); }
}, [4, 6]);
const wallTex = tex(1024, 1024, (g, w, h) => {
  g.fillStyle = '#efe2c8'; g.fillRect(0, 0, w, h); brush(g, w, h, '#f7ecd6', 120, 60, 0.3); brush(g, w, h, '#dccbaa', 80, 50, 0.2);
  g.fillStyle = '#c95b4a'; g.fillRect(0, h * 0.82, w, 18); line(g, 0, h * 0.82, w, h * 0.82, 4); line(g, 0, h * 0.82 + 18, w, h * 0.82 + 18, 4);
}, [3, 1]);
const ceilTex = tex(512, 512, (g, w, h) => {
  g.fillStyle = '#f2ead9'; g.fillRect(0, 0, w, h); const t = w / 4;
  for (let i = 0; i <= 4; i++) { line(g, i * t, 0, i * t, h, 4); line(g, 0, i * t, w, i * t, 4); }
}, [6, 10]);

// product labels: flat colours, a big word, a simple shape, brown lines
const WORDS = ['CHIPS', 'CHOCO', 'RICE', 'SODA', 'OATS', 'TEA', 'POPS', 'JAM', 'SOUP', 'FIZZ', 'CRUNCH', 'BEANS'];
const COLOURS = [['#e2483d', '#ffd84a'], ['#3b8fd9', '#ffffff'], ['#f2b632', '#7a2f1f'], ['#4cab6a', '#fff6d0'], ['#9b5fc0', '#ffe066'],
                 ['#ef7d2e', '#ffffff'], ['#e85d9a', '#fff0f6'], ['#2f6b5a', '#f6e7b0'], ['#d8d2c4', '#c23b2f'], ['#1f3f78', '#f3c84b']];
const labels = Array.from({length: 14}, (_, i) => {
  const [bg, fg] = COLOURS[i % COLOURS.length], word = WORDS[i % WORDS.length];
  return tex(256, 384, (g, w, h) => {
    g.fillStyle = bg; g.fillRect(0, 0, w, h);
    g.fillStyle = fg; g.globalAlpha = 0.85;
    if (i % 3 === 0) { g.beginPath(); g.arc(w / 2, h * 0.66, 60, 0, 7); g.fill(); }
    else if (i % 3 === 1) { g.fillRect(0, h * 0.62, w, 46); }
    else { g.beginPath(); g.moveTo(w * 0.2, h * 0.85); g.lineTo(w / 2, h * 0.5); g.lineTo(w * 0.8, h * 0.85); g.fill(); }
    g.globalAlpha = 1;
    g.font = `900 ${word.length > 5 ? 50 : 64}px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillStyle = fg; g.fillText(word, w / 2, h * 0.3);
    line(g, 4, 4, w - 4, 4, 7); line(g, w - 4, 4, w - 4, h - 4, 9); line(g, w - 4, h - 4, 4, h - 4, 9); line(g, 4, h - 4, 4, 4, 7);
  });
});
const priceStrip = tex(1024, 64, (g, w, h) => {
  g.fillStyle = '#f7f4ea'; g.fillRect(0, 0, w, h);
  g.font = '900 34px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.textBaseline = 'middle';
  for (let x = 20; x < w; x += 170) { g.fillStyle = '#ffd84a'; g.fillRect(x - 8, 8, 120, 48); g.fillStyle = '#c23b2f'; g.fillText(['$1.29', '$0.99', '$2.49', '$1.29'][(x / 170 | 0) % 4], x, 33); }
  line(g, 0, 3, w, 3, 5); line(g, 0, h - 3, w, h - 3, 5);
}, [3, 1]);
const aisleSign = tex(1024, 400, (g, w, h) => {
  g.fillStyle = '#1f5a8a'; g.fillRect(0, 0, w, h); brush(g, w, h, '#2a6aa0', 30, 80, 0.35);
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#ffffff';
  g.font = '900 120px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.fillText('AISLE 3', w / 2, h * 0.36);
  g.font = '900 58px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.fillStyle = '#ffd84a'; g.fillText('EVERYTHING BUT MILK', w / 2, h * 0.74);
  line(g, 8, 8, w - 8, 8, 12); line(g, w - 8, 8, w - 8, h - 8, 14); line(g, w - 8, h - 8, 8, h - 8, 14); line(g, 8, h - 8, 8, 8, 11);
});
const milkSign = tex(1024, 300, (g, w, h) => {
  g.fillStyle = '#f4f8ff'; g.fillRect(0, 0, w, h);
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#2f6fd0';
  g.font = '900 170px "Arial Rounded MT Bold", "Nunito", "Arial Black", "Segoe UI Black", "DejaVu Sans", sans-serif'; g.fillText('MILK', w * 0.5, h * 0.52);
  line(g, 8, 8, w - 8, 8, 12); line(g, w - 8, 8, w - 8, h - 8, 14); line(g, w - 8, h - 8, 8, h - 8, 14); line(g, 8, h - 8, 8, 8, 11);
});
const fridgeInside = tex(512, 1024, (g, w, h) => {
  const grd = g.createLinearGradient(0, 0, 0, h); grd.addColorStop(0, '#eaf6ff'); grd.addColorStop(1, '#b8dcf5'); g.fillStyle = grd; g.fillRect(0, 0, w, h);
  for (let r = 0; r < 4; r++) {
    const y = 120 + r * 230; line(g, 0, y + 150, w, y + 150, 6, '#6b8aa3');
    for (let k = 0; k < 5; k++) {
      const x = 30 + k * 95; g.fillStyle = '#ffffff'; g.fillRect(x, y, 70, 140);
      g.fillStyle = ['#3d74c9', '#e2483d', '#4cab6a'][(r + k) % 3]; g.fillRect(x, y + 60, 70, 34);
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + 35, y - 30); g.lineTo(x + 70, y); g.fillStyle = '#f2f2f2'; g.fill();
      line(g, x, y, x, y + 140, 4); line(g, x + 70, y, x + 70, y + 140, 5); line(g, x, y + 140, x + 70, y + 140, 5); line(g, x, y, x + 35, y - 30, 4); line(g, x + 35, y - 30, x + 70, y, 4);
    }
  }
});

// ---------- materials ----------
const M = {
  floor: paint({map: vinyl, roughness: 0.55}), wall: paint({map: wallTex}), ceil: paint({map: ceilTex}),
  shelf: paint({color: '#e4e0d6', roughness: 0.6}), shelfBack: paint({color: '#c9c2b2'}), price: paint({map: priceStrip}),
  sign: paint({map: aisleSign}), milkSign: paint({map: milkSign, emissive: '#ffffff', emissiveMap: milkSign, emissiveIntensity: 0.35}),
  fridge: new THREE.MeshBasicMaterial({map: fridgeInside, toneMapped: false}), fridgeFrame: paint({color: '#d9dde2', roughness: 0.5}),
  tube: new THREE.MeshBasicMaterial({color: '#fff8e6', toneMapped: false}), chrome: paint({color: '#b9bec4', metalness: 0.4, roughness: 0.35}),
  label: labels.map(t => paint({map: t, roughness: 0.6})),
  can: labels.map(t => paint({map: t, roughness: 0.4, metalness: 0.15})),
};
M.fridge.color.setScalar(0.95); M.tube.color.multiplyScalar(1.25);

// ---------- the shop ----------
add(new THREE.PlaneGeometry(10, 16), M.floor, [0, 0, -2], [-Math.PI / 2, 0, 0], false);
add(new THREE.PlaneGeometry(10, 16), M.ceil, [0, 3.0, -2], [Math.PI / 2, 0, 0], false);
box(8, 3.0, 0.2, M.wall, [0, 1.5, -6.6], 0.01);
box(0.2, 3.0, 14, M.wall, [-2.4, 1.5, -1], 0.01); box(0.2, 3.0, 14, M.wall, [2.4, 1.5, -1], 0.01);

// two runs of shelves, packed
const SHELF_X = 1.18, Z0 = 1.7, Z1 = -5.0, LEVELS = [0.12, 0.52, 0.92, 1.32, 1.72], DEPTH = 0.55;
for (const side of [-1, 1]) {
  const x = side * SHELF_X, len = Z0 - Z1, zc = (Z0 + Z1) / 2;
  box(0.06, 2.1, len, M.shelfBack, [x + side * DEPTH / 2, 1.05, zc], 0.01);        // the back panel
  box(DEPTH + 0.04, 0.06, 0.06, M.shelf, [x, 2.12, Z0], 0.01);
  for (const end of [Z0, Z1]) box(DEPTH, 2.1, 0.05, M.shelf, [x, 1.05, end], 0.01); // the end panels
  for (const y of LEVELS) {
    box(DEPTH, 0.04, len, M.shelf, [x, y, zc], 0.008);
    const strip = add(new THREE.PlaneGeometry(len, 0.07), M.price, [x - side * DEPTH / 2 - 0.003, y - 0.01, zc], [0, -side * Math.PI / 2, 0], false);
    strip.material = M.price;
    // products along the shelf, front to back
    let z = Z0 - 0.08;
    while (z > Z1 + 0.12) {
      const kind = rnd(), wide = 0.1 + rnd() * 0.12, tall = 0.18 + rnd() * 0.16;
      const lab = (rnd() * M.label.length) | 0;
      const px = x - side * (DEPTH / 2 - 0.16);
      if (kind < 0.55) {
        const b = box(0.16, tall, wide, M.label[lab], [px, y + 0.02 + tall / 2, z - wide / 2], 0.008, [0, -side * Math.PI / 2 + Math.PI / 2 * (side > 0 ? 2 : 0) * 0 + (side > 0 ? Math.PI : 0) * 0, 0]);
        b.rotation.y = side < 0 ? Math.PI / 2 : -Math.PI / 2;
        z -= wide + 0.012;
      } else if (kind < 0.85) {
        const r = 0.045 + rnd() * 0.02, ht = 0.12 + rnd() * 0.06;
        for (let k = 0; k < 2 && z > Z1 + 0.12; k++) {
          const c = add(new THREE.CylinderGeometry(r, r, ht, 20), M.can[lab], [px, y + 0.02 + ht / 2, z - r]);
          c.rotation.y = side < 0 ? Math.PI / 2 : -Math.PI / 2;
          z -= 2 * r + 0.01;
        }
      } else {
        const r = 0.04, ht = 0.26;   // a bottle: a body and a neck
        const c = add(new THREE.CylinderGeometry(r, r, ht * 0.7, 18), M.can[lab], [px, y + 0.02 + ht * 0.35, z - r]); c.rotation.y = side < 0 ? Math.PI / 2 : -Math.PI / 2;
        add(new THREE.CylinderGeometry(0.016, r, ht * 0.3, 18), M.can[lab], [px, y + 0.02 + ht * 0.85, z - r]);
        z -= 2 * r + 0.02;
      }
    }
  }
}

// the milk fridge at the very end, glowing cool: three glass doors, the sign above with its arrow
const FZ = -6.45;
for (let k = -1; k <= 1; k++) {
  add(new THREE.PlaneGeometry(0.78, 1.85), M.fridge, [k * 0.82, 1.05, FZ], [0, 0, 0], false);
  box(0.82, 0.06, 0.08, M.fridgeFrame, [k * 0.82, 2.0, FZ + 0.03], 0.01); box(0.82, 0.08, 0.08, M.fridgeFrame, [k * 0.82, 0.1, FZ + 0.03], 0.01);
  box(0.05, 1.95, 0.08, M.fridgeFrame, [k * 0.82 - 0.41, 1.05, FZ + 0.03], 0.01);
  box(0.03, 0.5, 0.04, M.chrome, [k * 0.82 + 0.3, 1.15, FZ + 0.1], 0.01);           // door handles
}
box(0.05, 1.95, 0.08, M.fridgeFrame, [1.64, 1.05, FZ + 0.03], 0.01);
box(2.6, 0.5, 0.06, M.fridgeFrame, [0, 2.3, FZ + 0.02], 0.01);
box(1.6, 0.47, 0.04, M.milkSign, [0, 2.52, FZ + 0.08], 0.01);
// a fat red arrow under the sign, pointing down at the milk (it bounces)
const arrowShape = new THREE.Shape([[-0.07, 0.2], [0.07, 0.2], [0.07, 0.04], [0.16, 0.04], [0, -0.16], [-0.16, 0.04], [-0.07, 0.04]].map(([x, y]) => new THREE.Vector2(x, y)));
const arrow = add(new THREE.ExtrudeGeometry(arrowShape, {depth: 0.05, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 3}),
  paint({color: '#e2483d', roughness: 0.5, emissive: '#e2483d', emissiveIntensity: 0.25}), [0, 2.0, FZ + 0.25]);

// the hanging aisle sign: "AISLE 3 / EVERYTHING BUT MILK"
box(1.1, 0.43, 0.03, M.sign, [0, 2.45, -1.6], 0.01);
for (const dx of [-0.45, 0.45]) add(new THREE.CylinderGeometry(0.006, 0.006, 0.35, 6), M.chrome, [dx, 2.83, -1.6], [0, 0, 0], false);

// light tubes along the ceiling, and a sale stack in the near right corner (soft, close to the lens)
for (const z of [1.2, -1.2, -3.6, -5.8]) box(0.16, 0.05, 1.3, M.tube, [0, 2.97, z], 0.01);
for (let k = 0; k < 3; k++) {
  const lab = (rnd() * M.label.length) | 0;
  box(0.42, 0.3, 0.42, M.label[lab], [0.95 - (k % 2) * 0.05, 0.15 + k * 0.3, 2.25], 0.01, [0, 0.3 * k, 0]);
}

// ---------- light: warm daylight from the tubes, one cool accent from the fridge ----------
scene.add(new THREE.HemisphereLight('#fff3df', '#8a7a64', 1.0));
const sun = new THREE.DirectionalLight('#ffe7c2', 1.2); sun.position.set(2.5, 5, 4); sun.target.position.set(-0.4, 0, -1.5);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.camera.left = -4; sun.shadow.camera.right = 4; sun.shadow.camera.top = 6; sun.shadow.camera.bottom = -6;
sun.shadow.bias = -0.0015; sun.shadow.radius = 5; scene.add(sun, sun.target);
for (const z of [1.2, -1.2, -3.6]) { const p = new THREE.PointLight('#fff4e0', 1.4, 5, 1.8); p.position.set(0, 2.8, z); scene.add(p); }
const cool = new THREE.PointLight('#9fd6ff', 1.8, 4.5, 1.6); cool.position.set(0, 1.2, FZ + 0.8); scene.add(cool);

// the front of the shop (seen when the camera looks back up the aisle): windows full of daylight, the door
const street = tex(1024, 512, (g, w, h) => {
  const grd = g.createLinearGradient(0, 0, 0, h); grd.addColorStop(0, '#bfe0f5'); grd.addColorStop(1, '#f3ead2'); g.fillStyle = grd; g.fillRect(0, 0, w, h);
  g.fillStyle = '#d98f5e'; g.fillRect(60, 150, 260, 362); g.fillStyle = '#9fc7a8'; g.fillRect(700, 120, 280, 392);
  for (const [x, y] of [[100, 200], [200, 200], [100, 320], [200, 320], [760, 180], [860, 180], [760, 300], [860, 300]]) { g.fillStyle = '#fff6dc'; g.fillRect(x, y, 60, 70); line(g, x, y, x + 60, y, 4); line(g, x, y + 70, x + 60, y + 70, 4); }
  line(g, 60, 150, 320, 150, 6); line(g, 700, 120, 980, 120, 6);
});
const glass = new THREE.MeshBasicMaterial({map: street, toneMapped: false}); glass.color.setScalar(1.05);
box(8, 3.0, 0.2, M.wall, [0, 1.5, 4.3], 0.01);
add(new THREE.PlaneGeometry(3.6, 1.9), glass, [0, 1.25, 4.19], [0, Math.PI, 0], false);
for (const x of [-1.8, -0.6, 0.6, 1.8]) box(0.08, 1.95, 0.1, M.fridgeFrame, [x, 1.25, 4.15], 0.01);
box(3.7, 0.08, 0.1, M.fridgeFrame, [0, 2.22, 4.15], 0.01); box(3.7, 0.1, 0.1, M.fridgeFrame, [0, 0.3, 4.15], 0.01);
const daylight = new THREE.PointLight('#fff1d6', 2.5, 6, 1.6); daylight.position.set(0, 1.6, 3.6); scene.add(daylight);

// ---------- the people (their looks; poses are set per shot with L.act) ----------
const shopper = L.person({seed: 9, hat: false, hair: '#2b211c', top: '#ec7a2e', topShade: '#c55a1c', apron: null, buttons: false,
                          zip: true, face: 'smirk', holding: 'basket'}, [-0.14, 0, 0.95], 1.74, 0.26);
const keeper = L.person({seed: 3, hat: false, hair: '#8f8a86', top: '#f4f1ea', topShade: '#cfc8d4', apron: '#3f8a5c', apronShade: '#2f6b46',
                         flour: false, buttons: false, tie: '#d23b2e', collar: '#ffffff', face: 'happy', holding: 'none'}, [0.52, 0, -2.4], 1.72, 0.22);
const air = L.dust(30, [-0.8, 0.6, -4.5], [0.8, 2.4, 0.5], '#fff4dc', 0.02, 0.5);
const aisle = scene.children.find(o => o.material === M.sign);

// ---------- the Short: four framings, each 1.3 to 1.9 s, joined by quick cross-fades ----------
// Faces sit at about 1.07 m on these big-headed figures: aim close-ups there. The captions are example words.
L.play({
  seconds: 6.8,
  captions: [[0.15, 0.8, 'Ever noticed'], [0.8, 1.6, 'the milk'], [1.75, 2.35, 'is always'], [2.35, 2.85, 'at the'], [2.85, 3.65, 'very back?'],
             [3.75, 4.9, "That's"], [5.05, 6.8, 'no accident.']],
  shots: [
    {from: 0, to: 1.7, zoom: {punches: [[0, 0.22], [0.8, 0.16]]},          // the shopper leans into the lens, smirking, blinks
     focusOn: () => shopper.position.toArray(),
     camera(t, k) {
       k = smooth(k);
       keeper.position.z = -2.4;
       shopper.position.set(-0.14 + 0.1 * k, shopper.position.y, 0.95 + 0.35 * k);
       camera.position.set(...mix([0.12, 1.4, 3.15], [0.08, 1.42, 2.95], k)); camera.lookAt(-0.06, 1.38, 0.5);
       L.face(shopper);
       L.act(shopper, {lean: 4 + 6 * k, tilt: 4 + 8 * k, blink: t > 0.95 && t < 1.02});
       L.act(keeper, {});
     }},
    {from: 1.7, to: 3.6, zoom: {start: 1.55, punches: [[1.6, -0.5, 0.7], [2.85, 0.12]]},   // turned round: the tired trudge (a pull-back reveal)
     focusOn: () => shopper.position.toArray(),
     camera(t, k) {
       shopper.position.set(-0.1, shopper.position.y, 0.1 - 1.2 * k);
       keeper.position.z = -3.9;                                          // out of this framing (behind the camera)
       camera.position.set(...mix([0.05, 1.3, -3.1], [0.05, 1.28, -3.3], k)); camera.lookAt(-0.05, 1.15, 1.5);
       L.face(shopper);
       L.act(shopper, {face: 'tired', walk: t * 9.5, bob: -Math.abs(Math.sin(t * 9.5)) * 16});
     }},
    {from: 3.6, to: 5.0, zoom: {punches: [[3.5, 0.18], [3.75, 0.08]]},      // the shopkeeper leans in, grinning and waving
     focusOn: () => keeper.position.toArray(),
     camera(t, k) {
       k = smooth(k);
       keeper.position.z = -2.4;
       camera.position.set(...mix([0.55, 1.2, -0.95], [0.58, 1.18, -1.15], k)); camera.lookAt(0.62, 1.02, -2.4);
       L.face(keeper);
       L.act(keeper, {lean: 7 - 4 * k, tilt: 9 + 4 * Math.sin(t * 9), wave: t > 3.9 ? (Math.floor(t / 0.16) % 2 ? 18 : 42) : undefined});
       L.act(shopper, {face: 'tired'});
     }},
    {from: 5.0, to: 6.8, zoom: {punches: [[4.9, 0.16], [5.05, 0.08]]},      // the MILK sign, the arrow bouncing
     focusOn: () => [0, 2.1, -6.4],
     camera(t, k) {
       camera.position.set(...mix([0.08, 1.45, -3.0], [0.03, 1.5, -3.35], smooth(k))); camera.lookAt(0, 1.86, -6.45);
     }},
  ],
  world(t) {                                                            // the world never stands still
    if (aisle) aisle.rotation.z = Math.sin(t * 1.6) * 0.015;
    arrow.position.y = 2.0 + 0.06 * Math.abs(Math.sin(t * 5.0));
    air.position.y = t * 0.03; air.rotation.y = t * 0.02;
  },
});
