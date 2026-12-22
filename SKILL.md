---
name: stiick-shorts
description: Make a new ~55-65 s vertical animated story Short in the STIICK repo (OneBipan/STIICK), rendered entirely on GitHub Actions. Two foundations, one pipeline - mromidev/claude-animated-shorts (2D ink-outlined bean characters in a painted three.js world, lens blur, warm grade; engine "kit", the default) and nocodehack/animation-engine (Python + ModernGL bean characters on a rig in snowy 3D worlds; engine "moderngl"). Use for any "make a short about ..." request in this repo.
---

# STIICK: make a new Short

You are director and developer. The whole film is one folder, `projects/<name>/`, and two workflows:
`preview` (stills, minutes) and `produce` (the film on up to 20 machines). Nothing renders on your own machine: push
the folder, dispatch the workflow through the GitHub API, read its artifact.

Follow the steps in order. Each step names the file it writes and the check that ends it.

## 0. Pick the renderer (`"engine"` in project.json)

| engine | foundation | look | pick it when |
|---|---|---|---|
| `kit` (default) | mromidev/claude-animated-shorts, `engines/three/kit` | flat 2D bean-head cards with plum ink in a painted, saturated 3D town; black ink on the world; lens blur; day + golden light; march score | history/science stories in towns, crowds, buildings, rivers, bridges (most topics) |
| `moderngl` | nocodehack/animation-engine, `engines/moderngl` | rounded 3D bean characters on a rig with rim light, snowy alpine worlds, particles, one-word pop captions, pizzicato bed | snow/mountain/outdoor stories, one hero and a hard continuous camera move, when you want measured feet/head/rim checks |
| `bridge` | mromidev's reference short exactly as shipped | - | only to re-render `projects/bridge` |

`moderngl` has three styles (`"style"` in project.json, or the `style` input of preview/produce; default **H**;
`both` renders B and C from one narration so only the style differs):
- **H = the house style (default, the user's choice 2026-12-21)**: style C's picture, sound pipeline and checks with
  these rules: captions are a switch (`"captions": false` by default; when true, one-word Fredoka pop captions placed per
  shot in the band that covers the least of the characters, never over faces); music + ambience differ per story
  (`"mood"`, `"music"`, `"ambience"`, see step 2); mostly wide framing, NO constant creep, at most 2 gentle punch-ins
  (zoom <= 1.25) only on marked words, easing back out; 7-frame impact kicks and crossfades kept; SFX clearly audible
  (impacts a few LU under the voice, footsteps ~14 LU under); soft background blur on close / medium shots (focus < 10 m).
- **B** = nocodehack exactly: the scene's camera, its synth SFX + pizzicato waltz mixed to -14 LUFS, one-word pop
  captions in Fredoka, its head / rim / feet / camera checks and 1 fps sheet.
- **C** = the same picture, engine and checks, with mromidev's sound (original march score + synth SFX, music ducked under
  the voice, -15 LUFS, <= -1.2 dBTP; `engines/three/audio/score.py`), mromidev's camera grammar (`engines/moderngl/tools/grammar.py`:
  creep 0.15-0.35 %/f on every frame, 0.6 %/f punch-in on key words, 7-frame flip kicks on impacts, 6-8 f crossfades),
  no captions, and `short_qa.py` (black frames or a frozen span >= 12 f fail the run).

Read once before the first project in an engine: for `kit` the pinned upstream `SKILL.md` and `references/STYLE_BIBLE.md`
(fetched on the runner into `upstream-c3/src/`, or on GitHub at the SHA in `locks/claude-animated-shorts.json`);
for `moderngl` the pinned `engine/SCENE_API.md` and `examples/*/scene.py` (`locks/animation-engine.json`).

## 1. Topic and facts -> `facts`
One surprising TRUE story with a physical cause and effect you can show, plus an everyday object that explains the
mechanism (a mattress settling, a kid on a swing, snow on a car roof). Write each fact with its source URL in
`project.json` `facts`. Mark what is invented (names, jokes) as invented. No real person's likeness.

## 2. Story in eight beats -> `beats`, `script`
Both foundations agree on this shape (nocodehack prompts/storytelling.md, mromidev STYLE_BIBLE):
1. **Hook (0-3 s):** the crazy-but-true action as a picture, stated as fact in one line, no setup.
2. **"You see," / setting + stakes:** year, place, who has something to lose, in one breath.
3. **Doubter:** someone says what the viewer thinks, with a joke line.
4. **Rival / temptation:** the option that looks smarter.
5. **Escalation:** 2-3 pictures, each bigger.
6. **Disaster / snap:** on screen, the moment it breaks.
7. **"Wait, what?" + mechanism:** the real cause through the everyday object.
8. **Callback twist:** the last line changes the meaning of the first. The video ends on the last word.
55-65 s, 190-230 words, ~3.7 words/s, present tense, plain spoken English, one script line per shot (8-15 lines).
Never narrate what the picture already shows. `script` = the lines; `beats` = which line is which beat.

## 3. Voice and word times (locked before any picture work)
`project.json` `voice`: `{"provider": "kokoro", "voice": "am_michael", "speed": 1.05-1.1, "lang": "a", "lead": 0.12, "gap": 0.12, "tail": 0.9}`.
The plan job runs `pipeline/voice.py` (Kokoro, one line at a time) and `pipeline/words.py` (faster-whisper small.en ->
`words.json` `[{w,s,e}]`, the format both engines read; mismatches against the script are printed). `moderngl` projects may set
`"provider": "elevenlabs"` (+ `voice_id`) when the repo secret `ELEVENLABS_API_KEY` exists; without it Kokoro is used.
From here the voice is the clock: picture follows words, never the reverse. Check in the plan summary: words/s 3.5-4.1,
no mismatched key words, total length.

## 4. Camera brief for the hardest shot -> `brief`
Pick the shot most likely to fail (fast, long, many things on cue). Write: where the camera STARTS, what we FOLLOW,
where it is on each key WORD, the END frame, and ONE visible success test. Build and preview that shot first.

## 5. Shot plan
**kit** (`projects/<name>/project.json`, see `projects/pisa/make_project.py` as the model; times are word anchors resolved by
`engines/three/tools/resolve.py`: `"L3"`, `"L3:bolt"`, `"L3.end"`, `"bolt#2"`, `"end"`, `+0.3`):
- `shots`: one per script line, `from` = its line, `light` day|golden, `xfade` 6-8 at place/time changes, `note`.
- `cams`: keys `{at, dur 18-40 | cut, pos, look, fov 38-50, roll ±0.04-0.06 rad, push 0.0015-0.0035, punch 0.006, follow, via}`.
  Grammar (mromidev, measured): hard cut only on a big reframe; otherwise a smootherstep glide centred on its word;
  every hold creeps (push); punch on punch words; 4-5 deg rolls; `kicks` (7-frame flip shake) on impacts; `flash` after the hook.
- `dof`: `cInf` px at 1080: close-ups 12-16, medium 8-12, wides/aerials 0; focus on the eyes (`{"actor": id}`).
- `world` (ground, paving, water, houses/rows, Kenney props, scatter, hills, `parts` built from box/cyl/cone/dome/torus
  with `keys` and `show`), `cast` (actors with `acts`/`moves`/`hits`, marching `groups`, `crowds`), `fx`, `music`, `sfx`.
- **Framing rules (learned on pisa):** a medium shot puts the lens 4-5 m from the character, ~1.4-1.7 m high, look point
  on the character (x within 0.3 m) so nobody sits on the frame edge; keep characters 7-9 m in front of big buildings
  so the building reads behind them instead of a wall filling the frame; a low lens (0.8-1 m) with fov 48-52 to show a
  tall structure over a character; no crowd member within 7 m of a lens; every new prop is re-checked from every camera near it.

**moderngl** (`projects/<name>/scene.py` + `project.json` `{"engine": "moderngl", "moderngl": {"scene": "scene.py", "quality": "preview"}}`):
- `Scene(length, shots, world, animate, cast, cues)`; `Shot(name, start, keys=[(t, eye, aim, fov[, bank])], light, shadow, sd)`.
  Times are scene seconds; take every key word's time from `words.json` (the plan summary prints them).
- `animate(m, t)` must be a pure function of `t` with fixed seeds (it is how 20 machines render one film).
- Start from an engine example (`examples/quick-test`, `character-swap`, `avalanche`): `projects/ae-quick-test` is the port.
- `require_checks: true` (default) fails the run when `check` fails; fix the scene, never loosen a check.
- A scene can read `words.json` and `script.txt` next to it (`Path(__file__).parent`) and key every time on a word
  (see `projects/snow-roof/scene.py`: `word("blanket")`, with a script-position fallback when the recogniser hears a word differently).
- House style H settings (top level of `project.json`, all optional):
  `captions` (false), `mood` (free text or a preset name; picks the score when `music` sets no preset),
  `camera` `{creep 0, lens {shot: 1.1-1.4 widen}, punch [{word, nth, zoom 1.08-1.15, in, hold, out}] (<= 2), kicks [..as C..], xfade, dof 0.9}`,
  `music` `{preset cozy-winter|sunny-morning|playful|heroic|mysterious|tense|melancholy|city, bpm, key, mode, seed, level,
  palette {lead, lead2, bass, comp, perc}, sections [{t | word+offset, feel intro|calm|groove|sneaky|tension|payoff|stop}], hits}`
  (no sections: the preset's feel, tension into the first kick, payoff + sting on it), `ambience` (preset name or
  `[{t | word+offset, kind birds-breeze|forest-dawn|breeze|winter-wind|wind|night-crickets|city|water|none}]`; default = the
  preset's), `sfx` extra cues, `sfx_db`. Staging rule: house() side walls carry lit window panes and transom bars at face height;
  for an actor knocking / pushing at a side wall, stand them ~0.5 m off it and draw that wall plain
  (`stiick_props.house(..., plain=("west",))`) rather than moving them away from the action; keep the lens on the open side.
- Style C settings, `project.json` `styles.C`: `creep` (per frame, 0.0015-0.0035), `punch` `[{word, nth, rate 0.006, n 24-35}]`,
  `kicks` `[{cue: "thump", nth, g 1-1.6} | {t, g} | {word, g}]`, `xfade` (frames, or `{shot name: frames}`; 6 same place,
  8 place change), `music` (score.py: `bpm`, `key`, `seed`, `level`, `sections` `[{t | word+offset, mood calm|light|march|hook|tension|finale|stop}]`,
  `hits` `[{t | word+offset, kind sting|cymbal|timpani|triangle}]`), extra `sfx`. The scene's own cues are mapped onto
  mromidev's generators (step, thump->thud, crack, click->thud, pass/wind/ski->whoosh, rumble->rattle+timpani, chime->triangle).

## 5b. Story actions (moderngl): script them, build them from the action library, check them
Never fake an action with the engine's `walk(wave=...)`: that is a hello-wave (the right hand lerps overhead to body-local
(0.75, 2.71, 0.32) with a sin(16 t) wobble, aimed at nothing), and freezing walk()'s clock leaves the legs in a stride.
- `project.json` `actions`: the story's actions in story terms, e.g.
  `{"id": "march", "who": "pip", "do": "walk", "to": "pip_house.west_wall", "start": {"word": "neighbor", "offset": 0.1}, "arrive": {"word": "banged", "offset": -0.5}}`,
  `{"id": "bang", "who": "pip", "do": "knock", "target": "pip_house.west_wall", "word": "banged", "hits": 3, "every": 0.3}`,
  `{"id": "load-lands", "do": "event", "what": "roof_load", "word": "down", "offset": 0.04}`. Kinds: walk, stand, knock,
  push, grab, point, event. ae.py copies them to the story folder as `actions.json`.
- `scene.py` builds them with `stiick_actions` (= `engines/moderngl/tools/actions.py`, copied next to the scene):
  `act.Script(HERE)` (times on words.json: `time(spec, "start")`, `hits(id)` snapped to frames), `act.Surface(name, point,
  normal, size)`, `act.Walk(id, spec, frm, to, t_start, t_arrive, stride, brake, settle, stand_lean)` (planted stance ->
  walk -> braking last step -> feet close into a planted stance with stable plant ids; `pose(m, t, act=[...], **pose_args)`,
  `step_times()`), `act.Stand`, `act.Knock(id, actor, surface, hits, side)`, `act.Push(id, actor, surface, t0, t1, side)`,
  `act.Grab(id, actor, grip_point_or_fn, t0, t1, side)`, `act.Point(id, actor, target, t0, t1, side)`, `act.Event(id, t, radius, name)`
  with `act.event(m, name, point)` logged each frame by the scene. Use the hand nearer the camera. End the scene with
  `scene.stiick_actions = [...]`. `stiick_props.house(..., plain=("west",), no_transom=("east",))` = the engine house
  without the side-wall window panes / transom bars on those sides (for an actor close to a side wall).
- The plan job runs `engines/moderngl/tools/action_check.py` (artifact `plan-<name>`: `action_check-<style>.json`,
  `action_check.txt`) and fails the run on any miss: fist / hand within 0.03 m of the target at every contact time,
  hand inside the safe area (|ndc| <= 0.9) and not hidden (depth buffer + line of sight past the actor's head / torso),
  body facing the target (yaw <= 30 deg), head not inside the surface; feet planted, still and side by side within
  0.4 s after a walk arrives; events inside the frame and visible at their time.
- RULE: every scripted action must pass the action check before any full render. Check a fix with a range render:
  `produce` with `range: 13.8-17.3` renders only those frames and returns `clip-<name>-<style>` (the clip, a still at
  every contact and 0.15 s before it, a 6 fps contact sheet, the action check). LOOK at the stills before a full render.

## 5c. House rules for effects, cuts and sound (all moderngl projects, user rules 2026-12-22)
- **No soft translucent particle clouds.** The engine's `m.air.powder` (90 half-transparent sprites, alpha 0.55) reads as
  milky ghost patches in front of characters and walls: it is banned, and `engines/moderngl/tools/lint.py` fails the plan
  job if a project's scene calls `air.powder` or `air.emit` (a project may opt in with `"allow_powder": true`, off by
  default; at render time `ae.py` also replaces `Air.powder` with an error). Use `stiick_fx` (= `engines/moderngl/tools/fx.py`,
  copied next to the scene): `fx.debris(m, t, t0, at, n, kind="shard"|"clump"|"drop"|"chip", ...)` = a few SOLID opaque
  pieces that fly, fall with gravity, land on `floor` and stay or shrink away (never alpha-fade); `fx.landings(...)` gives
  their touch-down times (for sounds); `fx.puddle`, `fx.stream` (solid pour), `fx.flecks` (the knock burst; `Knock.puff` uses it).
- **Hard cuts.** `camera.xfade` defaults to 0 (the 6-frame crossfade made double ghost images); crossfade only when a project asks.
- Captions OFF by default; camera wide enough to show the place, no creep, punch-ins only on marked words, easing back.
- **Feature switches** (`project.json` `"features"`, or `"audio"`): `{"music": true, "sfx": true, "ambience": true, "narration": true,
  "captions": false}`; the produce input `features` overrides them, e.g. `music=off,ambience=on`. A switched-off stem is not
  made at all (no silent track, no ducking without music, no stings); narration off keeps the voice only as the level reference.
  Audio switches never touch the picture hash, so `produce` with `shots: auto` + a new `features` value renders no frame
  and only re-mixes ("audio-only" run). `captions` changes the picture, so those shots re-render.
- **Per-action foley.** A scene lists its sounds in `scene.stiick_sfx = [{t, kind, level, action, dur, pan}]` at the scripted
  action / contact times (frame-snapped, e.g. `GRAB.t0`, `Walk.step_times()`, `fx.landings()`); `score.py` places every such
  sound so its ATTACK (first sample at 25 % of its peak) lands on `t`, measures where it landed in the sfx stem and fails the
  mix if any is more than one frame off (`final/sfx_sync.json`). Kinds: clink_glass, spoon_set, pour, hiss, kettle_lift,
  kettle_set, glass_set, glass_crack, shard, spill, drip, laugh, gasp, kitchen_step, cupboard, chair, plus the older
  whoosh / thud / crack / splash / bubbles / boot / step ... `project.json` `sfx` entries may be keyed to a word (`word`, `nth`, `offset`).
  `kick_sound: "none"` keeps impact kicks silent when the action has its own sound. Ambience presets add `room` / `kitchen` tone.
- Scenes can key times to a word inside a script line: `act.Script(HERE).lw(line, word, nth, end)` (lines.json + a difflib
  alignment of script and heard words, so a word heard as two never shifts the rest). `act.Stand(..., yaw_fn=f)` turns the
  body toward what the actor reaches for while the feet (and toes) stay planted; `Walk/Stand.pose(..., bob_add=)` for laughs.

## 7b. Clip cache: edit or re-render only chosen shots
Every full or edit `produce` run (moderngl) keeps each SHOT as its own H.264 segment (the parts' exact encoder settings, so
segments join with the ffmpeg concat demuxer by stream copy) in the GitHub Release `cache-<project>` of this repo
(artifacts expire, releases do not), named `<style>-<quality>-<hash>.mp4`, plus `manifest-<style>.json` (and the previous
one) and the narration (`voice-<key>.tar.gz`, keyed by script + voice settings + voice code, so word times stay identical).
- The hash (`ae.py hashes`, plan job) is MEASURED from what the frames are drawn from: for every frame and shutter sample of
  the shot, the camera spline values (lens / punch-ins), the frame's full mesh from `scene.geometry` (vertices, materials,
  particles, uniforms, palette), crossfade partners, the kick offset; plus the world mesh, the style settings, render
  size, the engine pin, grammar.py and the render code. An edit to one shot's camera or timing changes exactly the shots
  whose pictures change; a narration change re-renders every shot it moves; an audio-only change none.
- `produce` input `shots`: blank = full run (every shot rendered and cached; the film split evenly over `jobs` machines),
  `auto` = render only the shots whose hash has no cached segment, or a list (`crack,spill` or `15,16`) = those shots plus
  any other whose picture changed. The plan summary and log print one line per shot: RENDER (why) or CACHED (hash, asset).
  Unchanged shots are downloaded, the audio is re-mixed, everything is joined, checked (engine checks, short_qa) and
  published as `final-<project>-<style>` as usual; the release is updated with the new segments and old ones pruned.
- **How to edit one clip:** change that shot in `scene.py` (e.g. its camera keys) and/or `project.json`, push, dispatch
  `produce` with `project` and `shots: auto` (or `shots: <shot name>`). Check the `clip cache plan` lines in the plan log
  and the `segment shot ...` lines in the final log: only the edited shot says RENDER / rendered now.
- Each run writes `final/run_report.json` + `.md` (start / end in Asia/Kathmandu and UTC, wall time, plan / render
  min-avg-max / final durations, machines, frames rendered vs reused, s/frame, runner minutes, limits) and `runs_row.md`
  (a row for `projects/<name>/runs.md`). Limits: 20 jobs at once on a free account; timeouts plan 60 / render 300 /
  final 60 min; GitHub's 6 h job cap; public repo = free runner minutes.

## 6. Preview stills vs references
Push, then dispatch `preview` with `project` (and optionally `at`: frames for kit, seconds for moderngl; `timing: voice`
to use the real narration). Download `stills-<name>` and LOOK at every still:
- kit: `sbs_*.jpg` row 1 ours, row 2 mromidev reference frames. Expect: 2D ink-outlined characters large in frame in a
  painted 3D world, lens blur on close shots, saturated warm day / peach-violet golden. Fix: characters tiny or cut by
  the edge, walls filling the frame, cameras inside props, unreadable props (see mromidev's readability traps).
- moderngl: `grid.jpg` + `sbs_00.jpg` against the engine's README frames (tower.gif / flight.gif).
Ask of every still: does it show what the narration says at that moment? Repeat until yes.

## 7. Produce on 20 machines
Dispatch `produce` with `project`, `jobs: 20` and (moderngl) `style` H (default), B, C or both (+ `shots`, `features`, see 5c / 7b). plan (lint, voice, words, story, soundtrack, action check, clip hashes + cache plan) -> render (the frames to render split evenly over the machines, each machine's range cut at shot boundaries into chunks, every chunk frame-counted) -> final (one per style). Artifact `final-<name>-<style>` (`A` for kit/bridge): `<name>-<style>.mp4` (moderngl) / `<name>.mp4`, `contact_sheet`, `frames/`
(one per shot), `review/` (side-by-side vs references), `qa/` + `qa.txt` (mromidev short_qa.py), `loudness.txt`,
`info.json`; moderngl also `checks/checks.json`, `checks/feet.json`, `checks.txt`.

## 8. QA (a fix is done when a number says so)
- `info.json`: frames_verified, resolution 1080x1920 (kit) / per quality (moderngl), loudness -14 LUFS (style B) / -15 LUFS (kit, bridge, style C), true peak <= -1 dBTP.
- `qa.txt` (kit/bridge and moderngl styles C and H): no unplanned black, white, frozen (>= 12 f) or pop frames.
- moderngl `checks.txt` (nocodehack): head ratio inside its band, rim >= +20 %, feet slip < 2 px, camera no isolated jerk/rotation spikes.
- Contact sheet, one frame per second, read next to the words: **where does the picture stop keeping up with the story?**
  Name the second, the change, what stays fixed (always the voice), and compare the same frames after the fix.
- Then compare `frames/` with the references by eye and write down honestly what still differs.

## Rules
- One repo, `main` only; everything renders on Actions. Upstreams are fetched at their pinned SHAs (`locks/`), never vendored.
- Story, characters and voice are always our own; reference frames are style study only, never published.
- Never change the voice timing to fit the picture. Never loosen a check to pass it.
