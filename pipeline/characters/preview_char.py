"""Eevee check images of a character glb (re-imported, so it also verifies the file).
Run: sh pipeline/characters/preview.sh chimlac hac co   -> data/preview/char_<id>_<Action><frame>_<side|front|top>.png"""
import math, os, sys
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "landmarks"))
import bl_common as C

ROOT = C.ROOT
PREV = os.path.join(ROOT, "data", "preview")
ids = [a for a in sys.argv[sys.argv.index("--") + 1:] if not a.startswith("--")]
C.lower_priority()
POSES = [("Idle", 0, "side"), ("Idle", 0, "front"), ("Idle", 0, "top"), ("Idle", 0, "back"), ("Walk", None, "side"), ("Flap", None, "side"), ("Flap", None, "front"), ("Glide", 0, "side"), ("Glide", 0, "front"), ("Glide", 0, "top"), ("Land", 9, "side")]
DUR = {"Walk": 0.5, "Flap": 0.5}   # fraction of the clip for the "mid" frame


def engine(sc):
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            sc.render.engine = e
            return e
        except TypeError:
            continue


def run(cid):
    C.reset_scene()
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "web", "assets", "pigeon.glb" if cid == "bocau" else "characters/%s.glb" % cid))
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.62, 0.72, 0.85, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 3.5
    so = bpy.data.objects.new("Sun", sun); so.rotation_euler = (math.radians(55), 0, math.radians(35)); sc.collection.objects.link(so)
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    gm = bpy.data.materials.new("G"); gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.34, 0.22, 1)
    bpy.context.object.data.materials.append(gm)
    sc.view_settings.view_transform = "AgX"
    print("ENGINE", engine(sc))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    mesh = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Plane"][0]
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50
    for name, fr, view in POSES:
        act = bpy.data.actions.get(name)
        if not act:
            print("MISSING", name); continue
        arm.animation_data_create()
        arm.animation_data.action = act
        if hasattr(arm.animation_data, "action_slot") and act.slots:
            arm.animation_data.action_slot = act.slots[0]
        if fr is None:
            fr = int(act.frame_range[0] + (act.frame_range[1] - act.frame_range[0]) * DUR[name])
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        bb = [mesh.evaluated_get(dg).matrix_world @ Vector(c) for c in mesh.evaluated_get(dg).bound_box]
        lo = Vector((min(b.x for b in bb), min(b.y for b in bb), min(b.z for b in bb)))
        hi = Vector((max(b.x for b in bb), max(b.y for b in bb), max(b.z for b in bb)))
        mid = (lo + hi) / 2
        size = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
        dist = size * 2.1
        off = {"side": (dist, 0, 0), "front": (0, dist, 0.1 * size), "back": (0, -dist, 0.1 * size), "top": (0.001, -0.01, dist)}[view]
        cam.location = mid + Vector(off)
        cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 900, 600
        sc.render.filepath = os.path.join(PREV, "char_%s_%s%d_%s.png" % (cid, name, fr, view))
        sc.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", sc.render.filepath, "bbox", tuple(round(x, 2) for x in (hi - lo)))


for cid in ids:
    run(cid)
