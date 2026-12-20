// One composition, "Video". Its size, length and content all come from the timeline passed as input props
// (build/timeline.json written by tools/plan.py), so the same code path renders every project.
import React from "react";
import { Composition } from "remotion";
import { Video } from "./engine/Video";
import type { Timeline } from "./engine/types";

const placeholder: Timeline = {
  version: 1, project: "placeholder", title: "STIICK", style: "B1", aspect: "9:16", fps: 30, width: 1080, height: 1920, frames: 60,
  captions: true, cast: {}, cues: [{ text: "Run tools/plan.py to make a timeline.", start: 0, end: 60 }],
  scenes: [{ id: "s1", start: 0, end: 60, transition: "cut", bg: {}, camera: [], elements: [
    { id: "h", type: "heading", in: 0, out: null, text: "STIICK", x: 0.5, y: 0.25 },
    { id: "me", type: "character", in: 0, out: null, keys: [{ f: 0, pose: "wave", face: "happy", x: 0.5, y: 0.62 }] },
  ] }],
};

export const Root: React.FC = () => (
  <Composition
    id="Video"
    component={Video as any}
    defaultProps={placeholder as any}
    durationInFrames={60}
    fps={30}
    width={1080}
    height={1920}
    calculateMetadata={({ props }) => {
      const p = props as unknown as Timeline;
      return { durationInFrames: p.frames, fps: p.fps, width: p.width, height: p.height };
    }}
  />
);
