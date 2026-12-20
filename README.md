# STIICK: cloud-only stickman and animated-short production

STIICK makes finished short videos entirely on **GitHub Actions**. You write a script and a scene in this repo, press
**Run workflow**, and download an MP4. Nothing renders on your own computer.

It brings three render engines together under one set of workflows:

| Engine | What it makes | Comes from |
|---|---|---|
| **remotion** | 2D cartoon characters in a 3D world: three.js inside Remotion, with ink outlines, lens blur and a colour grade. The proven example is *The Bridge That Fell for a Song* (`src/videos/bridge/`, 2025 frames, 1080x1920). | [claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts) |
| **cartoon25d** | 2.5D cartoon scenes written as one `scene.js` file and drawn by three.js in headless Chrome (`scenes/*.js`). | the fork's `cartoon25d/` engine |
| **stickman** | Stickman / whiteboard explainers from the *Code Engine B* manifest runtime (styles B1-B4): image layers, layered animation, narration, captions, SFX and music, all rendered in code. | [stickman-video-director](https://github.com/doorlessai/stickman-video-director) |

The "20 CPUs" pattern from the fork is kept and made general. A **plan** job counts the frames. Then a matrix of up to
**20 parallel runners** each renders its own frame range (or, for stickman, its own share of shots). A **join** job
stitches the parts with ffmpeg, checks every frame count, re-times the frames and makes a contact sheet. The
hard-won fixes are kept too:
- static ffmpeg from BtbN releases, with apt as a timed fallback
- SwiftShader/ANGLE (`swangle`) GL on CPU runners
- frame-count checks on every part and on the joined film
- `setpts=N/(fps*TB)` re-timing on the join

---

## Quick start: make a video

1. **Write it in the repo.** Copy one of the sample projects in `projects/` (see [Making a new video](#making-a-new-video)).
2. **Check the look.** Go to *Actions → stills → Run workflow*, enter your project, and download the `stills-<project>` artifact.
3. **Produce it.** Go to *Actions → produce → Run workflow*, enter the same project, and keep `jobs = 20`.
4. **Download it.** Open the finished run and download the `final-<project>` artifact. It holds `<project>.mp4`, a contact sheet, the loudness report and the cue sheets.

You can also run the steps one at a time: **render**, then **audio**, then **mux**, passing the run IDs along.

From the command line (GitHub CLI):

```sh
gh workflow run stills.yml  -R OneBipan/STIICK -f project=milk-shop
gh workflow run produce.yml -R OneBipan/STIICK -f project=milk-shop -f jobs=20
gh run download <run-id>    -R OneBipan/STIICK -n final-milk-shop
```

## Sample projects

| Project | Engine | Length | Audio |
|---|---|---|---|
| `milk-shop` | cartoon25d `scenes/milk-shop.js` | 6.8 s, 204 frames | auto: 2-line Kokoro narration, procedural music, SFX cues |
| `bridge` | remotion `BridgeShort` | 67.5 s, 2025 frames | custom: the Bridge score (`audio/mix.py`), voice anchored to the shot starts in `story.ts` |
| `bridge-cartoon` | cartoon25d `scenes/bridge.js` (rebuild of the Bridge on the same 2025 frames) | 67.5 s | custom: same as `bridge` |
| `stickman-b1-demo` | stickman, style B1 (16:9, 1280x720) | 16.4 s, 492 frames | built in: the bundled original narration, captions |

## Verified runs (2026-12-20, all on GitHub Actions)

| What | Run | Result |
|---|---|---|
| stills, milk-shop (cartoon25d) | [50642873295](https://github.com/OneBipan/STIICK/actions/runs/50642873295) | `stills-milk-shop` |
| stills, stickman-b1-demo (B1) | [50642875698](https://github.com/OneBipan/STIICK/actions/runs/50642875698) | `stills-stickman-b1-demo` |
| stills, bridge (Remotion, 5 frames, about 40-60 s each) | [50643280912](https://github.com/OneBipan/STIICK/actions/runs/50643280912) | `stills-bridge` |
| **produce, milk-shop**: 20-way render, then Kokoro voice, words, auto score, then mux | [50644863203](https://github.com/OneBipan/STIICK/actions/runs/50644863203) | `final-milk-shop`: 1080x1920, 204/204 frames, -15.4 LUFS |
| render, stickman-b1-demo: 6 shards, join with 6/6 cache hits | [50644555785](https://github.com/OneBipan/STIICK/actions/runs/50644555785) | `video-stickman-b1-demo`: 1280x720, 492 frames, with audio |
| **produce, stickman-b1-demo** | [50643728441](https://github.com/OneBipan/STIICK/actions/runs/50643728441) | `final-stickman-b1-demo` |
| audio + mux, milk-shop (standalone, chained by run IDs) | [50643725512](https://github.com/OneBipan/STIICK/actions/runs/50643725512), [50644056453](https://github.com/OneBipan/STIICK/actions/runs/50644056453) | `audio-milk-shop`, `final-milk-shop` |

Not run yet: a full Bridge render, either Remotion `bridge` or `bridge-cartoon`. It is 2025 CPU-rendered frames and takes a long time. Its stills are verified.

---

## Folder map

```
README.md  CREDITS.md  LICENSE
.github/
  workflows/
    stills.yml             look-check stills for any project
    render.yml             plan -> up to 20 parallel parts -> join/verify/re-time/contact sheet  (dispatch + reusable)
    audio.yml              Kokoro voice -> faster-whisper words -> music + SFX -> mix          (dispatch + reusable)
    mux.yml                video + soundtrack -> final mp4, frame check, loudness              (dispatch + reusable)
    produce.yml            end to end: render -> audio -> mux -> final-<project>
    stickman-approve.yml   records a real user approval of a stickman preview (for kind=film renders)
  actions/
    setup-ffmpeg/          static BtbN ffmpeg, apt fallback with timeout
    setup-engine/          node + deps per engine; stickman: sparse-fetches style assets + npm ci
projects/                  one folder per video: video.json (+ script.txt, cues.json, stickman project.json, media)
  milk-shop/  bridge/  bridge-cartoon/  stickman-b1-demo/
src/                       Remotion entry (index.ts, Root.tsx) and compositions (videos/bridge/*)
scenes/                    cartoon25d scene files (bridge.js, milk-shop.js)
cartoon25d/                2.5D cartoon engine: cartoon/make.mjs, look.js, person.js, page.html; web/ (three.js)
audio/                     DSP kit (dsp.py, instruments.py, sfx_gen.py), the Bridge score (timeline/music/sfx/mix.py),
                           auto_score.py (generic music + SFX + mix for any project), requirements.txt
scripts/                   ci-render.mjs, ci-stills.mjs, remotion-info.mjs, remotion-bundle.mjs (generalised Remotion CLI),
                           make_voice.py (Kokoro narration), words.py (faster-whisper word timings)
tools/
  project.py               reads video.json; drives voice/score steps
  fetch-stickman-assets.sh sparse checkout of upstream style assets at a pinned SHA
  stickman/shard.mjs       splits a Code Engine B render across machines (same shot-cache keys as the runtime)
  stickman/stills.mjs      stills from the real B painter
skills/
  directing-stickman-videos/   the stickman skill: SKILL.md, agents/, references/, scripts/, tests/, examples/,
                               assets/fonts (other assets/<style> folders are fetched at run time)
  cartoon-3d-short/            the cartoon skill: SKILL.md, references/ (STYLE_BIBLE, reports, frames, sheets), templates/
docs/legacy-workflows/     the fork's original Bridge-specific workflows, kept for reference (not active)
package.json, package-lock.json, tsconfig.json   Remotion dependencies (Remotion 4.0.290, three 0.169, R3F 8)
```

---

## Making a new video

Every video is a folder `projects/<name>/` with a `video.json`. Pick an engine.

### `video.json`

```jsonc
{
  "name": "my-short",                 // artifact names: video-my-short, audio-my-short, final-my-short
  "engine": "cartoon25d",             // remotion | cartoon25d | stickman
  "scene": "scenes/my-short.js",      // cartoon25d: the scene file
  "composition": "MyShort",           // remotion: composition id registered in src/Root.tsx
  "entry": "src/index.ts",            // remotion: entry (default src/index.ts)
  "project": "projects/my-short/project.json",   // stickman: the Code Engine B manifest
  "stickman": {"kind": "preview", "seconds": 30, "assets": "b1"},  // stickman defaults
  "fps": 30,
  "duration": 0,                      // optional; otherwise taken from the render (frames / fps)
  "stills": "0.5,2,4",                // default stills: seconds (cartoon25d, stickman) or frame numbers (remotion)
  "audio": {
    "mode": "auto",                   // auto | custom | none | builtin (stickman)
    "script": "projects/my-short/script.txt",  // one sentence per line; blank lines and # comments are ignored
    "voice": "am_michael", "speed": 1.05, "lang": "a",      // Kokoro voice / speed / lang_code
    "timing": {"lead": 0.3, "gap": 0.35},                    // flow mode: lines follow each other
    // or anchored mode: {"anchors": [0.5, 3.2, ...]} or {"anchors_file": "...", "anchors_regex": "...", "anchors_unit": "frames", "offset": 0.12}
    "cues": "projects/my-short/cues.json",                   // SFX events + ambience beds + music mood
    "mood": "bright", "bpm": 104, "key": "C",                // music bed (bright | calm | tense | march | none)
    "command": "cd audio && python mix.py",                  // custom mode only: the project's own sound code
    "outputs": ["audio/mix.wav"]                             // custom mode only: files to publish (mix.wav first)
  }
}
```

### cartoon25d (fastest way to a new cartoon)
1. Copy `scenes/milk-shop.js` to `scenes/my-short.js`. It must set `window.FPS`, `window.FRAMES` and `window.READY`, and expose `renderFrame(f)` (the engine's `makeLook` helper does this; see `cartoon25d/cartoon/look.js` and `person.js`).
2. Write `projects/my-short/video.json` with `"engine": "cartoon25d"` and `"scene": "scenes/my-short.js"`, plus `script.txt` and optionally `cues.json`.
3. Run **stills**, then **produce**.

### remotion (the Bridge look)
1. Copy `src/videos/bridge/` to `src/videos/<name>/` and register a new `<Composition>` next to `BridgeShort` in `src/Root.tsx`.
   `skills/cartoon-3d-short/SKILL.md` is the full guide: shot plan in `story.ts`, world, characters, post and the look values.
2. Point `video.json` at the composition id. Stills take **frame numbers**.
3. Remotion bundles `public/` if it exists. The Bridge's Kenney props (`public/bridge/kenney/*.glb`) are not in the repo. Their 404s are filtered from the log and the scene falls back without them, exactly as in the fork's CI.

### stickman (Code Engine B: B1, B2, B3, B4)
1. Write a manifest `projects/<name>/project.json` as described in `skills/directing-stickman-videos/references/autopilot-runtime.md`. `projects/stickman-b1-demo/project.json` is a working B1 example.
   - Narration and timed captions are required.
   - Shots must cover the voice with no gaps.
   - Local motion layers need an `id` and a `motion: {role, reason}`. The runtime fails any stretch longer than 2.5 s with no principal-picture motion.
   - `@b1/...` points at the bundled B1 art.
2. In `video.json`, set `"engine": "stickman"` and `"stickman": {"kind": "preview", "seconds": N, "assets": "b1"}`. `assets` lists the upstream style folders to fetch (B2 = `b1 b2`, B3 = `b1 b3`, B4 = `b1 b4`).
3. Run **stills**, then **produce**. The video comes out with narration, captions (burned in, plus `.srt`/`.vtt`), SFX and music.
4. **Full films and approval.** The skill only lets `preview` (60 s or less) run without approval.
   - A full film (`kind=film`) needs the skill's own approval gate, and the review itself is a human or independent-agent step.
   - To do it: run a preview, review it (B1-B3: fill in `preview-reference/review-template.json` from the `stickman-output-<project>` artifact and commit it), then run **stickman-approve**.
   - After that, run **render** or **produce** with `kind=film` and `restore_run=<approve run id>`.

---

## Workflows and their inputs

### `stills.yml`: look-check stills
| Input | Default | Meaning |
|---|---|---|
| `project` | `milk-shop` | folder under `projects/` |
| `at` | from `video.json` | remotion: frame numbers; cartoon25d / stickman: seconds (comma list) |
| `scale` | `0.5` | remotion still scale (0.5 = 540x960) |
| `target` | blank | override composition id / scene file / project.json |

Artifact: **`stills-<project>`**, holding each still plus `stills_sheet.png`.

### `render.yml`: parallel video render (dispatchable and reusable)
| Input | Default | Meaning |
|---|---|---|
| `project` | `milk-shop` | folder under `projects/` |
| `jobs` | `20` | parallel machines (1-20); capped at the frame count (stickman: at the shot count) |
| `only` | blank | comma list of part indexes to render, to retry failed parts |
| `reuse_run` | blank | an earlier render run whose `part-*` artifacts fill in the parts not rendered here (the later run wins) |
| `scale` | `1` | remotion output scale (1 = 1080x1920, 1.3333 = 2K 1440x2560, 0.5 = draft) |
| `conc` | `4` | remotion: browser tabs per machine |
| `preset` | `medium` | cartoon25d: x264 preset of the parts |
| `kind` | from `video.json` | stickman: `preview` (60 s or less, no approval) or `film` (needs `restore_run`) |
| `seconds` | from `video.json` | stickman preview length |
| `restore_run` | blank | stickman: run whose `stickman-output-<project>` (preview + approval) is restored first |

The reusable form also takes `target` and `crf` (default 18).

Jobs:
- **plan**: frames and fps. Remotion uses `selectComposition`. cartoon25d uses `make.mjs` with `FRAMES_FILE`. Stickman uses `tools/stickman/shard.mjs plan`, which balances shots across machines by frame count.
- **part ×N**: each machine renders frames `I*N/J … (I+1)*N/J-1` and checks the part's frame count. Stickman renders its shots into the runtime's content-addressed shot cache.
- **join**:
  - Remotion and cartoon25d: decode-checks every part, checks each part's frame count and the total, concatenates, re-times with `setpts`, and makes a contact sheet.
  - Stickman: restores every shard's cache and runs the skill's own `autopilot.mjs preview|render`. Every shot is a cache hit, and the runtime then does narration, captions, SFX and music, a full decode check and its own evidence.

Artifacts:
- **`video-<project>`**: `video.mp4`, `contact_sheet.png`, `info.json`. Stickman also has the `.srt`/`.vtt`, the report and the B contact sheet.
- **`part-<i>`**: the individual parts.
- **`stickman-output-<project>`**: the stickman runtime's output folder, used for approval and film renders.

### `audio.yml`: soundtrack (dispatchable and reusable)
| Input | Default | Meaning |
|---|---|---|
| `project` | `milk-shop` | folder under `projects/` |
| `seconds` | blank | video length. If blank, it uses `frames`/`fps`, then `video.json` `duration`, then the voice length |
| `frames`, `fps` | blank, `30` | video length in frames (produce passes the render's count) |
| `voice` | from `video.json` | Kokoro voice override (`am_michael`, `af_heart`, `bm_george`, ...) |
| `mood` | from `video.json` | music mood override: `bright`, `calm`, `tense`, `march`, `none` |

Steps:
1. `scripts/make_voice.py`: Kokoro TTS. Anchored or flow timing. If a line does not fit, it is re-synthesised faster, up to 1.35x.
2. `scripts/words.py`: faster-whisper word timings, plus a check against the script.
3. The soundtrack, by mode:
   - **auto**: `audio/auto_score.py` makes an original procedural music bed and SFX cues, ducks the music under the words, masters to -15 LUFS integrated, and caps true peak at -1.2 dBTP.
   - **custom**: the project's own command, for example the Bridge score `audio/mix.py`.

Artifact: **`audio-<project>`**, holding `mix.wav`, the stems, `voice.wav`, `words.json`, `fit.json` and `cues.md`.

### `mux.yml`: final mux (dispatchable and reusable)
| Input | Meaning |
|---|---|
| `project` | folder under `projects/` |
| `video_run` | run holding `video-<project>` (blank when called inside produce) |
| `audio_run` | run holding `audio-<project>` (blank when called inside produce) |

The mux stream-copies the video and maps the audio with `-map 0:v:0 -map 1:a:0`. It pads or trims the audio to the exact picture length, re-checks the frame count, runs a full decode check and an EBU R128 loudness report.

Artifact: **`final-<project>`**.

### `produce.yml`: end to end
Inputs: `project`, `jobs`, `scale`, `preset`, `voice`, `mood`, `kind`, `seconds`, `restore_run` (same meanings as above).

It runs `render.yml`, then `audio.yml` (with the rendered frame count), then `mux.yml`. Stickman projects skip audio and mux because their audio is built into the render.

Artifact: **`final-<project>`**, plus every intermediate artifact.

### `stickman-approve.yml`: record a genuine approval
Inputs:
- `project`
- `preview_run`: the run holding `stickman-output-<project>`
- `visual_review` (B1-B3), or `text_review` and `picture_review` (B4): repo paths to completed review JSON files
- `note`: who approved it and what they authorised

It runs the skill's unchanged `autopilot.mjs approve`, which re-verifies the preview bytes and the review. Pass the run ID as `restore_run` to a `kind=film` render.

Only `GITHUB_TOKEN` is used, for `gh run download` across runs. No other secrets are needed.

---

## How the stickman engine runs on Linux CI

Code Engine B is Node 20+, `@napi-rs/canvas`, `sharp` and ffmpeg/ffprobe. It needs no GPU, no browser and no paid API for B1-B4 with supplied narration. `autopilot.mjs doctor` passes on `ubuntu-latest`.

The runtime renders shot by shot into `output/cache/<sha256>.mp4`. The key hashes the shot JSON, its frame range, style, size, captions in range, input-file hashes and the renderer source. `tools/stickman/shard.mjs` computes the same keys and renders one machine's shots. The join restores all the clips, and the normal runtime then reports `cache_hits == shot_count`. If the upstream key recipe ever changes, the join simply renders the missing shots itself and warns.

Style assets come from `doorlessai/stickman-video-director` at commit `d0a258a6`, via a sparse, `blob:none` fetch of only `skills/directing-stickman-videos/assets/<style>/`. Change the pin with `STICKMAN_ASSETS_SHA`.

### Gaps and limits (stickman)
- **Parallelism is per shot.** A 6-shot film uses at most 6 machines, and one long shot cannot be split.
- **Preview limit and approval.** `preview` is limited to 60 s by the runtime. Longer films need `kind=film` and the skill's approval gate, which needs a real independent review JSON (see above). The workflows never fabricate one.
- **B5-B10 are not wired into the parallel path.** Their routes are project-local code: B5 `character-explainer.mjs`, B6/B8 Python stage engines, B7/B9/B10 reviewed project code. They also often need image or TTS services and human review gates. For B6/B8, `autopilot.mjs` dispatches `preview`, which could run in a single job with Python 3 (Pillow, numpy, scipy), but it is not tested here.
- **Model Engine A (A1-A10)** produces prompts and storyboards for external video models. It is not a CI render.
- **New narration for stickman projects** must be supplied as a file (`voice.path`). The skill's own TTS adapters (OpenSpeaker, Edge, Gemini) need user accounts and keys. You can generate a Kokoro voice with `audio.yml` and commit it, but the skill's rules on voice choice still apply.
- **Check the results.** The skill's quality gates (reference-effect review, caption review, delivery completeness) are review steps. CI produces their evidence, such as `preview-reference/`, but passing CI is not acceptance.

### Gaps and limits (remotion, cartoon25d)
- Rendering is CPU-only (SwiftShader). The full 2025-frame Bridge at scale 1 takes a long time even on 20 machines, which is why each part has a 340-minute limit. Use `scale=0.5` for drafts. A failed part can be retried with `only=<i>` and `reuse_run=<run>`.
- The Bridge's Kenney `.glb` props (`public/bridge/kenney/`) were never in the fork. The scene renders without them.
- `cartoon25d` has no licence from its author: testing use only.

---

## Credits and licences
- STIICK integration, workflows and tools: MIT.
- Stickman skill: MIT, from [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director).
- Animated-shorts engine and Bridge short: MIT, from [OneBipan/claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts), a fork of [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts).
- `cartoon25d`: testing use only.
- Reference frames and sheets in `skills/cartoon-3d-short/references/`: **style study only**. Never publish them, and never copy their scripts, characters or shots.
- Fonts: SIL OFL.

See [CREDITS.md](CREDITS.md) for the full list.
