"""Render check images from the exported glb (re-import in a clean scene = also verifies the file).

Run: blender -b -t 5 --python pipeline/landmarks/preview.py -- landmarks|pigeon
Output: data/preview/landmarks_<name>_<view>.png / pigeon_<view>.png
"""
import math, os, sys
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C

ROOT = C.ROOT
PREV = os.path.join(ROOT, "data", "preview")
which = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "landmarks"
C.lower_priority()
C.reset_scene()
sc = bpy.context.scene


def setup_world(ground=True, size=2000):
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(200)
    nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(2)
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(so)
    if ground:
        for z, col, name in ((0.0, (0.30, 0.30, 0.28, 1), "Ground"), (-0.6, (0.12, 0.2, 0.22, 1), "Water")):
            bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
            o = bpy.context.object
            o.name = "Preview" + name
            m = bpy.data.materials.new(name)
            m.diffuse_color = col
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = col
            o.data.materials.append(m)
        # Ground only where there is land (water plane covers the lake): cut a hole by hiding ground under the lake bbox
        bpy.data.objects["PreviewGround"].hide_render = True


def render(path, cam_pos, target, lens=35, res=(1280, 720)):
    cam = bpy.data.objects.get("Cam")
    if not cam:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.05, 3000
    cam.location = cam_pos
    cam.rotation_euler = (Vector(target) - Vector(cam_pos)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path)


def engine():
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            sc.render.engine = e
            return e
        except TypeError:
            continue


def setup_view():
    sc.view_settings.view_transform = "AgX"
    print("ENGINE", engine())
    try:
        sc.eevee.taa_render_samples = 16
    except Exception:
        pass


if which == "landmarks":
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "web", "assets", "landmarks.glb"))
    setup_world()
    setup_view()
    roots = {o.name: o.location.copy() for o in bpy.data.objects if o.parent is None and o.type == "EMPTY"}
    print("ROOTS", roots)
    V = {
        "ThapRua": {"3q": ((16, -17, 8), (0, 0, 4.2), 40), "east": ((22, 0, 4), (0, 0, 4), 40), "top": ((0.1, -3, 35), (0, 0, 3), 45),
                    "close": ((5.5, -6.5, 3.2), (0, 0, 4.2), 35), "bird": ((3.2, -3.8, 1.2), (0, 0, 2.5), 28)},
        "CauTheHuc": {"side": ((0, -34, 7), (0, 0, 1.2), 50), "deck": ((-21, 0, 2.2), (0, 0, 1.6), 30), "close": ((-6, -5.5, 3.2), (0, 0, 1.4), 30), "top": ((0, -3, 60), (0, 0, 0), 50)},
        "DenNgocSon": {"3q": ((25, -30, 18), (-4, 0, 3), 45), "gate": ((24, 21, 6.5), (0, 0, 3), 28), "temple": ((13, -20, 6.0), (-2, 0, 3.5), 30), "top": ((-4, -2, 90), (-4, 0, 0), 45), "pavilion": ((15, -17, 5), (-1, -27, 4), 30)},
        "ThapBut": {"3q": ((-16, -18, 8), (0, 0, 5), 40), "gate": ((-52, 17.5, 3.0), (-37.4, 13.4, 2.2), 30), "close": ((-5.5, -6, 3), (0, 0, 6), 35)},
    }
    for name, views in V.items():
        r = roots[name]
        for v, (cp, tg, lens) in views.items():
            render(os.path.join(PREV, "landmarks_%s_%s.png" % (name, v)), r + Vector(cp), r + Vector(tg), lens)
else:
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pigeon", "preview_pigeon.py"), encoding="utf-8").read())
