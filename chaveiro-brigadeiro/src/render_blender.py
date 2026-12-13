"""
Blender (4.0) headless renderer for the brigadeiro keychain.

Usage:
  blender -b -P render_blender.py -- manifest.json

manifest = {
  "parts": [{"name":..., "npz":..., "color":[r,g,b] (sRGB 0-1), "kind":"massa|granulado|forminha|pla"}],
  "views": [{"az":..., "el":..., "out":"file.png", "lens":90, "fill":0.85,
             "flip": false (true: cut face up), "target":[x,y,z] (optional)}],
  "res": [w, h], "samples": 64, "transparent": true
}
Geometry is in millimetres, Z up, cut face at z = 0 (on the floor).
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
man = json.load(open(argv[0]))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
cy = scene.cycles
cy.device = "CPU"
cy.samples = int(man.get("samples", 64))
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.015
_has_oidn = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
cy.use_denoising = _has_oidn
if _has_oidn:
    cy.denoiser = "OPENIMAGEDENOISE"
cy.filter_width = 1.5
cy.sample_clamp_indirect = 3.0
cy.max_bounces = 6
cy.glossy_bounces = 4
cy.caustics_reflective = False
cy.caustics_refractive = False
scene.render.resolution_x, scene.render.resolution_y = man.get("res", [1200, 1200])
scene.render.resolution_percentage = 100
TRANSPARENT = bool(man.get("transparent", True))
scene.render.film_transparent = TRANSPARENT
vts = [v.identifier for v in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items]
scene.view_settings.view_transform = "AgX" if "AgX" in vts else ("Filmic" if "Filmic" in vts else "Standard")
try:
    scene.view_settings.look = "AgX - Medium High Contrast" if scene.view_settings.view_transform == "AgX" else "None"
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA" if TRANSPARENT else "RGB"


def lin(c):
    c = np.asarray(c, float)
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def principled(name, color, metallic=0.0, rough=0.5, spec=0.5, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = tuple(lin(color)) + (1.0,)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    for key in ("Specular IOR Level", "Specular"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = spec
            break
    if coat and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.25
    return m


def add_grain(m, scale, strength, distance=0.05):
    """Fine bump (fudge grain, paper fibre)."""
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def material_for(part):
    col, kind = part["color"], part.get("kind", "pla")
    if kind == "massa":
        return add_grain(principled("massa", col, 0.0, 0.42, 0.45, coat=0.15), 9.0, 0.25)
    if kind == "granulado":
        return add_grain(principled("granulado", col, 0.0, 0.33, 0.5, coat=0.25), 14.0, 0.15)
    if kind == "forminha":
        return add_grain(principled("forminha", col, 0.85, 0.30, 0.5), 5.0, 0.08)
    if kind == "ring":
        return principled("ring", col, 1.0, 0.22)
    return add_grain(principled("pla", col, 0.0, 0.48, 0.5), 30.0, 0.05)


objs = []
for part in man["parts"]:
    d = np.load(part["npz"])
    V = d["v"].astype(np.float32)
    F = d["f"].astype(np.int32)
    me = bpy.data.meshes.new(part["name"])
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(F), 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate(verbose=False)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    if hasattr(me, "use_auto_smooth"):
        me.use_auto_smooth = True
        me.auto_smooth_angle = math.radians(float(man.get("smooth_angle", 35)))
    ob = bpy.data.objects.new(part["name"], me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(material_for(part))
    objs.append(ob)

root = bpy.data.objects.new("root", None)
scene.collection.objects.link(root)
for ob in objs:
    ob.parent = root


def bbox():
    bpy.context.view_layer.update()
    mins = np.array([1e9, 1e9, 1e9])
    maxs = -mins
    for ob in objs:
        for c in ob.bound_box:
            p = ob.matrix_world @ Vector(c)
            mins = np.minimum(mins, p)
            maxs = np.maximum(maxs, p)
    return mins, maxs


def set_flip(flip):
    if flip:   # 180 deg about y: cut face up, resting on its lowest point
        root.matrix_world = Matrix.Rotation(math.pi, 4, "Y")
        mins, _ = bbox()
        root.matrix_world = Matrix.Translation((0, 0, -mins[2])) @ Matrix.Rotation(math.pi, 4, "Y")
    else:
        root.matrix_world = Matrix.Identity(4)
    return bbox()


mins, maxs = set_flip(False)
size = float(np.linalg.norm(maxs - mins))

# floor (shadow catcher) and a warm studio world
bpy.ops.mesh.primitive_plane_add(size=size * 30, location=(0, 0, -0.002))
floor = bpy.context.active_object
floor.data.materials.append(principled("floor", (0.85, 0.80, 0.74), 0.0, 0.7, 0.3))
if TRANSPARENT:
    floor.is_shadow_catcher = True

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.62, 0.58, 0.54, 1.0)
bg.inputs["Strength"].default_value = 0.35


def area_light(name, loc, power, size_, color=(1, 1, 1), target=(0, 0, 0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = power
    ld.size = size_
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return lo


S = size
c0 = (mins + maxs) / 2
pw = (S ** 2) * 3.2
area_light("key", c0 + np.array([-0.9, -1.1, 1.4]) * S, pw * 1.7, S * 0.9, (1.0, 0.94, 0.86), c0)
area_light("fill", c0 + np.array([1.3, -0.6, 0.7]) * S, pw * 0.55, S * 1.3, (0.88, 0.92, 1.0), c0)
area_light("rim", c0 + np.array([0.5, 1.4, 1.0]) * S, pw * 1.2, S * 0.6, (1.0, 0.98, 0.95), c0)
area_light("top", c0 + np.array([0.0, 0.0, 1.9]) * S, pw * 0.45, S * 1.2, (1, 1, 1), c0)

cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def place_camera(az, el, lens, fill, center, target=None):
    cam_data.lens = lens
    cam_data.sensor_width = 36
    tgt = Vector(center if target is None else target)
    w, h = scene.render.resolution_x, scene.render.resolution_y
    fov_h = 2 * math.atan(18 / lens)
    fov_v = 2 * math.atan(math.tan(fov_h / 2) * h / w)
    r = size * 0.5
    dist = r / math.sin(min(fov_h, fov_v) / 2) * fill
    a, e = math.radians(az), math.radians(el)
    dvec = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = tgt + dvec * dist
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_start = dist * 0.05
    cam_data.clip_end = dist * 20


for v in man["views"]:
    mins, maxs = set_flip(bool(v.get("flip", False)))
    center = (mins + maxs) / 2
    place_camera(v["az"], v["el"], v.get("lens", 90), v.get("fill", 0.85), center, v.get("target"))
    scene.render.filepath = v["out"]
    bpy.ops.render.render(write_still=True)
    print("[blender] wrote", v["out"], flush=True)
