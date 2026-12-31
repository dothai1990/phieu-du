"""City asset build, run inside Blender:  blender -b -t 5 --python pipeline/build_city.py -- [step ...] [--force step ...]
D18 / P3a per-tile build (staging, never touches web/assets):
  PYTHONHASHSEED=0 blender -b -t 3 --python pipeline/build_city.py -- --region ha-noi --tiles missing|all|tx_tz,... [--stage DIR] [--force]

Steps (each resumable; outputs in data/work/, .done markers, atomic writes): tex, ptex, prep, base, cells, wires, trees, export, near, props, tiles (D18 S1), preview.
Default = all except preview. Geometry is generated as triangle soups (citygen/groundgen/trees, pure Python), saved as .npz,
then assembled into Blender meshes/materials and exported to web/assets/city.glb (+ trees_models.glb, trees.json, manifest.json).
"""
import json, math, os, pickle, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, mathutils, numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
import geo, osmdata as O, zone as Z, citygen as C, groundgen as G, trees as T, wires as W, bldg as BG  # noqa: E402
import bh5 as BH5, ao as AO, gi as GI, neardetail as ND, rooftop as RP, signage as SG, tiles as TL, tilebuild as TB  # noqa: E402
import clutter as CL  # noqa: E402  (D31 clutter hook: near export merges Clut_/ClutW_)

ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, "data", "work")
CELLS = os.path.join(WORK, "cells")
TEX_RAW = os.path.join(ROOT, "data", "raw", "textures")
TEX = os.path.join(WORK, "tex")
ASSETS = os.path.join(ROOT, "web", "assets")
for d in (WORK, CELLS, TEX, ASSETS):
    os.makedirs(d, exist_ok=True)

x0, y0 = geo.to_blender(geo.BBOX[0], geo.BBOX[1])[:2]
x1, y1 = geo.to_blender(geo.BBOX[2], geo.BBOX[3])[:2]
BOUNDS = (x0, y0, x1, y1)


def log(*a):
    print("[city]", *a, flush=True)


def lower_priority():
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
    except Exception:
        pass


def marker(name):
    return os.path.join(WORK, name + ".done")


def tess(ring, holes=()):
    polys = [[Vector((p[0], p[1], 0)) for p in ring]] + [[Vector((p[0], p[1], 0)) for p in h] for h in holes]
    verts = [p for poly in (ring, *holes) for p in poly]
    try:
        tris = mathutils.geometry.tessellate_polygon(polys)
    except Exception:
        tris = []
    if not tris and not holes and len(ring) >= 3:
        tris = [(0, i, i + 1) for i in range(1, len(ring) - 1)]
    return verts, tris


C.Soup.tess = staticmethod(tess)


# ------------------------------------------------------------------ steps
def save_img(im, path, fmt, quality=82):
    im.file_format = fmt
    try:
        im.save(filepath=path, quality=quality)
    except TypeError:
        im.filepath_raw = path; im.save()


def step_tex():
    """Downscale the raw ambientCG JPEGs (bpy only; Blender's Python has no PIL) and draw the procedural leaf card."""
    big = {"wall_a", "wall_b", "wall_c", "wall_d", "asphalt", "pavement"}
    for alias in sorted(os.listdir(TEX_RAW)):
        d = os.path.join(TEX_RAW, alias)
        if not os.path.isdir(d):
            continue
        for kind in ("diff", "nor"):
            src = os.path.join(d, kind + ".jpg"); dst = os.path.join(TEX, f"{alias}_{kind}.jpg")
            if os.path.exists(src) and not os.path.exists(dst):
                im = bpy.data.images.load(src)
                sz = 1024 if (kind == "diff" and alias in big) else 512
                im.scale(sz, sz)
                if kind == "diff" and alias.startswith("wall_"):  # lift + partly desaturate so vertex-colour tints read as yellow/cream/white render
                    px = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(px)
                    a = px.reshape(-1, 4)
                    lum = a[:, :3].mean(axis=1, keepdims=True)
                    a[:, :3] = np.clip((a[:, :3] * 0.4 + lum * 0.6) * (0.8 / max(lum.mean(), 1e-3)), 0, 1)
                    im.pixels.foreach_set(a.reshape(-1))
                save_img(im, dst + ".tmp.jpg", "JPEG")
                os.replace(dst + ".tmp.jpg", dst)
                bpy.data.images.remove(im)
    leaf = os.path.join(TEX, "leaf.png")
    if not os.path.exists(leaf):  # own CC0 leaf-cluster alpha card (procedural, no external source)
        rng = np.random.default_rng(5)
        N = 256
        rgba = np.zeros((N, N, 4), np.float32)
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
        for _ in range(150):
            cx, cy = rng.uniform(20, N - 20, 2)
            if (cx - N / 2) ** 2 + (cy - N / 2) ** 2 > (N * 0.46) ** 2:
                continue
            a = rng.uniform(0, math.pi); l = rng.uniform(12, 22); w = l * 0.4
            dx, dy = xx - cx, yy - cy
            u = (dx * math.cos(a) + dy * math.sin(a)) / (l / 2); v = (-dx * math.sin(a) + dy * math.cos(a)) / (w / 2)
            m = (u * u + v * v) < 1
            g = rng.uniform(0.35, 0.6)
            rgba[m] = (rng.uniform(0.12, 0.3), g, rng.uniform(0.1, 0.22), 1.0)
        im = bpy.data.images.new("leaf_tmp", N, N, alpha=True)
        im.pixels.foreach_set(rgba.reshape(-1))
        save_img(im, leaf + ".tmp.png", "PNG")
        os.replace(leaf + ".tmp.png", leaf)
    open(marker("tex"), "w").write("ok")


def step_ptex():
    """Procedural wall/roof tiles + detail sprite atlas (texgen.py)."""
    import texgen
    texgen.main()
    open(marker("ptex"), "w").write("ok")


def load_prep():
    p = os.path.join(WORK, "prep.pkl")
    with open(p, "rb") as f:
        return pickle.load(f)


def step_prep():
    lake = O.load_lake(); B = O.load_buildings(); R = O.load_roads(); gr = O.load_green()
    import region as _region
    Z.configure(_region.load("ha-noi"))                  # detail-zone rule + landmark cut come from pipeline/regions/ha-noi.json (same values as the old constants)
    K = Z.prepare(B, lake)
    nd = Z.classify(K, lake, R)
    log("buildings", len(B), "kept", len(K), "detail", nd)
    tmp = os.path.join(WORK, "prep.pkl.tmp")
    with open(tmp, "wb") as f:
        pickle.dump({"lake": lake, "roads": R, "green": gr, "buildings": K}, f)
    os.replace(tmp, os.path.join(WORK, "prep.pkl"))
    open(marker("prep"), "w").write("ok")


def step_base():
    P = load_prep()
    for name, S in G.base_ground(P["lake"], BOUNDS, tess).items():
        S.save(os.path.join(CELLS, name + ".npz"))
        log(name, S.n_tris(), "tris")
    open(marker("base"), "w").write("ok")


def step_cells():
    P = load_prep()
    SG.set_roads(P["roads"])                   # D28: street half-widths for pavement plants
    rg = BG.road_grid(P["roads"])
    had = v1_has_cells()
    lots = BG.make_lots(P["buildings"], rg)    # all lots first: party-wall visibility needs the neighbours
    BG.RO.stamp(BG.POI_REGION, CELLS, keep=had)    # before any cell is written; keep = surviving cells keep their mark
    grid = BG.LotGrid(lots)
    AO.save_hmap(AO.build_hmap(lots, BOUNDS), os.path.join(WORK, "hmap.npz"))     # height raster for baked AO (used at export)
    by_cell = {}
    for l in lots:
        by_cell.setdefault(G.cell_of(*l["c"]), []).append(l)
    todo_b = [c for c in by_cell if not os.path.exists(os.path.join(CELLS, G.cell_name("Bldg", c) + ".npz"))]
    buckets = G.build_ground_buckets(P["roads"], P["lake"], P["green"], BOUNDS, tess)
    log("lots", len(lots), "buildings", len(P["buildings"]), "cells with buildings", len(by_cell), "todo", len(todo_b), "ground cells", len(buckets))
    t0 = time.time()
    for k, (c, ll) in enumerate(sorted(by_cell.items())):
        path = os.path.join(CELLS, G.cell_name("Bldg", c) + ".npz")
        if os.path.exists(path):
            continue
        S = C.Soup(); D = C.Soup(); NS = C.Soup(); KS = C.Soup(); props = []
        for l in ll:
            if l["whole"]:
                C.gen_building(S, l["b"], D, l)       # [shopfront] lot -> data colour + shopfront spec
            else:
                BG.gen_lot(S, l, grid, rg)
                ND.lot_detail(NS, l, grid, rg)          # near-camera real parts (balconies, cages, awnings ...) -> Near_<cell>_NoCol
                CL.lot_clutter(KS, l, grid)             # D31 clutter (same hook as tilebuild): tiles only, v1 near_detail.glb skips it
                props += BH5.warp_props(RP.place(l))    # rooftop clutter instances -> RoofProps_<cell>.json
        if NS.n_tris():
            NS.save(os.path.join(CELLS, G.cell_name("Near", c) + "_NoCol.npz"), warp=True)
        if KS.n_tris():
            KS.save(os.path.join(CELLS, G.cell_name("Near", c) + "_Clut.npz"), warp=True)
        if props:
            with open(os.path.join(CELLS, G.cell_name("RoofProps", c) + ".json"), "w") as fp:
                json.dump(props, fp, separators=(",", ":"))
        BG.pin_range(S, *ll[0]["c"])                    # exact Draco quantisation of seeds (see bldg.pin_range)
        S.save(path, warp=True)                         # BH5 warp; written last: its existence marks the cell done
        if D.n_tris():
            D.save(os.path.join(CELLS, G.cell_name("Detail", c) + "_NoCol.npz"), warp=True)
        if k % 20 == 0:
            log("cell", c, len(ll), "lots", S.n_tris(), "tris", "%.0fs" % (time.time() - t0))
    for c, S in buckets.items():
        path = os.path.join(CELLS, G.cell_name("Ground", c) + ".npz")
        if not os.path.exists(path):
            S.save(path)
    open(marker("cells"), "w").write("ok")


def step_nearcells():
    """NEAR_ONLY=1 (all cells) or "ix_iz,ix_iz" (subset): regenerate only Near_<cell>_NoCol.npz (the 3D window units etc.); Bldg/Ground/markers untouched.
    NEAR_EXPORT=1 afterwards also runs the `near` export (near_detail.glb + manifest)."""
    P = load_prep()
    SG.set_roads(P["roads"])                   # D28: street half-widths for pavement plants
    rg = BG.road_grid(P["roads"])
    lots = BG.make_lots(P["buildings"], rg)
    grid = BG.LotGrid(lots)
    by_cell = {}
    for l in lots:
        by_cell.setdefault(G.cell_of(*l["c"]), []).append(l)
    BG.RO.stamp(BG.POI_REGION, CELLS, keep=True)
    near_only = os.environ.get("NEAR_ONLY")
    want = None if near_only == "1" else set(near_only.split(","))
    t0 = time.time(); nn = 0
    for k, (c, ll) in enumerate(sorted(by_cell.items())):
        nm = G.cell_name("Near", c)
        if want is not None and nm[5:] not in want:
            continue
        S = C.Soup(); NS = C.Soup()
        for l in ll:
            if not l["whole"]:
                BG.gen_lot(S, l, grid, rg)
                ND.lot_detail(NS, l, grid, rg)
        npz = os.path.join(CELLS, nm + "_NoCol.npz")
        if NS.n_tris():
            NS.save(npz, warp=True); nn += 1
        elif os.path.exists(npz):
            os.remove(npz)   # cell lost all units: don't ship a stale npz on export
        if k % 20 == 0:
            log("near cell", c, NS.n_tris(), "tris", "%.0fs" % (time.time() - t0))
    import winunit
    log("near-only done", nn, "cells; window stats (style, lod): [units, tris]", dict(winunit.STATS))
    if os.environ.get("NEAR_EXPORT"):
        step_near()
        step_tiles()


def step_wires():
    """Poles, cables, drop cables, parked motorbikes -> Wire_<cell>.npz (merged into Detail_<cell>_NoCol at export)."""
    P = load_prep()
    for f in os.listdir(CELLS):
        if f.startswith(("Wire_", "Side_")) or (f.startswith("Near_") and f.endswith("_ClutW.npz")):
            os.remove(os.path.join(CELLS, f))
    nw = {}                                    # D31 near-layer wires (pole tangles, lane poles, extra cables): tiles only, like the tile build
    bk, sd = W.build(P["roads"], P["buildings"], BOUNDS, P["lake"], near_out=nw)
    n = 0
    for c, S in bk.items():
        S.save(os.path.join(CELLS, G.cell_name("Wire", c) + ".npz")); n += S.n_tris()
    for c, S in sorted(nw.items()):
        S.save(os.path.join(CELLS, G.cell_name("Near", c) + "_ClutW.npz")); n += S.n_tris()
    for c, S in sd.items():
        S.save(os.path.join(CELLS, G.cell_name("Side", c) + ".npz"))
    log("wires/bikes", len(bk), "cells", n, "tris; sidewalk cells", len(sd))
    open(marker("wires"), "w").write("ok")


def roof_guard():
    """v1 output goes straight to web/assets: refuse roofs observed from imagery we may not publish (roofobs.py)."""
    BG.RO.guard(BG.POI_REGION, ASSETS, CELLS)


def v1_has_cells():
    return os.path.isdir(CELLS) and any(f.startswith("Bldg_") and f.endswith(".npz") for f in os.listdir(CELLS))


def step_trees():
    roof_guard()
    P = load_prep()
    if os.path.exists(os.path.join(ASSETS, "trees", "lib.json")):  # species library owns trees.json/trees_models.glb: run pipeline/build_trees.py [--lib]
        log("trees: species library present, skip (use pipeline/build_trees.py)"); open(marker("trees"), "w").write("ok"); return
    lst, n_osm = T.place_trees(P["lake"], P["roads"], P["buildings"], P["green"], BOUNDS)
    log("trees", len(lst), "osm", n_osm)
    out = {"trees": [{k: v for k, v in t.items() if k != "src"} for t in lst],
           "info": "x,z scene metres (+X east, -Z north), y ground, h height m, r crown radius m, v model variant 0..2 in trees_models.glb (Tree_A..C, ~10 m tall unit models: scale by h/10)"}
    tmp = os.path.join(ASSETS, "trees.json.tmp")
    json.dump(out, open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, os.path.join(ASSETS, "trees.json"))
    for v, nm in enumerate("ABC"):
        T.tree_model(v).save(os.path.join(CELLS, "TreeModel_%s.npz" % nm))
    open(marker("trees"), "w").write("ok")


# ------------------------------------------------------------------ Blender assembly
NO_TEX = False      # D18 tile export: materials keep names/factors/flags but carry no images (textures live once in web/assets/materials.glb)


def img(alias, kind, nontcolor=False):
    if NO_TEX:
        return None
    path = os.path.join(TEX, f"{alias}_{kind}.jpg")
    if not os.path.exists(path):
        return None
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if nontcolor else "sRGB"
    return im


def make_mat(name, tex=None, nor=True, color=(1, 1, 1, 1), rough=0.9, metal=0.0, cull=True, alpha_tex=None):
    if NO_TEX:
        tex, nor = None, None
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Base Color"].default_value = color
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = tex
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_tex:
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if nor and isinstance(nor, bpy.types.Image):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = nor
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    m.use_backface_culling = cull
    if alpha_tex:
        try:
            m.blend_method = "CLIP"
        except Exception:
            pass
    return m


def build_materials():
    M = {}
    spec = {"wall_a": 0.92, "wall_b": 0.92, "wall_c": 0.9, "wall_d": 0.92, "roof_flat": 0.95, "roof_tile": 0.85, "roof_tin": 0.6,
            "asphalt": 0.95, "pavement": 0.9, "grass": 1.0, "stone": 0.85, "shutter": 0.55}
    for a, r in spec.items():
        use_nor = a in ("wall_a", "roof_tile", "roof_tin", "asphalt", "pavement", "shutter", "stone")
        M[a] = make_mat(a, img(a, "diff"), img(a, "nor", True) if use_nor else None, rough=r, metal=0.3 if a in ("roof_tin", "shutter") else 0.0)
    for a in ("wallwin_a", "wallwin_b", "wallbay", "roofcl"):
        M[a] = make_mat(a, img(a, "diff"), img(a, "nor", True), rough=0.93)
    M["roof_tin"] = make_mat("roof_tin", img("rooftin2", "diff"), img("roof_tin", "nor", True), rough=0.6, metal=0.3)
    atl = bpy.data.images.load(os.path.join(TEX, "detail_atlas.png"), check_existing=True)
    M["atlas"] = make_mat("atlas", atl, nor=None, rough=0.7, cull=False, alpha_tex=True)
    for a in ("bfacade", "broof"):   # drawn by web/src/buildingmat.js from vertex colour + _ba/_bl + uv metres
        M[a] = make_mat(a, color=(1, 1, 1, 1), rough=0.9, nor=None)
    M["paint"] = make_mat("paint", color=(1, 1, 1, 1), rough=0.7, nor=None)
    M["iron"] = make_mat("iron", color=(1, 1, 1, 1), rough=0.55, metal=0.3, nor=None, cull=False)      # near-detail / props: double sided, vertex colour
    M["cloth"] = make_mat("cloth", color=(1, 1, 1, 1), rough=0.95, nor=None, cull=False)
    M["facadeAtlas"] = make_mat("facadeAtlas", color=(1, 1, 1, 1), rough=0.5, nor=None)       # near-detail windows: the web binds the facade atlas to this name
    M["glass"] = make_mat("glass", color=(0.5, 0.5, 0.5, 1), rough=0.35, nor=None)
    M["water"] = make_mat("water", color=(0.06, 0.13, 0.14, 1), rough=0.05, nor=None)
    M["bark"] = make_mat("bark", color=(1, 1, 1, 1), rough=1.0, nor=None)
    leaf = bpy.data.images.load(os.path.join(TEX, "leaf.png"), check_existing=True)
    M["leaf"] = make_mat("leaf", leaf, nor=None, rough=0.9, cull=False, alpha_tex=True)
    return M


def srgb_to_lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def soup_to_object(name, paths, M, ao_hm=None):
    zs = [np.load(p) for p in ([paths] if isinstance(paths, str) else paths)]
    pos, uv, col, mat = (np.concatenate([z[k] for z in zs]) for k in ("pos", "uv", "col", "mat"))
    if len(mat) == 0:
        return None
    if ao_hm is not None and name.startswith("Ground_") and not name.startswith("Ground_Base"):
        pos, uv, col, mat = AO.refine_ground(ao_hm, pos, uv, col, mat)          # more vertices along wall bases for smooth baked AO
        ex = np.zeros((len(pos), 4), np.float32)
    else:
        ex = np.concatenate([z["ex"] if "ex" in z.files else np.zeros((len(z["pos"]), 4), np.float32) for z in zs])
    if ao_hm is not None and GI.FINE and name.startswith("Bldg_"):   # BAKE_GI2=1 BAKE_FINE=1: split wall / roof edges where the baked light bends (pipeline/bakefine.py)
        import bakefine as BF
        pos, (uv, col, ex, mc), st = BF.refine(ao_hm, pos, [uv, col.astype(np.float32), ex, np.repeat(mat, 3)[:, None].astype(np.float32)])
        col = np.clip(np.rint(col), 0, 255).astype(np.uint8); mat = np.rint(mc.reshape(-1, 3)[:, 0]).astype(mat.dtype); ex = ex.astype(np.float32); uv = uv.astype(np.float32)
        log("bakefine", name, "tris %d -> %d" % st)
    has_ex = bool(np.abs(ex).sum() > 0)
    cols = [pos, uv, col.astype(np.float32)] + ([ex] if has_ex else [])
    gi_on = os.environ.get("BAKE_GI") != "0"            # BAKE_GI=0: old contract (only _AO on Bldg_/Ground_), for before/after checks
    facade = gi_on and ao_hm is not None and name.startswith(("Near_", "Detail_"))
    has_ao = ao_hm is not None and (name.startswith(("Bldg_", "Ground_")) or facade)
    if has_ao:       # baked per-corner light (D31): _AO sky visibility + _GI one-bounce sun (pipeline/gi.py) on Bldg_/Ground_/Near_/Detail_
        if not gi_on:
            l_ao, l_gi = (AO.bake(ao_hm, pos) if not name.startswith("Ground_Base") else np.ones(len(pos), np.float32)), None
        elif name.startswith("Ground_Base"):
            l_ao, l_gi = np.ones(len(pos), np.float32), np.zeros(len(pos), np.float32)
        else:
            l_ao, l_gi = GI.bake(ao_hm, pos, facade=facade)
        cols += ([l_gi[:, None]] if l_gi is not None else []) + [l_ao[:, None]]        # AO stays the last column
    key = np.concatenate(cols, axis=1)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    faces = inv.reshape(-1, 3)
    # drop degenerate triangles
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    faces, mat = faces[ok], mat[ok]
    used = sorted(set(mat.tolist()))
    slot = {m: i for i, m in enumerate(used)}
    me = bpy.data.meshes.new(name)
    nv = len(uniq)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", uniq[:, :3].astype(np.float32).reshape(-1))
    nf = len(faces)
    me.loops.add(nf * 3)
    me.loops.foreach_set("vertex_index", faces.reshape(-1).astype(np.int32))
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    if hasattr(me.polygons[0], "loop_total"):
        me.polygons.foreach_set("loop_total", np.full(nf, 3, np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("material_index", np.array([slot[m] for m in mat.tolist()], np.int32))
    me.polygons.foreach_set("use_smooth", np.zeros(nf, bool))
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", uniq[faces.reshape(-1), 3:5].astype(np.float32).reshape(-1))
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    rgba = np.empty((nv, 4), np.float32)
    rgba[:, :3] = srgb_to_lin(uniq[:, 5:8]); rgba[:, 3] = uniq[:, 8] / 255.0
    ca.data.foreach_set("color", rgba.reshape(-1))
    if has_ex:   # custom glTF attributes (_ba, _bl) read by web/src/buildingmat.js
        ea = me.attributes.new("_ba", "FLOAT_VECTOR", "POINT"); ea.data.foreach_set("vector", uniq[:, 9:12].astype(np.float32).reshape(-1))
        eb = me.attributes.new("_bl", "FLOAT", "POINT"); eb.data.foreach_set("value", uniq[:, 12].astype(np.float32))
        ee = me.attributes.new("_el", "FLOAT", "POINT"); ee.data.foreach_set("value", uniq[:, 12].astype(np.float32))   # = facade wall length (m), 0 on roofs
    if has_ao:
        eo = me.attributes.new("_ao", "FLOAT", "POINT"); eo.data.foreach_set("value", uniq[:, -1].astype(np.float32))
        if gi_on:
            eg = me.attributes.new("_gi", "FLOAT", "POINT"); eg.data.foreach_set("value", uniq[:, -2].astype(np.float32))
    for m in used:
        me.materials.append(M[C.MATS[m]])
    ob = bpy.data.objects.new(name, me)
    return ob


def export_glb(objs, path, draco=True, quant=None, **extra):
    """quant = optional overrides of the Draco quantisation bits (near_detail uses coarser ones: size budget); extra = more exporter options."""
    bpy.ops.object.select_all(action="DESELECT") if bpy.context.object else None
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    kw = dict(filepath=path + ".tmp.glb", export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
              export_materials="EXPORT", export_image_format="AUTO", export_cameras=False, export_lights=False,
              export_draco_mesh_compression_enable=draco, export_draco_mesh_compression_level=(10 if quant else 6),
              export_draco_position_quantization=16, export_draco_normal_quantization=10, export_draco_texcoord_quantization=14,
              export_draco_color_quantization=10, export_draco_generic_quantization=14, export_vertex_color="ACTIVE", export_all_vertex_colors=True,
              export_attributes=True)
    if quant:
        kw.update({"export_draco_%s_quantization" % k: v for k, v in quant.items()})
    kw.update(extra)
    kw = {k: v for k, v in kw.items() if k in props}
    log("export kwargs", sorted(kw))
    bpy.ops.export_scene.gltf(**kw)
    os.replace(path + ".tmp.glb", path)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def step_export():
    roof_guard()
    reset_scene()
    M = build_materials()
    sc = bpy.context.scene
    objs = []
    ao_hm = AO.load_hmap(os.path.join(WORK, "hmap.npz"))
    names = TL.export_names(CELLS)                # shared with step_tiles (pipeline/tiles.py)
    for nm in names:
        paths = TL.city_paths(CELLS, nm)
        ob = soup_to_object(nm, paths, M, ao_hm)
        if ob:
            sc.collection.objects.link(ob); objs.append(ob)
    log("objects", len(objs), "tris", sum(len(o.data.polygons) for o in objs))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "city.blend"))
    export_glb(objs, os.path.join(ASSETS, "city.glb"))
    # tree models (skipped when the species library from pipeline/treegen.py is in place)
    if os.path.exists(os.path.join(ASSETS, "trees", "lib.json")):
        import glb_patch
        glb_patch.set_alpha_mask(os.path.join(ASSETS, "city.glb"), "M_atlas")
        open(marker("export"), "w").write("ok")
        import write_manifest
        write_manifest.main()
        return
    reset_scene()
    M = build_materials()
    tobjs = []
    for nm in "ABC":
        ob = soup_to_object("Tree_" + nm, os.path.join(CELLS, "TreeModel_%s.npz" % nm), M)
        bpy.context.scene.collection.objects.link(ob); tobjs.append(ob)
    export_glb(tobjs, os.path.join(ASSETS, "trees_models.glb"))
    import glb_patch
    glb_patch.set_alpha_mask(os.path.join(ASSETS, "trees_models.glb"), "M_leaf")
    glb_patch.set_alpha_mask(os.path.join(ASSETS, "city.glb"), "M_atlas")
    open(marker("export"), "w").write("ok")
    import write_manifest
    write_manifest.main()


def step_near():
    """Near-camera detail meshes Near_<ix>_<iz>_NoCol (one per 100 m cell) -> web/assets/near_detail.glb."""
    roof_guard()
    reset_scene()
    M = build_materials()
    objs = []
    for f in sorted(os.listdir(CELLS)):
        if f.startswith("Near_") and f.endswith("_NoCol.npz") and not f.endswith(".tmp.npz"):
            ob = soup_to_object(f[:-4], os.path.join(CELLS, f), M)
            if ob:
                bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    log("near objects", len(objs), "tris", sum(len(o.data.polygons) for o in objs))
    # No NORMAL attribute (-25 % size): every near-detail face is flat, and glTF/three.js GLTFLoader then shade it flat from the geometry (material clone flatShading).
    # NEAR_NORMALS=1 writes them again.
    export_glb(objs, os.path.join(ASSETS, "near_detail.glb"), quant=dict(position=14, normal=8, texcoord=12, color=8), export_normals=bool(os.environ.get("NEAR_NORMALS")))
    import write_manifest
    write_manifest.main()
    open(marker("near"), "w").write("ok")


def step_props():
    """Rooftop props library -> web/assets/props.glb (nodes Prop_<type>) + roofprops.json (instances, scene coords)."""
    if not os.environ.get("PROPS_OUT"):
        roof_guard()
    reset_scene()
    M = build_materials()
    objs = []
    for pre, lib in (("Prop_", RP.LIB), ("PropLod_", RP.LIB_LO)):   # PropLod_<t> = old low models, kept for a later distance LOD (props.js ignores them)
        for t, fn in lib.items():
            S = fn()
            tmp = os.path.join(WORK, "prop_%s.npz" % t)                  # reuse soup_to_object via a temp npz
            S.save(tmp)
            ob = soup_to_object(pre + t, tmp, M)
            os.remove(tmp)
            if pre == "Prop_":                                           # real models: weld + smooth below 40 deg (round tanks/pipes, crisp bevels)
                import bmesh
                bm = bmesh.new(); bm.from_mesh(ob.data)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
                bm.to_mesh(ob.data); bm.free()
                for p in ob.data.polygons:
                    p.use_smooth = True
                ob.data.set_sharp_from_angle(angle=math.radians(40))
            bpy.context.scene.collection.objects.link(ob); objs.append(ob)
            log("prop", pre + t, len(ob.data.polygons), "tris")
    out = os.environ.get("PROPS_OUT") or os.path.join(ASSETS, "props.glb")     # PROPS_OUT: test builds write elsewhere (never web/assets)
    export_glb(objs, out)
    if os.environ.get("PROPS_OUT"):
        log("props ->", out, "(test: roofprops/manifest not written)")
        return
    items = []
    for f in sorted(os.listdir(CELLS)):
        if f.startswith("RoofProps_") and f.endswith(".json"):
            for p in json.load(open(os.path.join(CELLS, f))):
                items.append({"t": p["t"], "x": p["x"], "y": p["z"], "z": -p["y"], "ry": p["ry"], "s": p["s"]})
    tmp = os.path.join(ASSETS, "roofprops.json.tmp")
    json.dump({"props": items, "info": "x,z scene metres (+X east, -Z north), y = roof top, ry rotation about +Y (rad), s scale; t = node Prop_<t> in props.glb"},
              open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, os.path.join(ASSETS, "roofprops.json"))
    log("roofprops", len(items))
    import write_manifest
    write_manifest.main()
    open(marker("props"), "w").write("ok")


def step_preview():
    import preview
    preview.main()


TILES_REBUILD = False


def _drop(objs):
    for o in objs:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)


def _marker_ok(mk, fp, out):
    return (not TILES_REBUILD) and os.path.exists(out) and os.path.exists(mk) and open(mk).read() == fp


def _export_nodes(names, path, M, ao_hm=None, near=False, cells=None):
    """Build the named nodes (same soup_to_object path as the v1 export) and export them to one GLB (atomic). Draco/quantisation as in v1."""
    objs = []
    for nm in names:
        cd = cells or CELLS
        ob = soup_to_object(nm, TL.city_paths(cd, nm) if not near else CL.near_paths(cd, nm), M, ao_hm)     # D31 clutter: Near_ + Clut_ + ClutW_
        if ob:
            bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if objs:
        if near:      # same settings as step_near: coarser Draco quantisation, no NORMAL (all faces flat)
            export_glb(objs, path, quant=dict(position=14, normal=8, texcoord=12, color=8, generic=10), export_normals=bool(os.environ.get("NEAR_NORMALS")))
        else:
            export_glb(objs, path)
        import glb_patch
        glb_patch.set_alpha_mask(path, "M_atlas")        # no-op when the file has no M_atlas
    elif os.path.exists(path):
        os.remove(path)
    n = sum(len(o.data.polygons) for o in objs)
    _drop(objs)
    return n


def step_tiles():
    """D18 S1: per-cell npz -> web/assets/regions/<id>/ (tiles/<tx>_<tz>/{city,near}.glb, props.json, trees.json, tile.json; features/{water,landmarks}.glb; region.json)
    + web/assets/materials.glb (textures once). Resumable: per-tile markers in data/work/<id>/tiles/<t>/{city,near}.done hold an input fingerprint;
    unchanged tiles are skipped (`--force tiles` or any forced earlier step re-exports all). v1 files (city.glb ...) are not touched."""
    global NO_TEX
    import shutil, glb_patch
    roof_guard()
    rid = TL.REGION_ID
    names = TL.export_names(CELLS)
    city_by_t, feat = TL.split_city(names)
    near_by_t = {}                             # D31: cells with Near_ units and/or clutter (Near_<c>_Clut/_ClutW merged into Near_<c>_NoCol)
    for nm in CL.near_nodes(CELLS):
        m = TL.NEAR_RE.match(nm)
        near_by_t.setdefault(TL.tile_of_cell(int(m.group(1)), int(m.group(2))), []).append(nm)
    props_by_t = TL.split_props(CELLS)
    trees_by_t, trees_info = TL.split_trees(os.path.join(ASSETS, "trees.json"))
    tiles = sorted(set(city_by_t) | set(near_by_t) | set(props_by_t) | set(trees_by_t))
    hm = os.path.join(WORK, "hmap.npz")
    hm_fp = TL.fingerprint([hm]) if os.path.exists(hm) else "-"
    osm = TL.osm_snapshot_id()
    bver = bpy.app.version_string
    log("tiles: %d tiles (%d with city, %d with near), features %s" % (len(tiles), len(city_by_t), len(near_by_t), feat))
    # 1) props/trees json (pure Python, written only when changed) + decide which glb exports are stale
    jobs, fps, gen = [], {}, {}
    for t in tiles:
        td, wd = TL.tile_dir(t, rid), TL.work_dir(t, rid)
        os.makedirs(wd, exist_ok=True)
        pb = TL.dump_json({"props": props_by_t.get(t, []), "info": TL.PROPS_INFO}) if t in props_by_t else None
        tb = TL.dump_json({"trees": trees_by_t[t], "info": trees_info}) if t in trees_by_t else None
        for fn, b in (("props.json", pb), ("trees.json", tb)):
            if b is not None:
                TL.write_atomic(os.path.join(td, fn), b)
            elif os.path.exists(os.path.join(td, fn)):
                os.remove(os.path.join(td, fn))
        fc = TL.fingerprint([p for nm in city_by_t.get(t, []) for p in TL.city_paths(CELLS, nm)], "city|%s|%s|%s|gi%s" % (TL.TILE_FORMAT, hm_fp, bver, GI.tag())) if t in city_by_t else ""
        fn_ = TL.fingerprint([p for nm in near_by_t.get(t, []) for p in CL.near_paths(CELLS, nm)], "near|%s|%s|%s|%s|gi%s" % (TL.TILE_FORMAT, bver, os.environ.get("NEAR_NORMALS", ""), hm_fp, GI.tag())) if t in near_by_t else ""
        fps[t] = (fc, fn_)
        import hashlib
        gen[t] = hashlib.sha256(("|".join([TL.TILE_FORMAT, bver, fc, fn_, hashlib.sha256(pb or b"").hexdigest(), hashlib.sha256(tb or b"").hexdigest()])).encode()).hexdigest()[:8]
        for kind, fp, fnm in (("city", fc, "city.glb"), ("near", fn_, "near.glb")):
            have = os.path.join(td, fnm)
            if not fp:
                if os.path.exists(have):
                    os.remove(have)
                continue
            if not _marker_ok(os.path.join(wd, kind + ".done"), fp, have):
                jobs.append((kind, t, fp))
    feat_fp = TL.fingerprint([os.path.join(CELLS, n + ".npz") for n in feat if os.path.exists(os.path.join(CELLS, n + ".npz"))], "feat|%s|%s|%s" % (TL.TILE_FORMAT, hm_fp, bver))
    fdir = os.path.join(TL.region_dir(rid), "features")
    fmk = os.path.join(WORK, rid, "features.done")
    water = os.path.join(fdir, "water.glb")
    feat_todo = not _marker_ok(fmk, feat_fp, water)
    log("tiles: %d glb exports to do%s" % (len(jobs), ", features" if feat_todo else ""))
    # 2) export with texture-less materials (names, factors, double-sided flags identical to v1)
    if jobs or feat_todo:
        NO_TEX = True
        reset_scene()
        M = build_materials()
        NO_TEX = False
        ao_hm = AO.load_hmap(hm)
        t0 = time.time()
        for k, (kind, t, fp) in enumerate(jobs):
            td, wd = TL.tile_dir(t, rid), TL.work_dir(t, rid)
            if kind == "city":
                n = _export_nodes(city_by_t[t], os.path.join(td, "city.glb"), M, ao_hm)
            else:
                n = _export_nodes(near_by_t[t], os.path.join(td, "near.glb"), M, ao_hm, near=True)
            TL.write_atomic(os.path.join(wd, kind + ".done"), fp.encode())         # marker last
            log("tile", TL.tkey(t), kind, n, "tris  (%d/%d, %.0fs)" % (k + 1, len(jobs), time.time() - t0))
        if feat_todo:
            n = _export_nodes([f for f in feat if os.path.exists(os.path.join(CELLS, f + ".npz"))], water, M, ao_hm)
            TL.write_atomic(fmk, feat_fp.encode()); log("features/water.glb", n, "tris")
    lm = os.path.join(ASSETS, "landmarks.glb")
    if os.path.exists(lm):
        dst = os.path.join(fdir, "landmarks.glb")
        if not os.path.exists(dst) or TL.sha256_file(dst) != TL.sha256_file(lm):
            os.makedirs(fdir, exist_ok=True); shutil.copyfile(lm, dst + ".tmp"); os.replace(dst + ".tmp", dst)
            log("features/landmarks.glb copied")
    # 3) shared material/texture carrier (one tiny triangle per material used by any tile file)
    used = set()
    for t in tiles:
        for fnm in ("city.glb", "near.glb"):
            p = os.path.join(TL.tile_dir(t, rid), fnm)
            if os.path.exists(p):
                used.update(TL.glb_stats(p)["materials"])
    if os.path.exists(water):
        used.update(TL.glb_stats(water)["materials"])
    texfiles = [os.path.join(TEX, f) for f in sorted(os.listdir(TEX)) if f.endswith((".jpg", ".png"))]
    mat_fp = TL.fingerprint(texfiles, "mat|%s|%s|%s" % (TL.TILE_FORMAT, bver, ",".join(sorted(used))))
    mpath, mmk = os.path.join(ASSETS, "materials.glb"), os.path.join(WORK, rid, "materials.done")
    if not _marker_ok(mmk, mat_fp, mpath):
        reset_scene()
        M = build_materials()
        objs = []
        for key, mat in sorted(M.items()):
            if mat.name in used:
                me = bpy.data.meshes.new("Mat_" + mat.name[2:])
                me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
                me.uv_layers.new(name="UVMap")
                me.materials.append(mat)
                ob = bpy.data.objects.new("Mat_" + mat.name[2:], me)
                bpy.context.scene.collection.objects.link(ob); objs.append(ob)
        export_glb(objs, mpath, draco=False)
        glb_patch.set_alpha_mask(mpath, "M_atlas")
        TL.write_atomic(mmk, mat_fp.encode()); log("materials.glb", len(objs), "materials", os.path.getsize(mpath), "bytes")
    # 4) tile.json per tile, then region.json + manifest
    for t in tiles:
        cells = {"city": sorted({(int(m.group(2)), int(m.group(3))) for m in map(TL.CITY_RE.match, city_by_t.get(t, []))}),
                 "near": sorted({(int(m.group(1)), int(m.group(2))) for m in map(TL.NEAR_RE.match, near_by_t.get(t, []))})}
        cells = {k: [list(c) for c in v] for k, v in cells.items()}
        TL.write_tile_json(t, gen[t], osm, cells, rid)
    import write_manifest
    write_manifest.main()


# ------------------------------------------------------------------ D18 / P3a: per-tile build into a staging dir
def _opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


GEN_FILES = ("ao.py", "gi.py", "bakefine.py", "bh5.py", "bldg.py", "build_city.py", "citygen.py", "geo.py", "glb_patch.py", "groundgen.py", "kit.py", "neardetail.py", "osmdata.py", "prim.py", "region.py", "roofedge.py",
             "bikes.py", "bikes_place.py", "modernfacade.py", "massing2.py", "poi_facade.py", "clutter.py", "rooftop.py", "signage.py", "tilebuild.py", "tiles.py", "trees.py", "roadmask.py", "wires.py", "lamps.py", "winunit.py", "wlayout.py", "zone.py",
             "styles/__init__.py", "styles/hanoi.py", "facadestyle.py", "facade_ref.py", "roofobs.py", "shopgoods.py", "frenchdepth.py", "treelow.py", "tree_lowfoliage.json", "neardepth.py")     # sources that shape tile content (not previews/checks)


def _gen_id(rc):
    """sha8 of everything that shapes a tile: pipeline sources + region config + Blender version (plan 2.5)."""
    import hashlib
    h = hashlib.sha256(bpy.app.version_string.encode())
    for f in GEN_FILES:
        h.update(f.encode()); h.update(open(os.path.join(HERE, f), "rb").read())
    h.update(json.dumps(rc.raw, sort_keys=True).encode())
    if os.environ.get("NDEPTH") == "1":                  # [depth] flag changes near.glb, so it is part of the generation id
        h.update(b"ndepth1")
    h.update(("gi-sun %r" % (GI.baked_sun(),)).encode())       # baked light follows the default sun of web/src/config.js
    if GI.V2:
        h.update(GI.tag().encode())                                            # BAKE_GI2 (t1231_bake): second bounce + refined walls / roofs
    root = os.path.dirname(HERE)
    for rel in (rc.raw.get("heightsSidecar"), "data/raw/poi/%s.json" % rc.id, "data/raw/landmarks/%s/road_clear.json" % rc.id, (rc.landmarks or {}).get("inventory")):   # data that shapes tiles: heights (D4) + POI classes + landmark ids dropped by zone.py + fitted roads (road_clear.py)
        if rel and os.path.exists(os.path.join(root, rel)):
            h.update(rel.encode()); h.update(open(os.path.join(root, rel), "rb").read())
    if BG.RO.ON and os.path.exists(BG.RO.path(rc.id)):                 # observed roofs shape tiles only when ROOFCOL is on
        h.update(b"roofcol"); h.update(open(BG.RO.path(rc.id), "rb").read()); h.update(("%r" % BG.RO.MIN_CONF).encode())
    return h.hexdigest()[:8]


def tile_features(rc, stage):
    """features/water.glb (Water + Embankment of the base-snapshot lake) + landmarks copy; resumable by a marker."""
    import shutil
    global NO_TEX
    rid = rc.id
    fdir = os.path.join(TL.region_dir(rid), "features")
    water = os.path.join(fdir, "water.glb")
    fwd = os.path.join(WORK, rid, "stage_features")
    os.makedirs(fwd, exist_ok=True)
    os.makedirs(fdir, exist_ok=True)
    O.use_source("snapshot", rc.base_osm_dir()); O.use_view(None)
    lake = O.load_lake()                                         # same rule as everywhere: biggest natural=water relation tagged water=lake
    if lake is None:                                             # region without a lake: no water.glb, no `water` feature in region.json (a stale file would be listed)
        for stale in (water, os.path.join(fwd, "water.done")):
            if os.path.exists(stale):
                os.remove(stale)
        log("features: no lake in the base snapshot of", rid, "-> no water.glb")
    elif not (os.path.exists(water) and TB.is_done(fwd, "water")):
        w, e = G.water_embankment(lake)
        w.save(os.path.join(fwd, "Water.npz")); e.save(os.path.join(fwd, "Embankment.npz"))
        NO_TEX = True; reset_scene(); M = build_materials(); NO_TEX = False
        n = _export_nodes(["Water", "Embankment"], water, M, None, cells=fwd)
        TB.mark(fwd, "water"); log("features/water.glb", n, "tris")
    lm = os.path.join(ASSETS, "landmarks.glb")
    dst = os.path.join(fdir, "landmarks.glb")
    if not (rc.landmarks or {}).get("nodes"):                    # the shared landmarks.glb is Ha Noi's: only a region whose config lists landmark nodes gets it
        if os.path.exists(dst):
            os.remove(dst)
    elif os.path.exists(lm) and (not os.path.exists(dst) or TL.sha256_file(dst) != TL.sha256_file(lm)):
        shutil.copyfile(lm, dst + ".tmp"); os.replace(dst + ".tmp", dst)
    mp, mdst = os.path.join(ASSETS, "materials.glb"), os.path.join(stage, "materials.glb")
    if os.path.exists(mp) and (not os.path.exists(mdst) or TL.sha256_file(mdst) != TL.sha256_file(mp)):
        shutil.copyfile(mp, mdst + ".tmp"); os.replace(mdst + ".tmp", mdst)


def tile_export(rc, t, wd, M, gen):
    """city.glb / near.glb / props.json / trees.json / tile.json of one tile from its cells dir (texture-less materials, same exporter settings as v1)."""
    rid = rc.id
    cdir, td = TB.cells_dir(wd), TL.tile_dir(t, rid)
    os.makedirs(td, exist_ok=True)
    ao_hm = AO.load_hmap(os.path.join(wd, "hmap.npz"))
    names = TL.export_names(cdir)
    nc = _export_nodes(names, os.path.join(td, "city.glb"), M, ao_hm, cells=cdir)
    nn = _export_nodes(CL.near_nodes(cdir), os.path.join(td, "near.glb"), M, ao_hm, near=True, cells=cdir)     # D31 clutter: cells with clutter only get a Near_ node too
    props = TL.split_props(cdir).get(t)
    for fn, b in (("props.json", TL.dump_json({"props": props, "info": TL.PROPS_INFO}) if props else None),
                  ("trees.json", open(os.path.join(wd, "trees.json"), "rb").read() if json.load(open(os.path.join(wd, "trees.json"), encoding="utf8"))["trees"] else None)):
        if b is not None:
            TL.write_atomic(os.path.join(td, fn), b)
        elif os.path.exists(os.path.join(td, fn)):
            os.remove(os.path.join(td, fn))
    import bikes_place as BKP                                   # parked motorbikes of the tile -> bikes.json (BIKES=0 = off)
    log("bikes", TL.tkey(t), BKP.write_tile(rc, t, wd, td))
    cells = {"city": sorted({(int(m.group(2)), int(m.group(3))) for m in map(TL.CITY_RE.match, names) if m}),
             "near": sorted({(int(m.group(1)), int(m.group(2))) for m in map(TL.NEAR_RE.match, CL.near_nodes(cdir)) if m})}     # D31 clutter
    cells = {k: [list(c) for c in v] for k, v in cells.items()}
    TL.write_tile_json(t, gen, TB.osm_id_of(rc, t), cells, rid)
    log("tile", TL.tkey(t), "exported: city", nc, "tris, near", nn, "tris")


def tile_main(argv):
    import region as R
    global NO_TEX, WORK
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise SystemExit("tile build needs PYTHONHASHSEED=0 in the environment (deterministic set/dict order): PYTHONHASHSEED=0 blender -b ...")
    rc = R.load(_opt(argv, "--region", "ha-noi"))
    rid = rc.id
    if _opt(argv, "--work"):                                    # isolated work dir (order-independence tests); default data/work
        WORK = TL.WORK = os.path.abspath(_opt(argv, "--work"))
    stage = os.path.abspath(_opt(argv, "--stage", os.path.join(WORK, rid, "stage")))
    BG.RO.guard(rid, stage)                                     # a --stage inside web/assets must not get local-only roofs
    TL.ASSETS = stage                                           # tile_dir/region_dir/write_tile_json now point into the staging tree
    os.makedirs(stage, exist_ok=True)
    force = "--force" in argv
    sel = _opt(argv, "--tiles", "missing")
    allt = rc.area_tiles()

    def roofs_changed(t):
        """ROOFCOL toggled / sidecar changed since this tile was built (work or staged files). Never marked + off = False."""
        td = TL.tile_dir(t, rid)
        return BG.RO.stale(rid, TL.work_dir(t, rid)) or (os.path.isfile(os.path.join(td, "tile.json")) and BG.RO.stale(rid, td))

    if sel in ("missing", "all"):
        todo = [t for t in allt if force or sel == "all" or not TB.is_done(TL.work_dir(t, rid), "tile") or roofs_changed(t)]
    else:
        todo = sorted({rc.parse_tkey(k) for k in sel.split(",") if k})
        bad = [TL.tkey(t) for t in todo if t not in set(allt)]
        if bad:
            raise SystemExit("tiles outside the region areas: %s" % bad)
    gen = _gen_id(rc)
    log("region", rid, "stage", stage, "gen", gen, "tiles to do", [TL.tkey(t) for t in todo])
    tile_features(rc, stage)
    M = None
    t_all = time.time()
    for t in todo:
        wd = TL.work_dir(t, rid)
        os.makedirs(wd, exist_ok=True)
        changed = roofs_changed(t)
        if force or changed:
            TB.unmark(wd, *TB.STEPS, "export", "tile")
        if TB.is_done(wd, "tile"):
            log("skip tile", TL.tkey(t), "(tile.done)"); continue
        BG.RO.stamp(rid, wd)                                    # after unmark: every step left to run uses the active roofs
        t0 = time.time(); dirty = False
        for step in (*TB.STEPS, "export"):
            if TB.is_done(wd, step) and not dirty:
                continue
            dirty = True
            TB.unmark(wd, step)
            if step == "prep":
                TB.step_prep(rc, t, wd)
            elif step == "ground":
                TB.step_ground(rc, t, wd, tess)
            elif step == "cells":
                TB.step_cells(rc, t, wd)
            elif step == "wires":
                TB.step_wires(rc, t, wd)
            elif step == "trees":
                mk = TB.step_trees(rc, t, wd)
            else:
                if M is None:
                    NO_TEX = True; reset_scene(); M = build_materials(); NO_TEX = False
                td = TL.tile_dir(t, rid)
                BG.RO.stamp(rid, td, keep=True)                 # old GLBs stay until overwritten: keep their mark meanwhile
                tile_export(rc, t, wd, M, gen)
                BG.RO.stamp(rid, td)
            TB.mark(wd, step, mk if step == "trees" else "ok")
        TB.mark(wd, "tile", gen)
        log("tile", TL.tkey(t), "DONE in %.0fs" % (time.time() - t0))
    TL.build_region(rid, attribution=rc.attribution, rc=rc)
    log("all done in %.0fs; staging region.json written" % (time.time() - t_all))


STEPS = [("tex", step_tex), ("ptex", step_ptex), ("prep", step_prep), ("base", step_base), ("cells", step_cells), ("wires", step_wires),
         ("trees", step_trees), ("export", step_export), ("near", step_near), ("props", step_props), ("tiles", step_tiles)]


def main():
    lower_priority()
    if os.environ.get("NEAR_ONLY"):
        step_nearcells(); return
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--region" in argv:
        tile_main(argv); return
    force = set()
    if "--force" in argv:
        i = argv.index("--force"); force = set(argv[i + 1:]); argv = argv[:i]
    want = argv or [s for s, _ in STEPS]
    if set(want) & {"trees", "export", "near", "tiles", *(() if os.environ.get("PROPS_OUT") else ("props",))}:
        BG.RO.guard(BG.POI_REGION, ASSETS)                    # fail now, not after hours of cells
    if v1_has_cells() and BG.RO.stale(BG.POI_REGION, CELLS):   # ROOFCOL toggled or new sidecar
        if "cells" in want:
            log("observed roofs changed: rebuild cells and later steps"); force.add("cells")
        else:
            log("WARNING: data/work/cells were built with other observed roofs; run the 'cells' step to refresh them")
    for name, fn in STEPS:
        if name not in want:
            continue
        if os.path.exists(marker(name)) and name not in force and name not in ("export", "tiles"):
            log("skip", name, "(done)"); continue
        if name in force:
            order = [n for n, _ in STEPS]
            later = order[order.index(name):]
            force.update(later)   # forcing a step invalidates every later step (markers + outputs)
            for n in later:
                if os.path.exists(marker(n)):
                    os.remove(marker(n))
            if "cells" in later:
                for f in os.listdir(CELLS):
                    if f.startswith(("Bldg_", "Ground_", "Detail_", "Wire_", "Side_", "Near_", "RoofProps_")) and f != "Ground_Base.npz":
                        os.remove(os.path.join(CELLS, f))
            if "trees" in later:
                for f in os.listdir(CELLS):
                    if f.startswith("TreeModel_"):
                        os.remove(os.path.join(CELLS, f))
        if name == "tiles":
            global TILES_REBUILD
            TILES_REBUILD = "tiles" in force      # tiles are re-exported only when their inputs changed, unless forced
        log("== step", name); t = time.time()
        fn()
        log("step", name, "done in %.0fs" % (time.time() - t))
    if "preview" in want:
        step_preview()


main()
