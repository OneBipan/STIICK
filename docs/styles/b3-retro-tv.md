# B3 · Retro TV

Ported from [b3-television.md](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/references/b3-television.md), [b3-semantic-motion.md](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/references/b3-semantic-motion.md)
and `televisionFinish` / `drawB3Silhouette` ([b3-graphics.mjs](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/scripts/b3-graphics.mjs), [b-code-motion-kit.mjs](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/scripts/b-code-motion-kit.mjs)), MIT.
Reference: [9:16 reference](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b3/portrait-approved-2026-11-13.mp4).

| element | rule | STIICK value |
|---|---|---|
| field | dark field, keep the black negative space | `#0B0C0D` + radial vignette |
| figures | faceless light-grey silhouettes, thick round limbs, filled head; people act through pose and staging | line 13 (limbs), torso 1.6x, `tone` for a second grey |
| finish | one restrained television pass on the whole frame: scanlines, vignette, slight beam flicker | `television: 0.45` |
| cuts | a brief signal displacement on the cut, kept out of the caption band | transition `signal` |
| captions | uppercase white heavy sans with a soft glow, no box | Poppins ExtraBold, 50 units in 9:16 (64/1280), 21.9 in 16:9 |
| headings | sparse, uppercase, small; a channel label top-left (`label`) | Poppins ExtraBold |
| staging | show the full space first; change one relationship per scene; no coloured flowchart boxes; no clicks on every cut | |
