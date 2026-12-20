// Pose library for the procedural stick figure. A pose places the hands relative to the shoulder and the
// feet relative to the hip (body-local units, character facing +x, y down; arm reach 94, leg reach 102),
// with an elbow/knee bend side for the two-bone IK. Between poses the solved joints are interpolated.
// Directions: "b" = back arm/leg, "f" = front arm/leg.
export type Limb = { t: [number, number]; bend: 1 | -1 };
export type Pose = {
  lean: number;          // torso lean in degrees (+ forward)
  head: number;          // head tilt in degrees (+ nods forward/down)
  bA: Limb; fA: Limb; bL: Limb; fL: Limb;
  lift?: number;         // body lifted off the ground (jump)
  gaze?: string;         // default gaze for the pose
  seat?: boolean;        // sitting: hip low, draw a stool when requested
  anim?: string;         // built-in motion: wave | bounce | shake | tap | nod
};
const arm = (x: number, y: number, bend: 1 | -1 = 1): Limb => ({ t: [x, y], bend });
const leg = (x: number, y: number, bend: 1 | -1 = -1): Limb => ({ t: [x, y], bend });
const stand = { bL: leg(-11, 101), fL: leg(12, 101) };

export const POSES: Record<string, Pose> = {
  stand:     { lean: 0, head: 0, bA: arm(-17, 86), fA: arm(18, 86), ...stand },
  idle:      { lean: 0, head: 0, bA: arm(-17, 86), fA: arm(18, 86), ...stand },
  wave:      { lean: -2, head: -4, bA: arm(-17, 86), fA: arm(46, -74, 1), ...stand, anim: "wave" },
  point:     { lean: 3, head: 0, bA: arm(-15, 86), fA: arm(91, -8, 1), ...stand },
  point_up:  { lean: -2, head: -10, bA: arm(-15, 86), fA: arm(30, -88, 1), ...stand, gaze: "up" },
  point_down:{ lean: 6, head: 12, bA: arm(-15, 86), fA: arm(66, 62, 1), ...stand, gaze: "down" },
  present:   { lean: 0, head: -3, bA: arm(-16, 86), fA: arm(72, 26, 1), ...stand },
  explain:   { lean: 2, head: 0, bA: arm(34, 40, 1), fA: arm(70, 8, 1), ...stand, anim: "tap" },
  think:     { lean: 0, head: -8, bA: arm(16, 40, 1), fA: arm(16, -14, 1), ...stand, gaze: "up" },
  cheer:     { lean: -3, head: -8, bA: arm(-40, -82, -1), fA: arm(40, -82, 1), bL: leg(-20, 99), fL: leg(20, 99) },
  celebrate: { lean: -3, head: -8, bA: arm(-40, -82, -1), fA: arm(40, -82, 1), bL: leg(-18, 92), fL: leg(18, 92), anim: "bounce" },
  shrug:     { lean: 0, head: 8, bA: arm(-50, -12, -1), fA: arm(50, -12, 1), ...stand },
  sad:       { lean: 9, head: 20, bA: arm(-7, 90), fA: arm(8, 90), bL: leg(-8, 101), fL: leg(8, 101), gaze: "down" },
  stressed:  { lean: 4, head: 6, bA: arm(-18, -66, -1), fA: arm(18, -66, 1), bL: leg(-15, 100), fL: leg(15, 100), anim: "shake" },
  facepalm:  { lean: 7, head: 16, bA: arm(-12, 88), fA: arm(14, -38, 1), ...stand },
  hold:      { lean: 2, head: 4, bA: arm(52, 26, 1), fA: arm(62, 22, 1), ...stand, gaze: "down" },
  carry:     { lean: -2, head: 0, bA: arm(40, -40, 1), fA: arm(50, -44, 1), bL: leg(-14, 100), fL: leg(14, 100) },
  sit:       { lean: 4, head: 2, bA: arm(40, 50, 1), fA: arm(48, 46, 1), bL: leg(48, 52), fL: leg(54, 52), seat: true },
  sit_think: { lean: 6, head: -6, bA: arm(40, 50, 1), fA: arm(16, -14, 1), bL: leg(48, 52), fL: leg(54, 52), seat: true, gaze: "up" },
  type:      { lean: 10, head: 8, bA: arm(60, 34, 1), fA: arm(68, 32, 1), bL: leg(48, 52), fL: leg(54, 52), seat: true, anim: "tap", gaze: "down" },
  jump:      { lean: -4, head: -8, bA: arm(-44, -76, -1), fA: arm(44, -76, 1), bL: leg(-16, 76), fL: leg(18, 72), lift: 40 },
  run:       { lean: 12, head: 0, bA: arm(-30, 50), fA: arm(40, 40, 1), bL: leg(-30, 90), fL: leg(34, 86) },
  walk:      { lean: 3, head: 0, bA: arm(-20, 84), fA: arm(22, 84), ...stand },
  scared:    { lean: -8, head: -4, bA: arm(30, -30, 1), fA: arm(44, -36, 1), bL: leg(-24, 99), fL: leg(8, 101), anim: "shake" },
  push:      { lean: 18, head: 0, bA: arm(78, -16, 1), fA: arm(84, -22, 1), bL: leg(-40, 92), fL: leg(10, 101) },
  kneel:     { lean: 6, head: 8, bA: arm(-12, 70), fA: arm(30, 60, 1), bL: leg(-50, 52), fL: leg(30, 60), gaze: "down" },
  sleep:     { lean: 14, head: 30, bA: arm(-6, 88), fA: arm(6, 88), bL: leg(-8, 101), fL: leg(8, 101), gaze: "closed" },
  nod:       { lean: 1, head: 4, bA: arm(-17, 86), fA: arm(18, 86), ...stand, anim: "nod" },
};
export const POSE_NAMES = Object.keys(POSES);
export const FACES = ["neutral", "happy", "grin", "laugh", "sad", "cry", "surprised", "shocked", "angry", "worried", "thinking", "determined", "sleepy", "smirk", "love", "scared"];
