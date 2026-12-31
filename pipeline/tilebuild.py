"""D18 / P3a: per-tile build of one 200 m tile (pure Python; Blender-only parts - tessellation and GLB export - live in build_city.py).

Steps (each writes into data/work/<region>/tiles/<t>/ and is followed by a <step>.done marker written by the caller; reruns resume):
  prep    OSM of the tile + 64 m context margin -> owned / context buildings, ledger file (pipeline/regions/<id>/ledger/<tx>_<tz>.json), prep.pkl
  ground  roads / kerbs / grass cut at the tile rect (groundgen.build_tile_ground) + Ground_Base_<tx>_<tz> (rect - water)
  cells   lots of ALL buildings (owned + context) -> Bldg_/Detail_/Near_<cell>.npz + RoofProps_<cell>.json for OWNED lots only, hmap.npz (AO raster)
  wires   poles/cables/bikes, computed with a 40 m wider window and kept only for the tile's 4 cells (owner = position); sidewalks (Side_) cut at the rect
  trees   D18 P3b: trees.place_trees on rect + 48 m (hash-priority spacing, neighbours' trees count as occupied), kept = trunk inside the rect
Ownership (docs/D18_PLAN.md 2.3): building -> tile of its centroid (first writer wins, ledger); lot -> cell of its centre clamped to the tile's 4 cells;
ground / roads / grass -> cut at the rect; wires -> poles by position, spans by their start pole; trees -> trunk position.
"""
import json, os, pickle, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bh5 as BH5, osmdata as O, zone as Z, groundgen as G, citygen as C, bldg as BG, ao as AO, neardetail as ND, rooftop as RP, signage as SG, wires as W, tiles as TL, trees as T  # noqa: E402
import clutter as CL  # noqa: E402  (D31 clutter hook)

CTX = 64.0                 # context margin (m): AO probes 48 m, facade/street search 18 m, party-wall gaps 3 m
WIRE_PAD = 42.0            # wires are computed this much beyond the rect (a span is <= 48 m, its far pole needs facades within 22 m: 42 + 22 = 64 = CTX), then filtered by span-start owner
LAKE_VIEW = 450.0          # the water layer is loaded this far around the tile: the lake ring decides the park rule (styles PARK_MAX_LAKE 400 m) and lake distances for trees
STEPS = ("prep", "ground", "cells", "wires", "trees")


def log(*a):
    print("[tile]", *a, flush=True)


# ---------------------------------------------------------------- paths + markers
def cells_dir(wd):
    d = os.path.join(wd, "cells")
    os.makedirs(d, exist_ok=True)
    return d


def is_done(wd, step):
    return os.path.exists(os.path.join(wd, step + ".done"))


def mark(wd, step, text="ok"):
    TL.write_atomic(os.path.join(wd, step + ".done"), (text + "\n").encode())


def unmark(wd, *steps):
    for s in steps:
        p = os.path.join(wd, s + ".done")
        if os.path.exists(p):
            os.remove(p)


def clean(cdir, pattern):
    """Remove stale outputs of a step before re-running it (regex on the file name)."""
    rx = re.compile(pattern)
    for f in os.listdir(cdir):
        if rx.match(f):
            os.remove(os.path.join(cdir, f))


def rect_b(t):
    """Tile rect in Blender metres (x east, y north): (x0, y0, x1, y1)."""
    x0, z0, x1, z1 = TL.rect_of(t)
    return (float(x0), float(-z1), float(x1), float(-z0))


def tile_cells(t):
    return {(t[0] * 2 + i, t[1] * 2 + j) for i in (0, 1) for j in (0, 1)}


def clamp_cell(c, t):
    return (min(max(c[0], t[0] * 2), t[0] * 2 + 1), min(max(c[1], t[1] * 2), t[1] * 2 + 1))


# ---------------------------------------------------------------- ledger (owner of every OSM building id)
def ledger_dir(rid):
    return os.path.join(HERE, "regions", rid, "ledger")


def ledger_path(rid, t):
    return os.path.join(ledger_dir(rid), TL.tkey(t) + ".json")


def frame_regions(rid):
    """Ids of the regions that share the frame (same origin lat/lon in pipeline/regions/<id>.json) of region `rid`, `rid` first, the rest sorted.
    Tile keys mean the same 200 m square in all of them, so a building on the border of two regions has ONE owner tile across their ledgers."""
    def origin(r):
        try:
            with open(os.path.join(HERE, "regions", r + ".json"), encoding="utf8") as f:
                o = json.load(f)["origin"]
            return (o["lat"], o["lon"])
        except (OSError, ValueError, KeyError):
            return None
    me, rd = origin(rid), os.path.join(HERE, "regions")
    others = sorted(f[:-5] for f in os.listdir(rd) if f.endswith(".json") and f[:-5] != rid) if os.path.isdir(rd) else []
    return [rid] + [r for r in others if me is not None and origin(r) == me]


def read_owners(rid):
    """{building id: 'tx_tz'} over the ledger files of the whole frame (the tile that wrote an id first owns it; this region's own ledger wins a tie)."""
    out = {}
    for r in frame_regions(rid):
        d = ledger_dir(r)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith(".json"):
                with open(os.path.join(d, f), encoding="utf8") as fh:
                    for i in json.load(fh)["buildings"]:
                        out.setdefault(i, f[:-5])
    return out


# ---------------------------------------------------------------- OSM source of a tile
def osm_id_of(rc, t):
    kind, sid, path = rc.osm_source(t)
    if kind == "snapshot":
        return sid + ":" + TL.osm_snapshot_id(rc.id)
    return "tile:" + TL.sha256_file(path)[:8]


def use_style(rc):
    """Bind the region style (pipeline/styles/<rc.style>.py) in every module that reads one."""
    BG.use_style(rc.style)
    T.use_style(rc.style)
    W.use_style(rc.style)


def set_osm(rc, t):
    kind, sid, path = rc.osm_source(t)
    if kind == "missing":
        raise SystemExit("tile %s has no OSM data (%s): python pipeline/fetch_osm.py --region %s --tiles %s" % (TL.tkey(t), path, rc.id, TL.tkey(t)))
    O.use_source("snapshot" if kind == "snapshot" else "tile", path)
    O.use_view(rc.tile_bbox(t, CTX), rc.tile_bbox(t, LAKE_VIEW))      # the lake reaches Z.LAKE_NEAR (110 m) and the park-tree rule (400 m) beyond the context window
    return kind, sid


# ---------------------------------------------------------------- steps
def step_prep(rc, t, wd):
    use_style(rc)
    set_osm(rc, t)
    Z.configure(rc)
    BG.use_poi(rc.id)                                   # POI shopfront table of THIS region (bldg defaults to ha-noi)
    lake = O.load_lake() or O.NOLAKE
    B, R, gr = O.load_buildings(), O.load_roads(), O.load_green()
    K = Z.prepare(B, lake)
    nd = Z.classify(K, lake, R)
    owners = read_owners(rc.id)
    tk = TL.tkey(t)
    x0, z0, x1, z1 = TL.rect_of(t)
    for b in K:
        own = owners.get(b["id"])
        cx, cz = b["c"][0], -b["c"][1]
        b["own"] = own == tk or (own is None and x0 <= cx < x1 and z0 <= cz < z1)       # first writer wins; a rebuild keeps its own set
    mine = sorted(b["id"] for b in K if b["own"])
    TL.write_atomic(ledger_path(rc.id, t), TL.dump_json({"version": 1, "region": rc.id, "tile": list(t), "osm": osm_id_of(rc, t), "buildings": mine}))
    tmp = os.path.join(wd, "prep.pkl.tmp")
    with open(tmp, "wb") as f:
        pickle.dump({"lake": lake, "roads": R, "green": gr, "buildings": K}, f)
    os.replace(tmp, os.path.join(wd, "prep.pkl"))
    log(tk, "buildings in view", len(B), "kept", len(K), "owned", len(mine), "detail", nd, "roads", len(R), "green", len(gr))


def load_prep(wd):
    with open(os.path.join(wd, "prep.pkl"), "rb") as f:
        return pickle.load(f)


def step_ground(rc, t, wd, tess):
    P = load_prep(wd)
    cdir = cells_dir(wd)
    clean(cdir, r"^(Ground_|Ground_Base_).*\.npz$")
    C.Soup.tess = staticmethod(tess)
    r = rect_b(t)
    n = 0
    for c, S in sorted(G.build_tile_ground(P["roads"], P["lake"], P["green"], r, tess, (t[0] * 2, t[1] * 2)).items()):
        S.save(os.path.join(cdir, G.cell_name("Ground", c) + ".npz")); n += S.n_tris()
    base = G.tile_base(r, P["lake"], tess)
    if base.n_tris():
        base.save(os.path.join(cdir, "Ground_Base_%d_%d.npz" % t))
    log(TL.tkey(t), "ground tris", n, "base tris", base.n_tris())


def step_cells(rc, t, wd):
    use_style(rc)
    P = load_prep(wd)
    cdir = cells_dir(wd)
    clean(cdir, r"^(Bldg_|Detail_|Near_|RoofProps_)")          # D31 clutter: Near_*_Clut / _ClutW too (ClutW is rewritten by step_wires, which reruns after cells)
    SG.set_roads(P["roads"])
    rg = BG.road_grid(P["roads"])
    lots = BG.make_lots(P["buildings"], rg)         # context buildings too: party-wall visibility, AO, facade search need the neighbours
    grid = BG.LotGrid(lots)
    x0, y0, x1, y1 = rect_b(t)
    AO.save_hmap(AO.build_hmap(lots, (x0 - CTX, y0 - CTX, x1 + CTX, y1 + CTX)), os.path.join(wd, "hmap.npz"))
    by_cell = {}
    for l in lots:
        if l["b"]["own"]:
            by_cell.setdefault(clamp_cell(G.cell_of(*l["c"]), t), []).append(l)
    for c, ll in sorted(by_cell.items()):
        S = C.Soup(); D = C.Soup(); NS = C.Soup(); KS = C.Soup(); props = []     # KS: D31 facade clutter (clutter.py)
        for l in ll:
            if l["whole"]:
                C.gen_building(S, l["b"], D, l)         # lot= like build_city.step_cells: data colour + shopfront spec (2026-12-29)
            else:
                BG.gen_lot(S, l, grid, rg)
                ND.lot_detail(NS, l, grid, rg)
                CL.lot_clutter(KS, l, grid)             # D31 clutter hook: after lot_detail (reuses its edge["_w"] window layout)
                props += BH5.warp_props(RP.place(l))
        if NS.n_tris():
            NS.save(os.path.join(cdir, G.cell_name("Near", c) + "_NoCol.npz"), warp=True)
        if KS.n_tris():                             # D31 clutter -> Clut_<cell>.npz, merged into Near_<cell>_NoCol at export (clutter.near_paths)
            KS.save(os.path.join(cdir, G.cell_name("Near", c) + "_Clut.npz"), warp=True)
        if props:
            with open(os.path.join(cdir, G.cell_name("RoofProps", c) + ".json"), "w", newline="\n") as fp:
                json.dump(props, fp, separators=(",", ":"))
        BG.pin_range(S, *ll[0]["c"])
        S.save(os.path.join(cdir, G.cell_name("Bldg", c) + ".npz"), warp=True)
        if D.n_tris():
            D.save(os.path.join(cdir, G.cell_name("Detail", c) + "_NoCol.npz"), warp=True)
    TL.write_atomic(os.path.join(wd, "lots_debug.json"), TL.dump_json({"buildings": sorted({l["b"]["id"] for v in by_cell.values() for l in v}),
                                                                        "cells": {"%d_%d" % c: len(v) for c, v in sorted(by_cell.items())}}))      # for seam_check: only owned lots written
    log(TL.tkey(t), "lots", len(lots), "owned lots", sum(len(v) for v in by_cell.values()), "cells", len(by_cell))


def clip_soups(d, rect, t):
    """{cell: Soup} -> {tile cell: Soup}: every triangle cut at rect (Blender x0, y0, x1, y1; 3D half-space cuts, so vertical faces work too;
    uv / colour / ex interpolated) and re-bucketed by its centroid (clamped to the tile's 4 cells). Used for the wires.sidewalk strips: a strip spans a
    whole facade and was kept by the facade midpoint, so a facade across the tile edge left the tile (Ground_-3_-2 of -2_-1 reached 16.7 m past it).
    The neighbour builds the same strip (per-facade seed), so each tile keeps exactly its own part and the seam has neither gap nor overlap."""
    x0, y0, x1, y1 = rect
    planes = ((0, x0, 1.0), (0, x1, -1.0), (1, y0, 1.0), (1, y1, -1.0))     # keep s * (p[axis] - value) >= 0
    out = {}
    for _, S in sorted(d.items()):
        for k, mi in enumerate(S.mat):
            poly = [(tuple(S.pos[3 * k + i]), tuple(S.uv[3 * k + i]), tuple(S.col[3 * k + i]), tuple(S.ex[3 * k + i])) for i in range(3)]
            if not all(x0 <= v[0][0] <= x1 and y0 <= v[0][1] <= y1 for v in poly):
                for ax, val, s in planes:
                    nxt = []
                    for i, a in enumerate(poly):
                        b = poly[(i + 1) % len(poly)]
                        da, db = s * (a[0][ax] - val), s * (b[0][ax] - val)
                        if da >= 0:
                            nxt.append(a)
                        if (da >= 0) != (db >= 0):
                            f = da / (da - db)
                            nxt.append(tuple(tuple(p + (q - p) * f for p, q in zip(A, B)) for A, B in zip(a, b)))
                    poly = nxt
                    if len(poly) < 3:
                        break
                if len(poly) < 3:
                    continue
                poly = [(v[0], v[1], tuple(int(round(c)) for c in v[2]), v[3]) for v in poly]
            for j in range(1, len(poly) - 1):
                tri = (poly[0], poly[j], poly[j + 1])
                p = [v[0] for v in tri]
                u = [p[1][i] - p[0][i] for i in range(3)]; w = [p[2][i] - p[0][i] for i in range(3)]
                if (u[1] * w[2] - u[2] * w[1]) ** 2 + (u[2] * w[0] - u[0] * w[2]) ** 2 + (u[0] * w[1] - u[1] * w[0]) ** 2 < 1e-12:
                    continue                                 # sliver of a vertex lying on the cut
                c = clamp_cell(G.cell_of(sum(q[0] for q in p) / 3, sum(q[1] for q in p) / 3), t)
                T = out.setdefault(c, C.Soup())
                T.pos.extend(p); T.uv.extend(v[1] for v in tri); T.col.extend(v[2] for v in tri); T.ex.extend(v[3] for v in tri); T.mat.append(mi)
    return out


def step_wires(rc, t, wd):
    P = load_prep(wd)
    cdir = cells_dir(wd)
    clean(cdir, r"^(Wire_|Side_|Near_.*_ClutW\.npz$)")                # D31 clutter: Near_<cell>_ClutW too
    use_style(rc)
    Z.configure(rc)
    x0, y0, x1, y1 = rect_b(t)
    spans, lamps = [], []
    nw = {}                                          # D31 clutter: pole tangles / extra cables (near layer)
    clip = None
    if rc.id == "ha-noi":                            # 2026-12-30: v1 exists only inside geo.BBOX; Old Quarter poles / lamps beyond it would break check_tiles (Detail)
        import geo as GEO
        cx0, cy0 = GEO.to_blender(GEO.BBOX[0], GEO.BBOX[1])[:2]; cx1, cy1 = GEO.to_blender(GEO.BBOX[2], GEO.BBOX[3])[:2]
        clip = (cx0, cy0, cx1, cy1)
    bk, sd = W.build(P["roads"], P["buildings"], (x0 - WIRE_PAD, y0 - WIRE_PAD, x1 + WIRE_PAD, y1 + WIRE_PAD), P["lake"], own=TL.rect_of(t), spans_out=spans, near_out=nw, lamps_out=lamps, clip=clip)
    mine = tile_cells(t)
    sd = clip_soups(sd, (x0, y0, x1, y1), t)          # sidewalks of every facade in the window, cut at the rect (not kept by facade midpoint)
    n = 0
    for pre, d in (("Wire", bk), ("Side", sd), ("NearW", nw)):
        for c, S in sorted(d.items()):
            if c in mine:                            # poles / drop cables / spans already are (own=rect); parked bikes by position; sidewalks already cut (clip_soups)
                S.save(os.path.join(cdir, (G.cell_name("Near", c) + "_ClutW" if pre == "NearW" else G.cell_name(pre, c)) + ".npz")); n += S.n_tris()   # D31 clutter: Near_<cell>_ClutW
    TL.write_atomic(os.path.join(wd, "lamps_debug.json"), TL.dump_json([[round(l["x"], 3), round(l["y"], 3), l["kind"]] for l in lamps]))      # bikes_place obstacles
    TL.write_atomic(os.path.join(wd, "wires_debug.json"), TL.dump_json(sorted(spans)))      # (road id, sample index, start x, y, end x, y) of every span this tile wrote
    log(TL.tkey(t), "wires/sidewalk tris", n, "spans", len(spans))


def trees_gen():
    """Id of the tree recipe (sources that shape the trees + the style file): neighbours' trees are trusted as `occupied` only when built with the same recipe."""
    import hashlib
    h = hashlib.sha256()
    for f in ("trees.py", "treelow.py", "tree_lowfoliage.json", "roadmask.py", "osmdata.py", "groundgen.py", "wires.py", "lamps.py", "zone.py", os.path.join("styles", "hanoi.py"), os.path.join("..", "data", "raw", "landmarks", "ha-noi", "road_clear.json")):
        if os.path.exists(os.path.join(HERE, f)):             # road_clear.json may be absent (deleting it = old roads)
            h.update(f.encode()); h.update(open(os.path.join(HERE, f), "rb").read())
    return h.hexdigest()[:8]


def occupied_trees(rc, t, gen):
    """Blender-frame (x, y) trunks of the 8 neighbour tiles already built with this tree recipe (trees.done holds `gen`)."""
    out = []
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            n = (t[0] + dx, t[1] + dz)
            if n == t:
                continue
            nd = TL.work_dir(n, rc.id)
            mk = os.path.join(nd, "trees.done")
            if os.path.exists(mk) and open(mk).read().strip() == gen and os.path.exists(os.path.join(nd, "trees.json")):
                out += [(tr["x"], -tr["z"]) for tr in json.load(open(os.path.join(nd, "trees.json"), encoding="utf8"))["trees"]]
    return sorted(out)


def step_trees(rc, t, wd):
    """Trees of the tile (docs/D18_PLAN.md 2.5): trees.place_trees on rect + TREE_PAD with the prep.pkl context, then the ones whose trunk is in the rect.
    Writes trees.json (+ trees_debug.json with src/rule for check_trees.py); returns the recipe id for the done marker."""
    use_style(rc)
    set_osm(rc, t)                              # OSM tree nodes come from the tile's source (a resumed run has no source set yet)
    P = load_prep(wd)
    gen = trees_gen()
    occ = occupied_trees(rc, t, gen)
    lst, n_osm = T.place_trees(P["lake"], P["roads"], P["buildings"], P["green"], rect_b(t), occupied=occ, pad=T.TREE_PAD)
    info = T.place_trees.LAST
    keep = ("src", "rule")
    obj = {"trees": [{k: v for k, v in tr.items() if k not in keep} for tr in lst],
           "info": "x,z scene metres (+X east, -Z north), y ground, h height m, r crown radius m, s species id, v variant index of that species, yaw rad (rotation about +Y; lean toward water already applied) in trees_models.glb nodes <s>_v<v>; scale = h / variant H (assets/trees/lib.json)"}
    TL.write_atomic(os.path.join(wd, "trees.json"), TL.dump_json(obj))
    TL.write_atomic(os.path.join(wd, "trees_debug.json"), TL.dump_json([{"x": tr["x"], "z": tr["z"], "s": tr["s"], "src": tr["src"], "rule": tr["rule"]} for tr in lst]))
    log(TL.tkey(t), "trees", len(lst), "(osm %d) candidates %d occupied %d changed-by-occupied %d" % (n_osm, info["candidates"], info["occupied"], info["occupied_changed"]))
    return gen
