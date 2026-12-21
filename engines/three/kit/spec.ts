// STIICK cartoon kit: the resolved story file a project's project.json becomes (engines/three/tools/resolve.py).
// Every time here is already in seconds (words resolved) and every shot/camera key in frames.
export type V3 = [number, number, number];
/** visible from..until (seconds), or several such windows */
export type Show = [number, number?] | [number, number?][];
export type V2 = [number, number];
export type Light = "day" | "golden";

/** camera key: `f` = first frame of the move (glides are centred on their word, cuts land on it) */
export type CamKey = {
  f: number; dur?: number; cut?: boolean;
  pos: V3; look: V3; fov?: number; roll?: number;
  /** creeping push-in per frame (0.0015-0.0035; 0 = none) and a punch (~0.006) over the first punchN frames */
  push?: number; punch?: number; punchN?: number;
  /** true: the lens stays put and the fov narrows (lenses next to walls); false: dolly toward the look point */
  zoom?: boolean;
  /** pos and look are offsets from this actor's (or group's) position at the frame */
  follow?: string; followY?: boolean;
  /** crane: curve the move through this point (quadratic Bezier), like the bridge's final crane-out */
  via?: V3;
};
export type Focus = V3 | { actor: string; dy?: number };
export type DofKey = { f: number; dur?: number; cInf: number; focus?: Focus };
export type ShotSpec = {
  id: number; a: number; b: number; light: Light; sunAz?: number; sunEl?: number; xfade?: number; cams: CamKey[];
  /** stage filter: names of actors / groups / crowds shown in this shot (default: all whose own `shots` allow it) */
  note?: string;
};

// ---------------- world ----------------
export type Rect = [number, number, number, number]; // x0, z0, x1, z1
export type Mat = string; // marble | stone | cream | wood | planks | beam | brick | iron | steel | cobble | grass | sand | mud | dirt | roof:#hex | slate:#hex | paint:#hex | cloth:#hex | unlit:#hex
export type PartKey = { t: number; dur?: number; ease?: "glide" | "smooth" | "in" | "out" | "lin"; pos?: V3; rot?: V3; scale?: V3 | number };
export type Part = {
  id?: string; parent?: string;
  shape: "box" | "cyl" | "cone" | "sphere" | "dome" | "torus" | "group" | "kit" | "plane" | "disc";
  /** box [w, h, d] (base on y = 0); cyl [rTop, rBottom, h, segments?]; cone [r, h, segments?]; sphere/dome [r]; torus [R, r]; plane [w, d]; kit [height] */
  size?: number[];
  kit?: string;
  pos?: V3; rot?: V3; scale?: V3 | number; mat?: Mat; tile?: number;
  /** copies around a ring: n copies at radius r (local y axis), optional start angle (deg) */
  ring?: { n: number; r: number; a0?: number };
  /** copies along a line: n copies, step [dx, dy, dz] */
  row?: { n: number; step: V3 };
  show?: Show;
  keys?: PartKey[];
  cast?: boolean; ink?: boolean;
};
export type House = { x: number; z: number; yaw: number; w?: number; d?: number; h?: number; style?: number; y?: number };
export type HouseRow = { x: number; z: number; dir: number; len: number; yaw: number; depth?: number; gap?: number; seed?: number; y?: number; skip?: number };
export type Prop = { kit: string; x: number; z: number; y?: number; h: number; yaw?: number };
export type Scatter = { kinds: string[]; count: number; area: Rect; h: V2; avoid?: [number, number, number][]; seed?: number; y?: number };
export type Water = { rect: Rect; level: number; walls?: boolean; bed?: number };
export type Paving = { rect?: Rect; disc?: [number, number, number]; mat: Mat; y?: number; tile?: number };
export type WorldSpec = {
  seed?: number;
  ground?: { mat?: Mat; y?: number };
  paving?: Paving[];
  water?: Water[];
  houses?: House[];
  rows?: HouseRow[];
  props?: Prop[];
  scatter?: Scatter[];
  hills?: boolean | [number, number, number, number, number][];
  parts?: Part[];
  smoke?: V3[];
  clouds?: boolean;
};

// ---------------- cast ----------------
export type OutfitSpec = string | ({ base?: string } & Record<string, unknown>);
export type Move = { t: number; dur: number; to: V2; y?: number; mode?: "stroll" | "march" };
export type Act = {
  t: number; mode?: "stand" | "sit" | "fall" | "march" | "stroll"; expr?: string; look?: number; wave?: boolean | number;
  prop?: null | "icecream" | "shako" | "hammer"; facing?: -1 | 0 | 1; tilt?: number; hop?: number; side?: boolean; yaw?: number;
};
export type Actor = {
  id: string; outfit: OutfitSpec; x: number; z: number; y?: number; scale?: number; yaw?: number;
  moves?: Move[]; acts?: Act[]; hits?: number[]; shots?: number[]; show?: Show;
};
export type Group = {
  id: string; outfits: OutfitSpec[]; rows: number; files: number; gap?: number; spacing?: number;
  x: number; z: number; y?: number; dir: number; moves?: Move[]; march?: boolean; acts?: Act[]; exprs?: string[]; shots?: number[]; show?: Show;
};
export type Crowd = {
  id: string; outfits: OutfitSpec[]; count: number; area?: Rect; ring?: [number, number, number, number]; y?: number; face?: V2;
  exprs?: string[]; cheer?: [number, number][]; kidEvery?: number; seed?: number; shots?: number[]; show?: Show; avoid?: [number, number, number][];
};
export type CastSpec = { actors?: Actor[]; groups?: Group[]; crowds?: Crowd[] };

export type FxSpec = {
  t: number; dur?: number; kind: "burst" | "splash" | "puff" | "stars" | "ring" | "creak" | "note" | "smoke";
  pos?: V3; actor?: string; dy?: number; size?: number; rot?: number; loop?: number; until?: number; col?: string; shots?: number[];
};

export type Spec = {
  name: string; fps: number; total: number; flash: number | null;
  shots: ShotSpec[]; dof: DofKey[]; kicks: [number, number][];
  foreground: { a: number; b: number; kit: string; pos: V3; s?: number; yaw?: number }[];
  world: WorldSpec; cast: CastSpec; fx: FxSpec[];
};
