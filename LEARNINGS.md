# LEARNINGS (moderngl-v2)

Short, dated lessons from real runs on GitHub Actions. Numbers come from `runs/metrics.jsonl` (one row per bench
variant / produce run, appended by the workflows) and the review notes. Add a line when a run teaches something.

## Where the time goes (Stage A, mgl-bench, 2026-12-29)
- The runner GPU is **Mesa llvmpipe** (CPU rasteriser, LLVM 22, 4 vCPU). About **95 % of a frame is pixel shading**
  in the GL passes; the Python geometry rebuild (scene.geometry + Mesh.pack) is only **2-3 %** (0.03-0.06 s per
  exposure), readback < 0.1 s. Optimise pixels shaded, not Python.
- **Shutter accumulation is the big cost.** The shipped path (V0) draws 5 full exposures per frame (11 / 20 in fast
  / rush spans) at 1.5x = 1620x2880: 10.79 s/frame on EPYC 7763. One exposure at the same size: 2.59 s (4.2x).
  One exposure at native 1080x1920: 1.21 s (8.9x). Cost scales almost linearly with exposures x pixels.
- Same code, different machine: EPYC 9V45 is ~1.9x faster than EPYC 7763; 9V74 in between. Always log the CPU;
  compare variants only within one run (one machine).
- PNGs are bit-identical across machines (llvmpipe is deterministic), so a pixel diff between variants is meaningful.

## Anti-aliasing
- Native 1080 with no AA shows stair-steps on the ink outlines (and the finish-shader unsharp, tuned for 1.5x, makes
  them harsher). FXAA at native removes most of them for ~0.02 s but leaves a few steps on thin near-horizontal
  lines and softens a little. Supersampling is the clean fix but costs pixels: plan for a light supersample (1.25x)
  + FXAA rather than 1.5x.
- Motion blur from one exposure: camera-only blur (depth reprojection) restores the camera smear but not the
  characters' own motion; a velocity buffer from previous-frame vertex positions is needed for limbs (render mode Q).

## Render mode Q (Stage B)
- See `engines/moderngl/tools/qmode.py`: one exposure, 1.25x, depth prepass, velocity buffer (characters from the
  shutter-open mesh matched part-by-part in Python, camera from the two view-projections), McGuire-style tile/neighbour
  reconstruction blur, FXAA, INTER_AREA. finish.frag's mipOffset = log2(target/1620) keeps AO radius and bloom the
  same on screen as V0.
- 2026-12-29 Stage B numbers (mgl-bench frames 607-626 of us-test, s/frame): EPYC 9V74 V0 7.9 / V2 0.81 / Q 1.04 /
  Q133 1.15; Xeon 8573C V0 9.6 / V2 0.95-1.0 / Q 1.34-1.41 / Q133 1.49-1.57; EPYC 9V45 V2 0.58 / Q 0.73 / Q133 0.81.
  Q is 7.6x (9V74) / 6.8x (8573C) faster than V0.
- **Depth prepass = -35 to -45 % GL time** (Q 0.89 vs 1.49 s GL on 9V74; 0.60 vs 1.20 without blur). llvmpipe does
  early-z, but the land mesh is drawn back-to-front-ish and the people after it, so without a prepass most pixels are
  shaded 2-3 times. Prepass and colour pass must use the SAME vertex shader (invariant gl_Position) and the same
  discards; the only pixel differences left are coplanar double-sided leaves (0.05-0.5 % of pixels). A polygon offset
  on the prepass made it worse (glove creases, poster edges), so none is used. The dark single-pixel specks inside
  the gloves are in every variant, V0 included (glove crease geometry), not a prepass artefact.
- Motion blur: blur over the span V0's samples actually cover (t +- 0.4 shutter, not the full shutter) and gather
  along BOTH the neighbourhood's dominant motion and the pixel's own motion (Jimenez 2014). Gathering only along the
  tile max made everything look out of focus (Laplacian sharpness fell to ~30 % of V0 on still edges).
- 1.33x vs 1.25x: no visible difference after FXAA + area downscale (+11 % time). 1.25x + a light output unsharp
  (0.35, sigma 0.8, ~free) gives V0's edge crispness back; that is mode Q.
- **Bench trap (fixed in grammar.py):** the house depth-of-field hook was bound to the FIRST renderer of a process,
  so every bench variant after the first drew the engine's raw background blur, which us-test's style switches off
  (bg_blur 0). Stage-A numbers/looks for V1/V2a/V2/V3 (and the first Stage-B Q runs) carried that extra blur and its
  bokeh cost (~10 %). Production renders one renderer per process and was never affected.
- Sharpness metric: Laplacian variance is dominated by film grain in flat areas and inflated by V0's 5-copy ghosting;
  judge with crops, use the metric only on edge-rich crops of the same frame.

## Workflow / CI gotchas
- `workflow_dispatch` through the API answers **404 Not Found** for a workflow file GitHub has not registered yet.
  Pushing the file (a `push:` trigger on the branch) registers it; after that the API dispatch works on any branch.
- git-over-https push is not authorised from the sandbox: push with the Git Data API (blobs -> tree -> commit ->
  ref update, no force). The CI commits `runs/metrics.jsonl` itself (Contents API), so a local push must fetch and
  rebase on the remote head first, or the next push diff fails on a commit the local clone does not have.
- `cv.remap` wants float32 maps (float64 failed a run). Numpy defaults to float64: cast explicitly.
- Commits made with `GITHUB_TOKEN` do not start workflows, so the metrics commit cannot loop.

## Splitting frames over machines
- Contiguous blocks put a whole slow shot on one machine; card-dealing (machine i draws frames i, i+J, i+2J ...)
  gives every machine the same mix. Dealt parts are lossless (libx264rgb qp 0); the final job deals them back into
  film order and cuts the same shot-bounded chunks, so the shot cache and every later step are unchanged.

## Produce with card-dealing (2026-12-29, run 52573643144)
- us-test 18.167-23.133 s (150 frames, includes the fast camera frame 619), mode Q, 20 machines x 7-8 dealt frames:
  wall 6.3 min, 24.4 runner-min (22 jobs). Per-machine steady s/frame 0.70 (EPYC 9V45) to 1.38 (EPYC 7763); the
  spread is the machine draw, not the frames (every machine got the same mix). Render jobs 44-87 s, of which the
  frames are only 6-14 s: on short ranges the per-job setup (checkout, ffmpeg, engine cache, artifact) dominates, so
  20 machines only pay off for long films. The plan job (voice cache, action check, storyboard) took 173 s, the
  final job ~90 s (merge 29 s for 150 frames).
- The merged clip's frame 619 matches the bench's Q render (mean abs diff 3.4 = H.264 loss; neighbours differ by
  41-43), so the deal-back order is right.
