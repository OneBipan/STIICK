# Credits and licences

STIICK combines two upstream projects and adds cloud (GitHub Actions) production around them.

| Part | Upstream | Licence | Notes |
|---|---|---|---|
| `skills/directing-stickman-videos/` | [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director) (skill folder `skills/directing-stickman-videos`, pinned at commit `d0a258a6d01139b2671c23f39d218ad15f287da2`) | MIT (`skills/directing-stickman-videos/LICENSE`) | SKILL.md, agents, references, scripts, tests, examples and fonts copied unchanged. The ~756 MB `assets/` folder is **not** vendored: `tools/fetch-stickman-assets.sh` sparse-fetches the needed style folders from the same pinned commit at run time. |
| `src/`, `scripts/` (originals), `audio/` (Bridge score + DSP kit), `scenes/`, `skills/cartoon-3d-short/` | [OneBipan/claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts), fork of [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts) | MIT (`skills/cartoon-3d-short/LICENSE`) | Remotion + three.js 2.5D cartoon shorts, the Bridge short, the synthesized Bridge soundtrack, and the user's CI workflows (kept verbatim in `docs/legacy-workflows/`). |
| `cartoon25d/` | "Sen Yapardin Blender Shorts" skill by Sen Yapardin (@senyapardin), supplied to the fork by its owner | **No licence file supplied: testing use only** (see `cartoon25d/CREDIT.md`) | Local change in the fork: `make.mjs` accepts `--frames A-B`, `CHROME_EXTRA`, `FRAMES_FILE`, `X264_PRESET` for split rendering. |
| `skills/cartoon-3d-short/references/frames`, `references/sheets` | frames measured from a privately studied reference channel | **Style study only** | Never upload, publish or reuse them as content; never name the channel in a voice-over. |
| `skills/directing-stickman-videos/assets/fonts/` | Google Fonts and others | SIL Open Font License 1.1 (licence files alongside) | |
| `audio/auto_score.py`, `tools/`, `.github/`, `projects/*/video.json`, `scripts/remotion-*.mjs`, generalised `scripts/*` | this repo | MIT | |
| Narration voices | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) via the `kokoro` package, run on the CI machine | Apache-2.0 | Model weights are downloaded at run time. |
| Word timings | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`small.en`) | MIT | Model downloaded at run time. |
| ffmpeg | static builds from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) (GPL build), apt fallback | GPL | Downloaded at run time, not redistributed. |

The bundled stickman example narration (`projects/stickman-b1-demo/narration.m4a`) and its pose/prop art come from the
stickman skill's own original B1 example (`examples/b1`), MIT.
