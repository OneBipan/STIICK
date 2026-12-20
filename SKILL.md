# STIICK project format

A project is one folder, `projects/<name>/`, holding `project.json` and any artwork it uses.
`project.json` **is an upstream Code Engine B manifest** (B1-B4), the same file upstream's
`node scripts/autopilot.mjs validate|preview|render` reads. Its full reference is upstream's
`references/autopilot-runtime.md`; the runnable model is upstream's `examples/b1/project.json`
(ported here as `projects/b1-your-channel`). STIICK adds one optional `stiick` block, which `tools/prepare.py`
removes before the engine sees the file.

Before authoring a style, read its upstream reference (`references/b1-minimal-handdrawn.md`, `b2-colorful-handdrawn.md`,
`b3-television.md`, `b4-survival-storytelling.md`) and look at its samples (`assets/b1/approved-2026-10-23.mp4`,
`assets/b1/approved-2026-10-23-contact-sheet.png`, `assets/readme/*.gif`).

## Manifest essentials (upstream)

```json
{
  "version": 1, "style": "B1", "width": 1280, "height": 720, "fps": 30,
  "voice": {"path": "narration.m4a", "lead": 0, "tail": 0, "contains_sfx": true},
  "captions": [{"start": 0.291, "end": 2.716, "text": "Want a YouTube channel without being on camera?"}],
  "shots": [
    {"start": 0, "end": 2.85, "layers": [
      {"type": "text", "text": "YOUR CHANNEL.", "x": 95, "y": 110, "size": 58, "bold": true},
      {"type": "text", "text": "NOT YOUR FACE.", "x": 95, "y": 185, "size": 58, "bold": true, "color": "#EC4338"},
      {"type": "pose", "pose": 1, "x": 720, "y": 35, "w": 445},
      {"type": "image", "path": "@b1/youtube-crayon.png", "x": 120, "y": 300, "w": 270},
      {"type": "image", "path": "@b1/camera-handdrawn.png", "x": 405, "y": 335, "w": 160,
       "keys": [{"t": 0, "angle": -0.08}, {"t": 0.5, "angle": 0.06}, {"t": 0.9, "angle": 0}]}
    ]}
  ],
  "sfx": []
}
```

- Coordinates are in a 1280-wide design plane (720 high for 16:9), scaled uniformly to the output size.
- Shots are back to back (`start` of one = `end` of the previous); the last ends at the voice length (+ lead + tail).
- Layer types: `text`, `image` (PNG/JPEG), `pose` (B1 only: `@b1/character-pose-sheet-v6.png`, pose 0 = leaning in
  and talking, 1 = shocked, hands on head, 2 = worried, hand on chin), `line`, `arrow`, `underline`; B4 adds `shadow`;
  B3 adds `group`, `path`, `rect`, `ellipse` and a `television` finish.
- `from`/`to` (seconds from the shot start) show a layer for part of the shot; `keys` animate
  `x, y, w, angle, alpha, progress, scaleX, scaleY`.
- B1 look: big expressive character (pose `w` about 435-465 at 720p, i.e. two thirds of the frame height), a bold
  two-line headline at the top left (size 55-58, second line red `#EC4338`), one or two crayon props, a quiet
  handwritten one-line caption at the bottom (drawn by the engine from `captions`). One visible change at a time.
- Bundled B1 art: `@b1/youtube-crayon.png`, `camera-handdrawn.png`, `idea-bulb-crayon.png`, `idea-note-crayon.png`,
  `clapper-crayon.png`, `calendar-crayon.png`, `open-source-crayon.png`, `script-page-crayon.png`.
  New stories usually need new art in the same drawing language; put the PNGs in the project folder and use relative paths.
- Upstream files beyond `@b1/` can be used through the `up/` link the workflows add (`"up/assets/b3/accepted-dog.png"`)
  or copied in with `stiick.upstream_files`.

## The `stiick` block (optional)

```json
"stiick": {
  "upstream_files": {"narration.m4a": "examples/b1/narration.m4a"},
  "tts":   {"voice": "am_michael", "speed": 1.0},
  "music": {"mood": "calm", "db": -16},
  "sfx":   "auto",
  "lufs":  -15,
  "gap":   0.4
}
```

- `upstream_files`: copy files from the pinned upstream skill into the project before rendering.
- **TTS projects**: give every shot `"say": "<narration for this shot>"` and no `start`/`end`/`captions`.
  Kokoro voices each shot (`tts.voice`, any Kokoro voice id), faster-whisper times every word, each shot starts just
  before its first word, captions are grouped from the timed words by upstream's `autopilot.mjs captions`, and the
  voice is mixed with an original music bed (`music.mood`: bright, calm, tense, march, or `"none"`) and SFX
  (`sfx: "auto"`: soft pop on art that enters mid-shot, quiet whoosh on cuts; `"none"` for silence) at `lufs`.
  `"after": 0.4` on a shot adds a pause after it.
- In TTS projects `from`, `to` and key `t` may be a **spoken word of that shot** instead of seconds: `"camera"`,
  `"one#2"` (second time), `"camera+0.2"`, `"end"` (end of the last word), `"end-0.5"`. A layer may set
  `"sfx": "ding"` (whoosh, pop, ding, chime, boot, step, stomp, hammer, thump, splash, clink, crack, snare, cymbal,
  timpani, oof, whoa, hurrah, applause, swoosh) or `"none"`.

## Run

- **produce** (`project`, `jobs` up to 20) -> artifact `final-<name>`.
- **preview** (`project`, optional `at` seconds) -> artifact `stills-<name>`, no TTS.
- Validation errors come from upstream's `loadProject()` in the plan job (step "validate with the upstream engine").
