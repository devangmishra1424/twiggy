"""A delivery scooter with its rider and box, rendered in 3D on a transparent background. It faces
right, the way it goes on the order page.

    pip install bpy==5.3.1   # Blender as a Python module
    python scooter.py OUT.png [width height samples]

The app's scooter is this picture, cropped and saved as web/src/assets/3d/scooter.webp.
"""

import math
import sys

import bpy
from mathutils import Vector

out = sys.argv[1]
width, height, samples = (int(a) for a in (sys.argv[2:5] if len(sys.argv) > 4 else (800, 720, 96)))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, metallic=0.0, roughness=0.45, emission=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


PAINT = material("paint", (0.012, 0.22, 0.09), roughness=0.22, coat=1.0)
YELLOW = material("yellow", (1.0, 0.55, 0.01), roughness=0.3, coat=0.6)
CREAM = material("cream", (0.92, 0.9, 0.8), roughness=0.4)
RUBBER = material("rubber", (0.012, 0.012, 0.012), roughness=0.75)
CHROME = material("chrome", (0.8, 0.82, 0.85), metallic=1.0, roughness=0.18)
LEATHER = material("leather", (0.045, 0.02, 0.012), roughness=0.55)
JEANS = material("jeans", (0.015, 0.045, 0.13), roughness=0.8)
SKIN = material("skin", (0.45, 0.2, 0.1), roughness=0.6)
VISOR = material("visor", (0.02, 0.03, 0.04), metallic=0.6, roughness=0.05)
LEAF = material("leaf", (0.02, 0.3, 0.07), roughness=0.4)
LAMP = material("lamp", (1, 0.85, 0.5), emission=(1.0, 0.82, 0.45), strength=2.0)
TAIL = material("tail", (0.7, 0.02, 0.01), emission=(1.0, 0.05, 0.02), strength=1.2)


def finish(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for polygon in getattr(obj.data, "polygons", []):
        polygon.use_smooth = True
    return obj


def box(at, size, mat, round_=0.1, rotate=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler = rotate
    bevel = obj.modifiers.new("bevel", "BEVEL")
    bevel.width = round_
    bevel.segments = 8
    bevel.limit_method = "NONE"
    finish(obj, mat)
    return obj


def ball(at, radius, mat, scale=(1, 1, 1), rotate=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=at, segments=48, ring_count=24)
    obj = bpy.context.object
    obj.scale = scale
    obj.rotation_euler = rotate
    return finish(obj, mat)


def cylinder(at, radius, depth, mat, rotate=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=at, vertices=48)
    obj = bpy.context.object
    obj.rotation_euler = rotate
    bevel = obj.modifiers.new("bevel", "BEVEL")
    bevel.width = min(radius, depth) * 0.25
    bevel.segments = 4
    return finish(obj, mat)


def tube(points, radius, mat, radii=None):
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 8
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for i, (point, co) in enumerate(zip(spline.bezier_points, points, strict=True)):
        point.co = co
        point.handle_left_type = point.handle_right_type = "AUTO"
        point.radius = radii[i] if radii else 1.0
    obj = bpy.data.objects.new("tube", curve)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


SIDE = math.pi / 2

# Wheels
for x in (-1.12, 1.18):
    bpy.ops.mesh.primitive_torus_add(
        location=(x, 0, 0.42),
        major_radius=0.3,
        minor_radius=0.13,
        major_segments=64,
        minor_segments=24,
        rotation=(SIDE, 0, 0),
    )
    finish(bpy.context.object, RUBBER)
    cylinder((x, 0, 0.42), 0.2, 0.16, CHROME, rotate=(SIDE, 0, 0))
    cylinder((x, 0, 0.42), 0.075, 0.3, RUBBER, rotate=(SIDE, 0, 0))

# Body: a floor, a rounded tail over the back wheel and a shield at the front
box((0.12, 0, 0.45), (1.2, 0.5, 0.14), PAINT, round_=0.06)
box((-0.93, 0, 0.82), (1.12, 0.56, 0.52), PAINT, round_=0.24)
box((-0.45, 0, 0.62), (0.34, 0.5, 0.34), PAINT, round_=0.14)
box((0.84, 0, 0.98), (0.2, 0.58, 1.02), PAINT, round_=0.09, rotate=(0, -0.22, 0))
box((0.62, 0, 0.55), (0.42, 0.5, 0.2), PAINT, round_=0.09, rotate=(0, -0.6, 0))
box((0.935, 0, 1.0), (0.05, 0.18, 0.66), CREAM, round_=0.022, rotate=(0, -0.22, 0))
# front mudguard
tube(
    [(0.78, 0, 0.73), (1.02, 0, 0.93), (1.3, 0, 0.93), (1.52, 0, 0.72)],
    0.11,
    PAINT,
    radii=[0.7, 1.3, 1.3, 0.5],
)
# fork, column and handlebar
tube([(1.18, 0, 0.42), (1.02, 0, 0.95), (0.93, 0, 1.52)], 0.055, CHROME)
box((0.9, 0, 1.6), (0.26, 0.34, 0.22), PAINT, round_=0.1)
tube([(0.86, -0.42, 1.66), (0.9, 0, 1.68), (0.86, 0.42, 1.66)], 0.035, CHROME)
for y in (-0.42, 0.42):
    cylinder((0.86, y, 1.66), 0.055, 0.18, RUBBER, rotate=(SIDE, 0, 0))
# mirrors
tube([(0.86, -0.28, 1.68), (0.82, -0.36, 1.92)], 0.016, CHROME)
ball((0.82, -0.37, 1.95), 0.075, PAINT, scale=(0.55, 1, 0.8))
ball((1.04, 0, 1.6), 0.1, LAMP, scale=(0.7, 1, 1))
ball((-1.5, 0, 0.9), 0.07, TAIL, scale=(0.6, 1.4, 0.8))
# seat and exhaust
box((-0.62, 0, 1.13), (0.92, 0.46, 0.13), LEATHER, round_=0.06)
tube(
    [(-0.5, -0.3, 0.42), (-1.05, -0.34, 0.36), (-1.62, -0.34, 0.45)],
    0.07,
    CHROME,
    radii=[0.6, 1.0, 1.2],
)

# The box behind the rider, with the twig and leaves of Twiggy on its side
box((-1.42, 0, 1.64), (0.86, 0.72, 0.8), YELLOW, round_=0.09)
box((-1.42, 0, 2.06), (0.9, 0.76, 0.1), PAINT, round_=0.04)
box((-1.0, 0, 1.2), (0.3, 0.4, 0.06), CHROME, round_=0.02)
tube([(-1.55, -0.372, 1.42), (-1.46, -0.372, 1.62), (-1.4, -0.372, 1.86)], 0.022, PAINT)
ball((-1.28, -0.37, 1.86), 0.13, LEAF, scale=(1.25, 0.12, 0.62), rotate=(0, -0.5, 0))
ball((-1.6, -0.37, 1.74), 0.13, LEAF, scale=(1.25, 0.12, 0.62), rotate=(0, 0.55, 0))
ball((-1.3, -0.37, 1.58), 0.12, LEAF, scale=(1.25, 0.12, 0.62), rotate=(0, -0.25, 0))

# The rider
for y in (-0.19, 0.19):
    tube([(-0.55, y, 1.3), (0.05, y * 1.25, 1.34), (0.3, y * 1.25, 1.2)], 0.14, JEANS)
    tube([(0.26, y * 1.25, 1.24), (0.42, y * 1.25, 0.86), (0.5, y * 1.25, 0.62)], 0.11, JEANS)
    box((0.58, y * 1.25, 0.56), (0.3, 0.15, 0.12), LEATHER, round_=0.05)
tube([(-0.52, 0, 1.3), (-0.44, 0, 1.68), (-0.22, 0, 2.02)], 0.24, YELLOW, radii=[0.85, 1.0, 1.05])
ball((-0.22, 0, 2.02), 0.26, YELLOW, scale=(1, 1.15, 0.9))
for y in (-0.3, 0.3):
    tube(
        [(-0.22, y, 2.0), (0.14, y * 1.2, 1.72), (0.5, y * 1.1, 1.78), (0.82, y * 1.3, 1.68)],
        0.085,
        YELLOW,
        radii=[1.1, 1.0, 0.85, 0.75],
    )
    ball((0.86, y * 1.32, 1.67), 0.075, LEATHER)
ball((-0.02, 0, 2.31), 0.2, SKIN)
ball((-0.1, 0, 2.44), 0.285, PAINT, scale=(1.05, 1.0, 0.95))
ball((0.055, 0, 2.41), 0.232, VISOR, scale=(0.72, 1.06, 0.55))
tube([(-0.36, -0.2, 2.4), (-0.1, -0.29, 2.47), (0.17, -0.2, 2.53)], 0.022, YELLOW)


def area(at, energy, color, size, to=(0, 0, 1.2)):
    light = bpy.data.lights.new("area", "AREA")
    light.energy, light.color, light.size = energy, color, size
    obj = bpy.data.objects.new("area", light)
    obj.location = at
    obj.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(obj)


area((-2.5, -5, 5), 320, (1.0, 0.95, 0.86), 3.0)
area((5, -3, 2), 140, (0.82, 0.92, 1.0), 3.0)
area((0, 4, 3.5), 240, (0.7, 1.0, 0.85), 2.5)
area((0, -1, 6), 90, (1.0, 0.9, 0.75), 4.0)

world = bpy.data.worlds.new("w")
world.use_nodes = True
background = world.node_tree.nodes["Background"]
background.inputs["Color"].default_value = (0.3, 0.34, 0.3, 1)
background.inputs["Strength"].default_value = 0.6
scene.world = world

camera_data = bpy.data.cameras.new("cam")
camera_data.lens = 85
camera = bpy.data.objects.new("cam", camera_data)
scene.collection.objects.link(camera)
target = Vector((-0.2, 0, 1.3))
camera.location = Vector((3.4, -11.6, 2.9))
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
