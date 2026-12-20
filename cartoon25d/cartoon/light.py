"""The Blender light: light every handed-over picture of a cartoon with Blender's real light paths.

    blender -b --factory-startup --python-exit-code 1 -P light.py -- <handoff folder> [samples]

Reads the NNNN-P.glb and .json files written by make.mjs --handoff and saves the light next to them (.exr) as plain values,
with no look applied: make.mjs --lit then adds the same lines, haze, blur, glow and caption as the cartoon way.
The ground is wet and mirrors the scene; people stay flat paper. Run it again after a stop and it goes on where it was.
"""
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

warnings.simplefilter("ignore", DeprecationWarning)
folder, *more = sys.argv[sys.argv.index("--") + 1:]
folder = Path(folder).resolve()
SAMPLES = int(more[0]) if more else 64
UP = Matrix.Rotation(math.radians(90), 4, "X")          # three.js has Y up, Blender has Z up


def add(name, data, matrix):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.matrix_world = matrix
    return o


def camera(info):
    m, cam = info["matrix"], bpy.data.cameras.new("camera")
    cam.sensor_fit, cam.angle, cam.clip_start = "VERTICAL", math.radians(info["fov"]), 0.02
    bpy.context.scene.camera = add("camera", cam, UP @ Matrix([[m[c * 4 + r] for c in range(4)] for r in range(4)]))


def lights(info):
    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    back = next(n for n in tree.nodes if n.type == "BACKGROUND")
    back.inputs["Strength"].default_value = 0.0
    for light in info["lights"]:
        colour, strength, at = light["colour"], light["intensity"], UP @ Vector(light["at"])
        if light["type"] == "HemisphereLight":           # sky above, ground below, as soft light from all round
            coord, split, half, ramp = (tree.nodes.new("ShaderNode" + n) for n in ("TexCoord", "SeparateXYZ", "MapRange", "ValToRGB"))
            half.inputs["From Min"].default_value = -1.0
            ramp.color_ramp.elements[0].color = (*light["ground"], 1)
            ramp.color_ramp.elements[1].color = (*colour, 1)
            tree.links.new(coord.outputs["Generated"], split.inputs[0])
            tree.links.new(split.outputs["Z"], half.inputs["Value"])
            tree.links.new(half.outputs["Result"], ramp.inputs[0])
            tree.links.new(ramp.outputs[0], back.inputs["Color"])
            back.inputs["Strength"].default_value = strength / math.pi
        elif light["type"] == "DirectionalLight":
            data = bpy.data.lights.new("sun", "SUN")
            data.color, data.energy, data.angle = colour, strength, math.radians(3)
            aim = (UP @ Vector(light["to"]) - at).to_track_quat("-Z", "Y")
            add("sun", data, Matrix.Translation(at) @ aim.to_matrix().to_4x4())
        elif light["type"] == "PointLight" and strength > 0.001:
            data = bpy.data.lights.new("lamp", "POINT")
            # the browser's lamps fade more slowly than real light does, about evenly with distance: match them at 3 metres
            data.color, data.energy, data.shadow_soft_size = colour, 4 * math.pi * strength * 3 ** (1 - light["decay"]), 0.12
            data.use_nodes = True
            fade, glow = data.node_tree.nodes.new("ShaderNodeLightFalloff"), next(n for n in data.node_tree.nodes if n.type == "EMISSION")
            fade.inputs["Strength"].default_value = 1.0
            data.node_tree.links.new(fade.outputs["Linear"], glow.inputs["Strength"])
            lamp = add("lamp", data, Matrix.Translation(at))
            lamp.visible_camera = lamp.visible_glossy = False     # it lights the set; only the lamps you modelled are seen, or mirrored
    # the camera sees the plain sky colour; only the light comes from the sky and ground colours above
    seen, pick, path = (tree.nodes.new("ShaderNode" + n) for n in ("Background", "MixShader", "LightPath"))
    seen.inputs["Color"].default_value = (*info["sky"], 1)
    end = next(n for n in tree.nodes if n.type == "OUTPUT_WORLD")
    tree.links.new(path.outputs["Is Camera Ray"], pick.inputs[0])
    tree.links.new(back.outputs[0], pick.inputs[1])
    tree.links.new(seen.outputs[0], pick.inputs[2])
    tree.links.new(pick.outputs[0], end.inputs["Surface"])


def noise(t, scale, detail):
    where, n = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
    t.links.new(where.outputs["Position"], n.inputs["Vector"])
    return n.outputs[0]


def spread(t, value, low, high, to_low, to_high):
    m = t.nodes.new("ShaderNodeMapRange")
    for name, v in zip(("From Min", "From Max", "To Min", "To Max"), (low, high, to_low, to_high)):
        m.inputs[name].default_value = v
    t.links.new(value, m.inputs["Value"])
    return m.outputs["Result"]


def wet_ground():
    """Puddles between damp stone, on every ground the scene called L.wet() for."""
    for m in [m for m in bpy.data.materials if m.use_nodes and m.get("wet")]:
        t, face = m.node_tree, next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not face:
            continue
        bump, wet = t.nodes.new("ShaderNodeBump"), noise(t, 1.1, 3.0)
        t.links.new(spread(t, wet, 0.44, 0.56, 0.42, 0.03), face.inputs["Roughness"])
        t.links.new(spread(t, wet, 0.44, 0.56, 0.35, 0.02), bump.inputs["Strength"])
        t.links.new(noise(t, 45.0, 4.0), bump.inputs["Height"])
        bump.inputs["Distance"].default_value = 0.01
        t.links.new(bump.outputs[0], face.inputs["Normal"])
        face.inputs["Metallic"].default_value = 0.0
        face.inputs["Coat Weight"].default_value, face.inputs["Coat Roughness"].default_value = 0.6, 0.06


def graphics_card():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if hasattr(prefs, "metalrt"):
        prefs.metalrt = "OFF"                             # the Apple ray tracer crashed at random
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            return "GPU"
    return "CPU"


def settings(info, out):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    c, r = scene.cycles, scene.render
    c.device = graphics_card()
    c.samples, c.use_denoising, c.max_bounces, c.transparent_max_bounces = SAMPLES, True, 8, 16
    c.sample_clamp_indirect = 4.0
    r.resolution_x, r.resolution_y, r.resolution_percentage = info["width"], info["height"], 100
    r.image_settings.file_format, r.image_settings.color_mode = "OPEN_EXR", "RGB"
    r.image_settings.color_depth, r.image_settings.exr_codec = "16", "ZIP"
    r.filepath = str(out)


jobs = [j for j in sorted(folder.glob("*.json")) if not j.with_suffix(".exr").exists()]
began = time.time()
for i, job in enumerate(jobs, 1):
    info, half_done = json.loads(job.read_text()), job.with_name("half-done.exr")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(job.with_suffix(".glb")))
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(o)
    camera(info)
    lights(info)
    wet_ground()
    settings(info, half_done)
    start = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(half_done, job.with_suffix(".exr"))        # a stopped render never leaves a broken picture behind
    left = (time.time() - began) / i * (len(jobs) - i)
    print(f"=== LIT {job.stem} in {time.time() - start:.1f} s | {i} of {len(jobs)}, about {left / 60:.0f} min left ===", flush=True)
print(f"=== ALL LIT: {len(jobs)} pictures in {(time.time() - began) / 60:.1f} min ===")
