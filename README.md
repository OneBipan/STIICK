# STIICK

**One system for stickman videos.** Write a short script as JSON, run one GitHub Actions workflow, download a
finished, voiced, captioned, scored MP4. Everything runs in the cloud on GitHub Actions; nothing is rendered
on your computer.

- **One renderer**: Remotion (React). Four stickman looks (B1-B4) are themes of the same components.
- **One project format**: `projects/<name>/video.json` + `script.json`.
- **One audio pipeline**: Kokoro voice → faster-whisper word timings (drive the captions and the moment each
  action appears) → procedural music + SFX → loudness-normalised mix.
- **One workflow**: `produce` (plan → up to 20 parallel render machines → join + verify → mux).

| style | look |
|---|---|
| B1 Minimal Line Art | near-white paper, faint grid, fine black pen stick figures, handwritten captions |
| B2 Colorful Hand-Drawn | warm paper and wood, fine brown ink, dot-eye figures, ivory caption pill |
| B3 Retro TV | black field, faceless grey silhouettes, CRT finish, uppercase captions |
| B4 Survival Thriller | painted night scenes with ink contours, white gloves, cream/coral poster titles |

## Folder map
```
projects/<name>/        a video: video.json, script.json, optional assets/
SKILL.md                how to write a project (for people and AI agents): every key, action, pose, icon
docs/styles/            B1-B4 style guides (look rules ported from the upstream skill)
docs/pipeline.md        what each CI job does, and the CI fixes it relies on
src/                    the Remotion composition "Video"
  engine/               timeline types, animation helpers, fonts, the composition
  characters/           the procedural stick figure and its pose library
  elements/             headings, props, icons, arrows, sticky notes, charts, emotes, ...
  styles/               style tokens (styles.json, shared with the planner) and backgrounds/finishes
tools/plan.py           project → voice → word timings → build/timeline.json, captions, sound cues
tools/remotion.mjs      bundle + render a frame range / stills
tools/fetch_assets.py   pinned upstream image assets (SHA-256 checked) → public/upstream/
assets/upstream.json    the list of those assets
audio/                  music, SFX and mix (numpy/scipy synthesis, no samples)
public/fonts/           bundled OFL fonts
.github/workflows/      produce.yml (the pipeline) and preview.yml (quick stills)
```

## Make a video, step by step
1. **Copy the demo**: duplicate `projects/stickman-b1-demo` to `projects/<your-name>`.
2. **Edit `video.json`**: title, `style` (B1/B2/B3/B4), `aspect` (9:16 or 16:9), `voice`, `music.mood`.
3. **Edit `script.json`**: one scene per idea. `say` is the narration; `actions` are what appears, each on
   the word you name in `"at"`. See `SKILL.md` for every action, pose, face, icon and layout tip.
4. **Commit** to `main`.
5. **Optional quick look**: Actions → **preview** → Run workflow → `project = <your-name>`. Download
   `stills-<your-name>` (`sheet.png` has one still per scene; timing is estimated, no voice).
6. **Produce**: Actions → **produce** → Run workflow → `project = <your-name>`. About 10-15 minutes for 30 s.
7. **Download** the artifact `final-<your-name>`: `<your-name>.mp4`, `.srt` captions, `contact_sheet.png`,
   `info.json` (resolution, frames, duration, loudness), `plan.md` (timings and warnings).

### produce inputs
| input | default | meaning |
|---|---|---|
| `project` | `stickman-b1-demo` | folder under `projects/` |
| `jobs` | `20` | parallel render machines (1-20; at least 15 frames each) |
| `scale` | `1` | output scale: 1 = 1080x1920 (9:16) or 1920x1080 (16:9), 0.5 = half, 2 = double |
| `preview` | `no` | `yes` = fast draft: half size, quick encode, artifact `draft-<project>` |

### preview inputs
| input | default | meaning |
|---|---|---|
| `project` | `stickman-b1-demo` | folder under `projects/` |
| `frames` | blank | comma list of frames; blank = the middle of every scene |
| `scale` | `0.5` | still size |

From a script: `POST /repos/OneBipan/STIICK/actions/workflows/produce.yml/dispatches` with
`{"ref":"main","inputs":{"project":"<name>"}}`.

## Credits and licences
See [CREDITS.md](CREDITS.md). In short: the stickman styles (look rules, character design, palettes, fonts,
crayon props) come from [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director)
(MIT); the Remotion setup, CI fixes and the audio DSP come from
[OneBipan/claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts) (MIT, fork of mromidev/claude-animated-shorts).
Fonts are SIL OFL 1.1. Kokoro (Apache-2.0) and faster-whisper (MIT) models are downloaded at run time.
Reference frames studied by the fork are style study only and are not part of this repo.
