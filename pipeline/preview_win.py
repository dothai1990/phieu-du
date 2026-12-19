"""Eevee previews of the TRUE 3D window units (near_detail) -> data/preview/w3d_front.png (6-8 m from a facade, window height, level),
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
    t = at.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(ROOT, "web", "assets", "facade_atlas", "albedo_delit_2k.jpg"))
    nt = at.node_tree; va = nt.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Color"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
    nt.links.new(t.outputs["Color"], mx.inputs[6]); nt.links.new(va.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"]); nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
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
    hz = (np.abs(n[:, 2]) < 0.1) & (c[:, 2] > 3.5) & (c[:, 2] < 8)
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
    def shot(name, ang, dist, camz, lens=28, dz=0.0):
        a = math.atan2(nn.y, nn.x) + ang
        cam = Vector((tgt.x + math.cos(a) * dist, tgt.y + math.sin(a) * dist, camz if camz else tgt.z))
        PN.render(name, cam, (tgt.x, tgt.y, tgt.z + dz), lens=lens)
    shot("w3d_front.png", 0.0, 7.0, 0)
    shot("w3d_oblique.png", math.radians(45), 7.0, 4.0, dz=0.0)
    gallery(sc, M)


def gallery(sc, M):
    """Units built straight on a plain wall far from the city: French closed / ajar / open, tube + grille, tube + shutters, mid detail."""
    import random
    import winunit as WU
    from prim import Fr, wquad
    O = (6000.0, 0.0)
    f = Fr((O[0], O[1]), (O[0] + 16.0, O[1]))
    S = C.Soup()
    wquad(S, f, "bfacade", 0, 0, 16, 7.0, 0.0, (214, 196, 150))
    wquad(S, f, "bfacade", 0, 0, 16, 7.0, 0.0, (214, 196, 150), -1.0)
    rng = random.Random(5)
    wall = (214, 196, 150)
    row = [(1.6, "french", "green", "closed", 0), (4.3, "french", "green", "ajar", 0), (7.0, "french", "teal", "open", 0), (9.7, "french", "dark", "closed", 1),
           (12.2, "tube", "brown", "closed", 0), (14.6, "tube", "green", "ajar", 0)]
    for uc, st, pal, state, lod in row:
        if st == "french":
            WU.unit(S, f, uc, 0.7, 1.2, 2.4, st, 0.18, rng, wall, pal, state, lod, bay=2.7)
        else:
            WU.unit(S, f, uc, 0.9, 1.2, 1.7, st, 0.18, rng, wall, pal, state, lod, bay=2.4, shut_on=True)
    for uc, pat, rust in ((3.0, 0, False), (6.0, 1, True), (9.0, 2, False)):
        WU.unit(S, f, uc, 3.9, 1.2, 1.7, "tube", 0.18, rng, wall, "brown", "closed", 0, bay=2.7, shut_on=False, grill=(pat, rust))
    WU.unit(S, f, 12.0, 3.9, 1.2, 1.7, "tube", 0.18, rng, wall, "teal", "ajar", 0, bay=2.7, shut_on=False)
    WU.unit(S, f, 14.6, 4.0, 1.2, 1.7, "tube", 0.18, rng, wall, "green", "closed", 1, bay=2.7, shut_on=True)
    S.save(os.path.join(ROOT, "data", "work", "w3d_gallery.npz"))
    sc.collection.objects.link(PN.soup_obj("Gallery", [os.path.join(ROOT, "data", "work", "w3d_gallery.npz")], M))
    print("[w3d] gallery tris", S.n_tris())
    for lamp in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        pass
    PN.render("w3d_gallery.png", Vector((O[0] + 8.0, O[1] - 9.0, 3.0)), (O[0] + 8.0, O[1], 3.2), lens=24)
    PN.render("w3d_close.png", Vector((O[0] + 5.0, O[1] - 1.6, 1.7)), (O[0] + 4.3, O[1], 1.9), lens=30)
    PN.render("w3d_close_oblique.png", Vector((O[0] + 9.2, O[1] - 2.0, 1.6)), (O[0] + 7.0, O[1], 1.8), lens=30)


main()
