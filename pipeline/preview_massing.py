"""D31 'phá khối hộp' preview: Eevee renders of the far-city cells (Bldg_ + Ground_, no Near_) of staged tiles, before vs after, from
3 heights (street 2 m, roof 40 m, bird 120 m) over the same Old Quarter spot, plus one side-by-side image.
  blender -b -t 3 --python pipeline/preview_massing.py -- --before data/work/massing_before --after data/work/massing --tiles -1_-3,0_-3
      [--region ha-noi] [--out data/preview] [--px 960]
Writes data/preview/massing_{before,after}_{street,roof,bird}.png and massing_compare.png. The street camera is put on the longest
building-free run found from the roof triangles (a street), so it never starts inside a house. Facade = vertex colour only (no web shader)."""
import math, os, sys
import bpy, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)


def opt(a, n, d=None):
    return a[a.index(n) + 1] if n in a else d


def load(work, rid, tiles, coll):
    allpos = []
    for t in tiles:
        cd = os.path.join(work, rid, "tiles", t, "cells")
        for f in sorted(os.listdir(cd)) if os.path.isdir(cd) else []:
            if not f.endswith(".npz") or f.endswith(".tmp.npz") or not (f.startswith("Bldg_") or f.startswith("Ground_")):
                continue
            z = np.load(os.path.join(cd, f))
            pos, col = z["pos"].astype(np.float32), z["col"].astype(np.float32) / 255.0
            if len(pos) == 0:
                continue
            if f.startswith("Bldg_"):
                allpos.append(pos)
            lin = np.where(col[:, :3] <= 0.04045, col[:, :3] / 12.92, ((col[:, :3] + 0.055) / 1.055) ** 2.4)
            me = bpy.data.meshes.new(f[:-4]); n = len(pos) // 3
            me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.reshape(-1))
            me.loops.add(n * 3); me.loops.foreach_set("vertex_index", np.arange(n * 3, dtype=np.int32))
            me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
            me.polygons.foreach_set("loop_total", np.full(n, 3, np.int32))
            me.update(calc_edges=True)
            ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            rgba = np.ones((len(pos), 4), np.float32); rgba[:, :3] = lin
            ca.data.foreach_set("color", rgba.reshape(-1))
            me.materials.append(MAT)
            ob = bpy.data.objects.new(f[:-4], me); coll.objects.link(ob)
    return np.concatenate(allpos) if allpos else np.zeros((0, 3), np.float32)


def street_spot(pos, x0, y0, x1, y1):
    """(x, y, heading) on the longest free run of a 1 m occupancy grid of building triangles above 2 m."""
    W, H = int(x1 - x0), int(y1 - y0)
    occ = np.zeros((H, W), bool)
    tri = pos.reshape(-1, 3, 3)
    tri = tri[tri[:, :, 2].max(1) > 2.0]
    for tr in tri:
        a = np.clip(((tr[:, 0].min() - x0), (tr[:, 0].max() - x0)), 0, W - 1).astype(int)
        b = np.clip(((tr[:, 1].min() - y0), (tr[:, 1].max() - y0)), 0, H - 1).astype(int)
        occ[b[0]:b[1] + 1, a[0]:a[1] + 1] = True
    best = (0, W // 2, H // 2, 0.0)
    for yy in range(20, H - 20, 6):
        for xx in range(20, W - 20, 6):
            if occ[yy - 1:yy + 2, xx - 1:xx + 2].any():
                continue
            for k in range(16):
                ang = math.pi * 2 * k / 16; dx, dy = math.cos(ang), math.sin(ang); r = 0
                while r < 120:
                    px, py = int(xx + dx * r), int(yy + dy * r)
                    if not (0 <= px < W and 0 <= py < H) or occ[py, px]:
                        break
                    r += 1
                if r > best[0]:
                    best = (r, xx, yy, ang)
    return x0 + best[1], y0 + best[2], best[3]


def cam_at(sc, loc, look):
    cam = sc.camera
    cam.location = loc
    d = (look[0] - loc[0], look[1] - loc[1], look[2] - loc[2])
    cam.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0.0, math.atan2(d[1], d[0]) - math.pi / 2)


def main():
    global MAT
    a = sys.argv[sys.argv.index("--") + 1:]
    rid = opt(a, "--region", "ha-noi"); tiles = opt(a, "--tiles").split(",")
    out = os.path.abspath(opt(a, "--out", os.path.join(ROOT, "data", "preview"))); px = int(opt(a, "--px", "960"))
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.render.resolution_x, sc.render.resolution_y = px, px * 9 // 16
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.72, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sun.data.energy = 3.2; sun.data.angle = 0.02
    sun.rotation_euler = (math.radians(50), 0, math.radians(35)); sc.collection.objects.link(sun)
    MAT = bpy.data.materials.new("VC"); MAT.use_nodes = True
    nt = MAT.node_tree; bs = nt.nodes["Principled BSDF"]; bs.inputs["Roughness"].default_value = 0.85
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"; nt.links.new(at.outputs["Color"], bs.inputs["Base Color"])
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.lens = 24; cam.data.clip_end = 3000
    sc.collection.objects.link(cam); sc.camera = cam
    import tiles as TL
    tl = [tuple(int(v) for v in t.split("_")) for t in tiles]
    x0 = min(TL.rect_of(t)[0] for t in tl); x1 = max(TL.rect_of(t)[2] for t in tl)
    z0 = min(TL.rect_of(t)[1] for t in tl); z1 = max(TL.rect_of(t)[3] for t in tl)
    spot = None; shots = []
    for tag in ("before", "after"):
        coll = bpy.data.collections.new(tag); sc.collection.children.link(coll)
        pos = load(os.path.abspath(opt(a, "--" + tag)), rid, tiles, coll)
        if spot is None:
            spot = street_spot(pos, x0, -z1, x1, -z0)
            print("street spot", spot)
        sx, sy, hd = spot; dx, dy = math.cos(hd), math.sin(hd)
        views = {"street": ((sx, sy, 2.0), (sx + dx * 60, sy + dy * 60, 6.0)),
                 "roof": ((sx - dx * 30, sy - dy * 30, 40.0), (sx + dx * 90, sy + dy * 90, 8.0)),
                 "bird": ((sx - dx * 120, sy - dy * 120, 120.0), (sx + dx * 120, sy + dy * 120, 0.0))}
        for v, (loc, look) in views.items():
            cam_at(sc, loc, look)
            sc.render.filepath = os.path.join(out, "massing_%s_%s.png" % (tag, v))
            bpy.ops.render.render(write_still=True); shots.append(sc.render.filepath)
        coll.hide_render = True
    rows = []
    for v in ("street", "roof", "bird"):
        row = []
        for tag in ("before", "after"):
            im = bpy.data.images.load(os.path.join(out, "massing_%s_%s.png" % (tag, v)))
            arr = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4); row.append(arr)
        rows.append(np.concatenate([row[0], np.ones((row[0].shape[0], 8, 4), np.float32), row[1]], 1))
    big = np.concatenate(rows[::-1], 0)                         # Blender pixels are bottom-up: reverse so 'street' is the top row
    img = bpy.data.images.new("cmp", big.shape[1], big.shape[0]); img.pixels = big.reshape(-1)
    img.filepath_raw = os.path.join(out, "massing_compare.png"); img.file_format = "PNG"; img.save()
    print("wrote", shots, img.filepath_raw)


main()
