---
name: stiick-stickman-video
description: Write a stickman explainer/story video project for the STIICK repo (OneBipan/STIICK) and produce it on GitHub Actions. Use when asked to make, edit or render a stickman video in this repo.
---

# STIICK: how to write a video

STIICK is one system: a project folder, one workflow, one renderer (Remotion). You write two JSON files,
commit them, run **produce**, and download `final-<project>`. Nothing is rendered on your own machine.

```
projects/<name>/
  video.json     title, style, aspect, fps, voice, music
  script.json    cast + scenes (narration lines + on-screen actions)
  assets/        optional: your own PNG/JPG props ("src": "my-prop.png")
```

The voice is generated first; every action is then timed to the spoken word you name in `"at"`. You never
write seconds or frame numbers unless you want to.

## 1. Decide before writing

1. **One idea per scene.** A scene is one or two narration lines (about 3-6 seconds) and the picture that
   explains them. 25-40 s videos have 5-8 scenes.
2. **Picture first, then words.** Show the problem or result, then make the cause visible. Each spoken
   label, number or object gets its own action that appears **on its word**.
3. **Pick the style** (details in `docs/styles/`):

| style | look | good for | default music |
|---|---|---|---|
| `B1` Minimal Line Art | near-white paper, faint grid, fine black pen stick figure with two hair tufts, few warm accents, handwritten gray captions, no caption box | explainers, tips, tutorials | calm |
| `B2` Colorful Hand-Drawn | warm matte paper, wood table/floor, fine brown ink, dot-eye round white heads, ivory caption pill | cosy stories, everyday life | bright |
| `B3` Retro TV | black field, faceless light-grey silhouettes, CRT scanlines and vignette, uppercase white captions | mystery, late-night, eerie facts | tense |
| `B4` Survival Thriller | painted night/interior/street settings with ink contours, white heads, white cartoon gloves, cream + coral poster titles | suspense, "what would you do", survival | tense |

4. **Aspect**: `9:16` (Shorts/Reels/TikTok, default) or `16:9`. Compose for it: the same coordinates do not
   make a good picture in both.

## 2. video.json

```json
{
  "title": "The Two-Minute Rule",
  "style": "B1",
  "aspect": "9:16",
  "fps": 30,
  "voice": { "name": "am_michael", "speed": 1.0 },
  "music": { "mood": "calm" },
  "captions": true,
  "loudness": -14
}
```

| key | values | default |
|---|---|---|
| `style` | `B1` `B2` `B3` `B4` | required |
| `aspect` | `9:16` `16:9` | `9:16` |
| `fps` | 24-60 | 30 |
| `voice.name` | Kokoro voice: `am_michael`, `am_adam`, `am_eric`, `am_liam`, `af_heart`, `af_bella`, `af_nicole`, `af_sarah`, `bm_george`, `bm_lewis`, `bf_emma`, `bf_isabella` (a* = US, b* = UK) | `am_michael` |
| `voice.speed` | 0.8-1.3 | 1.0 |
| `music.mood` | `calm` `bright` `tense` `march` `none` | by style |
| `music.level` | music loudness vs the voice, in LU (after ducking) | B1 -16, B2 -13, B3 -12, B4 -11 |
| `music.bed` | ambience under everything: `breeze` `birds` `crickets` `water` `crowd` | none |
| `sfx` | `auto` (pops on reveals, ding on checks, soft swoosh on cuts, steps on walks) or `none` | `auto` |
| `captions` | true / false | true |
| `loudness` | integrated LUFS target of the final mix | -14 |
| `label` | B3 only: small channel label top-left | the title |
| `max_seconds` | safety limit for the narration | 180 |

## 3. script.json

```json
{
  "cast": { "sam": { "hair": "tufts" } },
  "scenes": [
    {
      "id": "hook",
      "say": "Big goals feel amazing on Monday.",
      "actions": [
        { "do": "heading", "text": "BIG *GOALS*", "y": 0.16, "underline": true },
        { "do": "character", "id": "sam", "x": 0.5, "y": 0.7, "pose": "stand", "face": "happy" },
        { "do": "pose", "id": "sam", "pose": "cheer", "face": "grin", "at": "amazing" },
        { "do": "prop", "src": "upstream:b1/calendar-crayon.png", "x": 0.77, "y": 0.36, "w": 220, "at": "Monday" }
      ]
    }
  ]
}
```

### Scene keys
| key | meaning |
|---|---|
| `id` | unique name (used in logs and for `hide`) |
| `say` | a line, or a list of lines. Each line is spoken in one breath; lines in a scene follow each other closely |
| `hold` | extra silent seconds after the scene (a beat for the result to read) |
| `transition` | `fade` `cut` `slide` `wipe` `signal` (default by style: B1/B2 fade, B3 signal, B4 cut) |
| `bg` | background options: `{"ground": "line" or "table" or "floor", "groundY": 0.78}`; B2 `{"wall": true}`; B4 `{"setting": "night" or "interior" or "street" or "day" or "dark"}`; any style `{"color": "#..."}`; B1 `{"grid": false}` |
| `actions` | what happens on screen, in order |

### Timing: `at`, `delay`, `until`
- `"at": "Monday"` fires when that word starts being spoken in this scene. Phrases work: `"at": "first step"`.
  Repeated words: `"at": "read#2"`. Offsets: `"at": "fix+0.3"`. Also `"at": "start"`, `"at": "end"`, or a
  number of seconds from the scene start (`"at": 1.2`).
- No `at`: the action fires together with the previous action (the first one at the scene start).
- `"delay": 0.3` adds seconds after `at`. `"until": "<word>"` hides the element on that word.
- Everything in a scene disappears when the next scene starts. Characters carry over: a character keeps its
  position, pose and face into the next scene until you change it.

### Coordinates
- `x`, `y` are fractions of the frame from the top-left (0..1). Sizes (`w`, `h`, `size`) are in design units:
  **the frame is 1000 units wide** (1778 units high in 9:16, 562 in 16:9).
- A character's `x, y` is where its **feet** stand. Default scale is 2.0 in 9:16 (about 455 units tall) and
  1.05 in 16:9 (about 240 units tall).
- 9:16 safe area: keep important things inside x 0.06-0.88 and y 0.08-0.74. The captions sit at about
  y 0.79; nothing important below y 0.75. In 16:9 keep the bottom 15% for captions.
- A good 9:16 layout: heading y 0.13-0.18, props/diagram y 0.28-0.55 on the side the character faces,
  character feet y 0.68-0.72.

### Actions
Characters (`id` = a cast name):
| do | keys |
|---|---|
| `character` | `id`, `x`, `y`, `pose`, `face`, `facing` (1 right / -1 left), `scale`, `look` (appearance override object) |
| `pose` | `id`, `pose`, optional `face`, `dur` (transition seconds, default 0.27) |
| `face` | `id`, `face` |
| `move` | `id`, `x` and/or `y` (or `to: [x, y]`), `dur` (default 0.8), `walk` (default true: legs cycle, steps SFX) |
| `turn` | `id`, optional `facing` (otherwise flips) |
| `look` | `id`, `look`: `forward` `up` `down` `viewer` `closed` |
| `exit` | `id`: the character fades out |

Poses: `stand idle wave point point_up point_down present explain think cheer celebrate shrug sad stressed
facepalm hold carry sit sit_think type jump run walk scared push kneel sleep nod`
(`wave`, `celebrate`, `stressed`, `scared`, `explain`, `type`, `nod` move by themselves; `sit*` and `type`
draw a stool unless the cast sets `"seat": false`).

Faces: `neutral happy grin laugh sad cry surprised shocked angry worried thinking determined sleepy smirk love scared`

Cast appearance (`cast.<id>`): `hair` (`tufts` B1 default, `none`, `spiky`, `long`, `bun`, `cap`, `beanie`),
`accessory` (`tie`, `scarf`, `glasses`), `accent` (colour for cap/beanie/tie/scarf), `tone` (B3 silhouette grey).
Give each cast member one clear difference (hair or accessory), not a costume.

Graphics:
| do | keys |
|---|---|
| `heading` | `text` (use `*word*` for the accent colour, `\n` for a second line), `x`, `y`, `size` (default 78 in 9:16, 50 in 16:9), `color`, `align`, `underline`, `font: "display"` (B4 poster font), `anim` |
| `text` | `text`, `x`, `y`, `size` (40 / 26), `w` (wrap width), `color`, `align`, `font` (`heading` `label` `display`) |
| `prop` / `image` | `src` (`upstream:<path>` from `assets/upstream.json`, or a file in the project's `assets/`), `x`, `y`, `w`, `rot`, `float`, `wiggle`, `anim` |
| `icon` | `name`, `x`, `y`, `size` (150 / 90), `color`, `ink`, `anim` |
| `sticky` | `text`, `x`, `y`, `w`, `h`, `rot`, `color`, `lines` (pen lines under the text), `variant: "card"` (white card with accent bar) |
| `arrow` | `from: [x, y]`, `to: [x, y]`, `bend` (-0.5..0.5), `color`, `width`, `dashed`, `dur` |
| `underline` | `x`, `y`, `w`, `color`, `width` |
| `circle` | `x`, `y`, `w`, `h`, `color`: a marker circle drawn around something |
| `counter` | `from`, `to`, `prefix`, `suffix`, `decimals`, `dur`, `x`, `y`, `size`, `color` |
| `chart` | `values`, `labels`, `colors`, `x`, `y`, `w`, `h`, `stagger`: bars grow one after another |
| `shape` | `shape` (`rect` `circle` `line` `path`), `x`, `y`, `w`, `h`, `fill`, `stroke`, `width`, `d` (path in design units): scenery such as a desk or a door |
| `emote` | `target` (character id), `kind`: `sweat` `sparkle` `question` `exclaim` `heart` `zzz` `idea` `anger` `lines` |

Scene control: `camera` (`zoom`, `x`, `y` focus point, `dur`), `sfx` (`kind`, `gain` dB), `hide` (`target`
= an action `id` or character id).

Icons: `check cross star heart bulb clock chart coin money phone laptop book calendar flag question exclaim
up down gear target lock mail home trophy rocket mug plant screen play person people warning`

Colours: palette names `accent yellow green navy gray label note white ink paper` (B2 also `wood wall`,
B4 `cream`, B3 `dim`) or any CSS colour.

`anim` (entrances): `pop` (springPop, props/icons default), `write` (B1 heading default: written left to
right), `fade`, `settle` (B4 title), `slide`, `slide-left`, `slide-right`, `drop`, `none`.

Upstream images (B1 crayon props, MIT, fetched at run time): `b1/calendar-crayon.png`,
`b1/camera-handdrawn.png`, `b1/clapper-crayon.png`, `b1/idea-bulb-crayon.png`, `b1/idea-note-crayon.png`,
`b1/open-source-crayon.png`, `b1/script-page-crayon.png`, `b1/youtube-crayon.png`.

## 4. Style rules that matter (from the upstream style guides)
- **B1**: fixed whole-body poses that change on the word, not constant limb animation. Reveal labels,
  numbers and props one by one on their words; leave the result readable for a beat. One focal action per
  scene. Large, short headings with one accent word and an underline. Captions are one line of gray
  handwriting, no box. Accents: red, yellow, green, navy. Keep music very low.
- **B2**: warm paper, a table or floor in most scenes, props on the table, the character seated or standing
  near them; terracotta heading accent, sage checks, mustard stars; caption pill.
- **B3**: show the whole space first; change one relationship per scene; silhouettes act through pose and
  staging (no faces); sparse uppercase headings; no coloured flowchart boxes; the CRT finish is subtle.
- **B4**: open on a poster hook: a small cream setup line and a big coral payoff (`heading` with
  `font: "display"`), on its word. Every shot changes something within 3 s (a pose, a reveal, a move).
  Night settings stay legible: cool fields and warm practical lights.

## 5. Produce
1. Commit `projects/<name>/`.
2. Optional quick look: run **preview** (`project=<name>`): stills of every scene with estimated timing,
   artifact `stills-<name>` (`sheet.png`).
3. Run **produce** (`project=<name>`, `jobs=20`, `scale=1`, `preview=no`). Artifact `final-<name>`:
   `<name>.mp4`, `<name>.srt`, `contact_sheet.png`, `info.json` (resolution, frames, duration, loudness),
   `loudness.txt`, `plan.md`, `sound.md`, `timeline.json`.
4. Read `plan.md` in the run summary: it lists scene timings and **warnings** (for example an `at` word that
   is not in the narration). Fix warnings and run again.

Via the API: `POST /repos/OneBipan/STIICK/actions/workflows/produce.yml/dispatches` with
`{"ref": "main", "inputs": {"project": "<name>"}}`.

## 6. Checklist before you commit
- [ ] every scene has `say`; 5-8 scenes for 30 s
- [ ] each visible label/prop/number has an `at` on its word
- [ ] nothing important below y 0.75 (9:16) and the character's feet around y 0.7
- [ ] poses, faces, icons and colours are from the lists above (the plan step fails on unknown names)
- [ ] headings are short (2-4 words); captions are generated from the narration, do not repeat them as text
