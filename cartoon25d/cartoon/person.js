// A flat cartoon person drawn on a 2D canvas, to stand in the 3D world as a cut-out (no Blender).
// The lines are dark brown and drawn like a brush pen: thin on the lit side, heavy on the shadow side.
// Plain white face shading to lavender-grey at its edge and bottom; a bean body with two-tone clothes; stick limbs.
// Canvas units: 1000 wide, 2000 tall; the feet touch the bottom edge. Light comes from the viewer's upper left.

// window.DEMO = {ink: '#111111'} before the look loads draws every line in another colour (to show why brown matters)
export const INK = globalThis.DEMO?.ink ?? '#43291c';

// ---------- freehand helpers ----------
let seed = 7;
const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
// smooth random wobble along a line: a few slow sine waves with random phases
function wobble(n = 1) {
  const w = Array.from({length: n}, (_, i) => [rand() * 6.28, 1 + i * 1.7 + rand(), 1 / (1 + i)]);
  return t => w.reduce((s, [p, f, a]) => s + a * Math.sin(p + f * t * 6.28), 0) / 1.8;
}

function ellipsePts(cx, cy, rx, ry, n = 160) {
  return Array.from({length: n}, (_, i) => { const a = i / n * Math.PI * 2; return [cx + rx * Math.cos(a), cy + ry * Math.sin(a)]; });
}
// a tall bean: flat-ish sides, round bottom, a little narrower at the shoulders
function beanPts(cx, top, w, h, n = 160) {
  const cy = top + h / 2, p = 2.7;
  return Array.from({length: n}, (_, i) => {
    const a = i / n * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
    const narrow = 1 - 0.1 * Math.max(0, -s);
    return [cx + (w / 2) * narrow * Math.sign(c) * Math.abs(c) ** (2 / p), cy + (h / 2) * Math.sign(s) * Math.abs(s) ** (2 / p)];
  });
}
function polygon(g, pts) { g.beginPath(); g.moveTo(...pts[0]); for (const q of pts.slice(1)) g.lineTo(...q); g.closePath(); }

// Outward normals of a closed point list (screen y points down).
function normals(pts) {
  const n = pts.length;
  return pts.map((_, i) => {
    const a = pts[(i - 1 + n) % n], b = pts[(i + 1) % n];
    const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
    return [dy / l, -dx / l];
  });
}
// The ink round a shape: the shape grown outward by a width that is thin toward the light and heavy away from it,
// with a slow freehand wobble. Several shapes inked together read as one outlined cut-out (draw all ink first).
function inkRing(g, pts, lit, heavy) {
  const nm = normals(pts), wob = wobble();
  // the light comes from upper left, so the shadow side faces lower right
  const sd = [0.62, 0.78];
  const mx = pts.reduce((a, p) => a + p[0], 0) / pts.length, my = pts.reduce((a, p) => a + p[1], 0) / pts.length;
  const out = pts.map((p, i) => {
    const flip = nm[i][0] * (p[0] - mx) + nm[i][1] * (p[1] - my) < 0 ? -1 : 1;
    const nx = nm[i][0] * flip, ny = nm[i][1] * flip;
    const away = Math.max(0, nx * sd[0] + ny * sd[1]);
    const w = (lit + (heavy - lit) * away ** 1.3) * (1 + 0.1 * wob(i / pts.length));
    return [p[0] + nx * w, p[1] + ny * w];
  });
  polygon(g, out); g.fillStyle = INK; g.fill();
}
// A freehand stroke: a polygon strip whose width swells and thins along the line, with round ends.
function hand(g, pts, width, colour = INK, swell = 0.12) {
  // smooth the given corner points into a curve
  const sm = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
    for (let k = 0; k < 16; k++) {
      const t = k / 16, t2 = t * t, t3 = t2 * t;
      sm.push([0, 1].map(j => 0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)));
    }
  }
  sm.push(pts[pts.length - 1]);
  swell = Math.min(swell, 0.15);   // smooth: a gentle swell, never a ripple
  const wob = wobble(), left = [], right = [];
  sm.forEach((p, i) => {
    const a = sm[Math.max(0, i - 1)], b = sm[Math.min(sm.length - 1, i + 1)];
    const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
    const t = i / (sm.length - 1);
    const w = width / 2 * (1 + swell * wob(t)) * (0.6 + 0.4 * Math.sin(Math.PI * t));    // brush pen: fuller in the middle, lighter at the ends
    left.push([p[0] - dy / l * w, p[1] + dx / l * w]); right.push([p[0] + dy / l * w, p[1] - dx / l * w]);
  });
  g.beginPath(); g.moveTo(...left[0]);
  for (const q of left.slice(1)) g.lineTo(...q);
  for (const q of right.reverse()) g.lineTo(...q);
  g.closePath(); g.fillStyle = colour; g.fill();
  for (const e of [sm[0], sm[sm.length - 1]]) { g.beginPath(); g.arc(e[0], e[1], width * 0.42, 0, 7); g.fill(); }
}
function blob(g, cx, cy, rx, ry, colour = INK) {   // a solid feature with a slightly uneven edge
  const wob = wobble(2);
  polygon(g, ellipsePts(cx, cy, rx, ry, 64));
  g.fillStyle = colour; g.fill();
}
// a thick tapered brow
function brow(g, x1, y1, x2, y2, bend, thick) {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2 - bend;
  g.beginPath(); g.moveTo(x1, y1);
  g.quadraticCurveTo(mx, my - thick, x2, y2);
  g.quadraticCurveTo(mx, my + thick * 0.35, x1, y1);
  g.fillStyle = INK; g.fill();
  hand(g, [[x1, y1], [mx, my - thick * 0.3], [x2, y2]], thick * 0.55, INK, 0.3);
}

export function drawPerson(opts = {}) {
  const o = Object.assign({hair: '#5a3a24', top: '#f6f3ee', topShade: '#d3cad8', apron: '#e9d6b4', apronShade: '#c9ad84',
                           hat: true, face: 'tired', holding: 'pin', buttons: true, tie: null, zip: false, seed: 7}, opts);
  seed = o.seed;
  // A body that acts:
  //   lean: degrees, the whole figure tips over its feet (+ toward the viewer's right)
  //   tilt: degrees, the head tips on the neck; bob: units the body rises (- up) above its legs
  //   walk: a phase in radians (legs step, arms swing); into: a canvas to redraw (for animation)
  //   reach, reachL: [x, y] on the canvas for the right (viewer's right) or left hand to touch (L.act works them out from a place in the world)
  // The canvas has room round the figure (1400 x 2100) so a lean or a raised arm is never cut off.
  const c = o.into || document.createElement('canvas'); c.width = 1400; c.height = 2100;
  const g = c.getContext('2d');
  g.translate(200, 100);
  const lean = (o.lean || 0) * Math.PI / 180, tilt = (o.tilt || 0) * Math.PI / 180, bob = o.bob || 0, walk = o.walk;
  g.translate(500, 1965); g.rotate(lean); g.translate(-500, -1965);
  const HX = 500, HY = 760, RX = 250, RY = 222;            // head: a little wider than tall
  const LIT = RX * 2 * 0.018, HEAVY = RX * 2 * 0.06;       // outline: about 2% lit side, up to 6% shadow side

  // ---- legs (thin freehand lines) with short L-stroke feet ----
  const hip = 1560, foot = 1965;
  const step = walk == null ? [0, 0, 0, 0] : [Math.sin(walk) * 55, Math.max(0, Math.cos(walk)) * 40, -Math.sin(walk) * 55, Math.max(0, -Math.cos(walk)) * 40];
  const legs = (x0, dx, lift, toe) => hand(g, [[x0, hip + bob], [x0 + dx * 0.45 - 4, 1760 - lift * 0.5], [x0 + dx - 8, foot - 6 - lift], [x0 + dx - 8 + toe, foot - lift]], 17);
  legs(440, step[0], step[1], -40);
  legs(560, step[2], step[3], 44);
  g.save(); g.translate(0, bob);                                   // everything above the legs rides the bob

  // ---- body: a bean with the clothes painted on, two-tone ----
  const BT = 930, BW = 330, BH = 700;
  const body = beanPts(HX, BT, BW, BH);
  inkRing(g, body, LIT, HEAVY);
  polygon(g, body); g.fillStyle = o.top; g.fill();
  g.save(); polygon(g, body); g.clip();
  g.fillStyle = o.topShade;                                  // shadow side
  g.beginPath(); g.ellipse(HX + BW * 0.66, BT + BH * 0.55, BW * 0.42, BH * 0.72, 0, 0, Math.PI * 2); g.fill();
  if (o.apron) {
  // apron from the chest down, with a pocket
  g.fillStyle = o.apron;
  g.beginPath(); g.moveTo(HX - 105, BT + 250); g.lineTo(HX + 105, BT + 250); g.lineTo(HX + 175, BT + BH); g.lineTo(HX - 175, BT + BH); g.closePath(); g.fill();
  g.fillStyle = o.apronShade;
  g.beginPath(); g.moveTo(HX + 40, BT + 250); g.lineTo(HX + 105, BT + 250); g.lineTo(HX + 175, BT + BH); g.lineTo(HX + 70, BT + BH); g.closePath(); g.fill();
  hand(g, [[HX - 108, BT + 250], [HX, BT + 247], [HX + 108, BT + 250]], 10);
  hand(g, [[HX - 105, BT + 250], [HX - 140, BT + 480], [HX - 175, BT + BH]], 9);
  hand(g, [[HX + 105, BT + 250], [HX + 140, BT + 480], [HX + 175, BT + BH]], 12);
  hand(g, [[HX - 70, BT + 420], [HX + 70, BT + 424], [HX + 68, BT + 515], [HX - 68, BT + 512], [HX - 70, BT + 420]], 8, INK, 0.3);   // pocket
  g.fillStyle = 'rgba(255,255,255,0.55)';                   // flour on the apron
  if (o.flour !== false) for (const [x, y, r] of [[HX - 60, BT + 360, 26], [HX - 30, BT + 385, 16], [HX + 50, BT + 600, 20]]) { g.beginPath(); g.ellipse(x, y, r, r * 0.7, 0, 0, 7); g.fill(); }
  }
  if (o.buttons) for (const y of [BT + 110, BT + 185]) for (const x of [HX - 48, HX + 48]) blob(g, x, y, 11, 11);
  if (o.zip) { hand(g, [[HX + 4, BT + 40], [HX + 2, BT + 380], [HX + 6, BT + BH - 40]], 9); g.fillStyle = '#d9d2c4'; g.fillRect(HX - 8, BT + 70, 18, 34); }
  if (o.collar) { g.fillStyle = o.collar; for (const sgn of [-1, 1]) { g.beginPath(); g.moveTo(HX, BT + 30); g.lineTo(HX + sgn * 95, BT + 20); g.lineTo(HX + sgn * 70, BT + 95); g.closePath(); g.fill(); hand(g, [[HX, BT + 30], [HX + sgn * 95, BT + 20], [HX + sgn * 70, BT + 95], [HX, BT + 30]], 7, INK, 0.3); } }
  if (o.tie) {
    const tie = [[HX - 20, BT + 40], [HX + 20, BT + 40], [HX + 12, BT + 70], [HX + 34, BT + 250], [HX, BT + 295], [HX - 34, BT + 250], [HX - 12, BT + 70]];
    polygon(g, tie); g.fillStyle = o.tie; g.fill(); hand(g, [...tie, tie[0]], 7, INK, 0.3);
  }
  g.restore();

  // ---- arms: thin freehand lines, round ball hands ----
  const armW = 17, handR = 27;
  // an arm to a given spot on the canvas, bending at the elbow like a real one
  const reachTo = (to, side) => {
    const c = Math.cos(-lean), n = Math.sin(-lean), dx = to[0] - 200 - 500, dy = to[1] - 100 - 1965;      // undo the lean, then the bob
    const sx = HX + side * (BW / 2 - 14), sy = BT + 250;
    let hx = 500 + dx * c - dy * n - sx, hy = 1965 + dx * n + dy * c - bob - sy;
    const far = Math.hypot(hx, hy) || 1, k = Math.min(1, 560 / far), bend = Math.sqrt(Math.max(0, 400 ** 2 - (far * k) ** 2)) * 0.35;
    hx = sx + hx * k; hy = sy + hy * k;
    hand(g, [[sx, sy], [(sx + hx) / 2 + side * bend, (sy + hy) / 2 + bend * 0.6], [hx, hy]], armW);
    blob(g, hx, hy, handR, handR);
  };
  if (o.reachL) reachTo(o.reachL, -1);
  const sw = (walk == null ? 0 : -Math.sin(walk) * 45) + (o.armL || 0);
  if (!o.reachL) {
    hand(g, [[HX - BW / 2 + 14, BT + 250], [HX - BW / 2 - 40 + sw * 0.4, BT + 470], [HX - BW / 2 - 30 + sw, BT + 600]], armW);
    blob(g, HX - BW / 2 - 30 + sw, BT + 610, handR, handR);
  }
  if (o.reach) { reachTo(o.reach, 1); o.holding = 'reach'; }
  if (o.holding === 'pin') {
    const hx = HX + BW / 2 + 55, hy = BT + 520;
    hand(g, [[HX + BW / 2 - 14, BT + 250], [HX + BW / 2 + 50, BT + 400], [hx, hy]], armW);
    g.save(); g.translate(hx, hy); g.rotate(-0.95);
    const pin = [[-140, -32], [140, -32], [140, 32], [-140, 32]];
    const round = pts => { const out = []; for (let i = 0; i < 40; i++) { const t = i / 40, a = t * Math.PI * 2; out.push([Math.cos(a) * 140, Math.sin(a) * 32]); } return out.map(([x, y]) => [Math.sign(x) * Math.min(140, Math.abs(x) * 1.6), y]); };
    const body2 = round(pin);
    g.fillStyle = INK; g.beginPath(); g.roundRect(-210, -17, 420, 34, 16); g.fill();   // handles
    inkRing(g, body2, 6, 16);
    polygon(g, body2); g.fillStyle = '#d7a462'; g.fill();
    g.save(); polygon(g, body2); g.clip(); g.fillStyle = '#b07a3e'; g.fillRect(-150, 6, 300, 40); g.restore();
    g.restore();
    blob(g, hx, hy, handR, handR);
  }

  if (o.holding === 'phone') {
    // the right hand holds a phone up in front of the chest; o.screen is the screen's colour (default a light blue)
    const sx = HX + BW / 2 - 14, sy = BT + 250, hx = HX + 85, hy = BT + 330;
    hand(g, [[sx, sy], [sx + 25, BT + 440], [hx + 20, hy + 40]], armW);
    g.save(); g.translate(hx, hy - 30); g.rotate(-0.12);
    const ph = [[-48, -85], [48, -85], [48, 85], [-48, 85]];
    inkRing(g, ph, LIT, HEAVY * 0.6); polygon(g, ph); g.fillStyle = '#2b2d33'; g.fill();
    g.fillStyle = o.screen || '#bfe3ff'; g.fillRect(-38, -72, 76, 140);
    g.restore();
    blob(g, hx + 18, hy + 38, handR, handR);
  }
  if (o.holding === 'none' || o.holding == null) {
    const sx = HX + BW / 2 - 14, sy = BT + 250;
    if (o.wave != null) {
      const a = o.wave * Math.PI / 180, ex = sx + 115, ey = sy - 50, hx = ex + Math.sin(a) * 250, hy = ey - Math.cos(a) * 250;   // elbow out, hand up beside the head
      hand(g, [[sx, sy], [ex, ey], [hx, hy]], armW);
      blob(g, hx, hy, handR, handR);
    } else {
      hand(g, [[sx, sy], [sx + 40, BT + 470], [sx + 30, BT + 600]], armW);
      blob(g, sx + 30, BT + 610, handR, handR);
    }
  }
  if (o.holding === 'basket') {
    // a red shopping basket held in front by its handle, a loaf and a milk carton inside
    const bx = HX + 40, by = BT + 470, bw2 = 330, bh2 = 200;
    hand(g, [[HX + BW / 2 - 14, BT + 250], [HX + BW / 2 + 10, BT + 380], [bx + 60, by - 110]], armW);
    hand(g, [[bx - 120, by + 5], [bx - 100, by - 120], [bx + 100, by - 120], [bx + 120, by + 5]], 16, INK, 0.25);   // handle
    hand(g, [[bx - 112, by + 2], [bx - 95, by - 112], [bx + 95, by - 112], [bx + 112, by + 2]], 8, '#c8312a', 0.2);
    // contents peeking out
    g.fillStyle = '#d79a4a'; g.beginPath(); g.ellipse(bx - 60, by - 10, 85, 34, -0.25, 0, 7); g.fill(); hand(g, [[bx - 140, by + 5], [bx - 60, by - 46], [bx + 20, by - 30]], 7);
    const carton = [[bx + 30, by - 70], [bx + 95, by - 70], [bx + 95, by + 20], [bx + 30, by + 20]];
    polygon(g, carton); g.fillStyle = '#f5f7fb'; g.fill(); g.fillStyle = '#3d74c9'; g.fillRect(bx + 30, by - 30, 65, 22);
    hand(g, [...carton, carton[0]], 7, INK, 0.3);
    const bk = [[bx - bw2 / 2, by], [bx + bw2 / 2, by], [bx + bw2 / 2 - 22, by + bh2], [bx - bw2 / 2 + 22, by + bh2]];
    inkRing(g, bk, LIT, HEAVY * 0.7); polygon(g, bk); g.fillStyle = '#d8362d'; g.fill();
    g.save(); polygon(g, bk); g.clip(); g.fillStyle = '#a92820'; g.fillRect(bx + bw2 * 0.2, by, bw2, bh2);
    g.fillStyle = '#7a1c16'; for (let r = 0; r < 3; r++) for (let k = 0; k < 6; k++) g.fillRect(bx - bw2 / 2 + 40 + k * 46, by + 34 + r * 52, 26, 30);   // holes
    g.restore();
    blob(g, bx + 60, by - 110, handR, handR);
  }

  // ---- head (it tips on the neck) ----
  g.save(); g.translate(HX, BT + 15); g.rotate(tilt); g.translate(-HX, -(BT + 15));
  const head = ellipsePts(HX, HY, RX, RY);
  // hat first behind the head's top edge (its ink joins the head's)
  let hat = null;
  if (o.hat === true) {
    const bandTop = HY - RY * 0.8 - 62, bw = RX * 1.02;
    const puffs = [[-0.62, -0.1, 0.42], [-0.2, -0.38, 0.5], [0.3, -0.32, 0.48], [0.66, -0.06, 0.4], [0.05, 0.05, 0.55]]
      .map(([dx, dy, r]) => ellipsePts(HX + dx * bw, bandTop + dy * bw, r * bw, r * bw * 0.86, 90));
    const band = [[HX - bw * 0.78, bandTop], [HX + bw * 0.78, bandTop], [HX + bw * 0.78, bandTop + 95], [HX - bw * 0.78, bandTop + 95]];
    hat = {bandTop, bw, puffs, band};
    for (const p of puffs) inkRing(g, p, LIT, HEAVY);
    for (const p of puffs) { polygon(g, p); g.fillStyle = '#f7f5f8'; g.fill(); }
    g.save(); g.beginPath(); for (const p of puffs) { g.moveTo(...p[0]); for (const q of p) g.lineTo(...q); g.closePath(); } g.clip();
    const hs = g.createRadialGradient(HX - bw * 0.4, bandTop - bw * 0.4, bw * 0.2, HX, bandTop, bw * 1.2);
    hs.addColorStop(0, 'rgba(255,255,255,0)'); hs.addColorStop(1, 'rgba(170,160,196,0.75)');
    g.fillStyle = hs; g.fillRect(HX - bw * 1.3, bandTop - bw, bw * 2.6, bw * 1.4);
    g.restore();
    for (const k of [-0.38, 0.12]) hand(g, [[HX + k * bw, bandTop - bw * 0.05], [HX + (k + 0.08) * bw, bandTop - bw * 0.35], [HX + (k + 0.02) * bw, bandTop - bw * 0.6]], LIT * 1.6);
  }
  inkRing(g, head, LIT, HEAVY);
  polygon(g, head); g.fillStyle = '#f4f3f4'; g.fill();
  g.save(); polygon(g, head); g.clip();
  const shade = g.createRadialGradient(HX - RX * 0.28, HY - RY * 0.35, RX * 0.25, HX, HY, RX * 1.05);
  shade.addColorStop(0, 'rgba(255,255,255,0)'); shade.addColorStop(0.62, 'rgba(206,198,222,0.18)'); shade.addColorStop(1, 'rgba(160,150,186,0.75)');
  g.fillStyle = shade; g.fillRect(HX - RX, HY - RY, RX * 2, RY * 2);
  g.fillStyle = 'rgba(255,255,255,0.7)'; g.beginPath(); g.ellipse(HX - RX * 0.52, HY - RY * 0.42, RX * 0.12, RY * 0.07, -0.3, 0, 7); g.fill();
  // hair: down to the sides of the face, a parting, long light bands
  const hairEdge = [[HX - RX - 10, HY + 10], [HX - RX * 0.85, HY - RY * 0.3], [HX - RX * 0.4, HY - RY * 0.44], [HX + 20, HY - RY * 0.5],
                    [HX + RX * 0.3, HY - RY * 0.44], [HX + RX * 0.82, HY - RY * 0.3], [HX + RX + 10, HY + 10]];
  g.beginPath(); g.moveTo(...hairEdge[0]);
  g.lineTo(HX - RX - 10, HY - RY * 1.2); g.lineTo(HX + RX + 10, HY - RY * 1.2); g.lineTo(...hairEdge[6]);
  for (const q of hairEdge.slice().reverse().slice(1)) g.lineTo(...q);
  g.closePath(); g.fillStyle = o.hair; g.fill();
  // long light bands that follow the round of the head, like brush strokes in the hair
  for (const [r, a0, a1, wd] of [[0.84, 200, 245, 16], [0.7, 210, 250, 11], [0.84, 290, 330, 14]]) {
    const pts = []; for (let i = 0; i <= 6; i++) { const a = (a0 + (a1 - a0) * i / 6) * Math.PI / 180; pts.push([HX + Math.cos(a) * RX * r, HY + 10 + Math.sin(a) * RY * r * 1.05]); }
    hand(g, pts, wd, 'rgba(255,232,205,0.22)', 0.5);
  }
  g.restore();
  hand(g, hairEdge.slice(1, 6), LIT * 2.2, INK, 0.5);
  hand(g, [[HX + 20, HY - RY * 0.5], [HX + 32, HY - RY * 0.72], [HX + 14, HY - RY * 0.95]], LIT * 1.7);   // parting

  // hat band over the top of the head
  if (hat) {
    const {bandTop, bw} = hat;
    // a band that wraps the head: its bottom edge curves with the head
    const band = [];
    for (let i = 0; i <= 30; i++) { const t = i / 30; band.push([HX - bw * 0.8 + t * bw * 1.6, bandTop + 8 * Math.sin(t * Math.PI) * -1]); }
    for (let i = 30; i >= 0; i--) { const t = i / 30; band.push([HX - bw * 0.82 + t * bw * 1.64, bandTop + 100 + 22 * Math.sin(t * Math.PI)]); }
    inkRing(g, band, LIT, HEAVY * 0.85);
    polygon(g, band); g.fillStyle = '#f3f0f5'; g.fill();
    g.save(); polygon(g, band); g.clip();
    const bs = g.createLinearGradient(HX - bw * 0.8, 0, HX + bw * 0.8, 0); bs.addColorStop(0, 'rgba(160,150,186,0)'); bs.addColorStop(0.55, 'rgba(160,150,186,0.1)'); bs.addColorStop(1, 'rgba(150,140,180,0.6)');
    g.fillStyle = bs; g.fillRect(HX - bw, bandTop - 20, bw * 2, 160); g.restore();
  }

  // ---- the face: features as bold as the outline (3.5 to 4.5% of the head's width) ----
  const F = RX * 2 * 0.04;
  const eyeY = HY + RY * 0.12, eyeDX = RX * 2 * 0.14;
  const open = o.blink ? [] : [-1, 1];                       // the eyes to draw: none during a blink
  if (o.face === 'tired') {
    for (const s of open) {
      const ex = HX + s * eyeDX;
      blob(g, ex, eyeY + 12, RX * 0.07, RX * 0.075);
      hand(g, [[ex - RX * 0.15, eyeY - 2], [ex, eyeY - 6], [ex + RX * 0.15, eyeY - 1]], F * 1.1, INK, 0.35);       // heavy lid
      hand(g, [[ex - RX * 0.1, eyeY + RX * 0.17], [ex, eyeY + RX * 0.23], [ex + RX * 0.1, eyeY + RX * 0.17]], F * 0.45, '#9a8fa8', 0.3);   // bags
    }
    brow(g, HX - eyeDX - RX * 0.17, eyeY - RY * 0.2, HX - eyeDX + RX * 0.14, eyeY - RY * 0.32, 4, F * 1.2);
    brow(g, HX + eyeDX - RX * 0.14, eyeY - RY * 0.32, HX + eyeDX + RX * 0.17, eyeY - RY * 0.2, 4, F * 1.2);
    const my = HY + RY * 0.55;
    hand(g, [[HX - RX * 0.2, my], [HX - RX * 0.08, my - 12], [HX + RX * 0.04, my + 8], [HX + RX * 0.15, my - 6], [HX + RX * 0.22, my]], F * 0.85, INK, 0.4);   // wavy, worried
  }
  if (o.face === 'smirk') {
    // plain tall oval eyes, one brow cocked, a side smile: the calm one who knows something
    for (const sgn of open) blob(g, HX + sgn * eyeDX, eyeY + 6, RX * 0.085, RX * 0.115);
    brow(g, HX - eyeDX - RX * 0.16, eyeY - RY * 0.28, HX - eyeDX + RX * 0.14, eyeY - RY * 0.27, 2, F * 1.15);
    brow(g, HX + eyeDX - RX * 0.14, eyeY - RY * 0.36, HX + eyeDX + RX * 0.17, eyeY - RY * 0.44, 10, F * 1.15);
    const my = HY + RY * 0.52;
    hand(g, [[HX - RX * 0.12, my + 4], [HX + RX * 0.06, my + 6], [HX + RX * 0.2, my - 10]], F * 0.85, INK, 0.3);
  }
  if (o.face === 'shock') {
    // white rings with tiny pupils, brows flung up, a small round mouth
    for (const sgn of open) {
      const ex = HX + sgn * eyeDX, ring = ellipsePts(ex, eyeY + 4, RX * 0.13, RX * 0.14, 48);
      inkRing(g, ring, F * 0.45, F * 0.75); polygon(g, ring); g.fillStyle = '#ffffff'; g.fill();
      blob(g, ex, eyeY + 6, RX * 0.035, RX * 0.035);
    }
    brow(g, HX - eyeDX - RX * 0.15, eyeY - RY * 0.42, HX - eyeDX + RX * 0.13, eyeY - RY * 0.5, 10, F * 1.1);
    brow(g, HX + eyeDX - RX * 0.13, eyeY - RY * 0.5, HX + eyeDX + RX * 0.15, eyeY - RY * 0.42, 10, F * 1.1);
    blob(g, HX, HY + RY * 0.58, RX * 0.075, RX * 0.1);
  }
  if (o.face === 'down') {
    // eyes on something below (a phone): pupils low under heavy lids, a flat mouth
    for (const sgn of open) {
      const ex = HX + sgn * eyeDX;
      blob(g, ex, eyeY + 20, RX * 0.07, RX * 0.06);
      hand(g, [[ex - RX * 0.14, eyeY + 6], [ex, eyeY + 2], [ex + RX * 0.14, eyeY + 6]], F * 1.05);
    }
    brow(g, HX - eyeDX - RX * 0.15, eyeY - RY * 0.24, HX - eyeDX + RX * 0.14, eyeY - RY * 0.25, 2, F * 1.1);
    brow(g, HX + eyeDX - RX * 0.14, eyeY - RY * 0.25, HX + eyeDX + RX * 0.15, eyeY - RY * 0.24, 2, F * 1.1);
    hand(g, [[HX - RX * 0.12, HY + RY * 0.56], [HX + RX * 0.12, HY + RY * 0.56]], F * 0.8);
  }
  if (o.face === 'angry') {
    // brows pulled down to the middle, flat-topped eyes, a frown
    for (const sgn of open) blob(g, HX + sgn * eyeDX, eyeY + 10, RX * 0.075, RX * 0.08);
    brow(g, HX - eyeDX - RX * 0.16, eyeY - RY * 0.36, HX - eyeDX + RX * 0.14, eyeY - RY * 0.16, -2, F * 1.35);
    brow(g, HX + eyeDX - RX * 0.14, eyeY - RY * 0.16, HX + eyeDX + RX * 0.16, eyeY - RY * 0.36, -2, F * 1.35);
    hand(g, [[HX - RX * 0.18, HY + RY * 0.62], [HX, HY + RY * 0.5], [HX + RX * 0.18, HY + RY * 0.62]], F * 0.85);
  }
  if (o.face === 'happy') {
    // eyes shut in two arcs, a big grin with a teeth grid
    for (const sgn of open) { const ex = HX + sgn * eyeDX; hand(g, [[ex - RX * 0.11, eyeY + 10], [ex, eyeY - 14], [ex + RX * 0.11, eyeY + 10]], F, INK, 0.25); }
    brow(g, HX - eyeDX - RX * 0.15, eyeY - RY * 0.34, HX - eyeDX + RX * 0.14, eyeY - RY * 0.38, 6, F * 1.1);
    brow(g, HX + eyeDX - RX * 0.14, eyeY - RY * 0.38, HX + eyeDX + RX * 0.15, eyeY - RY * 0.34, 6, F * 1.1);
    const my = HY + RY * 0.42, mw = RX * 0.3, mh = RY * 0.28;
    const mouth = [[HX - mw, my], [HX + mw, my], [HX + mw * 0.7, my + mh], [HX - mw * 0.7, my + mh]];
    const rounded = []; for (let i = 0; i <= 24; i++) { const t = i / 24; rounded.push([HX - mw + 2 * mw * t, my]); }
    for (let i = 24; i >= 0; i--) { const t = i / 24; rounded.push([HX - mw + 2 * mw * t, my + mh * Math.sin(Math.PI * t) ** 0.6]); }
    polygon(g, rounded); g.fillStyle = '#ffffff'; g.fill();
    g.save(); polygon(g, rounded); g.clip();
    for (const k of [-0.5, 0, 0.5]) hand(g, [[HX + mw * k, my - 4], [HX + mw * k, my + mh + 4]], F * 0.45);
    hand(g, [[HX - mw, my + mh * 0.45], [HX + mw, my + mh * 0.45]], F * 0.45);
    g.restore();
    hand(g, [...rounded.filter((_, i) => i % 2 === 0), rounded[0]], F * 0.75, INK, 0.25);
  }
  if (o.blink) {
    // eyes shut for two frames: a closed lid line (a blink hides a change of face)
    for (const sgn of [-1, 1]) {
      const ex = HX + sgn * eyeDX;
      hand(g, [[ex - RX * 0.1, eyeY + 10], [ex, eyeY + 18], [ex + RX * 0.1, eyeY + 10]], F * 0.9);
    }
  }
  g.restore(); g.restore();
  return c;
}
