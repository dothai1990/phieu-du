"""Stand-alone Eevee preview of Cau The Huc + both gates (builds only these pieces, no glb export) for photo comparisons.

Run: sh pipeline/landmarks/blend.sh pipeline/landmarks/thehuc_preview.py [view ...]
Output: data/preview/thehuc_v_<view>.png (cameras are given in bridge-local metres: x shore->island, y left, z up)."""
import json, math, os, random, sys
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C
from bl_common import Builder, geo
import thehuc

ROOT = C.ROOT
PREV = os.path.join(ROOT, "data", "preview")
OSM = json.load(open(os.path.join(ROOT, "data", "raw", "landmarks", "osm.json"), encoding="utf-8"))
EL = {(e["type"], e["id"]): e for e in OSM["elements"]}
tag = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TAG = os.environ.get("HUC_TAG", "")


def way_pts(i):
    g = [geo.to_blender(p["lat"], p["lon"])[:2] for p in EL[("way", i)]["geometry"]]
    return g[:-1] if g[0] == g[-1] else g


C.lower_priority()
C.reset_scene()
S = C.std_mats()
(ax, ay), (bx, by) = way_pts(9566542)
mx, my = (ax + bx) / 2, (ay + by) / 2
yaw = math.atan2(by - ay, bx - ax)
Lb = math.hypot(bx - ax, by - ay)
Bb = Builder("CauTheHuc", (mx, my, 0), yaw)
thehuc.build_bridge(Bb, S, Lb)
Bd = Builder("DenNgocSon", (-13, 213, 0))
# island ground (OSM outline) so the gate sits on something
ring = [Bd.w2l(*p) for p in way_pts(39168425)]
Bd.prism(S["grass"], C.ccw(ring), -1.0, 0.30, bottom=False)
thehuc.dac_nguyet_lau(Bd, S, yaw, (bx, by), 0.36)
Bt = Builder("ThapBut", (92.3, 202.4, 0))
thehuc.dai_nghien(Bt, S, yaw, (ax, ay), random.Random(4))
# shore ground: a big slab on the shore side of the bridge axis
Bs = Builder("Shore", (mx, my, 0), yaw)
Bs.box(S["paving"], (-Lb / 2 - 30, 0, -0.5), (60, 26, 1.0))
for B in (Bb, Bd, Bt, Bs):
    B.finish()

sc = bpy.context.scene
w = bpy.data.worlds.new("W")
sc.world = w
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(45)
sky.sun_rotation = math.radians(200)
w.node_tree.links.new(sky.outputs["Color"], w.node_tree.nodes["Background"].inputs["Color"])
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 3.2
so = bpy.data.objects.new("Sun", sun)
so.rotation_euler = (math.radians(48), 0, math.radians(35))
sc.collection.objects.link(so)
bpy.ops.mesh.primitive_plane_add(size=800, location=(mx, my, -0.6))
wt = bpy.context.object
m = bpy.data.materials.new("PW")
m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.06, 0.13, 0.07, 1)
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.55
wt.data.materials.append(m)
for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = e
        break
    except TypeError:
        pass
sc.view_settings.view_transform = "Khronos PBR Neutral"
try:
    sc.eevee.taa_render_samples = 24
except Exception:
    pass

BR = Matrix.Translation((mx, my, 0)) @ Matrix.Rotation(yaw, 4, "Z")
zd = lambda x: thehuc.zd(x, Lb)
H = Lb / 2
# name: (camera local, target local, lens, res)
V = {
    "side": ((8, -34, 2.6), (8, 0, 2.0), 70, (1280, 720)),
    "sideclose": ((4, -15, 1.8), (4, 0, 1.2), 70, (1280, 720)),
    "whole": ((0, -45, 3.0), (0, 0, 1.2), 50, (1280, 720)),
    "deck": ((-H + 5, 0, zd(-H + 5) + 1.6), (H, 0, zd(H) + 1.9), 32, (1280, 853)),
    "deckrail": ((-H + 12, 0.7, zd(-H + 12) + 1.5), (-H + 20, 1.4, zd(-H + 20) + 0.9), 40, (1280, 853)),
    "gate": ((H - 4.5, 0, 1.8), (H + 2.8, 0, 3.5), 28, (1280, 960)),
    "gatefront": ((H - 3.6, 0.2, 1.7), (H + 2.8, 0, 3.3), 26, (1280, 960)),
    "end": ((-H + 4, -26, 2.2), (-H - 4.5, 0, 2.2), 32, (1280, 853)),
    "shoredeck": ((H - 6, 0, zd(H - 6) + 1.7), (-H - 3, 0, 1.4), 30, (1280, 853)),
    "textclose": ((-H + 2.4, -0.2, zd(-H + 2.4) + 1.25), (-H + 2.4, 1.3, zd(-H + 2.4) + 0.65), 40, (1280, 853)),   # ~1.5 m from the rail panel text
    "plaqueclose": ((H + 0.7, 1.72, 1.9), (H + 2.2, 1.72, 1.6), 40, (1280, 960)),                                # gate plaque / couplets
    "under": ((-6, -12, -0.3), (0, 0, 0.8), 28, (1280, 720)),
}
which = tag or list(V)
for name in which:
    cp, tg, lens, res = V[name]
    cam = bpy.data.objects.get("Cam") or bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.05, 600
    cw, tw = BR @ Vector(cp), BR @ Vector(tg)
    cam.location = cw
    cam.rotation_euler = (tw - cw).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(PREV, "thehuc_v_%s%s.png" % (name, TAG))
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath)
tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print("TRIS", tris, {B.name: None for B in (Bb, Bd, Bt)})
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.startswith(("CauTheHuc", "DenNgocSon", "ThapBut")):
        pass
