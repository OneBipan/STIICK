# egg-spin: runs (branch dynamic-camera)

Times are Asia/Kathmandu (+0545), as GitHub reports them (minute resolution); runner min = sum of job durations.
Produce rows also carry final/runs_row.md of the run's artifact when there is one.

| run | workflow | kind | commit | start | end | wall min | runner min | result | notes |
|---|---|---|---|---|---|---|---|---|---|
| 51115717270 | preview | sheets+beats | 6051fc0 | 2026-12-22 22:39 | 22:41 | ~2 | ~2 | green | first sheets (estimate timing) |
| 51115781118 | produce | range beat:7-8 | 6051fc0 | 2026-12-22 22:40 | 22:45 | 5 | ~5 | FAILED at plan / action_check | 4 gestures out of frame; re-framed in 478fe79 |
| 51117354390 | preview | sheets+beats, voice | 478fe79 | 2026-12-22 22:47 | 22:55 | 8 | 8 | green (storyboard camera check FAIL, report only) | camera 0.785 from Papa's head at 25.97 s |
| 51315732558 | preview | sheets+beats+12 stills, voice | 1a820db | 2026-12-23 16:45 | 16:49 | 4 | 3 | green (camera check FAIL: lens change 46->42 with 0.4 travel at 51 s) | fixes: hand-off ends, pallu, bun, cutaway, wider close-ups |
| 51317113722 | preview | sheets+beats+14 stills, voice | b332ad9 | 2026-12-23 16:53 | 16:56 | 3 | ~3 | green; action check + storyboard/camera check PASS | opening key, mid-swing key, no-zoom lens |
| 51318046357 | produce | range beat:7-8 (35.63-51.80 s, 486 frames), jobs 12 | b332ad9 | 2026-12-23 16:57:51 | 17:10:06 | 12.2 | 65.3 | green (plan 196 s, render 254/304/431 s, final 72 s, 6.27 s/frame) | SFX far too quiet: sfx_db ignored with music off (root cause in score.py); beat 7 camera on empty door / Nani's back; beat 8 static |
| 51321302863 | preview | sheets + 11 stills 35.9-50.5 s, voice | f7d50c7 | 2026-12-23 17:15 | 17:18 | 3 | ~3 | green; action check + storyboard/camera PASS | Nani in through the door, 3/4 front, arc on egg |
| 51322256138 | produce | range beat:7-8 (35.63-51.80 s, 486 frames), jobs 12 | 80ec291 | 2026-12-23 17:20:09 | 17:34:29 | 14.3 | 63.6 | green (plan 180 s, render 196/297/583 s, final 75 s, 6.19 s/frame) | SFX stem -19.6 LUFS (hits 3 s median -20.8), clip mix -15.0 LUFS / -1.2 dBTP, sync worst 0.03 ms (score) |
