"""Eevee previews of near-camera detail + rooftop props on an Old Quarter block -> data/preview/near_*.png.
Run: blender -b -t 3 --python pipeline/preview_near.py   (needs data/work/cells/*.npz, web/assets/{props.glb, roofprops.json}; no browser involved).
Walls/roofs use a crude node approximation of the web facade shader (windows = brick pattern) only so the real parts read in context.
"""
import json, math, os, sys
import numpy as np
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
CELLS = os.path.join(ROOT, "data", "work", "cells"); ASSETS = os.path.join(ROOT, "web", "assets"); OUT = os.path.join(ROOT, "data", "preview")
import citygen as C, ao as AO  # noqa: E402


def vc_mat(name, rough=0.7, metal=0.0, cull=True, window=None):
    m = bpy.data.materials.new("P_" + name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Color"
    src = at.outputs["Color"]
    if window:      # crude facade: dark glass bricks of bw x fh inside wall colour
        uv = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / window[0], 1 / window[1], 1)
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        # window rectangle inside each cell: separate XYZ of mapped coords
        sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
        fx = nt.nodes.new("ShaderNodeMath"); fx.operation = "FRACT"; nt.links.new(sep.outputs["X"], fx.inputs[0])
        fy = nt.nodes.new("ShaderNodeMath"); fy.operation = "FRACT"; nt.links.new(sep.outputs["Y"], fy.inputs[0])
        def band(node, lo, hi):
            a = nt.nodes.new("ShaderNodeMath"); a.operation = "GREATER_THAN"; nt.links.new(node.outputs[0], a.inputs[0]); a.inputs[1].default_value = lo
            c = nt.nodes.new("ShaderNodeMath"); c.operation = "LESS_THAN"; nt.links.new(node.outputs[0], c.inputs[0]); c.inputs[1].default_value = hi
            r = nt.nodes.new("ShaderNodeMath"); r.operation = "MULTIPLY"; nt.links.new(a.outputs[0], r.inputs[0]); nt.links.new(c.outputs[0], r.inputs[1]); return r
        bx, by = band(fx, 0.2, 0.8), band(fy, 0.32, 0.8)
        mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; nt.links.new(bx.outputs[0], mm.inputs[0]); nt.links.new(by.outputs[0], mm.inputs[1])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        nt.links.new(mm.outputs[0], mix.inputs[0]); nt.links.new(at.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (0.04, 0.05, 0.07, 1)
        src = mix.outputs[2]
    nt.links.new(src, b.inputs["Base Color"])
    m.use_backface_culling = cull
    return m


def mats():
    M = {}
    for a in C.MATS:
        if a in ("paint", "glass", "bfacade", "broof", "iron", "cloth", "wall_a", "wall_b", "wall_c", "wall_d", "wallwin_a", "wallwin_b", "wallbay", "roofcl",
                 "roof_flat", "roof_tile", "roof_tin", "atlas", "leaf", "bark", "shutter", "stone"):
            M[a] = vc_mat(a, rough=0.35 if a == "glass" else 0.8, metal=0.3 if a == "iron" else 0.0, cull=a not in ("iron", "cloth"),
                          window=(3.4, 3.4) if a == "bfacade" else None)
        else:
            c = {"asphalt": (0.05, 0.05, 0.055), "pavement": (0.3, 0.3, 0.28), "grass": (0.12, 0.2, 0.08), "water": (0.03, 0.08, 0.1)}.get(a, (0.4, 0.4, 0.4))
            m = bpy.data.materials.new("P_" + a); m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
            M[a] = m
    return M


def soup_obj(name, paths, M):
    zs = [np.load(p) for p in paths]
    pos, uv, col, mat = (np.concatenate([z[k] for z in zs]) for k in ("pos", "uv", "col", "mat"))
    if not len(mat):
        return None
    nf = len(mat)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.astype(np.float32).reshape(-1))
    me.loops.add(nf * 3); me.loops.foreach_set("vertex_index", np.arange(nf * 3, dtype=np.int32))
    me.polygons.add(nf); me.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    used = sorted(set(mat.tolist())); slot = {m: i for i, m in enumerate(used)}
    me.polygons.foreach_set("material_index", np.array([slot[m] for m in mat.tolist()], np.int32))
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", uv.astype(np.float32).reshape(-1))
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    rgba = np.empty((len(pos), 4), np.float32); c = col / 255.0
    rgba[:, :3] = np.where(c[:, :3] <= 0.04045, c[:, :3] / 12.92, ((c[:, :3] + 0.055) / 1.055) ** 2.4); rgba[:, 3] = 1
    ca.data.foreach_set("color", rgba.reshape(-1))
    for m in used:
        me.materials.append(M[C.MATS[m]])
    return bpy.data.objects.new(name, me)


def look(cam, target):
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()


def render(name, loc, tgt, lens=30):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("PrevCam")
    if not cam:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam")); sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.data.clip_end = 2000; cam.location = loc; look(cam, tgt); sc.camera = cam
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("[near-preview] wrote", sc.render.filepath, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    # pick the Old Quarter cell (y > 300) with the most near-detail triangles
    best, bt = None, 0
    for f in os.listdir(CELLS):
        if f.startswith("Near_") and f.endswith("_NoCol.npz") and ".tmp" not in f:
            ix, iz = [int(v) for v in f[5:-10].split("_")]
            if -iz * 100 > 300 and abs(ix * 100 + 50) < 330:
                n = len(np.load(os.path.join(CELLS, f))["mat"])
                if n > bt:
                    best, bt = (ix, iz), n
    ix, iz = best
    z = np.load(os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % (ix, iz)))["pos"]
    sel = z[(z[:, 2] > 4) & (z[:, 2] < 14)]
    C0 = sel.mean(axis=0) if len(sel) else z.mean(axis=0)
    print("[near-preview] cell", best, "tris", bt, "focus", C0)
    M = mats()
    cells = [(ix + i, iz + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for c in cells:
        for pre in ("Bldg", "Ground"):
            p = os.path.join(CELLS, "%s_%d_%d.npz" % (pre, *c))
            if os.path.exists(p):
                ps = [p] + ([os.path.join(CELLS, "Side_%d_%d.npz" % c)] if pre == "Ground" and os.path.exists(os.path.join(CELLS, "Side_%d_%d.npz" % c)) else [])
                ob = soup_obj("%s_%d_%d" % (pre, *c), ps, M)
                if ob:
                    sc.collection.objects.link(ob)
        p = os.path.join(CELLS, "Near_%d_%d_NoCol.npz" % c)
        if os.path.exists(p):
            sc.collection.objects.link(soup_obj("Near_%d_%d" % c, [p], M))
    # props: import library, instance the ones within 90 m of the focus
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, "props.glb"))
    src = {o.name.split(".")[0][5:]: o for o in bpy.data.objects if o.name.startswith("Prop_") and o.type == "MESH"}
    for o in src.values():
        o.hide_render = True; o.hide_viewport = True
    for pr in json.load(open(os.path.join(ASSETS, "roofprops.json")))["props"]:
        if math.hypot(pr["x"] - C0[0], -pr["z"] - C0[1]) < 90 and pr["t"] in src:
            o = bpy.data.objects.new("pp", src[pr["t"]].data); sc.collection.objects.link(o)
            o.location = (pr["x"], -pr["z"], pr["y"]); o.rotation_euler = (0, 0, pr["ry"]); o.scale = (pr["s"],) * 3
    # lighting + render settings
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.6, 0.72, 0.9, 1); bg.inputs["Strength"].default_value = 1.1
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-40)); sun.data.angle = 0.03
    # camera: free direction (longest empty run in the height raster) at 5.5 m
    hm = AO.load_hmap(os.path.join(ROOT, "data", "work", "hmap.npz"))
    def freerun(a):
        r = 0.0
        for s in np.arange(2.0, 34.0, 1.5):
            x, y = C0[0] + math.cos(a) * s, C0[1] + math.sin(a) * s
            if hm["h"][int((y - hm["y0"]) / AO.RES), int((x - hm["x0"]) / AO.RES)] > 2.5:
                break
            r = s
        return r
    angs = [k * math.pi / 8 for k in range(16)]
    a = max(angs, key=freerun); d = min(freerun(a) - 1, 15)
    cam = (C0[0] + math.cos(a) * d, C0[1] + math.sin(a) * d, 5.0)
    render("near_facade.png", cam, (C0[0], C0[1], 7.0), lens=24)
    cam2 = (C0[0] + math.cos(a) * (d + 16), C0[1] + math.sin(a) * (d + 16), 15.0)
    render("near_facade_oblique.png", cam2, (C0[0] - math.cos(a) * 10, C0[1] - math.sin(a) * 10, 9.0), lens=32)
    cam3 = (C0[0] + math.cos(a + 0.6) * 55, C0[1] + math.sin(a + 0.6) * 55, 38.0)
    render("near_roofs.png", cam3, (C0[0], C0[1], 14.0), lens=38)


if __name__ == "__main__":
    main()
