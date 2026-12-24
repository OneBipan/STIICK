# dynamic-camera branch: Dec 22 look + one continuous camera + TOI-study toon kit

Everything renders on GitHub Actions; nothing here changes `main`. Rebuilt 2026-12-24 on the Dec 22 (spoon-glass)
system: the engine's own characters, textured wood, painted walls and lighting are the base. The rejected Dec 23
primitive-mesh art (acting.py, flat neutral paint) is gone.

## Engine patches (engines/moderngl/tools/patch_engine.py, run by fetch.sh)
Counted text edits re-applied from a pristine copy after every fetch (a missed match fails the run):
- 12 expressions: neutral smile surprised squint determined blink sad + happy smug angry worried laughing.
- TOI face layer for the bean styles (curl / knit / swept / plain): thick brows (height, angle, arch), half-lidded
  eyes with a lid line + white highlight, lashes on `female=True` specs, 9 mouth shapes (line, smile, frown, smirk,
  wavy, o, grin, laugh, grimace).
- CharacterSpec `female`, `scale` (kid 0.84, grandma 0.93; drawn about the feet, hand / foot targets kept exact).
- Switches: `characters.SWAY` (0 = no idle sway), `characters.HAND_HOOK` (gloves), `core.OUTLINE` (ink shell width),
  uniforms `toon` (2-3 tone cel ramp on faces, clothes, gloves) and `inA` / `inB` (indoor box: no static sun shadow
  inside a roofed house, character shadows kept). Palette kinds >= 80 take character shadows + contact AO.

## Toon kit (tools/toon.py -> stiick_toon)
`setup()`, `uniforms(m, indoor)`, `look(spec, bun / glasses / earrings / skirt / necklace / hood / hair / cap)`,
`Face([(t, expr)])` (snappy swaps + blinks), `Gesture(id, actor, name, t0, t1, side)` pose-to-pose (0.14 s snap, dead
hold), gloves with poses relax point fist hold thumbs_up peace open wave palm_up hip phone (Grab -> hold,
Point -> point, Knock -> fist, Push -> open automatically). Gestures: thumbs_up peace hip palm_up fist_up wave chin
cover_mouth hands_up open_palm phone point_fwd.

## Sets (tools/sets.py -> stiick_sets, tools/assets.py, locks/assets.json)
`Palette` colours lit by the ENGINE's own shading (paint() recovers the engine light factor, so shadows, sky tint,
AO and fog match the wood / walls); patterns siding, shingles, grass, tile, concrete, asphalt, screen (self-lit),
trim; `game_ui()` recolours sign kinds 50 / 51 into a phone UI. `Library` places Kenney CC0 OBJ models (furniture +
nature, sha256-pinned, converted at prepare into the story's npz). `roof()`, `gable()`, `window()` builders.

## One-take camera (tools/onetake.py -> stiick_onetake)
K (orbit a world point), T (follow an actor), E (exact eye), hold(). Between two E keys the eye moves on a straight
line (dolly through a doorway, crane over a counter); E yaws unwrap next to the previous key, so a long orbit never
spins back the wrong way; keys closer than 0.2 s are refused. check(): eye never in a solid (walls, roof, attic,
furniture) or within a character's head / body radius + 0.25; lens changes need travel; the fastest move is
reported. The whole path is Gaussian smoothed and cut into cache windows at holds only (no visible cut).

## Sound
score.py: `music.duck` (dB under the words), `music.compress` (RMS glue compressor before the limiter), `music.width`
(music + SFX stereo width; the voice is always centred), `music.lufs` (-14 for TOI parity). Recorded CC0 foley
(sfx_lib, locks/sfx.json) on the action frames, attack-aligned (sfx_sync.json). Voice: Kokoro; `voice.provider:
"elevenlabs"` uses ElevenLabs when the `ELEVENLABS_API_KEY` secret exists, else Kokoro with a warning.

## Preview tokens
`at`: seconds, `sheets` (cast turnarounds, expression sheet, gesture sheet, set views), `beats` (a still mid every
storyboard beat), `path` (a still every 1.5 s along the camera). `scale: 1` = 1080x1920 stills.

## Test project
projects/us-test: Max (kid), Grandma, Dad + neighbour and mail carrier extras; street -> lawn -> through the door ->
Dad -> 275 deg orbit around Grandma -> phone insert -> Max's reaction -> two-shot. ~20 s.
