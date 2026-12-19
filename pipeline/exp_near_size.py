"""EXPERIMENT (size budget of near_detail.glb): export a subset of Near_*.npz with variants, print bytes per material.
blender -b -t 3 --python pipeline/exp_near_size.py -- <variant> [<variant>...]   (EXP_STEP=n picks every n-th cell, default 18)"""
import os, sys, json, struct, time, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, numpy as np
import citygen as C
ROOT = os.path.dirname(HERE); CELLS = os.path.join(ROOT, "data", "work", "cells")
OUT = os.environ.get("EXP_OUT", os.path.join(ROOT, "data", "work", "exp"))
os.makedirs(OUT, exist_ok=True)
STEP = int(os.environ.get("EXP_STEP", "18"))


def srgb_to_lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mk(name, pos, uv, col, mat, mats):
    key = np.concatenate([pos, uv, col.astype(np.float32)], axis=1)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    faces = inv.reshape(-1).reshape(-1, 3)
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    faces, mat = faces[ok], mat[ok]
    used = sorted(set(mat.tolist())); slot = {m: i for i, m in enumerate(used)}
    me = bpy.data.meshes.new(name); nv = len(uniq)
    me.vertices.add(nv); me.vertices.foreach_set("co", uniq[:, :3].astype(np.float32).reshape(-1))
    nf = len(faces); me.loops.add(nf * 3); me.loops.foreach_set("vertex_index", faces.reshape(-1).astype(np.int32))
    me.polygons.add(nf); me.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    if hasattr(me.polygons[0], "loop_total"):
        me.polygons.foreach_set("loop_total", np.full(nf, 3, np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("material_index", np.array([slot[m] for m in mat.tolist()], np.int32))
    me.polygons.foreach_set("use_smooth", np.zeros(nf, bool))
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", uniq[faces.reshape(-1), 3:5].astype(np.float32).reshape(-1))
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    rgba = np.empty((nv, 4), np.float32); rgba[:, :3] = srgb_to_lin(uniq[:, 5:8]); rgba[:, 3] = uniq[:, 8] / 255.0
    ca.data.foreach_set("color", rgba.reshape(-1))
    for m in used:
        me.materials.append(mats[C.MATS[m]])
    return bpy.data.objects.new(name, me)


def stat(path):
    d = open(path, "rb").read(); l = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + l])
    acc = j["accessors"]; names = [m["name"] for m in j["materials"]]
    tri, byt = collections.Counter(), collections.Counter()
    for m in j["meshes"]:
        for pr in m["primitives"]:
            n = names[pr["material"]]; tri[n] += acc[pr["indices"]]["count"] // 3
            byt[n] += j["bufferViews"][pr["extensions"]["KHR_draco_mesh_compression"]["bufferView"]]["byteLength"]
    return len(d), tri, byt


def run(variant, quant, tweak=None, **ek):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    for n in set(C.MATS):
        m = bpy.data.materials.new("M_" + n); m.use_nodes = True; mats[n] = m
    fs = [f for f in sorted(os.listdir(CELLS)) if f.startswith("Near_") and f.endswith("_NoCol.npz") and ".tmp" not in f][::STEP]
    if os.environ.get("EXP_CELLS"):
        fs = ["Near_%s_NoCol.npz" % c for c in os.environ["EXP_CELLS"].split(",")]
    objs = []
    for f in fs:
        z = np.load(os.path.join(CELLS, f))
        pos, uv, col, mat = z["pos"], z["uv"], z["col"], z["mat"]
        if tweak:
            pos, uv, col, mat = tweak(pos, uv, col, mat)
        ob = mk(f[:-4], pos, uv, col, mat, mats)
        bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    p = os.path.join(OUT, variant + ".glb")
    kw = dict(filepath=p, export_format="GLB", use_selection=True, export_apply=False, export_yup=True, export_materials="EXPORT",
              export_image_format="AUTO", export_cameras=False, export_lights=False, export_draco_mesh_compression_enable=True,
              export_draco_mesh_compression_level=10, export_draco_generic_quantization=14, export_vertex_color="ACTIVE",
              export_all_vertex_colors=True, export_attributes=True)
    for k, v in quant.items():
        kw["export_draco_%s_quantization" % k] = v
    kw.update(ek)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props})
    size, tri, byt = stat(p)
    print("[exp] %-14s size %8d tris %8d | " % (variant, size, sum(tri.values())) + " ".join("%s %d/%dk" % (k[2:], byt[k] // 1000, tri[k] // 1000) for k in tri), flush=True)


Q0 = dict(position=14, normal=8, texcoord=12, color=8)
ATLAS = C.MI["facadeAtlas"]


def uv_const(pos, uv, col, mat):
    uv = uv.copy(); uv[:] = 0.5; return pos, uv, col, mat


def col_const(pos, uv, col, mat):
    col = col.copy(); col[:] = 255; return pos, uv, col, mat


def uv_quad_center(pos, uv, col, mat):          # every 2 tris (a quad) get one uv = centre of its rect
    uv = uv.copy().reshape(-1, 6, 2); uv[:] = uv.mean(axis=1, keepdims=True); return pos, uv.reshape(-1, 2), col, mat


def col_snap(k):
    def f(pos, uv, col, mat):
        col = col.copy(); col[:, :3] = (np.round(col[:, :3] / k) * k).clip(0, 255); return pos, uv, col, mat
    return f


def uv_snap(S):
    def f(pos, uv, col, mat):
        uv = np.round(uv.astype(np.float64) * S) / S; return pos, uv.astype(np.float32), col, mat
    return f


V = {"cs8": (Q0, col_snap(8), {}), "cs16": (Q0, col_snap(16), {}), "us1024": (Q0, uv_snap(1024), {}), "us512": (Q0, uv_snap(512), {}), "us256": (Q0, uv_snap(256), {}), "base": (Q0, None, {}), "nonormal": (Q0, None, dict(export_normals=False)), "uvconst": (Q0, uv_const, {}), "colconst": (Q0, col_const, {}),
     "uvquad": (Q0, uv_quad_center, {}), "q_uv10": (dict(Q0, texcoord=10), None, {}), "q_pos12": (dict(Q0, position=12), None, {}),
     "g8": (dict(Q0, generic=8), None, {}), "c10": (dict(Q0, color=10), None, {}), "n6": (dict(Q0, normal=6), None, {}), "n5": (dict(Q0, normal=5), None, {}), "c6": (dict(Q0, color=6), None, {}), "c5": (dict(Q0, color=5), None, {}),
     "n6c6u11": (dict(Q0, normal=6, color=6, texcoord=11), None, {}), "nn_c6": (dict(Q0, color=6), None, dict(export_normals=False)),
     "nn_c6u11": (dict(Q0, color=6, texcoord=11), None, dict(export_normals=False))}
if __name__ == "__main__" or True:
    for v in sys.argv[sys.argv.index("--") + 1:]:
        q, t, ek = V[v]; run(v, q, t, **ek)
