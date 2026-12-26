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

(r3: trimmed to the assets the sets actually load; every texture, tree, prop and the bar stool is procedural code.)

| kind | key | asset | authors | licence |
|---|---|---|---|---|
| hdri | `sky` | [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) (`kloofendal_48d_partly_cloudy_puresky`) | Greg Zaal, Jarod Guest | CC0 1.0 |
| model | `rocking_chair` | [Rockingchair 01](https://polyhaven.com/a/Rockingchair_01) (`Rockingchair_01`) | Jorge Camacho | CC0 1.0 |
| model | `watering_can` | [Watering Can Metal 01](https://polyhaven.com/a/watering_can_metal_01) (`watering_can_metal_01`) | Charles Nderitu | CC0 1.0 |
