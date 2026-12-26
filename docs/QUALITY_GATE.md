# STIICK quality gate (art-director checklist)

Written 2026-12-24 after the us-test review (user: dull blurred sets, faces in shadow, whip pans over empty walls).
The bar is the TOI reference channel (references/*.jpg in the project notes): crisp, bright, saturated, lived-in 3D sets
with flat-bright cartoon characters. Nothing goes to the user, and no produce run starts, until a preview passes the
automated gate AND the manual checklist below has been walked still by still.

## 1. Automated (preview fails)

`engines/moderngl/tools/quality_gate.py`, run by `preview.yml` on every moderngl preview. ae.py `still` measures each
still with the renderer's own depth buffer and head ids (qa-NNNNN.json next to the png); the last workflow step
enforces the verdict for projects with `"quality_gate": true` (house default for toon projects) and needs `scale 1`
(1080x1920 stills). Thresholds were calibrated on the TOI frames vs the rejected us-test stills (numbers in the tool).

| check | measure | fail when |
|---|---|---|
| background sharpness | Laplacian variance of the sharpest 30 % of background tiles (pixels > 1.35x the focus distance), 540 px short side | < 110 (TOI 200-617; blurred us-test walls 15-90) |
| face brightness | median lit-skin luma of every head >= 0.4 % of the frame, relative to its own skin colour | < 0.78 |
| face evenness | p20 / p80 of lit-skin luma per head (half-dark face / hard terminator band) | < 0.70 |
| face dark patch | share of head pixels < 0.30 luma (decal ink + rim is 10-20 %) | > 0.30 |
| subject in frame | largest head share of the frame (inserts excepted: `scene.stiick_qa["inserts"]`) | < 0.25 % |
| empty / featureless frame | share of ~1 % cells with no colour structure, heads excluded | > 0.35 (TOI 0.02-0.10) |
| exposure | mean luma | < 0.42 (TOI 0.50-0.71) |
| saturation | mean HSV saturation | < 0.28 |
| contrast | luma standard deviation | < 0.16 |
| haze | background dark channel > 0.55 AND background saturation < 0.22 | both |
| camera | one-take view yaw rate (camera.json, every frame, not only stills) | > 70 deg/s, or any solid / mover / lens failure |
| empty frames | per-frame subject check (camera.json `empty_stretches`): a story character's head / chest or a key prop (phone, the opening door) inside the frame (ndc 0.9 / 0.95), in front of the lens, line of sight not blocked by a wall / furniture box | any stretch > 0.25 s with none (added 2026-12-25: the 1.5 s still grid missed 0.3-0.4 s pans over empty walls) |

The one-take camera check (`onetake.check(max_yaw_rate=70, subjects=..., max_empty=0.25)`) also fails the plan job of a
produce run (storyboard check); a one-take scene whose camera report has no subject check fails there too.

## 2. Manual, still by still (before reporting anything)

Compare every preview still side by side with a TOI frame of the same kind (wide, medium, close, insert).

1. Background: crisp and readable at phone size; no blur on wide / medium shots (only a hint on true close-ups); walls
   carry detail (wallpaper / wainscot / trim / pictures / shelves / curtains / windows); no large empty wall area.
2. Light: clear neutral daylight (not yellow, not grey haze); real contrast; colours saturated; mild contact shadows
   under furniture; characters cast a ground shadow.
3. Faces: every face bright, only a soft shadow edge; eyes, brows and mouth fully readable; no cast-shadow band, no
   half-dark face, nothing (hair, glasses, props) covering the mouth or eyes.
4. Look and culture: US setting by default (houses, interiors, flag, mailbox, clothes); no sari / sash / bindi unless the
   script asks; female characters read as female at a glance.
5. Geometry: no clipping (hands through props, props through walls), nothing floating, no broken or z-fighting
   surfaces, props sit on their surfaces, doors / windows sit in their walls.
6. Hands: gloves posed for the action (hold, point, thumbs up), on target, not inside the body or the head.
7. Acting: the expression matches the beat (storyboard.json), gestures read in silhouette, no idle sway.
8. Camera: every frame frames something meaningful (a character, a prop the story is about); moves are steady (<= 70
   deg/s), never swing over empty wall; no camera inside furniture or heads.
9. Story beats: each scripted action is visible when the narration says it (action_check passes).
10. Delivery: captions off unless asked; 1080x1920 30 fps; -14 LUFS; real SFX on the action frames; no powder effects.

Report every failed item found and what was done about it; list anything still below the TOI bar honestly.


## toi-v2 checks (2026-12-26)

Projects whose scene calls `stiick_toon.setup(toi=True)` (white sphere heads, unlit characters) get three more checks
per still (thresholds in `quality_gate.py` T, measured against the TOI reference in
references/deep_study_2026-12-26/lighting.md):

| check | rule | measured how |
|---|---|---|
| face luma | median of the light part (> 0.55) of every head >= 240/255 | trace-pass head ids |
| outline width | 0.20 % .. 2.0 % of the short side round every head | 90th percentile distance of the indigo #2A0F66 ink pixels from the character silhouette |
| cast shadow ratio | 0.35 .. 0.55 | toi trace pass: per floor kind, luma of pixels with sun visibility < 0.2 over lit pixels (> 0.97) of the same kind within ~60 px |

The background-sharpness check is skipped where the toi depth of field is on (close / medium shots, `dof` >= 0.3).
Report-only: `sharp720` (median 8x8-tile Laplacian variance at 720 px short side; TOI 178, v3 80) and `dof`.
