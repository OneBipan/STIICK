# Styles in STIICK

All four run through the same upstream manifest runtime (`autopilot-core.mjs` `loadProject()` validates,
`autopilot-render.mjs` paints and assembles). Read the upstream style reference before authoring; the fetched copy is in
`upstream/skills/directing-stickman-videos/references/` on the runner, or on GitHub at the pinned commit.

| style | upstream reference | art | status in STIICK |
|---|---|---|---|
| B1 Minimal Line Art | `references/b1-minimal-handdrawn.md`, `b1-production-qa.md` | `@b1/character-pose-sheet-v6.png` (pose 0, 1, 2) and `@b1/*-crayon.png`, `@b1/camera-handdrawn.png` | demo projects render green on Actions |
| B2 Colorful Hand-Drawn | `references/b2-colorful-handdrawn.md` | story PNGs you supply in the project folder (upstream generates them with an image model); the pose atlas is B1-only | engine path ready; no bundled upstream art or runnable upstream example exists |
| B3 Retro TV | `references/b3-television.md`, `b3-semantic-motion.md` | `group`/`path`/`rect`/`ellipse` layers authored in the manifest + `television` finish | engine path ready; no runnable upstream example exists |
| B4 Survival Thriller | `references/b4-survival-storytelling.md` and the B4 opening/typography/picture references | story PNGs you supply; upstream rejects its own reference images as story art; shots are at most 3 s | engine path ready; no runnable upstream example exists |

Upstream asset folders fetched: `assets/fonts`, `assets/b1`, `assets/b2`, `assets/b3`, `assets/b4`,
`assets/style-previews` (see `upstream.lock.json`). A project can use any fetched upstream file through the `up/`
link that the workflows create inside the build folder, e.g. `"path": "up/assets/b3/accepted-dog.png"`, or copy one in
with `stiick.upstream_files`.

Upstream's sample-review and approval commands (`approve`, `accept-visual`, ...) record a human's acceptance and are not
run by CI. The film's `report.json` keeps upstream's `visual_acceptance: pending_independent_review` until someone
actually reviews it.
