# Credits and licences

| Part | Comes from | Licence | How it is used |
|---|---|---|---|
| Rendering engine (`skills/directing-stickman-videos/scripts/`), its validation, captions grouping, SRT/VTT, contact sheet and reference evidence | [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director) at `d0a258a6d01139b2671c23f39d218ad15f287da2` | MIT | Fetched at run time and run unmodified (`tools/fetch_upstream.sh`, `tools/engine.mjs` imports it). |
| B1 character pose sheet, crayon props, B1 example project and its narration | same repo and commit, `assets/b1/`, `examples/b1/` (see upstream `assets/b1/ATTRIBUTION.md`) | MIT; the bundled narration is upstream's provider-generated sample, reused under its terms | Fetched at run time, not stored here. |
| Fonts (Comic Neue, Caveat, Noto Sans, Nunito, Anton, ...) | upstream `assets/fonts/` | SIL Open Font License 1.1 | Fetched at run time. |
| Audio DSP (`audio/dsp.py`, `instruments.py`, `sfx_gen.py`, `auto_score.py`) | [OneBipan/claude-animated-shorts](https://github.com/OneBipan/claude-animated-shorts), fork of [mromidev/claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts) | MIT | Original procedural music bed and SFX for TTS projects. |
| Narration for TTS projects | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 | Weights downloaded on the CI machine. |
| Word timings | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small.en` | MIT | Model downloaded on the CI machine. |
| ffmpeg | [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) static GPL build, apt fallback | GPL | Downloaded at run time. |
| `tools/`, workflows, `projects/b1-first-video` | this repo | | |

Upstream licence notice (MIT), required when copies of upstream files are redistributed:

> MIT License. Copyright (c) 2026 Stickman Video Director contributors. Permission is hereby granted, free of charge, to
> any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the
> Software without restriction, including without limitation the rights to use, copy, modify, merge, publish,
> distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to
> do so, subject to the following conditions: The above copyright notice and this permission notice shall be included
> in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
> The full text travels with the fetched copy (`upstream/LICENSE`).
