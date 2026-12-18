"""Render preview PNGs of the exported city.glb (+landmarks if present) with Eevee -> data/preview/. Run via build_city.py -- preview
or:  blender -b --python pipeline/build_city.py -- preview"""
import json, math, os, pickle, sys
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "web", "assets"); OUT = os.path.join(ROOT, "data", "preview")


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def render(name, loc, tgt, lens=28):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("PrevCam")
    if not cam:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam")); sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.data.clip_end = 3000; cam.location = loc; look(cam, tgt)
    sc.camera = cam
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("[preview] wrote", sc.render.filepath, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for f in ("city.glb", "landmarks.glb"):
        p = os.path.join(ASSETS, f)
        if os.path.exists(p):
            bpy.ops.import_scene.gltf(filepath=p)
    # trees: linked duplicates of the 3 models
    tm = os.path.join(ASSETS, "trees_models.glb")
    if os.path.exists(tm):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=tm)
        models = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        models.sort(key=lambda o: o.name)
        for o in models:
            o.hide_render = True
        trees = json.load(open(os.path.join(ASSETS, "trees.json")))["trees"]
        for t in trees:
            src = models[t.get("v", 0) % len(models)]
            o = bpy.data.objects.new("T", src.data); sc.collection.objects.link(o)
            s = t["h"] / 10.0
            o.location = (t["x"], -t["z"], t["y"]); o.scale = (s, s, s)
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    sc.view_settings.view_transform = "AgX" if "AgX" in [v.identifier for v in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.55, 0.7, 0.9, 1); bg.inputs["Strength"].default_value = 1.0
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 4.0; sun.rotation_euler = (math.radians(55), 0, math.radians(-35)); sun.data.angle = 0.02
    render("v2_overview.png", (520, -520, 300), (0, 0, 0), lens=30)
    # street-level (pigeon height ~6 m): best clusters of detail facades, at least 90 m apart
    P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
    det = [b for b in P["buildings"] if b["detail"]]
    cands = []
    for b in det:
        if b["levels"] not in (3, 4, 5, 6):
            continue
        near = sum(1 for o in det if o is not b and math.hypot(o["c"][0] - b["c"][0], o["c"][1] - b["c"][1]) < 18)
        for i in b["detail"]:
            a, c = b["ring"][i], b["ring"][(i + 1) % len(b["ring"])]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if 5 <= L <= 14:
                cands.append((near, b["id"], b, i))
    cands.sort(key=lambda t: -t[0])
    chosen = []
    for near, _, b, i in cands:
        if all(math.hypot(b["c"][0] - o["c"][0], b["c"][1] - o["c"][1]) > 90 for o in chosen):
            chosen.append(b); b["_i"] = i
        if len(chosen) == 3:
            break
    for k, b in enumerate(chosen):
        i = b["_i"]
        a, c = b["ring"][i], b["ring"][(i + 1) % len(b["ring"])]
        L = math.hypot(c[0] - a[0], c[1] - a[1]); n = ((c[1] - a[1]) / L, -(c[0] - a[0]) / L); t = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        print("[preview] street view", k + 1, "building", b["id"], "levels", b["levels"], "edge", round(L, 1), "at", [round(v) for v in mid], flush=True)
        if k == 0:   # facing the facade from across the street, 6 m up
            render("v2_street_1.png", (mid[0] + n[0] * 14, mid[1] + n[1] * 14, 6.0), (mid[0], mid[1], 8.0), lens=24)
        elif k == 1:  # oblique along the street
            render("v2_street_2.png", (mid[0] + n[0] * 8 - t[0] * 22, mid[1] + n[1] * 8 - t[1] * 22, 6.0), (mid[0] + t[0] * 12, mid[1] + t[1] * 12, 6.5), lens=22)
        else:        # close, ground-floor shops + wires
            render("v2_street_3.png", (mid[0] + n[0] * 7 - t[0] * 5, mid[1] + n[1] * 7 - t[1] * 5, 4.0), (mid[0] + t[0] * 3, mid[1] + t[1] * 3, 5.5), lens=22)
