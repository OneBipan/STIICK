// The timeline is the only input of the renderer. tools/plan.py writes it (build/timeline.json) from
// projects/<name>/video.json + script.json after the voice and word timings are known, so every frame
// number below is absolute (frames from the start of the video).

export type StyleId = "B1" | "B2" | "B3" | "B4";

export type CharState = {
  f: number;            // frame the change starts
  pose?: string;
  face?: string;
  x?: number;           // 0..1 of the frame width
  y?: number;           // 0..1 of the frame height (where the feet stand)
  facing?: 1 | -1;
  scale?: number;
  dur?: number;         // frames a move/pose change takes
  walk?: boolean;       // legs cycle while moving
  look?: string;        // gaze: forward | up | down | viewer
};

export type El = {
  id: string;
  type: string;         // character | heading | text | prop | icon | arrow | underline | circle | counter | sticky | chart | emote | shape
  in: number;           // first frame visible
  out: number | null;   // first frame hidden (null = until the scene ends)
  [k: string]: any;
};

export type CameraKey = { f: number; zoom: number; x: number; y: number; dur: number };

export type Scene = {
  id: string;
  start: number;
  end: number;          // exclusive
  transition: string;   // cut | fade | slide | wipe | signal
  bg: Record<string, any>;
  camera: CameraKey[];
  elements: El[];
};

export type Cue = { text: string; start: number; end: number };

export type Timeline = {
  version: number;
  project: string;
  title: string;
  style: StyleId;
  aspect: "9:16" | "16:9";
  fps: number;
  width: number;
  height: number;
  frames: number;
  captions: boolean;
  label?: string;
  cast: Record<string, Record<string, any>>;
  scenes: Scene[];
  cues: Cue[];
};
