# STIICK

Stickman videos made on GitHub Actions with the **upstream Stickman Video Director engine**
([doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director), MIT), pinned to commit
`d0a258a6d01139b2671c23f39d218ad15f287da2` in [`upstream.lock.json`](upstream.lock.json).

STIICK does not redraw anything. Every frame is painted by upstream's own Code Engine B runtime
(`skills/directing-stickman-videos/scripts/autopilot-render.mjs`: `painter()` and `render()`), with upstream's own
hand-drawn character pose sheet, crayon props and fonts. The engine and the art are fetched at run time (sparse,
blob-filtered git fetch of that commit, about 60 MB instead of 756 MB) and cached with `actions/cache`. Nothing from
upstream is committed here.

What STIICK adds:

- **20-machine rendering**: the film's frames are split into up to 20 equal ranges (cut at shot boundaries); each
  machine paints its ranges; the joining machine turns the pieces into upstream's content-addressed shot cache, so
  upstream `render()` assembles the finished film with 100 % cache hits.
- **Free narration for new stories**: Kokoro TTS, faster-whisper word timings, shot timing and word-anchored
  entrances from the real speech, captions grouped by upstream's own `autopilot.mjs captions`, and an original
  procedural music/SFX bed mixed to a loudness target (`audio/`).

## Use

1. Add `projects/<name>/project.json` (format: [SKILL.md](SKILL.md)).
2. Run **Actions → produce** with `project = <name>` (jobs: 20).
3. Download the `final-<name>` artifact: `<name>.mp4`, `.srt`, `.vtt`, `contact_sheet.png`, `frames/` (one full-size
   frame per shot), `report.json` (upstream's render report), `reference-evidence/` (upstream's B1-B3 comparison pack),
   `loudness.txt`, `info.json`.

**preview** paints single frames without TTS (estimated timing) for a quick layout check: artifact `stills-<name>`.

## Projects

| project | what it is |
|---|---|
| `b1-your-channel` | upstream's own runnable B1 example (`examples/b1/project.json`) with its bundled narration. Its first shot is the README B1 poster. |
| `b1-first-video` | a new story in the same B1 grammar with upstream's pose sheet and crayon props, narrated by Kokoro. |

## Styles

The engine renders **B1 Minimal Line Art, B2 Colorful Hand-Drawn, B3 Retro TV and B4 Survival Thriller** (upstream's
shared manifest runtime). B1 ships with reusable art (three-pose character sheet + eight crayon props). B2 and B4 need
story-specific artwork (upstream makes it with an image model; put the PNGs in the project folder). B3 is drawn from
code paths and shapes in the manifest. Upstream's other ten B styles and the A (video-model) styles use separate,
project-local routes and are not wired here. See [docs/styles.md](docs/styles.md).

Credits and licences: [CREDITS.md](CREDITS.md).
