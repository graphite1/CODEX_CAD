"""Blender 4.3 with Open Image Denoise, after the df06g assembly step.
blender -b --python-exit-code 1 -P white_fasteners.py -- /path/to/ECC2/Assembly /path/to/output.png
The hex drives, button domes and fine edge highlights are for display only.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
folder, output = (Path(t).resolve() for t in args[:2])
draft = "draft" in args
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 5 if draft else 12
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.cycles.sample_clamp_indirect = 3
scene.render.resolution_x = 1600
scene.render.resolution_y = 1232
scene.render.resolution_percentage = 50 if draft else 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(output)
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new("Overhead")
scene.world.color = (0.15, 0.172, 0.21)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"


def finish(name, color, rough=0.47, metal=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    s = mat.node_tree.nodes["Principled BSDF"]
    s.inputs["Base Color"].default_value = (*color, 1)
    s.inputs["Roughness"].default_value = rough
    s.inputs["Metallic"].default_value = metal
    return mat


petg = finish("White PETG", (0.833, 0.823, 0.802), 0.39)
black = finish("Black oxide", (0.046, 0.049, 0.051), 0.39, 0.72)
inox = finish("Satin stainless", (0.64, 0.66, 0.70), 0.29, 0.96)
brass = finish("Heat inserts", (0.85, 0.46, 0.095), 0.31, 0.68)
ground = finish("Slate", (0.094, 0.117, 0.14), 0.83)
recess = finish("Inside socket", (0.012, 0.014, 0.016), 0.62)

# Both identical sets are translated along the camera horizontal.
target = Vector((0, -4, 78))
eye = Vector((-0.37, -1, 0.29)).normalized()
horiz = Vector((-eye.y, eye.x, 0)).normalized()
bpy.ops.object.camera_add(location=target + eye * 660)
cam = bpy.context.object
cam.data.type = "ORTHO"
cam.data.ortho_scale = 267
cam.data.clip_end = 3000
cam.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam


def area(p, watts, w, h, tint):
    bpy.ops.object.light_add(type="AREA", location=p)
    lamp = bpy.context.object
    lamp.data.energy = watts
    lamp.data.color = tint
    lamp.data.shape = "RECTANGLE"
    lamp.data.size = w
    lamp.data.size_y = h
    lamp.rotation_euler = (target - lamp.location).to_track_quat("-Z", "Y").to_euler()


area((-366, -205, 485), 2340000, 245, 310, (1, 0.96, 0.91))
area((240, 160, 360), 1620000, 120, 345, (0.81, 0.90, 1))
area((185, -388, 25), 374000, 158, 285, (0.9, 0.95, 1))
bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, -8.01))
bpy.context.object.data.materials.append(ground)


def edge(o, value):
    b = o.modifiers.new("Micro bevel", "BEVEL")
    b.width = value
    b.segments = 3
    b.angle_limit = 0.52
    b.harden_normals = True
    o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")


def screw(n, bb):
    # A recessed 2 mm hex, a 90 degree cone or a rounded button, in mm.
    a, b = bb
    if n[3] == "F":
        normal = Vector((0, -1, 0))
    elif n[3] == "R":
        normal = Vector((0, 1, 0))
    else:
        normal = Vector((-1, 0, 0))
    axis = 0 if normal.x else 1
    center = (a + b) * 0.5
    center[axis] = a[axis] if normal[axis] < 0 else b[axis]
    shaft = (b - a)[axis]
    local_u = Vector((0, 0, 1))
    local_v = normal.cross(local_u)
    if n[3] == "F":
        profile = [(1.5, shaft), (1.5, 1.675), (3.175, 0.0), (3.1, -0.025)]
    else:
        profile = [
            (1.5, shaft),
            (1.5, 1.65),
            (2.85, 1.65),
            (2.85, 1.38),
            (2.80, 1.21),
            (2.66, 0.98),
            (2.43, 0.67),
            (2.13, 0.39),
            (1.8, 0.15),
            (1.52, 0.0),
        ]
    profile += [(1.10, 0), (1.014, 0.10), (1.014, 1.16)]
    points, faces = [], []
    count = 72
    phase = (sum(map(ord, n)) * 0.37) % (math.pi / 3)
    for i, (radius, dep) in enumerate(profile):
        for j in range(count):
            theta = 2 * math.pi * j / count
            r = radius
            if i >= len(profile) - 3:
                r /= math.cos((theta % (math.pi / 3)) - math.pi / 6)
            ray = math.cos(theta + phase) * local_u + math.sin(theta + phase) * local_v
            points.append(center + ray * r - normal * dep)
        if i:
            for j in range(count):
                lo = (i - 1) * count
                l, r = lo + j, lo + (j + 1) % count
                faces.append((l, r, r + count, l + count))
    faces += [tuple(reversed(range(count))), tuple(range(len(points) - count, len(points)))]
    mesh = bpy.data.meshes.new(n)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(n, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(black)
    mesh.materials.append(recess)
    mesh.polygons[-1].material_index = 1
    edge(obj, 0.031)
    return obj


items = [p for p in sorted(folder.glob("*.stl")) if not p.stem.startswith(("Free_", "Open_", "Dummy"))]
assert len(items) == 38
for file in items:
    name = file.stem
    bpy.ops.wm.stl_import(filepath=str(file))
    left = bpy.context.object
    if name.startswith("M3_"):
        bounds = tuple(Vector(left.bound_box[ix]) for ix in (0, 6))
        bpy.data.objects.remove(left, do_unlink=True)
        left = screw(name, bounds)
    else:
        left.data.materials.append(brass if name.startswith("Core_") else petg)
        edge(left, 0.11)
    right = left.copy()
    bpy.context.collection.objects.link(right)
    if name.startswith("M3_"):
        right.material_slots[0].link = "OBJECT"
        right.material_slots[0].material = inox
        assert left.material_slots[0].material is black
    left.location -= horiz * 60.0
    right.location += horiz * 60.0

bpy.ops.render.render(write_still=True)
