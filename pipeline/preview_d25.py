"""D25 check: Eevee close-ups of lake-zone shop rows (city.glb only) -> data/preview/d25_shops.png (+ d25_shops2.png).
Run: blender -b -t 3 --python pipeline/preview_d25.py"""
import math, os, pickle, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import preview as PV
import preview_near as PN

PV.ASSETS = PV.ASSETS


def main():
    os.makedirs(PV.OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.55, 0.7, 0.9, 1); bg.inputs["Strength"].default_value = 1.0
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 4.0; sun.rotation_euler = (math.radians(55), 0, math.radians(-35)); sun.data.angle = 0.02
    P = pickle.load(open(os.path.join(PV.ROOT, "data", "work", "prep.pkl"), "rb"))
    det = [b for b in P["buildings"] if b["detail"] and b["levels"] in (3, 4, 5)]
    best = None
    for b in det:
        near = sum(1 for o in det if o is not b and math.hypot(o["c"][0] - b["c"][0], o["c"][1] - b["c"][1]) < 18)
        for i in b["detail"]:
            a, c = b["ring"][i], b["ring"][(i + 1) % len(b["ring"])]
            L = math.hypot(c[0] - a[0], c[1] - a[1])
            if 5 <= L <= 14 and (best is None or near > best[0]):
                best = (near, b, i)
    _, b, i = best
    a, c = b["ring"][i], b["ring"][(i + 1) % len(b["ring"])]
    L = math.hypot(c[0] - a[0], c[1] - a[1]); n = ((c[1] - a[1]) / L, -(c[0] - a[0]) / L); t = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
    M = PN.mats()
    M["bfacade"] = PN.vc_mat("bfacade", rough=0.9)
    at = bpy.data.materials.new("P_atlas"); at.use_nodes = True; at.blend_method = "HASHED"; at.use_backface_culling = False
    nt = at.node_tree; tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(PV.ROOT, "data", "work", "tex", "detail_atlas.png"))
    tx.interpolation = "Linear"; va = nt.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Color"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mx.inputs[6]); nt.links.new(va.outputs["Color"], mx.inputs[7])
    bs = nt.nodes["Principled BSDF"]; nt.links.new(mx.outputs[2], bs.inputs["Base Color"]); nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"]); bs.inputs["Roughness"].default_value = 0.7
    M["atlas"] = at
    cx, cy = int(mid[0] // 100), int(mid[1] // 100)
    for ix in range(cx - 1, cx + 2):
        for iz in range(-cy - 2, -cy + 3):
            for pre, suf in (("Bldg", ""), ("Detail", "_NoCol"), ("Ground", "")):
                p = os.path.join(PV.ROOT, "data", "work", "cells", "%s_%d_%d%s.npz" % (pre, ix, iz, suf))
                if os.path.exists(p):
                    ob = PN.soup_obj("%s_%d_%d" % (pre, ix, iz), [p], M)
                    if ob:
                        sc.collection.objects.link(ob)
    print("[d25] building", b["id"], "at", [round(v) for v in mid], flush=True)
    PV.render("d25_shops.png", (mid[0] + n[0] * 9 - t[0] * 3, mid[1] + n[1] * 9 - t[1] * 3, 2.6), (mid[0] + t[0] * 4, mid[1] + t[1] * 4, 3.2), lens=26)
    PV.render("d25_shops2.png", (mid[0] + n[0] * 3.5 + t[0] * 2, mid[1] + n[1] * 3.5 + t[1] * 2, 2.2), (mid[0] + t[0] * 4, mid[1] + t[1] * 4, 3.0), lens=24)


main()
