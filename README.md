# STIICK

Vertical animated story Shorts (1080x1920, 30 fps) made entirely on GitHub Actions, from two open-source
foundations pinned in `locks/`:

- **[mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts)** (MIT): 2D ink-outlined bean
  characters in a painted three.js world, camera grammar, march score + synthesized SFX, frame QA. Engines `kit`
  (any new story, default) and `bridge` (its reference short).
- **[nocodehack/animation-engine](https://github.com/nocodehack/animation-engine)** (Apache-2.0): Python + ModernGL
  rounded bean characters on a rig in snowy 3D worlds, its own sound, captions and numeric checks. Engine `moderngl`,
  rendered headless on Mesa llvmpipe through EGL.

## ModernGL styles

| style | picture | camera | sound | captions | checks |
|---|---|---|---|---|---|
| **H** (house, default) | the same engine and scene, soft background blur on close / medium shots; solid effects only | mostly wide, no creep, <= 2 gentle punch-ins that ease back out, impact kicks, hard cuts | a score + ambience chosen per story (`mood` / `music` / `ambience` presets), louder SFX, ducked, -15 LUFS, <= -1.2 dBTP | off by default (`"captions": true` = one-word pop captions in a safe band away from the characters) | as C |
| **B** | nocodehack engine | the scene's own splines | the engine's cue synth + pizzicato waltz + voice, -14 LUFS | one-word pop captions (Fredoka) | engine head / rim / feet / camera, 1 fps sheet |
| **C** | the same engine and scene | + mromidev grammar: creep on every frame, punch-in on key words, 7-frame impact kicks, crossfades | mromidev's original march-band score + synth SFX, music ducked under the voice, -15 LUFS, <= -1.2 dBTP | none (mromidev's rule) | the same engine checks + mromidev `short_qa.py` (black / frozen gate) |

The voice for all styles is Kokoro TTS with faster-whisper word times. `style: both` renders B and C from one narration.

## Use

1. Add `projects/<name>/project.json` (+ `scene.py` for moderngl). Format and recipe: [SKILL.md](SKILL.md).
2. **Actions -> preview** (`project`, `timing: voice`, `style`): stills per style, artifact `stills-<name>`.
3. **Actions -> produce** (`project`, `jobs: 20`, `style: H | B | C | both`, blank = the project's, default H): plan (voice, words, scene per style) ->
   render (frames split over up to 20 machines, shared between the styles) -> final per style.
   Artifact `final-<name>-<style>`: `<name>-<style>.mp4`, `contact_sheet.jpg`, `frames/`, `checks/`, `checks.txt`,
   `loudness.txt`, `info.json`; styles C and H also `qa.txt` + `qa/`, `cues.md`, `mix.json`. three.js engines: `final-<name>-A`.

   `range: 13.8-17.3` (moderngl) renders only that time range: artifact `clip-<name>-<style>` with the short clip, a still at
   every scripted contact and 0.15 s before it, a 6 fps contact sheet and the action check.
4. **Clip cache / edit one shot** (moderngl): every produce run stores each shot as its own segment in the release
   `cache-<name>`; `shots: auto` re-renders only the shots whose content hash changed (or `shots: crack,spill`), the rest
   come from the cache. `features: music=off,ambience=on` (over project.json `"features"`: music, sfx, ambience, narration,
   captions) switches stems; audio-only changes render no frame. Details: SKILL.md 5c and 7b. Each run writes `run_report.json/.md`.
5. **Effects**: soft translucent powder clouds are banned (lint in the plan job); use the solid `stiick_fx` helpers. Shots
   cut hard by default (`camera.xfade` 0).
6. **Action check** (moderngl, plan job, before any frame renders): every action in `project.json` `actions` (walk, knock,
   push, grab, point, event; built with `engines/moderngl/tools/actions.py`) is measured on the real frames
   (`engines/moderngl/tools/action_check.py`); a miss fails the run. Every scripted action must pass it before a full render.

## Projects

| project | engine | what it is |
|---|---|---|
| `ae-quick-test` | moderngl | nocodehack `examples/quick-test` (Dew in a snowy clearing, 6 s) with a short Kokoro narration |
| `snow-roof` | moderngl | new ~25 s story (beats 1-3 + the disaster): why Ren keeps the snow on his roof |
| `spoon-glass` | moderngl | ~2 min story: why Grandma Mei puts a metal spoon in the glass before pouring boiling tea (script: projects/spoon-glass/script.md); no music, per-action foley |
| `pisa` | kit | a new story in mromidev's look |
| `bridge` | bridge | mromidev's reference short as shipped |

Credits and licences: [CREDITS.md](CREDITS.md).
