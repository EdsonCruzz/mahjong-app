"""
Blender (4.0) headless renderer for the miniature.

Usage:
  blender -b -P render_blender.py -- manifest.json

manifest = {
  "parts": [{"name":..., "npz":..., "color":[r,g,b], "kind":"steel|gold|cloth|leather|stone|paint|resin"}],
  "views": [{"az":..., "el":..., "out":"file.png", "lens":85}],
  "res": [w, h], "samples": 64, "mode": "painted" | "resin", "turntable": {...} (optional),
  "transparent": false   (true: transparent film + shadow-catcher floor, for compositing)
}
Geometry is in millimetres; Z up; the miniature faces -Y.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
man = json.load(open(argv[0]))

# ---------------------------------------------------------------- reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = scene.cycles
prefs.device = "CPU"
prefs.samples = int(man.get("samples", 64))
prefs.use_adaptive_sampling = True
prefs.adaptive_threshold = 0.02
_has_oidn = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
prefs.use_denoising = _has_oidn
if _has_oidn:
    prefs.denoiser = "OPENIMAGEDENOISE"
prefs.filter_width = 1.5
prefs.sample_clamp_indirect = 3.0
prefs.max_bounces = 6
prefs.glossy_bounces = 4
prefs.transmission_bounces = 2
prefs.caustics_reflective = False
prefs.caustics_refractive = False
scene.render.resolution_x, scene.render.resolution_y = man.get("res", [1200, 1500])
scene.render.resolution_percentage = 100
TRANSPARENT = bool(man.get("transparent", False))
scene.render.film_transparent = TRANSPARENT
scene.view_settings.view_transform = "Filmic" if "Filmic" in [v.identifier for v in
    bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Standard"
try:
    scene.view_settings.look = "Medium High Contrast" if scene.view_settings.view_transform == "Filmic" else "None"
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA" if TRANSPARENT else "RGB"
scene.render.threads_mode = "AUTO"

mode = man.get("mode", "painted")


# ---------------------------------------------------------------- materials
def principled(name, color, metallic=0.0, rough=0.5, spec=0.5, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    c = list(color) + [1.0] if len(color) == 3 else list(color)
    bsdf.inputs["Base Color"].default_value = c
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    for key in ("Specular IOR Level", "Specular"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = spec
            break
    if coat and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if sheen:
        for key in ("Sheen Weight", "Sheen"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = sheen
                break
    return m


def add_ao(m, distance, floor):
    """Darken the base colour in creases (cloth folds, gaps between stones)."""
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    base = tuple(bsdf.inputs["Base Color"].default_value)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = distance
    ao.samples = 8
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = floor
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(ao.outputs["AO"], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[6].default_value = base
    nt.links.new(mr.outputs["Result"], mix.inputs[7])
    if "variation" in m.name:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.9
        noise.inputs["Detail"].default_value = 2.0
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = tuple(c * 0.78 for c in base[:3]) + (1.0,)
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[1].color = tuple(min(1.0, c * 1.12) for c in base[:3]) + (1.0,)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return m


def material_for(part):
    col = part["color"]
    kind = part.get("kind", "paint")
    if mode == "resin":
        return principled("resin_" + part["name"], (0.42, 0.43, 0.45), 0.0, 0.42, 0.5)
    if kind == "steel":
        return principled(part["name"], col, 1.0, 0.27)
    if kind == "gold":
        return principled(part["name"], col, 1.0, 0.24)
    if kind == "cloth":
        return add_ao(principled(part["name"], col, 0.0, 0.85, 0.3, sheen=0.6), 1.2, 0.45)
    if kind == "leather":
        return principled(part["name"], col, 0.0, 0.55, 0.4)
    if kind == "stone":
        return add_ao(principled(part["name"] + "_variation", col, 0.0, 0.9, 0.3), 0.8, 0.3)
    return principled(part["name"], col, 0.0, 0.45, 0.5)


# ---------------------------------------------------------------- geometry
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
        me.auto_smooth_angle = math.radians(float(man.get("smooth_angle", 40)))
    ob = bpy.data.objects.new(part["name"], me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(material_for(part))
    objs.append(ob)

# bounding box of everything
mins = np.array([1e9, 1e9, 1e9])
maxs = -mins
for ob in objs:
    for c in ob.bound_box:
        p = ob.matrix_world @ Vector(c)
        mins = np.minimum(mins, p)
        maxs = np.maximum(maxs, p)
center = (mins + maxs) / 2
size = float(np.linalg.norm(maxs - mins))

# ---------------------------------------------------------------- backdrop + world
bpy.ops.mesh.primitive_plane_add(size=size * 30, location=(center[0], center[1], mins[2] - 0.001))
floor = bpy.context.active_object
fm = principled("floor", (0.18, 0.18, 0.19), 0.0, 0.6, 0.3)
floor.data.materials.append(fm)
if TRANSPARENT:
    floor.is_shadow_catcher = True

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
nt = world.node_tree
bg = nt.nodes["Background"]
out_node = nt.nodes["World Output"]
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.35
ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.025, 1)
ramp.color_ramp.elements[1].position = 1.0
ramp.color_ramp.elements[1].color = (0.75, 0.78, 0.85, 1)
maprange = nt.nodes.new("ShaderNodeMapRange")
maprange.inputs["From Min"].default_value = -1.0
maprange.inputs["From Max"].default_value = 1.0
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(tc.outputs["Normal"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], maprange.inputs["Value"])
nt.links.new(maprange.outputs["Result"], ramp.inputs["Fac"])
env = nt.nodes.new("ShaderNodeBackground")
nt.links.new(ramp.outputs["Color"], env.inputs["Color"])
env.inputs["Strength"].default_value = 0.6
cam_bg = nt.nodes.new("ShaderNodeBackground")
cam_bg.inputs["Color"].default_value = (0.045, 0.048, 0.055, 1)
cam_bg.inputs["Strength"].default_value = 1.0
lp = nt.nodes.new("ShaderNodeLightPath")
mix = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
nt.links.new(env.outputs["Background"], mix.inputs[1])
nt.links.new(cam_bg.outputs["Background"], mix.inputs[2])
nt.links.new(mix.outputs["Shader"], out_node.inputs["Surface"])


def area_light(name, loc, power, size_, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = power
    ld.size = size_
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    direction = Vector(center) - Vector(loc)
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo


S = size
pw = (S ** 2) * 4.0
area_light("key", center + np.array([-0.9, -1.2, 1.3]) * S, pw * 1.6, S * 0.9, (1.0, 0.95, 0.88))
area_light("fill", center + np.array([1.3, -0.8, 0.5]) * S, pw * 0.55, S * 1.2, (0.85, 0.9, 1.0))
area_light("rim", center + np.array([0.6, 1.4, 1.1]) * S, pw * 1.3, S * 0.6, (1.0, 1.0, 1.0))
area_light("top", center + np.array([0.0, 0.0, 1.8]) * S, pw * 0.5, S * 1.0)

# ---------------------------------------------------------------- camera
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def place_camera(az, el, lens, fill=0.86, target=None):
    cam_data.lens = lens
    cam_data.sensor_width = 36
    tgt = Vector(center if target is None else target)
    # fit the bounding sphere into the frame
    w, h = scene.render.resolution_x, scene.render.resolution_y
    fov_h = 2 * math.atan(18 / lens)
    fov_v = 2 * math.atan(18 * h / w / lens) if w >= h else fov_h
    if h > w:
        fov_v = fov_h
        fov_h = 2 * math.atan(math.tan(fov_v / 2) * w / h)
    r = size * 0.5
    dist = r / math.sin(min(fov_h, fov_v) / 2) * fill
    a, e = math.radians(az), math.radians(el)
    # az=0 -> camera in front (-Y), positive az rotates toward +X
    dvec = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = tgt + dvec * dist
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_start = dist * 0.01
    cam_data.clip_end = dist * 100


for v in man["views"]:
    place_camera(v.get("az", 25), v.get("el", 15), v.get("lens", 85), v.get("fill", 0.86), v.get("target"))
    scene.render.filepath = v["out"]
    bpy.ops.render.render(write_still=True)
    print("rendered", v["out"], flush=True)

tt = man.get("turntable")
if tt:
    n = int(tt["frames"])
    for i in range(n):
        az = tt.get("az0", 0) + 360.0 * i / n
        place_camera(az, tt.get("el", 15), tt.get("lens", 85), tt.get("fill", 0.86), tt.get("target"))
        scene.render.filepath = tt["out"] % i
        bpy.ops.render.render(write_still=True)
    print("turntable done", flush=True)
