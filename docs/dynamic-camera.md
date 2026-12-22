# dynamic-camera branch: one-take camera, storyboard, acting kit, recorded foley

Everything renders on GitHub Actions; nothing here changes `main`.

## One-take camera (engines/moderngl/tools/onetake.py -> stiick_onetake.py)
- `cam = OneTake(length, sd=0.14)`; keys: `K(t, aim, dist, yaw, pitch, fov)` (orbit a world point), `T(t, target_fn,
  offset, dist, yaw, pitch, fov)` (follow a moving actor / prop), `E(t, eye, aim, fov)` (exact eye point, e.g. a
  doorway); `hold(t0, t1)`. Parameters blend per key (smooth ease) and the path is Gaussian smoothed like the kit's
  track(). Bank is automatic: a small roll into fast arcs (<= 3.5 deg) that unwinds on arrival.
- `cam.check(solids)` -> camera.json: the eye never enters a wall / furniture box (doorways are the gaps), a lens
  change > 3 deg needs >= 0.6 units of travel, and the fastest move is reported (pick a range render around it).
- `cam.shots(Shot)` -> the engine shots: ONE path cut into windows at the middle of each hold (>= 2 s apart); every
  window carries every key, so the path is identical across a window edge (storyboard.py validate checks the joins).
- Clip cache: produce's cache keys each window (= engine shot) on its own frames, so a fix inside one window
  re-renders only that window (`shots: auto`). Cuts stay possible: a project with ordinary shots is unchanged.

## Storyboard (projects/<name>/storyboard.json, engines/moderngl/tools/storyboard.py)
- `{"camera": "one_take", "cast": {...}, "beats": [{title, lines [first, last], narration, emotion {who: expr},
  action, gesture [{who, g}], camera, sound [kinds]}]}`, like the kit's edit.json but keyed to script lines (real
  times come from the narration).
- `storyboard.py validate` runs in the plan job (fails the run) and in preview (report): fields, script match,
  contiguous coverage, known expressions / gestures / sound kinds, 3-4 cast, one-take joins + camera check.
- `range: beat:7-8` in produce renders exactly those beats; preview `at: beats` takes a still mid-beat, `at: sheets`
  makes the character / expression sheets and set views (sheets.py).

## Acting kit (engines/moderngl/tools/acting.py -> stiick_acting.py)
- `Look(...)`: our own character mesh on the engine rig proportions (actions.py Walk / Stand / Turn / Seq / Grab /
  Point drive it unchanged). Design knobs: scale, head, hunch, hair_style (bun / braid / curly / short), outfit
  (sari / kurta / tshirt / shirt), glasses, lashes, bindi, mustache, earrings, wrinkles. No always-on sway
  (actions.SWAY = 0 also freezes the engine pose()'s sway for old projects); only a tiny breath every ~4 s and
  scripted weight shifts (`Shift`).
- Faces: 11 expressions (neutral, curious, confident, teasing, worried, shocked, angry, sad, relieved, laughing,
  smug), each setting brows (height, inner raise, skew), lids (upper / lower), pupils, mouth (width, curve, jaw,
  smirk), cheeks and head tilt / nod; `Face` blends them and blinks; `Gaze` turns eyes then head toward a target.
- Gestures: point, wave_off, hips, palm_up, facepalm, thumbs_up, clutch_head, glasses_push, ear, shrug, reach,
  finger_tap (`Gesture` act items).
- Props: `Prop(name, keys)` = one continuous path [(t, point | fn(t), holder)], hands follow it (Grab), and
  `Handoff` marks the contact; action_check measures the prop every frame around each hand-off and attach / detach
  key (no frame may jump more than 2.5x its neighbours + 1 cm) and both hands on it at the contact frame.
- Palette: `color(name, hex)`; `shader()` lights every palette kind with one neutral daylight (no warm cast).

## action_check additions
gesture (the drawn hand at the gesture's middle where the gesture puts it, in frame), handoff (above), storyboard
beats (each beat's emotion is the drawn dominant expression at 40 / 70 / 90 % of the beat).

## Recorded foley (engines/three/audio/sfx_lib.py, locks/sfx.json)
CC0 packs fetched at run time with sha256 pinning (CREDITS.md). Kinds: step, run_step, soft_step, door_open,
door_close, box_set, box_rattle, handoff, egg_set, egg_spin, egg_wobble, egg_stop, egg_crack, splat, paper, cloth,
click, pot, clap. Each is contact + body + tail layers, random variant, +-semitone pitch and +-1.5 dB per hit;
score.py still puts each sound's attack on its action frame and writes sfx_sync.json.
