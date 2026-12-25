"""A brass lamp with a flame, rendered in 3D with a transparent background: Genie's face.

    pip install bpy==5.3.1   # Blender as a Python module
    python lamp.py OUT.png [width height samples]

The app's lamp is this picture, cropped and saved as web/src/assets/3d/lamp.webp.
"""

import math
import sys

# isort: off
import bpy  # first: it brings bmesh and mathutils with it
import bmesh
from mathutils import Vector

# isort: on

out = sys.argv[1]
width, height, samples = (int(a) for a in (sys.argv[2:5] if len(sys.argv) > 4 else (960, 720, 96)))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, metallic=0.0, roughness=0.5, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


BRASS = material("brass", (0.93, 0.62, 0.18), metallic=1.0, roughness=0.2)
BRASS_DARK = material("brass-dark", (0.70, 0.42, 0.09), metallic=1.0, roughness=0.32)
GEM = material("gem", (0.01, 0.22, 0.12), metallic=0.35, roughness=0.05)


def add(obj, mat, smooth=True, subdiv=0):
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if smooth and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    if subdiv:
        mod = obj.modifiers.new("sub", "SUBSURF")
        mod.levels = mod.render_levels = subdiv
    return obj


def lathe(name, profile, mat, segments=64, scale=(1, 1, 1), at=(0, 0, 0)):
    """A surface of revolution around z from (radius, height) pairs."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = [
            bm.verts.new((r * math.cos(a), r * math.sin(a), z))
            for a in (2 * math.pi * i / segments for i in range(segments))
        ]
        rings.append(ring)
    for low, high in zip(rings, rings[1:], strict=False):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((low[i], low[j], high[j], high[i]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.scale = scale
    obj.location = at
    return add(obj, mat)


def tube(name, points, radii, mat, bevel=1.0, resolution=24):
    """A smooth tube along the points, thicker or thinner at each."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = resolution
    curve.bevel_depth = bevel
    curve.bevel_resolution = 10
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for p, co, r in zip(spline.bezier_points, points, radii, strict=True):
        p.co = co
        p.handle_left_type = p.handle_right_type = "AUTO"
        p.radius = r
    obj = bpy.data.objects.new(name, curve)
    return add(obj, mat, smooth=False)


def ball(name, radius, at, mat, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=radius)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = at
    obj.scale = scale
    return add(obj, mat)


# The vessel: a wide, low bowl on a small foot, stretched along x like the lamps of the stories.
STRETCH = (1.42, 1.0, 1.0)
lathe(
    "foot",
    [(0.56, 0.0), (0.58, 0.04), (0.5, 0.09), (0.34, 0.14), (0.24, 0.22), (0.27, 0.3)],
    BRASS_DARK,
    scale=(1.2, 1.0, 1.0),
)
lathe(
    "bowl",
    [
        (0.24, 0.28),
        (0.55, 0.33),
        (0.86, 0.48),
        (1.0, 0.66),
        (0.95, 0.82),
        (0.74, 0.95),
        (0.46, 1.03),
        (0.38, 1.08),
    ],
    BRASS,
    scale=STRETCH,
)
lathe(
    "band", [(1.0, 0.63), (1.035, 0.665), (1.035, 0.705), (1.0, 0.735)], BRASS_DARK, scale=STRETCH
)
lathe("rim", [(0.40, 1.05), (0.47, 1.09), (0.47, 1.13), (0.40, 1.16)], BRASS_DARK, scale=STRETCH)
lathe(
    "lid",
    [(0.41, 1.14), (0.39, 1.22), (0.30, 1.31), (0.18, 1.37), (0.08, 1.40), (0.07, 1.45)],
    BRASS,
    scale=STRETCH,
)
ball("knob", 0.13, (0, 0, 1.55), BRASS)
ball("knob-tip", 0.05, (0, 0, 1.71), BRASS_DARK)

# A green stone set into the front of the band.
ball("stone", 0.17, (0, -0.99, 0.69), GEM, scale=(1.35, 0.5, 1.0))
bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.035, location=(0, -1.03, 0.69))
setting = bpy.context.object
setting.rotation_euler = (math.pi / 2, 0, 0)
setting.scale = (1.35, 1.0, 1.0)
setting.data.materials.append(BRASS_DARK)
for p in setting.data.polygons:
    p.use_smooth = True

# The spout: it leaves the bowl low and rises to a flared mouth.
tube(
    "spout",
    [(0.85, 0, 0.64), (1.75, 0, 0.73), (2.25, 0, 0.98), (2.58, 0, 1.28)],
    [0.3, 0.19, 0.13, 0.12],
    BRASS,
)
tube("mouth", [(2.54, 0, 1.24), (2.66, 0, 1.36)], [0.12, 0.19], BRASS_DARK)

# The handle curls back on itself.
tube(
    "handle",
    [(-0.92, 0, 0.9), (-1.85, 0, 1.18), (-2.3, 0, 0.86), (-1.98, 0, 0.52), (-1.3, 0, 0.56)],
    [0.11, 0.11, 0.11, 0.1, 0.1],
    BRASS,
)
tube(
    "curl",
    [(-1.85, 0, 1.18), (-2.02, 0, 1.36), (-1.8, 0, 1.45), (-1.72, 0, 1.31)],
    [0.09, 0.075, 0.06, 0.035],
    BRASS,
)


def flame(name, at, size, color, strength):
    """A teardrop of light."""
    obj = ball(name, 1.0, at, material(name, color, emission=color, strength=strength))
    for v in obj.data.vertices:
        z = v.co.z
        if z > 0:  # drawn upwards to a point that leans with the draught
            v.co.z = z * (1 + 1.5 * z**3)
            v.co.x *= 1 - 0.75 * z**2
            v.co.y *= 1 - 0.75 * z**2
            v.co.x += 0.45 * z**3
    obj.scale = (size, size, size * 1.15)
    obj.visible_shadow = False
    return obj


flame("flame-outer", (2.72, 0, 1.6), 0.21, (1.0, 0.27, 0.01), 1.15)
flame("flame-inner", (2.71, -0.13, 1.52), 0.11, (1.0, 0.75, 0.16), 1.5)

glow = bpy.data.lights.new("glow", "POINT")
glow.color = (1.0, 0.55, 0.2)
glow.energy = 45
glow.shadow_soft_size = 0.2
lamp = bpy.data.objects.new("glow", glow)
lamp.location = (2.73, -0.35, 1.67)
scene.collection.objects.link(lamp)


def area(name, at, energy, color, size, to=(0.2, 0, 0.8)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = energy
    light.color = color
    light.size = size
    obj = bpy.data.objects.new(name, light)
    obj.location = at
    obj.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(obj)
    return obj


area("key", (-3.2, -4.2, 4.4), 260, (1.0, 0.93, 0.82), 2.6)
area("fill", (4.6, -2.6, 1.6), 90, (0.72, 0.9, 1.0), 3.0)
area("rim", (-1.0, 3.4, 3.0), 260, (0.55, 1.0, 0.78), 2.0)
area("top", (0.6, -0.4, 5.2), 90, (1.0, 0.86, 0.62), 3.5)
area("strip", (0.0, -5.5, 0.4), 40, (1.0, 0.97, 0.9), 5.0)

world = bpy.data.worlds.new("w")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.035, 0.11, 0.075, 1)  # the dark green of the page around it
bg.inputs["Strength"].default_value = 1.0
scene.world = world

cam = bpy.data.cameras.new("cam")
cam.lens = 78
camera = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(camera)
target = Vector((0.22, 0, 0.98))
camera.location = Vector((1.3, -12.4, 3.6))
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = camera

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
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("done", out)
