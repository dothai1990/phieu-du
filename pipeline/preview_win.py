"""Eevee previews of the real window units (near_detail) on an Old Quarter facade, camera ~8 m from the wall, level, looking at it.
Run: blender -b -t 3 --python pipeline/preview_win.py  -> data/preview/c_near_*.png. Atlas texture on M_facadeAtlas; walls plain (no painted windows)."""
import math, os, sys
import numpy as np
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import preview_near as PN
import citygen as C

CELLS, OUT, ROOT = PN.CELLS, PN.OUT, PN.ROOT


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    ai = C.MI["facadeAtlas"]
    best, bt = None, 0
    for f in os.listdir(CELLS):
        if f.startswith("Near_") and f.endswith("_NoCol.npz") and ".tmp" not in f:
            ix, iz = [int(v) for v in f[5:-10].split("_")]
            if -iz * 100 > 300 and abs(ix * 100 + 50) < 330:
                n = int((np.load(os.path.join(CELLS, f))["mat"] == ai).sum())
                if n > bt:
                    best, bt = (ix, iz), n
    ix, iz = best
    M = PN.mats()
    M["bfacade"] = PN.vc_mat("bfacade", rough=0.9)
    at = bpy.data.materials.new("P_atlas"); at.use_nodes = True
    t = at.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(ROOT, "web", "assets", "facade_atlas", "albedo_2k.jpg"))
    at.node_tree.links.new(t.outputs["Color"], at.node_tree.nodes["Principled BSDF"].inputs["Base Color"]); at.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.5
    M["facadeAtlas"] = at
    for c in [(ix + i, iz + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
        for pre in ("Bldg", "Ground"):
            p = os.path.join(CELLS, "%s_%d_%d.npz" % (pre, *c))
            if os.path.exists(p):
                ob = PN.soup_obj("%s_%d_%d" % (pre, *c), [p], M)
                if ob:
                    sc.collection.objects.link(ob)
        p = os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % c)
        if os.path.exists(p):
            sc.collection.objects.link(PN.soup_obj("Near_%d_%d" % c, [p], M))
    z = np.load(os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % (ix, iz)))
    pos = z["pos"].reshape(-1, 3, 3); mat = z["mat"]
    q = pos[mat == ai]
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    c = q.mean(axis=1)
    hz = (np.abs(n[:, 2]) < 0.1) & (c[:, 2] > 5) & (c[:, 2] < 9)
    # wall with the most windows nearby: score by count of window quads within 6 m along the same normal direction
    best_i, bs = 0, -1
    idx = np.nonzero(hz)[0]
    for i in idx[:: max(1, len(idx) // 400)]:
        d = np.linalg.norm(c[idx] - c[i], axis=1)
        s = int(((d < 8) & ((n[idx] @ n[i]) > 0.95)).sum())
        if s > bs:
            best_i, bs = i, s
    tgt = Vector(c[best_i]); nn = Vector(n[best_i])
    print("[win-preview] cell", best, "window quads", bt, "focus", tuple(tgt), "normal", tuple(nn), "neighbours", bs)
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.6, 0.72, 0.9, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.data.angle = 0.03
    sun.rotation_euler = (nn.to_track_quat("-Z", "Y").to_euler()[0], 0, 0)
    sun.rotation_euler = (math.radians(55), 0, math.atan2(nn.y, nn.x) + math.pi / 2 + math.radians(35) - math.pi / 2)
    for name, ang, dist, lens in (("c_near_front.png", 0.0, 8.0, 28), ("c_near_oblique.png", 0.6, 8.0, 28)):
        a = math.atan2(nn.y, nn.x) + ang
        cam = Vector((tgt.x + math.cos(a) * dist, tgt.y + math.sin(a) * dist, 5.0))
        PN.render(name, cam, (tgt.x, tgt.y, tgt.z - 0.3), lens=lens)


main()
