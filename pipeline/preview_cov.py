"""(coverage previews) data/preview/cov_french.png (ochre French front) + cov_alley.png (side wall facing an alley) from targets in data/work/cov_targets.json, written by tools/cov_targets (see README).
base: Eevee previews of the TRUE 3D window units (near_detail) -> data/preview/w3d_front.png (6-8 m from a facade, window height, level),
w3d_oblique.png (45 deg street view, camera 4 m high), w3d_close.png + w3d_gallery.png (units built directly on a plain wall: French closed / ajar / open, tube
with grille / shutters, mid detail). Run: blender -b -t 3 --python pipeline/preview_win.py. Atlas = albedo_delit_2k.jpg x vertex colour on M_facadeAtlas; walls plain."""
import math, os, sys
import numpy as np
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import preview_near as PN
import citygen as C

CELLS, OUT, ROOT = PN.CELLS, PN.OUT, PN.ROOT


def main():
    import json, groundgen as G
    os.makedirs(OUT, exist_ok=True)
    T = json.load(open(os.path.join(ROOT, "data", "work", "cov_targets.json")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    M = PN.mats()
    M["bfacade"] = PN.vc_mat("bfacade", rough=0.9)
    at = bpy.data.materials.new("P_atlas"); at.use_nodes = True
    t = at.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(ROOT, "web", "assets", "facade_atlas", "albedo_delit_2k.jpg"))
    nt = at.node_tree; va = nt.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Color"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
    nt.links.new(t.outputs["Color"], mx.inputs[6]); nt.links.new(va.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"]); nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    M["facadeAtlas"] = at
    fr = sorted([r for r in T["fr"] if r["n"] >= 6], key=lambda r: r["H"])[0]
    al = sorted([r for r in T["al"] if r["n"] >= 6 and 8 <= r["L"] <= 16 and r["typ"] in (0, 2)], key=lambda r: r["H"])[0]
    cells = set()
    for r in (fr, al):
        c = G.cell_of(*r["mid"])
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                cells.add((c[0] + i, c[1] + j))
    for c in cells:
        for pre in ("Bldg", "Ground"):
            p = os.path.join(CELLS, "%s_%d_%d.npz" % (pre, *c))
            if os.path.exists(p):
                ob = PN.soup_obj("%s_%d_%d" % (pre, *c), [p], M)
                if ob:
                    sc.collection.objects.link(ob)
        p = os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % c)
        if os.path.exists(p):
            sc.collection.objects.link(PN.soup_obj("Near_%d_%d" % c, [p], M))
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.6, 0.72, 0.9, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.data.angle = 0.03; sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    for name, r, dist, camz, lens, tz in (("cov_french.png", fr, 8.0, 3.0, 28, 5.0), ("cov_alley.png", al, 7.0, 2.5, 24, 4.5)):
        n = r["nrm"]; m = r["mid"]
        a = math.atan2(n[1], n[0]) + (math.radians(25) if name == "cov_french.png" else math.radians(35))
        print("[cov]", name, r)
        PN.render(name, Vector((m[0] + math.cos(a) * dist, m[1] + math.sin(a) * dist, camz)), (m[0], m[1], tz), lens=lens)


main()
