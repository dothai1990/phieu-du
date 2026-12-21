"""D18 / P3a preview: top-down Workbench render of staged tiles (vertex colours, no browser, no GPU-heavy settings).
  blender -b -t 2 --python pipeline/preview_p3a.py -- --stage data/work/ha-noi/stage --tiles 2_3,3_3,2_4,3_4 --out data/preview/p3a_tiles.png [--px 1400] [--trees]
--trees (D18 P3b): also draws every tree of the tiles (work/<t>/trees.json) as a crown disc of radius r, colour by species (willow light, others darker, street trees by rule).
Draws the pre-export cell soups of each tile (data/work/<region>/tiles/<t>/cells/*.npz minus Near_; the lake is the background colour showing
through the Ground_Base hole) and draws the tile rect borders (red) so seams can be judged by eye."""
import os, sys

import bpy, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tiles as TL  # noqa: E402


def opt(a, n, d=None):
    return a[a.index(n) + 1] if n in a else d


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    stage = os.path.abspath(opt(a, "--stage"))
    out = os.path.abspath(opt(a, "--out", "p3a_tiles.png"))
    px = int(opt(a, "--px", "1400"))
    tiles = [tuple(int(v) for v in k.split("_")) for k in opt(a, "--tiles").split(",")]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    rid = opt(a, "--region", "ha-noi")
    for t in tiles:       # the Blender glTF importer chokes on the custom _BA/_AO attributes, so draw the pre-export soups of the tile's cells dir
        cd = os.path.join(TL.work_dir(t, rid), "cells")
        for f in sorted(os.listdir(cd)) if os.path.isdir(cd) else []:
            if not f.endswith(".npz") or f.endswith(".tmp.npz") or f.startswith("Near_"):
                continue
            z = np.load(os.path.join(cd, f))
            pos, col = z["pos"].astype(np.float32), z["col"].astype(np.float32) / 255.0
            if len(pos) == 0:
                continue
            lin = np.where(col[:, :3] <= 0.04045, col[:, :3] / 12.92, ((col[:, :3] + 0.055) / 1.055) ** 2.4)
            me = bpy.data.meshes.new(f[:-4])
            n = len(pos) // 3
            me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.reshape(-1))
            me.loops.add(n * 3); me.loops.foreach_set("vertex_index", np.arange(n * 3, dtype=np.int32))
            me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
            if hasattr(me.polygons[0], "loop_total"):
                me.polygons.foreach_set("loop_total", np.full(n, 3, np.int32))
            me.update(calc_edges=True)
            ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            rgba = np.ones((len(pos), 4), np.float32); rgba[:, :3] = lin
            ca.data.foreach_set("color", rgba.reshape(-1))
            sc.collection.objects.link(bpy.data.objects.new(f[:-4], me))
    if "--trees" in a:
        import json
        cols = {"lieu": (0.55, 0.78, 0.30), "locvung": (0.35, 0.65, 0.30), "banglang": (0.80, 0.45, 0.65), "phuong": (0.85, 0.25, 0.20), "si": (0.12, 0.40, 0.18),
                "sau": (0.14, 0.45, 0.22), "xacu": (0.10, 0.36, 0.20), "bang": (0.25, 0.50, 0.15), "sua": (0.30, 0.55, 0.35)}
        by_sp = {}
        for t in tiles:
            tp = os.path.join(TL.work_dir(t, rid), "trees.json")
            for tr in (json.load(open(tp, encoding="utf8"))["trees"] if os.path.exists(tp) else []):
                by_sp.setdefault(tr["s"], []).append(tr)
        for sp, lst in sorted(by_sp.items()):
            pos, K = [], 14
            for tr in lst:
                x, y, r = tr["x"], -tr["z"], max(tr["r"], 1.5)
                for k in range(K):
                    a0, a1 = 2 * np.pi * k / K, 2 * np.pi * (k + 1) / K
                    pos += [(x, y, 40.0), (x + r * np.cos(a0), y + r * np.sin(a0), 40.0), (x + r * np.cos(a1), y + r * np.sin(a1), 40.0)]
            pos = np.array(pos, np.float32)
            me = bpy.data.meshes.new("trees_" + sp)
            n = len(pos) // 3
            me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.reshape(-1))
            me.loops.add(n * 3); me.loops.foreach_set("vertex_index", np.arange(n * 3, dtype=np.int32))
            me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
            if hasattr(me.polygons[0], "loop_total"):
                me.polygons.foreach_set("loop_total", np.full(n, 3, np.int32))
            me.update(calc_edges=True)
            ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            c = np.array(cols.get(sp, (0.2, 0.5, 0.2)), np.float32) ** 2.2
            rgba = np.ones((len(pos), 4), np.float32); rgba[:, :3] = c
            ca.data.foreach_set("color", rgba.reshape(-1))
            sc.collection.objects.link(bpy.data.objects.new("trees_" + sp, me))
    x0 = min(TL.rect_of(t)[0] for t in tiles); x1 = max(TL.rect_of(t)[2] for t in tiles)
    z0 = min(TL.rect_of(t)[1] for t in tiles); z1 = max(TL.rect_of(t)[3] for t in tiles)
    size = max(x1 - x0, z1 - z0) + 40.0
    cx, cy = (x0 + x1) / 2, -(z0 + z1) / 2                     # Blender coords (y = -z)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"; cam.data.ortho_scale = size; cam.data.clip_start = 1.0; cam.data.clip_end = 4000.0
    cam.location = (cx, cy, 1500); cam.rotation_euler = (0, 0, 0)
    sc.collection.objects.link(cam); sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.display.shading.light = "FLAT"; sc.display.shading.color_type = "VERTEX"
    sc.world = bpy.data.worlds.new("W"); sc.world.color = (0.05, 0.14, 0.2)
    sc.view_settings.view_transform = "Standard"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(out)
    arr = np.array(im.pixels[:], np.float32).reshape(px, px, 4)
    for t in tiles:                                              # tile borders
        r = TL.rect_of(t)
        for (ax, vals) in ((0, (r[0], r[2])), (1, (r[1], r[3]))):
            for v in vals:
                if ax == 0:
                    i = int(round((v - (cx - size / 2)) / size * px))
                    arr[:, max(0, i - 1):i + 1] = (0.9, 0.1, 0.1, 1)
                else:
                    j = int(round(((-v) - (cy - size / 2)) / size * px))
                    arr[max(0, j - 1):j + 1, :] = (0.9, 0.1, 0.1, 1)
    im.pixels.foreach_set(arr.reshape(-1))
    im.filepath_raw = out; im.file_format = "PNG"; im.save()
    print("[preview] wrote", out, "scale %.2f px/m" % (px / size))


main()
