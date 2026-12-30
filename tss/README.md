# tss: toon-story-studio method on GitHub Actions (branch tss-v1)
- Rooms: Blender 4.2 LTS (EEVEE, software OpenGL under xvfb) renders each camera view once as a plate + depth.
- Camera moves (OneTake style): one smooth spline per move, one plate per film frame, frames dealt like cards over the plate machines (tools/gen_views.py), joined back by tools/merge_plates.py.
- Characters: the engine's 2D puppets (skia), placed in world metres on the plate, drawn per frame (tools/render_shots.py).
- The engine itself is downloaded at run time from the user's Drive file (fetch_engine.sh, sha256 checked). It is not committed: its licence is not stated. Its music and sound folders are deleted on download.
- test1: kitchen, Dad + Grandma + Max, 3.6 s camera move + 2.0 s still with 2D push-in, 1920x1080 25 fps (engine native). Vertical 1080x1920 30 fps comes after this test.
