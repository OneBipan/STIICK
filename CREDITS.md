# Credits and licences

STIICK is built on two open-source foundations. Both are fetched at their pinned commits on the GitHub Actions machine
(`locks/`) and run as shipped; nothing of theirs is vendored here except the files named below.

| Part | Comes from | Licence | How it is used |
|---|---|---|---|
| ModernGL engine: renderer, shaders, characters (Dew, Pip, Ren, ...), environments, camera, lighting, animation, particles, captions, audio mix, review sheet, head / rim / feet / camera checks, README frames | [nocodehack/animation-engine](https://github.com/nocodehack/animation-engine) at `6f317821e63c1afcaac873d3973aebe5cab3b87d` | Apache-2.0 (LICENSE + NOTICE travel with the fetched copy) | Fetched by `engines/moderngl/tools/fetch.sh`; on the dynamic-camera branch `engines/moderngl/tools/patch_engine.py` then applies counted text edits (face layer + 5 expressions in `costume.glsl`, toon / indoor uniforms in `model.frag`, switches in `characters` / `core`; Apache-2.0 section 4: modified files carry the change notice in patch_engine.py). With the switches at their defaults it draws as shipped. |
| `projects/ae-quick-test/scene.py` | a copy of that repo's `examples/quick-test/scene.py` | Apache-2.0 | Ported unchanged (header added). |
| `engines/moderngl/tools/grammar.py` `_draw_shot` | adapted from that repo's `engine/renderer/__init__.py` `Renderer.draw` | Apache-2.0 | Same frame code with the shot passed in and no caption (style C crossfades). |
| Caption font Fredoka | The Fredoka Project Authors, shipped in the engine | SIL OFL 1.1 | Style B captions. |
| three.js world, kit, bridge reference short, camera grammar, march score + SFX generators + mix (`templates/audio`), `short_qa.py`, reference frames | [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts) at `e3b817b6afc6cd413466d43f11ba31209e034bbf` | MIT | Fetched by `engines/three/tools/fetch.sh`. `engines/three/audio/score.py` drives upstream's own `instruments.py` / `sfx_gen.py` / `dsp.py`; style C uses it for the ModernGL films and `grammar.py` re-implements its camera grammar (pushK creep + punch, kickAt, layersAt crossfades from `templates/bridge/story.ts`). Reference frames are study material only, never published. |
| Kenney Nature Kit, Fantasy Town Kit | [kenney.nl](https://kenney.nl) | CC0 | Props for the three.js world, downloaded at run time. |
| Narration | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 | Weights downloaded on the CI machine. |
| Word timings | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small.en` | MIT | Model downloaded on the CI machine. |
| Headless OpenGL | Mesa llvmpipe (EGL) | MIT | Installed from Ubuntu packages on the runner. |
| ffmpeg | [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) static GPL build, apt fallback | GPL | Downloaded at run time. |
| Everything else (workflows, `pipeline/`, `engines/*/tools`, `engines/three/kit`, the projects' stories) | this repo | | |

nocodehack/animation-engine NOTICE (kept because `projects/ae-quick-test/scene.py` and part of `grammar.py` are
redistributed from it):

> NoCodeHack Animation Engine. Created by NoCodeHack (https://www.youtube.com/@nocodehack). This product is licensed
> under the Apache License, Version 2.0 (see LICENSE). Redistributions of the engine or skill must keep this NOTICE
> file. Shorts made with the engine belong to their makers; no credit is required. The caption font
> engine/fonts/Fredoka.ttf is by The Fredoka Project Authors, licensed under the SIL Open Font License 1.1.

mromidev/claude-animated-shorts licence notice (MIT):

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
> documentation files (the "Software"), to deal in the Software without restriction, ... The above copyright notice
> and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS
> PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND. The full text travels with the fetched copy (`upstream-c3/src/LICENSE`).

## Recorded sound effects (CC0, fetched at run time, never vendored)

The house soundtrack's action foley (engines/three/audio/sfx_lib.py) layers recordings from these packs, pinned by
URL and sha256 in `locks/sfx.json`. All three are dedicated to the public domain under CC0 1.0
(https://creativecommons.org/publicdomain/zero/1.0/); credit is not required but is given gladly:

- "50 RPG sound effects" by Kenney (kenney.nl), https://opengameart.org/content/50-rpg-sound-effects (footsteps,
  cloth, doors, creaks, book / paper, metal pot, metal click). Its license.txt: CC0.
- "54 casino sound effects (cards, dice, chips)" by Kenney (kenney.nl),
  https://opengameart.org/content/54-casino-sound-effects-cards-dice-chips (chips, dice, card slides: egg taps,
  spins, wobbles). Its License.txt: CC0.
- "80 CC0 RPG SFX" by rubberduck, https://opengameart.org/content/80-cc0-rpg-sfx (wood snaps and slime: the egg
  crack and splat). Licence on its OpenGameArt page: CC0.

## OneTake Shorts kit (reference only)

The one-take camera keys (onetake.py), the storyboard format (storyboard.json) and the acting goals (expression set,
hand gestures, tracked hand-offs) follow the ideas of the "OneTake Shorts" kit by Shailendra Soni that the user
shared. No code, character, asset, voice or sound from it is used or redistributed.

## CC0 3D prop packs (dynamic-camera branch; fetched at run time, never vendored)

`engines/moderngl/tools/assets.py` downloads these zips (URL + sha256 pinned in `locks/assets.json`), reads only the
OBJ/MTL models a project lists and writes them into the story folder as one npz:

- "Furniture Pack 1.0" by Kenney (kenney.nl), https://opengameart.org/sites/default/files/kenney_furniturePack.zip,
  CC0 1.0 (License.txt in the zip). Kitchen, living-room and entry furniture.
- "Nature Kit 2.1" by Kenney (kenney.nl), https://opengameart.org/content/nature-kit, CC0 1.0 (License.txt in the zip).
  Trees, bushes, flowers, fence, rocks.

## TOI (@TOI-Histoire) study (reference only)

The toon kit (stiick_toon: half-lidded face layer, cel ramp, thick outline, big gloves with a pose library,
pose-to-pose gestures, phone inserts) follows an analysis of frames from the TOI channel (references/ in the
project workspace). No frame, character, asset or sound of theirs is used or redistributed.

## toi-v2 three.js renderer (engines/threejs)

| Part | Comes from | Licence | How it is used |
|---|---|---|---|
| three.js 0.170.0 | [mrdoob/three.js](https://github.com/mrdoob/three.js) | MIT | npm, loaded by the render page |
| Puppeteer 23.11.1 + chrome-headless-shell | [puppeteer/puppeteer](https://github.com/puppeteer/puppeteer) / Chromium | Apache-2.0 / BSD | headless browser on the runner |
| HDRI, PBR textures, glTF props (34 assets) | [Poly Haven](https://polyhaven.com) | CC0 1.0 | downloaded at run time; full list with authors in `engines/threejs/README.md` |
