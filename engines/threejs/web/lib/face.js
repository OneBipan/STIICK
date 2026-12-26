// Face layer: drawn on a 1024x512 canvas wrapped lon/lat on the white sphere head (three.js SphereGeometry uv:
// u = 0.25 is the front (+Z), v = 0.5 the equator). Ink #2A0F66 for every drawn line (TOI study: one ink colour,
// big half-lidded pupils hanging from a flat lid bar, thick bar brows, small low mouth, lashes/blush for women).
export const FW = 1024, FH = 512;
const PX = FW / 360;                    // pixels per degree (same both ways)
const INK = '#2a0f66';
const X = lon => (0.25 + lon / 360) * FW;
const Y = lat => (90 - lat) / 180 * FH;

// expression table: lid 0 open .. 1 closed; brows [inner dy, outer dy] in degrees per side (+ = up); mouth
export const EXPR = {
  neutral:    { lid: 0.30, brow: [[0, 0], [0, 0]], mouth: 'rest' },
  happy:      { lid: 0.25, brow: [[3, 1.5], [3, 1.5]], mouth: 'smile' },
  smug:       { lid: 0.55, brow: [[-1.5, 2.5], [2.5, 5]], mouth: 'smirk' },
  squint:     { lid: 0.62, brow: [[-3, 1], [-3, 1]], mouth: 'flat' },
  determined: { lid: 0.40, brow: [[-3.5, 1.5], [-3.5, 1.5]], mouth: 'flat' },
  surprised:  { lid: 0.00, brow: [[6, 5], [6, 5]], mouth: 'jawdrop', pupil: 0.8 },
  shrug:      { lid: 0.45, brow: [[4, 1], [5, 2]], mouth: 'smirk' },
  sly:        { lid: 0.50, brow: [[-2, 2], [3, 4]], mouth: 'smirk' },
};

// talking mouth shapes (Rhubarb-like A..F); a talk track picks one every 2 frames (~15 changes/s)
export const TALK = ['B', 'C', 'D', 'C', 'E', 'B', 'F', 'A', 'C', 'D', 'B', 'E'];

function roundBar(g, x0, y0, x1, y1, w) {
  g.lineCap = 'round'; g.lineWidth = w; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
}

function eye(g, side, st, style, gaze) {
  // side +1 = the character's left (+X), -1 = right
  const cx = X(side * 19.5), cy = Y(4);
  const ew = 34 * PX, eh = 26 * PX * (st.pupil ?? 1);
  const pw = 20 * PX * (st.pupil ?? 1), ph = 24.5 * PX * (st.pupil ?? 1);
  const lid = st.blink ? 1 : st.lid;
  const px = cx + (gaze?.[0] ?? 0) * 3.5 * PX, py = cy - (gaze?.[1] ?? 0) * 2.5 * PX;
  const lidY = cy - ph / 2 + lid * ph * 0.95;               // lid line
  if (lid < 0.97) {
    g.save();
    g.beginPath(); g.rect(cx - ew, lidY, ew * 2, eh * 2); g.clip();
    const gr = g.createLinearGradient(0, py - ph / 2, 0, py + ph / 2);
    gr.addColorStop(0, INK); gr.addColorStop(0.55, INK); gr.addColorStop(1, '#6a4fb0');
    g.fillStyle = gr; g.beginPath(); g.ellipse(px, py, pw / 2, ph / 2, 0, 0, Math.PI * 2); g.fill();
    // highlight (lower inner side)
    g.fillStyle = '#ffffff'; g.beginPath(); g.ellipse(px - side * pw * 0.18, py + ph * 0.18, pw * 0.12, ph * 0.10, 0, 0, Math.PI * 2); g.fill();
    g.restore();
  }
  // eyeshadow above the lid (grandma)
  if (style.eyeshadow && lid < 0.97) {
    g.fillStyle = style.eyeshadow;
    g.beginPath(); g.ellipse(cx, lidY - 1.2 * PX, ew * 0.40, 2.6 * PX, 0, Math.PI, Math.PI * 2); g.fill();
  }
  g.strokeStyle = INK;
  if (lid >= 0.97) {                                          // closed: a curved lid line
    g.lineWidth = 4.0 * PX; g.lineCap = 'round';
    g.beginPath(); g.moveTo(cx - ew * 0.38, cy + 1 * PX); g.quadraticCurveTo(cx, cy + 4.5 * PX, cx + ew * 0.38, cy + 1 * PX); g.stroke();
  } else {
    roundBar(g, cx - ew * 0.40, lidY, cx + ew * 0.40, lidY, 4.2 * PX);
  }
  if (style.lashes) {                                         // 2-3 flicks at the outer corner
    const ox = cx + side * ew * 0.40, oy = lid >= 0.97 ? cy + 1 * PX : lidY;
    g.lineWidth = 2.0 * PX; g.lineCap = 'round';
    for (let i = 0; i < 3; i++) {
      const a = (-0.35 - i * 0.42);
      g.beginPath(); g.moveTo(ox - side * i * 1.6 * PX, oy);
      g.quadraticCurveTo(ox + side * (1.5 + i * 0.3) * PX, oy - 2.5 * PX, ox + side * Math.cos(a) * 5 * PX, oy + Math.sin(a) * 5.5 * PX);
      g.stroke();
    }
  }
  if (style.bags) {
    g.strokeStyle = '#b9b2cc'; g.lineWidth = 1.0 * PX;
    g.beginPath(); g.moveTo(cx - ew * 0.25, cy + ph * 0.62); g.quadraticCurveTo(cx, cy + ph * 0.78, cx + ew * 0.25, cy + ph * 0.62); g.stroke();
  }
}

function brow(g, side, st, style) {
  const b = st.brow[side > 0 ? 0 : 1];
  const inner = X(side * 8.5), outer = X(side * 31);
  const base = 23 + (style.browY ?? 0);
  g.strokeStyle = style.browColor || INK;
  roundBar(g, inner, Y(base + b[0] * 1.3), outer, Y(base + b[1] * 1.3 - 1), (style.browW ?? 4.6) * 1.2 * PX);
}

function mouth(g, shape, style) {
  const cx = X(0), cy = Y(-25);
  const w = 27 * PX;
  g.fillStyle = INK; g.strokeStyle = INK; g.lineCap = 'round'; g.lineJoin = 'round';
  const tongue = '#d98fb8';
  const lip = style.lips;
  const oval = (rx, ry, tg) => {
    g.fillStyle = INK; g.beginPath(); g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); g.fill();
    if (tg) { g.fillStyle = tongue; g.beginPath(); g.ellipse(cx, cy + ry * 0.45, rx * 0.6, ry * 0.4, 0, 0, Math.PI * 2); g.fill(); }
    if (lip) { g.strokeStyle = lip; g.lineWidth = 1.4 * PX; g.beginPath(); g.ellipse(cx, cy, rx + 0.8 * PX, ry + 0.8 * PX, 0, 0, Math.PI * 2); g.stroke(); }
  };
  const dShape = (rx, ry, tg) => {             // flat top, round bottom (open laugh)
    g.fillStyle = INK; g.beginPath(); g.moveTo(cx - rx, cy - ry * 0.25); g.lineTo(cx + rx, cy - ry * 0.25);
    g.bezierCurveTo(cx + rx, cy + ry * 1.1, cx - rx, cy + ry * 1.1, cx - rx, cy - ry * 0.25); g.fill();
    if (tg) { g.fillStyle = tongue; g.beginPath(); g.ellipse(cx, cy + ry * 0.55, rx * 0.55, ry * 0.3, 0, 0, Math.PI * 2); g.fill(); }
  };
  switch (shape) {
    case 'rest': case 'X':
      g.lineWidth = 3.8 * PX; g.beginPath(); g.moveTo(cx - w * 0.32, cy); g.quadraticCurveTo(cx, cy + 2.6 * PX, cx + w * 0.32, cy); g.stroke(); break;
    case 'A': case 'flat':
      g.lineWidth = 3.8 * PX; g.beginPath(); g.moveTo(cx - w * 0.30, cy); g.lineTo(cx + w * 0.30, cy); g.stroke(); break;
    case 'smile':
      g.lineWidth = 4.0 * PX; g.beginPath(); g.moveTo(cx - w * 0.45, cy - 2.5 * PX); g.quadraticCurveTo(cx, cy + 8 * PX, cx + w * 0.45, cy - 2.5 * PX); g.stroke(); if (lip) { g.strokeStyle = lip; g.lineWidth = 2.2 * PX; g.beginPath(); g.moveTo(cx - w * 0.36, cy + 1.2 * PX); g.quadraticCurveTo(cx, cy + 8.5 * PX, cx + w * 0.36, cy + 1.2 * PX); g.stroke(); } break;
    case 'smirk':
      g.lineWidth = 4.0 * PX; g.beginPath(); g.moveTo(cx - w * 0.38, cy + 0.5 * PX); g.quadraticCurveTo(cx + w * 0.05, cy + 3 * PX, cx + w * 0.42, cy - 4 * PX); g.stroke(); if (lip) { g.strokeStyle = lip; g.lineWidth = 2 * PX; g.beginPath(); g.moveTo(cx - w * 0.3, cy + 2.6 * PX); g.quadraticCurveTo(cx + w * 0.05, cy + 4.8 * PX, cx + w * 0.3, cy + 0.6 * PX); g.stroke(); } break;
    case 'B': oval(w * 0.26, 2.6 * PX, false); break;
    case 'C': oval(w * 0.30, 4.6 * PX, true); break;
    case 'D': dShape(w * 0.42, 7.5 * PX, true); break;
    case 'E': oval(w * 0.24, 5.2 * PX, true); break;
    case 'F': oval(w * 0.14, 3.4 * PX, false); break;
    case 'jawdrop': oval(w * 0.30, 10 * PX, true); break;
    default: g.lineWidth = 3 * PX; g.beginPath(); g.moveTo(cx - w * 0.3, cy); g.lineTo(cx + w * 0.3, cy); g.stroke();
  }
}

export function drawFace(canvas, style, st, mouthShape, gaze) {
  const g = canvas.getContext('2d');
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, FW, FH);
  if (style.blush) {
    for (const s of [-1, 1]) {
      const cx = X(s * 27), cy = Y(-12), r = 8 * PX;
      const gr = g.createRadialGradient(cx, cy, 0, cx, cy, r);
      gr.addColorStop(0, style.blush); gr.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = gr; g.beginPath(); g.ellipse(cx, cy, r, r * 0.65, 0, 0, Math.PI * 2); g.fill();
    }
  }
  if (style.wrinkles) {
    g.strokeStyle = '#c8c2d6'; g.lineWidth = 0.9 * PX; g.lineCap = 'round';
    for (const s of [-1, 1]) {
      for (let i = 0; i < 3; i++) {             // crow's feet
        const ox = X(s * 33), oy = Y(5 + (i - 1) * 3.2);
        g.beginPath(); g.moveTo(ox, oy); g.lineTo(ox + s * 4 * PX, oy + (i - 1) * 1.6 * PX); g.stroke();
      }
      g.beginPath(); g.moveTo(X(s * 14), Y(-16)); g.quadraticCurveTo(X(s * 17), Y(-22), X(s * 15), Y(-28)); g.stroke();  // smile lines
    }
    g.beginPath(); g.moveTo(X(-8), Y(31)); g.quadraticCurveTo(X(0), Y(32.5), X(8), Y(31)); g.stroke();
  }
  if (style.moustache) {
    g.fillStyle = style.hairColor || INK;
    g.beginPath(); g.ellipse(X(-4.2), Y(-18.5), 5.5 * PX, 2.6 * PX, 0.25, 0, Math.PI * 2); g.fill();
    g.beginPath(); g.ellipse(X(4.2), Y(-18.5), 5.5 * PX, 2.6 * PX, -0.25, 0, Math.PI * 2); g.fill();
  }
  for (const s of [-1, 1]) { eye(g, s, st, style, gaze); brow(g, s, st, style); }
  mouth(g, mouthShape || st.mouth, style);
}
