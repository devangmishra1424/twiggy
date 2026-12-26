"""The sun, the moon and two clouds of the sky behind the greeting, rendered in 3D on a transparent
background.

    pip install bpy==5.3.1   # Blender as a Python module
    python sky.py OUT_FOLDER [samples]

The app's pictures are these, cropped to their outline and saved as web/src/assets/3d/*.webp.
The moon is rendered full. The page shades it to the phase of that night.
"""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector, noise

folder = Path(sys.argv[1])
samples = int(sys.argv[2]) if len(sys.argv) > 2 else 96


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(color, roughness=0.5, emission=None, strength=0.0, rim=None, subsurface=0.0):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    if subsurface:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Scale"].default_value = 0.4
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    if rim:  # a warmer colour towards the edge, as the real sun has
        facing = nodes.new("ShaderNodeLayerWeight")
        facing.inputs["Blend"].default_value = 0.45
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*emission, 1)
        mix.inputs["B"].default_value = (*rim, 1)
        links.new(facing.outputs["Facing"], mix.inputs["Factor"])
        links.new(mix.outputs["Result"], bsdf.inputs["Emission Color"])
    return m


def sphere(at, radius, segments=96):
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=radius, location=at, segments=segments, ring_count=segments // 2
    )
    obj = bpy.context.object
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def light(kind, at, energy, color, size=2.0):
    data = bpy.data.lights.new("l", kind)
    data.energy, data.color = energy, color
    if kind == "AREA":
        data.size = size
    obj = bpy.data.objects.new("l", data)
    obj.location = at
    obj.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(obj)
    return obj


def render(name, width, height, frame, ambient):
    """`frame` is how wide the camera sees, in the units of the scene."""
    scene = bpy.context.scene
    camera = bpy.data.cameras.new("c")
    camera.type = "ORTHO"
    camera.ortho_scale = frame
    eye = bpy.data.objects.new("c", camera)
    eye.location = (0, -10, 0)
    eye.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(eye)
    scene.camera = eye
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*ambient, 1)
    background.inputs["Strength"].default_value = 1.0
    scene.world = world
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = str(folder / f"{name}.png")
    bpy.ops.render.render(write_still=True)


def sun():
    clear()
    core = sphere((0, 0, 0), 1.0, segments=128)
    # Brightest in the middle and orange at the edge, with a fine grain, as the real one has.
    skin = bpy.data.materials.new("sun")
    skin.use_nodes = True
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    bsdf.inputs["Roughness"].default_value = 0.5
    facing = nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    where = nodes.new("ShaderNodeNewGeometry")
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 5.5
    grain.inputs["Detail"].default_value = 8.0
    links.new(where.outputs["Position"], grain.inputs["Vector"])
    stirred = nodes.new("ShaderNodeMath")
    stirred.operation = "MULTIPLY_ADD"
    stirred.inputs[1].default_value = 0.55
    stirred.inputs[2].default_value = -0.27
    links.new(grain.outputs["Fac"], stirred.inputs[0])
    where_from_middle = nodes.new("ShaderNodeMath")
    links.new(facing.outputs["Facing"], where_from_middle.inputs[0])
    links.new(stirred.outputs["Value"], where_from_middle.inputs[1])
    ramp = nodes.new("ShaderNodeValToRGB")
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.0, (1.0, 0.83, 0.3, 1)
    stops[1].position, stops[1].color = 1.0, (1.0, 0.2, 0.0, 1)
    middle = stops.new(0.45)
    middle.color = (1.0, 0.6, 0.04, 1)
    links.new(where_from_middle.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.05
    core.data.materials.append(skin)
    render("sun", 360, 360, 2.06, (0.0, 0.0, 0.0))


def moon():
    clear()
    body = sphere((0, 0, 0), 1.0, segments=256)
    rng = random.Random(7)
    # Darker seas where the large ones are on the real moon's near side, and many craters.
    seas = [
        ((-0.35, -0.8, 0.45), 0.42),
        ((0.1, -0.85, 0.5), 0.24),
        ((0.38, -0.85, 0.15), 0.3),
        ((-0.55, -0.82, -0.05), 0.33),
        ((0.55, -0.75, -0.3), 0.2),
        ((0.0, -0.95, -0.1), 0.18),
    ]
    seas = [(Vector(centre).normalized(), size) for centre, size in seas]
    craters = []
    for _ in range(160):
        towards = Vector((rng.gauss(0, 1), -abs(rng.gauss(0, 1)), rng.gauss(0, 1))).normalized()
        craters.append((towards, rng.choice([0.025, 0.03, 0.04, 0.05, 0.07, 0.1, 0.14])))
    craters.append((Vector((-0.1, -0.7, -0.7)).normalized(), 0.11))  # Tycho, with its bright rays
    mesh = body.data
    tones = []
    for vertex in mesh.vertices:
        at = vertex.co.normalized()
        height = 0.004 * noise.fractal(at * 3.1, 0.9, 2.1, 5)
        tone = 0.66 + 0.06 * noise.fractal(at * 4.0, 0.8, 2.2, 6)
        ragged = 0.14 * noise.fractal(at * 3.4, 0.7, 2.0, 6)
        for centre, size in seas:
            inside = min(1.0, max(0.0, (size - (at - centre).length + ragged) / 0.07))
            tone = tone * (1 - inside) + (0.36 + 0.05 * noise.fractal(at * 9, 0.9, 2, 4)) * inside
        for centre, size in craters:
            away = (at - centre).length / size
            if away < 1.4:
                height += -0.06 * size * max(0.0, 1 - away * away)
                rim = math.exp(-(((away - 1.0) / 0.2) ** 2))
                height += 0.03 * size * rim
                tone += 0.09 * rim
        tycho = craters[-1][0]
        away = (at - tycho).length
        if away < 0.9:  # rays of bright dust
            side = (at - tycho).normalized()
            spoke = max(0.0, noise.noise(side * 7.0))
            tone += 0.22 * spoke * max(0.0, 1 - away / 0.9)
        vertex.co = at * (1.0 + height)
        tones.append(min(0.9, tone))
    colours = mesh.color_attributes.new("tone", "FLOAT_COLOR", "POINT")
    for i, tone in enumerate(tones):
        colours.data[i].color = (tone, tone * 0.985, tone * 0.95, 1)
    stone = bpy.data.materials.new("stone")
    stone.use_nodes = True
    nodes, links = stone.node_tree.nodes, stone.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    tone = nodes.new("ShaderNodeAttribute")
    tone.attribute_name = "tone"
    links.new(tone.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tone.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.14
    body.data.materials.append(stone)
    light("SUN", (-1.8, -4, 1.6), 2.2, (1.0, 0.97, 0.92))
    light("SUN", (3.5, -2, -1.5), 0.3, (0.6, 0.72, 1.0))
    render("moon", 360, 360, 2.06, (0.06, 0.08, 0.14))


def cloud(name, color, shade, ambient, puffs):
    clear()
    parts = [sphere((x, y, z), radius, segments=48) for x, y, z, radius in puffs]
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    body = bpy.context.object
    # The spheres become one soft skin.
    remesh = body.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", 0.05
    remesh.use_smooth_shade = True
    soften = body.modifiers.new("soften", "SMOOTH")
    soften.factor, soften.iterations = 0.8, 24
    body.data.materials.clear()
    body.data.materials.append(material(color, 0.85, subsurface=0.35))
    light("SUN", (-2.5, -3, 3.5), 2.2, (1.0, 0.96, 0.9))
    light("AREA", (2.5, -2.5, -2.5), 60, shade, size=4.0)
    render(name, 640, 400, 4.6, ambient)


PUFFS = [
    (-1.25, 0, -0.28, 0.55),
    (-0.55, -0.15, 0.08, 0.78),
    (0.3, 0, 0.32, 0.92),
    (1.05, -0.1, 0.0, 0.66),
    (1.55, 0, -0.34, 0.45),
    (-0.6, -0.3, -0.36, 0.52),
    (0.35, -0.4, -0.3, 0.6),
    (1.0, -0.25, -0.38, 0.46),
    (-0.1, 0.35, 0.0, 0.7),
]

folder.mkdir(parents=True, exist_ok=True)
sun()
moon()
cloud("cloud", (0.92, 0.94, 0.98), (0.55, 0.7, 1.0), (0.42, 0.5, 0.66), PUFFS)
cloud("cloud-rain", (0.23, 0.29, 0.38), (0.25, 0.35, 0.6), (0.14, 0.18, 0.26), PUFFS)
