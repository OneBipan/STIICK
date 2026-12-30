"""Run-time patches to the downloaded engine copy (the engine is not in this repo). Each patch must match exactly once.
1. sets.py: the depth plate is rendered with Cycles (1 sample, box filter, no dither) instead of EEVEE.
   Seen on run 52732528907: EEVEE under software OpenGL (llvmpipe) wrote a broken depth (most pixels clipped to 65535,
   the oven glass near), so furniture did not hide the characters and dark plate pieces were cut into faces.
2. plates.py: TSS_SKIP=1 keeps colour plates that are already there (re-render only what is missing, e.g. depth)."""
import sys, os
E = sys.argv[1]
def patch(f, a, b):
    p = os.path.join(E, f); s = open(p, encoding='utf-8').read()
    if b in s: print('already', f); return
    assert s.count(a) == 1, (f, s.count(a), a[:60]); open(p, 'w', encoding='utf-8').write(s.replace(a, b)); print('patched', f)
patch('sets.py', "            S.eevee.taa_render_samples = 1\n            S.view_settings.view_transform = 'Raw'; S.view_settings.exposure = 0\n",
      "            _eng = S.render.engine; S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = 1; S.cycles.use_denoising = False\n"
      "            S.cycles.pixel_filter_type = 'BOX'; S.cycles.filter_width = 0.01; S.render.dither_intensity = 0; S.cycles.max_bounces = 0\n"
      "            S.view_settings.view_transform = 'Raw'; S.view_settings.exposure = 0\n")
patch('sets.py', "            S.render.image_settings.color_depth = '8'; S.render.image_settings.color_mode = 'RGB'\n",
      "            S.render.image_settings.color_depth = '8'; S.render.image_settings.color_mode = 'RGB'; S.render.engine = _eng; S.render.dither_intensity = 1\n")
patch('plates.py', "J['skip'] = 0;", "J['skip'] = int(os.environ.get('TSS_SKIP', '0'));")
