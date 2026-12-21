#!/usr/bin/env python3
"""Find a working headless OpenGL 3.3 core context for moderngl and print the backend (egl | x11).
  python3 engines/moderngl/tools/glprobe.py egl"""
import sys
import moderngl
kw = {} if sys.argv[1] in ("x11", "default") else {"backend": sys.argv[1]}
ctx = moderngl.create_standalone_context(require=330, **kw)
print(sys.argv[1], "|", ctx.info["GL_VERSION"], "|", ctx.info["GL_RENDERER"])
t = ctx.texture((64, 64), 4, dtype="f2"); fb = ctx.framebuffer(t, ctx.depth_renderbuffer((64, 64))); fb.use(); fb.clear(0.2, 0.4, 0.6, 1.0)
px = fb.read(components=3); assert len(px) == 64 * 64 * 3
ctx.release()
