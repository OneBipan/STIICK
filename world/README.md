# world/ — the series' single source of truth

Everything that must look the same in every video lives here, as plain JSON. Shots never describe how a character
looks or where a wall, window or prop is: they only name ids. The renderer (engines/threejs) builds characters and
locations from these files and nothing else, and CI checks every run that the same id still builds the same model.

```
world/
  world_map.json             town grid: compass north, latitude + date, time-of-day clock, streets, lots (house, neighbours, school stub)
  characters/<id>.json       one file per character
  locations/<id>.json        one file per location (a house, a school, a park ...)
  fingerprints.lock.json     the approved model hashes (written by the checker; review its diff like code)
```

Units are metres. +Y is up. In the world and in max_house, +X is east and +Z is south, so north is -Z (world_map.north).

## Characters (`characters/<id>.json`)

| field | meaning |
|---|---|
| `id` | lowercase id used by shots (`max`, `grandma`, `mail_carrier`) |
| `name`, `role`, `gender` (`male`/`female`/`nonbinary`), `age` | who they are |
| `voice` | `provider` + `voice_id` (Kokoro ids now; placeholders until auditioned) |
| `body` | proportions: `build` (boy / man / woman / grandma: torso shape) and the measured rig: head radius `R`, heights of head / neck / shoulders / hips, shoulder + hip half-widths, arm + leg segment lengths, sleeve + leg radii, `hand` scale, `hem` for dresses |
| `clothes` | `shirt`, `pants` or `legs`, `shoes`, `sole`, `cut` (dress / blouse), `pattern`, `cardigan`, `collar`, `hood` |
| `hair` | `style` (null, short, bun, strands, cap ...), `color`, `opts`, `cap_color` |
| `accessories` | `glasses`, `pearls`, `earrings`, `bag` |
| `face` | the drawn TOI-style face: brows, lashes, eyeshadow, blush, lips, wrinkles, moustache ... |
| `default_expression` | `expr`, `mouth`, `gaze` used when a shot does not set them |
| `shading`, `outline` | head/glove shading and the indigo ink outline (colour, px, hair/glove scale) |

**Add a character:** copy the closest file (e.g. `dad.json`), give it a new `id` and file name, change what differs.
Run the checker with `--update-lock` once (it reports the new id as NEW), review, commit. From then on every shot
that names the id gets exactly that model.

## Locations (`locations/<id>.json`)

| part | meaning |
|---|---|
| `frame` | where the origin is and which way the axes point (max_house: front-centre of the foundation at lawn level) |
| `world` | where the location sits in world_map (`origin`, `rotation_deg`, `lot`) — must match the lot |
| `palette` | named materials (colour + procedural texture), referenced by name everywhere else |
| `house` | the building shell: footprint, foundation + eave heights, roof, dormer, chimney, front door, porch, and `facades` (windows that belong to no modelled room yet) |
| `rooms` | each room: `frame` (origin + rotation inside the location), `bounds` [x0, x1, z0, z1] in room coordinates, `height`, `walls` (side z0 / z1 / x0 / x1, `exterior` compass side or null, `openings`) and `items`. `stub: true` = reserved space, not dressed yet. `bump_out: true` = sticks out of the main box (drawn on the outside automatically) |
| openings | `window` / `doorway`, `from`..`to` along the wall, `sill`, `top`, curtains, and for windows `view.faces` + `view.zones` (what you see out of it) |
| `exterior.items` | everything outdoors, each with an `id`, a `type`, a `zone` and an exact `pos` / `rot_deg` (or bounds `b` for slabs, end points for fences) |
| `zones` | named regions (front_yard, back_yard, west_side_yard ...). A window's view builds the SAME exterior items of its zones, so the yard seen from the kitchen is the yard seen from outside |
| `areas` | what a shot can stand in: `porch` (exterior) or `kitchen` (interior room + connected rooms). Interior shots use room coordinates |
| `lighting` | presets per area (exposure, fill, AO, grade ...). The sun direction is never set here: it comes from world_map time of day; the sun colour must be white |

A window defined in a room is drawn on the outside of the house automatically, at the same place. The checker fails
if a window sits on an interior wall, runs past its wall, overlaps another opening, declares a view that does not
match the way it faces, or looks onto a zone that lies behind it, and if any outdoor item stands inside a building.

**Add a location:** copy `max_house.json`, change `id`, `world.lot` and add the matching lot in `world_map.json`.
Describe the shell, the rooms (walls, openings, items) and the exterior items; give every item a unique `id`. Item
`type`s are the builders in `engines/threejs/web/lib/location.js` (a new kind of prop = one new builder there).
Add an `areas` entry per place a camera can stand and a `lighting` preset. Run the checker, look at the maps, commit.

## Shots (e.g. `projects/us-test/threejs/continuity_stills.json`)

Allowed keys only: `id`, `location`, `area`, `time_of_day`, `camera` (pos, target, fov, push, dof), `cast`
(`id`, `pos` [x, z] or [x, y, z] in the area frame, `rot_deg`, `expr`, `mouth`, `gaze`, `pose`), `lines`, `blinks`,
`frames`, `size`, `fps`. Anything else (`look`, `set`, `setOpts`, colours, a character `spec`) is a continuity error.

## Checker

`node engines/threejs/tools/continuity.mjs --shots <shots.json> [--update-lock]` validates the world and the shots,
builds every character and location item, hashes them and compares with `fingerprints.lock.json`, then
`python3 engines/threejs/tools/maps.py <out>` draws the top-down maps (site, floor plan, world map with cameras).
In CI the renderer also hashes what each shot actually built; `tools/check_render_fp.mjs` fails the run if any
character or item in a rendered shot differs from the lock.
