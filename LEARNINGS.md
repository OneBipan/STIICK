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
- Results and the honest quality verdict: see the dated entries below.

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
