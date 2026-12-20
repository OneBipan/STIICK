# Credits and licences

| Part of STIICK | Comes from | Licence | Notes |
|---|---|---|---|
| B1-B4 look rules, character design, palettes, caption treatments, poses/expressions direction (`src/styles/styles.json`, `src/characters/`, `src/styles/Backgrounds.tsx`, `docs/styles/`) | [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director), skill `skills/directing-stickman-videos` at commit `d0a258a6d01139b2671c23f39d218ad15f287da2` | MIT | Re-implemented as Remotion components; the upstream canvas/Node runtime is not included. |
| Crayon prop images (`assets/upstream.json` → `public/upstream/`) | same repo and commit, `assets/b1/` | MIT (see upstream `assets/b1/ATTRIBUTION.md`) | Downloaded at run time and SHA-256 checked, not stored in this repo. |
| Fonts in `public/fonts/` (Comic Neue, Caveat, Poppins, Nunito 900 static instance, Anton) | Google Fonts, bundled by the upstream skill | SIL Open Font License 1.1 (licence files alongside) | Chalkboard (macOS) is not redistributed; Comic Neue is the portable stand-in. |
| Remotion setup, CI patterns (swangle GL, static ffmpeg with apt fallback, frame-count checks, setpts re-time on join), audio DSP (`audio/dsp.py`, `instruments.py`, `sfx_gen.py`, `auto_score.py`) | [OneBipan/claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts), fork of [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts) | MIT | |
| Reference frames and sheets studied in the fork | a privately studied reference channel | **Style study only** | Not included here. Never upload, publish or reuse them as content; never name the channel in a voice-over. |
| Narration | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) via the `kokoro` package | Apache-2.0 | Weights downloaded at run time on the CI machine. |
| Word timings | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`small.en`) | MIT | Model downloaded at run time. |
| Renderer | [Remotion](https://www.remotion.dev) 4.0.290 | Remotion licence (free for individuals and small teams; companies above the threshold need a company licence) | Installed from npm in CI. |
| ffmpeg | static builds from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) (GPL build), apt fallback | GPL | Downloaded at run time, not redistributed. |
| Everything else (`tools/`, `src/` code, workflows, `projects/`) | this repo | MIT | |

Removed in this version: the `cartoon25d` engine (no licence was supplied for it), the separate stickman
Node runtime and its approval/split workflows, the three.js Bridge short, and the legacy workflows.
