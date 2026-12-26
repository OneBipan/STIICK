# STIICK three.js renderer (toi-v2)

Replaces the hand-written ModernGL renderer for the toi-v2 look. All code, no Blender, no TOI material (the TOI video
was studied only; nothing of it is copied, traced or loaded).

* `web/` - the page. `main.js` (set-up + deterministic `renderFrame(f)`), `lib/look.js` (PBR texture sets, world-scale
  UVs, ACES-exact ink colour, rim light, inverted-hull ink), `lib/characters.js` + `lib/face.js` (stick cast, faces,
  IK poses, mouth track), `lib/sets.js` (porch/yard and kitchen, roofs and ceilings kept), `lib/models.js` (glTF props).
* `render.mjs` - static server + headless Chromium (chrome-headless-shell, WebGL2 via ANGLE/SwiftShader, no GPU).
  Each frame is posed from its number (t = f / fps) and rendered synchronously; PNG capture per frame.
* `fetch_assets.py` + `assets.json` - CC0 assets, downloaded on the runner (cached), never committed.
* Workflow: `.github/workflows/threejs-preview.yml` (stills + per-frame timing). Renders run only on GitHub Actions.

Look: Poly Haven HDRI image-based light + sky; one neutral white sun, PCF soft shadow map; GTAO ambient occlusion;
PBR materials; ACES filmic; bokeh DOF only on close/medium shots; 4x MSAA; vignette 0.12. Characters: white heads and
gloves lit by the scene (PBR + small emissive floor + fresnel rim), indigo #2A0F66 outline (inverse-ACES colour so it
lands exactly on #2A0F66), cast and receive shadows. Mouths flap every 2 frames (15/s) only inside a character's line;
closed on narration. No idle sway, no translucency (alpha-blended leaves become alpha-tested), no captions.

## Assets and licences

All from Poly Haven, licence CC0 1.0 (public domain, https://polyhaven.com/license). Characters and set architecture
are built in code (no external assets).

| kind | key | asset | authors | licence |
|---|---|---|---|---|
| hdri | `sky` | [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) (`kloofendal_48d_partly_cloudy_puresky`) | Greg Zaal, Jarod Guest | CC0 1.0 |
| texture | `siding` | [Exterior Wall Cladding 03](https://polyhaven.com/a/exterior_wall_cladding_03) (`exterior_wall_cladding_03`) | Charlotte Baglioni | CC0 1.0 |
| texture | `roof` | [Grey Roof 01](https://polyhaven.com/a/grey_roof_01) (`grey_roof_01`) | Rob Tuytel | CC0 1.0 |
| texture | `lawn` | [Sparse Grass](https://polyhaven.com/a/sparse_grass) (`sparse_grass`) | Amal Kumar | CC0 1.0 |
| texture | `deck` | [Wood Floor Deck](https://polyhaven.com/a/wood_floor_deck) (`wood_floor_deck`) | Dimitrios Savva | CC0 1.0 |
| texture | `pavement` | [Concrete Pavement](https://polyhaven.com/a/concrete_pavement) (`concrete_pavement`) | Charlotte Baglioni | CC0 1.0 |
| texture | `asphalt` | [Asphalt 02](https://polyhaven.com/a/asphalt_02) (`asphalt_02`) | Rob Tuytel | CC0 1.0 |
| texture | `concrete` | [Brushed Concrete ](https://polyhaven.com/a/brushed_concrete) (`brushed_concrete`) | Dario Barresi, Dimitrios Savva | CC0 1.0 |
| texture | `brick` | [Red Brick 03](https://polyhaven.com/a/red_brick_03) (`red_brick_03`) | Rob Tuytel | CC0 1.0 |
| texture | `plaster` | [Painted Plaster Wall](https://polyhaven.com/a/painted_plaster_wall) (`painted_plaster_wall`) | Amal Kumar | CC0 1.0 |
| texture | `ceiling` | [White Plaster 02](https://polyhaven.com/a/white_plaster_02) (`white_plaster_02`) | Rob Tuytel | CC0 1.0 |
| texture | `floor` | [Wood Floor](https://polyhaven.com/a/wood_floor) (`wood_floor`) | Dimitrios Savva | CC0 1.0 |
| texture | `butcher` | [Oak Wood Planks](https://polyhaven.com/a/oak_wood_planks) (`oak_wood_planks`) | Dimitrios Savva | CC0 1.0 |
| texture | `subway` | [Long White Tiles](https://polyhaven.com/a/long_white_tiles) (`long_white_tiles`) | Jenelle van Heerden, Sergej Majboroda | CC0 1.0 |
| model | `rocking_chair` | [Rockingchair 01](https://polyhaven.com/a/Rockingchair_01) (`Rockingchair_01`) | Jorge Camacho | CC0 1.0 |
| model | `planter_big` | [Potted Plant 01](https://polyhaven.com/a/potted_plant_01) (`potted_plant_01`) | Rico Cilliers | CC0 1.0 |
| model | `planter_leafy` | [Potted Plant 02](https://polyhaven.com/a/potted_plant_02) (`potted_plant_02`) | Rico Cilliers | CC0 1.0 |
| model | `succulent` | [Potted Plant 04](https://polyhaven.com/a/potted_plant_04) (`potted_plant_04`) | James Ray Cock | CC0 1.0 |
| model | `shrubs` | [Shrub 04](https://polyhaven.com/a/shrub_04) (`shrub_04`) | Rico Cilliers | CC0 1.0 |
| model | `hydrant` | [Fire Hydrant](https://polyhaven.com/a/fire_hydrant) (`fire_hydrant`) | Gonçalo Felício | CC0 1.0 |
| model | `watering_can` | [Watering Can Metal 01](https://polyhaven.com/a/watering_can_metal_01) (`watering_can_metal_01`) | Charles Nderitu | CC0 1.0 |
| model | `hose` | [Garden Hose Wall Mounted 01](https://polyhaven.com/a/garden_hose_wall_mounted_01) (`garden_hose_wall_mounted_01`) | Kuutti Siitonen | CC0 1.0 |
| model | `stool` | [Bar Chair Round 01](https://polyhaven.com/a/bar_chair_round_01) (`bar_chair_round_01`) | Dairon Sanchez | CC0 1.0 |
| model | `kettle` | [Vintage Electric Kettle](https://polyhaven.com/a/vintage_electric_kettle) (`vintage_electric_kettle`) | SV Garip | CC0 1.0 |
| model | `cutting_board` | [Wooden Cutting Board](https://polyhaven.com/a/wooden_cutting_board) (`wooden_cutting_board`) | Kuutti Siitonen | CC0 1.0 |
| model | `bananas` | [Bananas](https://polyhaven.com/a/bananas) (`bananas`) | Alexander Shulha | CC0 1.0 |
| model | `bowl` | [Wooden Bowl 01](https://polyhaven.com/a/wooden_bowl_01) (`wooden_bowl_01`) | Oliver Harries | CC0 1.0 |
| model | `apple` | [Food Apple 01](https://polyhaven.com/a/food_apple_01) (`food_apple_01`) | Oliver Harries | CC0 1.0 |
| model | `lemon` | [Lemon](https://polyhaven.com/a/lemon) (`lemon`) | Kuutti Siitonen | CC0 1.0 |
| model | `clock` | [Wall Clock](https://polyhaven.com/a/wall_clock) (`wall_clock`) | PierreB3D | CC0 1.0 |
| model | `pendant` | [Modern Ceiling Lamp 01](https://polyhaven.com/a/modern_ceiling_lamp_01) (`modern_ceiling_lamp_01`) | James Ray Cock | CC0 1.0 |
| model | `stove` | [Electric Stove](https://polyhaven.com/a/electric_stove) (`electric_stove`) | Kuutti Siitonen | CC0 1.0 |
| model | `vase` | [Ceramic Vase 01](https://polyhaven.com/a/ceramic_vase_01) (`ceramic_vase_01`) | James Ray Cock | CC0 1.0 |
| model | `jug` | [Jug 01](https://polyhaven.com/a/jug_01) (`jug_01`) | Kuutti Siitonen | CC0 1.0 |
