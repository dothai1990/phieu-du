"""Validate the D18 tile export (S1): python pipeline/check_tiles.py [--region ha-noi] [--fast] [--no-v1]
Pure Python (reads GLB JSON chunks only). `--stage DIR` = validate staged P3a tiles (DIR/regions/<id>/, see build_city.py --region) instead of web/assets. Checks: region.json/tile.json/manifest v2 schema, files + bytes + sha256 (skip sha with --fast),
every cell exactly once and in its own tile, tile glb carry no images and only materials present in materials.glb, per-node triangle counts and
attribute sets equal the v1 single files (city.glb, near_detail.glb), props/trees union == v1 roofprops.json/trees.json. Exit 1 on any error.
D31 clutter: a tile near.glb node Near_<c>_NoCol also holds the cell's Near_<c>_Clut / _ClutW npz (facade clutter, pole tangles); v1 near_detail.glb has none,
so the near comparison with v1 allows exactly that: nodes of clutter-only cells, and tris between v1 and v1 + the clutter npz tris of data/work/cells."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tiles as TL  # noqa: E402

ERR, WARN = [], []
LEGACY_CLUT_RE = re.compile(r"^(Clut|ClutW)_(-?\d+)_(-?\d+)(_NoCol)?$")      # D31 first test build named the clutter nodes like this (current code merges them into Near_<c>_NoCol)


def err(m):
    ERR.append(m)


def load(p):
    return json.load(open(p, encoding="utf8"))


def clutter_tris(cdir):
    """{Near_<c>_NoCol: triangles of its Near_<c>_Clut + Near_<c>_ClutW npz} of a cells dir (D31 clutter layer); None when the dir does not exist."""
    if not os.path.isdir(cdir):
        return None
    import numpy as np
    out = {}
    for f in os.listdir(cdir):
        m = re.match(r"^Near_(-?\d+)_(-?\d+)_Clut(W?)\.npz$", f)
        if m:
            nm = "Near_%s_%s_NoCol" % m.group(1, 2)
            out[nm] = out.get(nm, 0) + int(np.load(os.path.join(cdir, f))["pos"].size // 9)
    return out


def node_attrs(path):
    """{node name: sorted attribute names of its first primitive} + per-node tris."""
    j = TL.glb_json(path)
    out = {}
    for nd in j["nodes"]:
        if "mesh" in nd:
            out[nd["name"]] = sorted(j["meshes"][nd["mesh"]]["primitives"][0]["attributes"])
    return out, j


GROUND_TOL, BUILD_TOL = 12.0, 30.0       # m beyond the tile rect: ground/roads are cut AT the rect (P3a; cap corners of wide roads reach a few m), buildings may overhang by owner rule


def node_boxes(path):
    """{node name: [x0,y0,z0,x1,y1,z1]} from POSITION accessor min/max (Draco keeps them)."""
    j = TL.glb_json(path)
    out = {}
    for nd in j["nodes"]:
        if "mesh" not in nd:
            continue
        lo, hi = [1e18] * 3, [-1e18] * 3
        for pr in j["meshes"][nd["mesh"]]["primitives"]:
            P = j["accessors"][pr["attributes"]["POSITION"]]
            if "min" in P:
                lo = [min(a, b) for a, b in zip(lo, P["min"])]; hi = [max(a, b) for a, b in zip(hi, P["max"])]
        out[nd["name"]] = lo + hi
    return out


def overflow(path, rc, strict_ground=False):
    """Messages for nodes whose geometry leaves the tile rect [x0,z0,x1,z1]: ground nodes (Ground_*) beyond GROUND_TOL, building-owned nodes
    (Bldg_/Detail_/Near_) beyond BUILD_TOL. Ground over-reach is a defect of centroid-gathered ground (v1) -> `ground` messages; building overhang
    is allowed by the owner rule (building belongs to the tile of its centroid) -> `building` messages. Returns (ground, building) lists when strict_ground."""
    g, b = [], []
    for nm, bb in node_boxes(path).items():
        tol = GROUND_TOL if nm.startswith("Ground_") else BUILD_TOL
        if bb[0] < rc[0] - tol or bb[3] > rc[2] + tol or bb[2] < rc[1] - tol or bb[5] > rc[3] + tol:
            (g if nm.startswith("Ground_") else b).append(nm)
    if strict_ground:
        return g, b
    out = []
    if g:
        out.append("ground >%g m outside rect (centroid-gathered, fixed by the P3a tile build): %s %s" % (GROUND_TOL, os.path.basename(os.path.dirname(path)) + "/" + os.path.basename(path), g[:3]))
    if b:
        out.append("building overhang >%g m outside rect (owner rule allows it): %s %s" % (BUILD_TOL, os.path.basename(os.path.dirname(path)) + "/" + os.path.basename(path), b[:3]))
    return out


SHIFT_KINDS = ("Bldg", "Detail", "Near")      # nodes whose cell is picked by the lot (v1: one point of the lot, tiles: owner tile of its buildings, cell clamped into the tile): lots at tile edges change cell
V1_ONLY = ("Ground_Base",)                    # v1 single base quad; tiles carry Ground_Base_<tx>_<tz> (rect - water) instead
BAKED = {"_AO", "_GI"}                        # D31 baked light: tile near nodes carry it (build_city passes the height map), v1 step_near does not
SUM_TOL, MOVE_TOL, NODE_FRAC = 0.001, 0.03, 0.03   # shift kinds: total within 0.1 % (measured 3 of 1.04M tris); tris that changed cell <= 3 % (measured 1.7 %); one-sided nodes <= 3 % of nodes (measured 1.3 %)
RIM, GROUND_MAX, GROUND_LOW = 2, 3.0, 8                        # tile grid = bbox rounded up to whole tiles: Ground nodes only in tiles lie <= 2 cells from the grid edge; D31 street ground (kerbs, 1.4 m pavement, paint) is 2.4x v1 (limit 3x); a tile Ground node may lose <= 8 tris (tile clip of a sliver cell: Ground_-2_7 20 -> 14)
CLUT_SLACK = 0.05                             # ClutW tangles near the region edge are not clipped at v1 BOUNDS: +1.9 % measured (limit 5 %); Old Quarter poles + street lamps ARE clipped (tilebuild clip=, 2026-12-30)
TREE_V1_MIN = 0.75                            # share of v1 trees.json found in the tile trees (measured 79 %: the OSM trees)
TREE_MOVE = 5.1                               # trees.off_road() moves an OSM tree off the carriageway by <= 5 m: a v1 tree counts as present when a tile tree is this close


def cell_of(nm):
    """(prefix, (ix, iz)) of Bldg_/Ground_/Detail_/Near_ nodes, else (prefix, None)."""
    m = re.match(r"^(Bldg|Detail|Near|Ground)_(-?\d+)_(-?\d+)", nm)
    return (m.group(1), (int(m.group(2)), int(m.group(3)))) if m else (nm.split("_")[0], None)


def compare_v1(kind, v1n, v1a, mine, clut, cr):
    """Tile nodes vs v1 file, per node family (prefix), each difference by design and bounded. v1n {node: tris}, v1a {node: attrs}, mine {node: (tris, attrs)},
    clut {Near_<c>_NoCol: clutter tris} | None, cr = region cellRange [x0, z0, x1, z1]. Returns (errors, one summary line)."""
    out, rows = [], []
    v1n = {n: t for n, t in v1n.items() if n not in V1_ONLY}
    fam = {}
    for n in set(v1n) | set(mine):
        fam.setdefault(cell_of(n)[0], []).append(n)
    for pre, names in sorted(fam.items()):
        a = {n: v1n[n] for n in names if n in v1n}
        b = {n: mine[n][0] for n in names if n in mine}
        sa, sb = sum(a.values()), sum(b.values())
        both, only_v, only_t = sorted(set(a) & set(b)), sorted(set(a) - set(b)), sorted(set(b) - set(a))
        rows.append("%s %d/%d" % (pre, sb, sa))
        for n in both:                       # attributes: equal; near tiles may add the baked light
            ta, va = set(mine[n][1]), set(v1a[n])
            if not ((va <= ta and ta - va <= BAKED) if pre == "Near" else ta == va):
                out.append("%s node %s attrs %s vs v1 %s" % (kind, n, sorted(ta), sorted(va))); break
        if pre not in SHIFT_KINDS and pre != "Ground":      # Water, Embankment ...: identical
            if only_v or only_t:
                out.append("%s %s node set differs from v1: only-v1 %s only-tiles %s" % (kind, pre, only_v[:5], only_t[:5]))
            bad = [n for n in both if a[n] != b[n]]
            if bad:
                out.append("%s node %s differs from v1 (%d vs %d tris)" % (kind, bad[0], b[bad[0]], a[bad[0]]))
        elif pre == "Ground":
            if only_v:
                out.append("%s Ground nodes only in v1: %s" % (kind, only_v[:5]))
            for n in only_t:                 # outside the v1 bbox: must be on the rim of the tile grid
                ix, iz = cell_of(n)[1]
                if min(ix - cr[0], cr[2] - ix, iz - cr[1], cr[3] - iz) > RIM:
                    out.append("%s %s is only in tiles but %d+ cells inside the grid (v1 covers it)" % (kind, n, RIM + 1)); break
            low = [n for n in both if b[n] < a[n] - GROUND_LOW]
            if low:
                out.append("%s %s has fewer tris than v1 (%d vs %d): tile ground only adds street detail (slack %d)" % (kind, low[0], b[low[0]], a[low[0]], GROUND_LOW))
            if sb > GROUND_MAX * sa:
                out.append("%s Ground tris %d > %gx v1 %d (D31 street ground is ~2.4x)" % (kind, sb, GROUND_MAX, sa))
        else:                                # Bldg / Detail / Near: lots at tile edges change cell
            cells_b = {cell_of(n)[1] for n in b}; cells_a = {cell_of(n)[1] for n in a}
            near_ = lambda c, S: any((c[0] + i, c[1] + j) in S for i in range(-2, 3) for j in range(-2, 3))  # noqa: E731
            lone = [n for n in only_v if not near_(cell_of(n)[1], cells_b)] + \
                   [n for n in only_t if not near_(cell_of(n)[1], cells_a) and not (pre == "Near" and clut is not None and n in clut)]
            if lone:
                out.append("%s %s node has no same-kind node within 2 cells on the other side: %s" % (kind, pre, lone[:5]))
            if len(only_v) + len(only_t) > max(3, NODE_FRAC * len(a)) + (sum(1 for n in only_t if pre == "Near" and clut and n in clut)):
                out.append("%s %s: %d one-sided nodes (only-v1 %s only-tiles %s)" % (kind, pre, len(only_v) + len(only_t), only_v[:4], only_t[:4]))
            if pre == "Near":                # tile = v1 + the cell clutter (+ CLUT_SLACK on ClutW at the region edge)
                cl = sum(clut.values()) if clut else 0
                hi = sa + int(cl * (1 + CLUT_SLACK))
                if sb < sa or (clut is not None and sb > hi):
                    out.append("%s Near tris %d outside v1 %d .. %d (clutter %d x %.2f)" % (kind, sb, sa, hi, cl, 1 + CLUT_SLACK))
            else:
                moved = sum(max(0, b[n] - a[n]) for n in both) + sum(b[n] for n in only_t)
                if abs(sb - sa) > SUM_TOL * sa:
                    out.append("%s %s tris %d != v1 %d (> %.1f %%)" % (kind, pre, sb, sa, SUM_TOL * 100))
                if moved > MOVE_TOL * sa:
                    out.append("%s %s: %d tris sit in another cell than in v1 (> %.0f %% of %d)" % (kind, pre, moved, MOVE_TOL * 100, sa))
    return out, "%s vs v1 (tiles/v1 tris): %s" % (kind, ", ".join(rows))


def check_stage(root, rid):
    """python pipeline/check_tiles.py --stage DIR : staged P3a tiles (DIR/regions/<id>/..., no manifest, no v1 comparison): tile.json rows, bytes/sha256,
    cells of each node inside its own tile and unique, no images, materials in materials.glb, ground nodes cut at the rect (ERROR when > GROUND_TOL)."""
    base = os.path.join(root, "regions", rid)
    mp = os.path.join(root, "materials.glb")
    carrier = set(TL.glb_stats(mp)["materials"]) if os.path.exists(mp) else set()
    if not carrier:
        err("materials.glb missing in " + root)
    td = os.path.join(base, "tiles")
    seen, n = {}, 0
    for d in sorted(os.listdir(td)) if os.path.isdir(td) else []:
        tj = os.path.join(td, d, "tile.json")
        if not os.path.exists(tj):
            err("missing tile.json " + d); continue
        r = load(tj); t = tuple(r["t"])
        if TL.tkey(t) != d or r["rect"] != TL.rect_of(t):
            err("tile.json t/rect mismatch " + d)
        for kind, f in r["files"].items():
            p = os.path.join(base, f["file"])
            if not os.path.exists(p) or os.path.getsize(p) != f["bytes"] or TL.sha256_file(p) != f["sha256"]:
                err("bytes/sha256 mismatch " + f["file"]); continue
            n += 1
            if kind not in ("city", "near"):
                continue
            st = TL.glb_stats(p)
            if st["images"]:
                err("tile glb must carry no images: " + f["file"])
            if set(st["materials"]) - carrier:
                err("%s uses materials absent from materials.glb: %s" % (f["file"], sorted(set(st["materials"]) - carrier)))
            if kind == "near" and any("NORMAL" in x for x in node_attrs(p)[0].values()):
                err("near glb must have no NORMAL " + f["file"])
            g, b = overflow(p, r["rect"], True)
            if g:
                err("ground leaves the tile rect by > %g m in %s: %s" % (GROUND_TOL, f["file"], g[:3]))
            if b:
                WARN.append("building overhang > %g m (owner rule) in %s: %s" % (BUILD_TOL, f["file"], b[:3]))
            for nm in st["nodes"]:
                m = TL.CITY_RE.match(nm) or TL.NEAR_RE.match(nm) or LEGACY_CLUT_RE.match(nm) or re.match(r"^Ground_Base_(-?\d+)_(-?\d+)$", nm)
                if not m:
                    err("unexpected node %s in %s" % (nm, f["file"])); continue
                g_ = m.groups()
                if nm.startswith("Ground_Base_"):
                    if (int(g_[0]), int(g_[1])) != t:
                        err("%s is in the wrong tile %s" % (nm, d))
                    key = (nm, )
                else:
                    cell = (int(g_[1]), int(g_[2])) if not nm.startswith("Near_") else (int(g_[0]), int(g_[1]))
                    if TL.tile_of_cell(*cell) != t:
                        err("node %s is in the wrong tile %s" % (nm, d))
                    key = (nm.split("_")[0], cell)
                if key in seen:
                    err("%s appears twice (%s, %s)" % (nm, seen[key], d))
                seen[key] = d
    print("stage %s: %d tile files checked, %d nodes" % (root, n, len(seen)))
    for w in WARN[:10]:
        print("warn:", w)
    for e in ERR[:30]:
        print("ERROR:", e)
    print("check_tiles --stage:", "FAIL (%d errors)" % len(ERR) if ERR else "PASS")
    sys.exit(1 if ERR else 0)


def main():
    a = sys.argv[1:]
    rid = a[a.index("--region") + 1] if "--region" in a else TL.REGION_ID
    if "--stage" in a:
        check_stage(os.path.abspath(a[a.index("--stage") + 1]), rid)
    fast, nov1 = "--fast" in a, "--no-v1" in a
    A = TL.ASSETS
    rp = os.path.join(A, "regions", rid, "region.json")
    if not os.path.exists(rp):
        print("FAIL: missing", rp); sys.exit(1)
    reg = load(rp)
    for k in ("version", "id", "origin", "projection", "axes", "waterY", "cell", "tile", "block", "cellRange", "bbox", "tiles", "far", "features", "spawns", "attribution"):
        if k not in reg:
            err("region.json lacks key " + k)
    if reg.get("cell") != TL.CELL or reg.get("tile") != TL.TILE:
        err("cell/tile size differs from tiles.py")
    # materials carrier
    mpath = os.path.join(A, "materials.glb")
    carrier = set(TL.glb_stats(mpath)["materials"]) if os.path.exists(mpath) else set()
    if not carrier:
        err("web/assets/materials.glb missing/empty")
    seen = {"Bldg": {}, "Ground": {}, "Detail": {}, "Near": {}, "Clut": {}, "ClutW": {}}      # kind -> {cell: tile key}
    legacy = {"city": 0, "near": 0}                                 # tris of legacy Clut_/ClutW_ nodes (not in v1)
    tot = {"city": [0, 0], "near": [0, 0]}                          # [tris, bytes]
    v2nodes = {"city": {}, "near": {}}                              # node -> (tris, attrs) across tiles
    n_files = 0
    keys = set()
    for r in reg["tiles"]:
        t = tuple(r["t"]); tk = TL.tkey(t)
        if tk in keys:
            err("duplicate tile " + tk)
        keys.add(tk)
        if r["rect"] != TL.rect_of(t):
            err("rect mismatch " + tk)
        tj = os.path.join(A, "regions", rid, "tiles", tk, "tile.json")
        if not os.path.exists(tj):
            err("missing tile.json " + tk)
        else:
            t2 = load(tj)
            if {k: t2[k] for k in ("t", "rect", "aabb", "gen", "osm", "files")} != {k: r[k] for k in ("t", "rect", "aabb", "gen", "osm", "files")}:
                err("tile.json differs from region.json row " + tk)
        for d in os.listdir(os.path.join(A, "regions", rid, "tiles", tk)):
            if ".tmp" in d:
                err("leftover temp file %s/%s" % (tk, d))
        if not r["aabb"] or r["aabb"][0] > r["aabb"][3] or r["aabb"][1] > r["aabb"][4] or r["aabb"][2] > r["aabb"][5]:
            err("bad aabb " + tk)
        for kind, f in r["files"].items():
            p = os.path.join(A, "regions", rid, f["file"]); n_files += 1
            if not os.path.exists(p):
                err("missing file " + f["file"]); continue
            if os.path.getsize(p) != f["bytes"]:
                err("size differs " + f["file"])
            elif not fast and TL.sha256_file(p) != f["sha256"]:
                err("sha256 differs " + f["file"])
            if kind in ("city", "near"):
                st = TL.glb_stats(p)
                at, j = node_attrs(p)
                if st["tris"] != f["tris"] or st["gpu"] != f["gpu"]:
                    err("tris/gpu differ from file " + f["file"])
                if st["images"]:
                    err("tile glb must carry no images: " + f["file"])
                if "KHR_draco_mesh_compression" not in j.get("extensionsUsed", []):
                    err("not Draco: " + f["file"])
                bad = set(st["materials"]) - carrier
                if bad:
                    err("%s uses materials absent from materials.glb: %s" % (f["file"], sorted(bad)))
                tot[kind][0] += st["tris"]; tot[kind][1] += f["bytes"]
                if st["aabb"]:       # building overhang tolerance 30 m beyond the rect; box must cover the geometry (0.011 m slack)
                    b, bb = r["aabb"], st["aabb"]
                    if any(bb[i] < b[i] - 0.011 or bb[i + 3] > b[i + 3] + 0.011 for i in range(3)):
                        err("aabb does not cover geometry " + f["file"])
                    for w in overflow(p, r["rect"]):
                        WARN.append(w)
                for nm, nt in st["nodes"].items():
                    gb = re.match(r"^Ground_Base_(-?\d+)_(-?\d+)$", nm)     # tile-only base quad (rect - water): v1 has no such node, keep it out of the v1 comparison
                    if gb:
                        if (int(gb.group(1)), int(gb.group(2))) != t:
                            err("node %s is in the wrong tile %s" % (nm, tk))
                        tot[kind][0] -= nt
                        continue
                    m = TL.CITY_RE.match(nm) or TL.NEAR_RE.match(nm) or LEGACY_CLUT_RE.match(nm)
                    if not m:
                        err("unexpected node %s in %s" % (nm, f["file"])); continue
                    g = m.groups()
                    pre = nm.split("_")[0]
                    cell = (int(g[1]), int(g[2])) if pre != "Near" else (int(g[0]), int(g[1]))
                    if TL.tile_of_cell(*cell) != t:
                        err("node %s is in the wrong tile %s" % (nm, tk))
                    if cell in seen[pre]:
                        err("cell %s of %s appears twice (%s, %s)" % (cell, pre, seen[pre][cell], tk))
                    seen[pre][cell] = tk
                    if pre in ("Clut", "ClutW"):
                        legacy[kind] += nt
                    else:
                        v2nodes[kind][nm] = (nt, at[nm])
                if kind == "near" and any("NORMAL" in x for x in at.values()):
                    err("near glb must have no NORMAL " + f["file"])
    # features
    fe = reg["features"]
    for k, f in fe.items():
        p = os.path.join(A, "regions", rid, f["file"])
        if not os.path.exists(p) or os.path.getsize(p) != f["bytes"]:
            err("feature file missing/size " + k)
        elif not fast and TL.sha256_file(p) != f["sha256"]:
            err("feature sha256 differs " + k)
    if "water" in fe:
        for nm in TL.glb_stats(os.path.join(A, "regions", rid, fe["water"]["file"]))["nodes"]:
            v2nodes["city"][nm] = (TL.glb_stats(os.path.join(A, "regions", rid, fe["water"]["file"]))["nodes"][nm],
                                   node_attrs(os.path.join(A, "regions", rid, fe["water"]["file"]))[0][nm])
    # props / trees union vs v1
    pn = tn = 0
    props_all, trees_all = [], []
    for r in reg["tiles"]:
        d = os.path.join(A, "regions", rid, "tiles", TL.tkey(r["t"]))
        if "props" in r["files"]:
            L = load(os.path.join(d, "props.json"))["props"]; pn += len(L); props_all += L
            if len(L) != r["files"]["props"]["n"]:
                err("props n differs " + TL.tkey(r["t"]))
        if "trees" in r["files"]:
            L = load(os.path.join(d, "trees.json"))["trees"]; tn += len(L); trees_all += L
            if len(L) != r["files"]["trees"]["n"]:
                err("trees n differs " + TL.tkey(r["t"]))
            for tr in L:
                if TL.tile_of_xz(tr["x"], tr["z"]) != tuple(r["t"]):
                    err("tree outside its tile " + TL.tkey(r["t"])); break
    v1 = {}
    if not nov1:
        k = lambda o: json.dumps(o, sort_keys=True)  # noqa: E731
        if os.path.exists(os.path.join(A, "roofprops.json")):
            v = load(os.path.join(A, "roofprops.json"))["props"]
            if sorted(map(k, v)) != sorted(map(k, props_all)):
                err("props union != roofprops.json (%d vs %d)" % (len(props_all), len(v)))
            v1["props"] = len(v)
        if os.path.exists(os.path.join(A, "trees.json")):
            v = load(os.path.join(A, "trees.json"))["trees"]
            # v1 trees.json is owned by build_trees.py (species library, build_city.step_trees skips it), tiles place their own trees per tile (trees.place_trees,
            # incl. D31 street-tree rows): OSM trees are identical, park/infill are re-seeded, rows are tile-only -> compare as "v1 mostly contained", not equal.
            xz = lambda o: (round(o["x"], 2), round(o["z"], 2))  # noqa: E731
            tk_, vk_ = set(map(xz, trees_all)), set(map(xz, v))
            # 2026-12-28: trees.off_road() moves OSM trees standing on the carriageway up to TREE_MOVE m onto the pavement -> match v1 by distance, not exact position
            grid = {}
            for (tx, tz) in tk_:
                grid.setdefault((int(tx // TREE_MOVE), int(tz // TREE_MOVE)), []).append((tx, tz))
            def _near(x, z):
                gx, gz = int(x // TREE_MOVE), int(z // TREE_MOVE)
                return any((px - x) ** 2 + (pz - z) ** 2 <= TREE_MOVE ** 2 for i in (-1, 0, 1) for j in (-1, 0, 1) for (px, pz) in grid.get((gx + i, gz + j), ()))
            hit = sum(1 for (x, z) in vk_ if _near(x, z)) / max(len(vk_), 1)
            if hit < TREE_V1_MIN:
                err("trees: only %.0f %% of v1 trees.json are in the tiles (need >= %.0f %%: OSM trees are the same in both)" % (hit * 100, TREE_V1_MIN * 100))
            if len(trees_all) < len(v):
                err("trees: tiles have fewer trees than v1 (%d vs %d)" % (len(trees_all), len(v)))
            if len(tk_) != len(trees_all):
                err("trees: %d tree positions appear twice in the tile union (a tree is owned by exactly one tile)" % (len(trees_all) - len(tk_)))
            v1["trees"] = len(v)
        for kind, fn in (("city", "city.glb"), ("near", "near_detail.glb")):
            p = os.path.join(A, fn)
            if not os.path.exists(p):
                continue
            st = TL.glb_stats(p); at, _ = node_attrs(p)
            # D31 clutter: tile near nodes also hold the cell's clutter (Near_<c>_Clut/_ClutW, only in the tile path); v1 near_detail.glb has none.
            # clut = {node: clutter tris} from the v1 cells dir (None = dir gone: only the lower bound is checked).
            clut = clutter_tris(os.path.join(TL.WORK, "cells")) if kind == "near" else {}
            if clut is None:
                WARN.append("near: data/work/cells missing, clutter tris of the tile near nodes are not verified (only >= v1)")
            errs, line = compare_v1(kind, st["nodes"], at, v2nodes[kind], clut, reg["cellRange"])
            for e in errs:
                err(e)
            print(line)
            v1[kind] = st["tris"]
    # manifest
    mf = load(os.path.join(A, "manifest.json"))
    for k in ("files", "bbox", "coordinates", "cell", "totalBytes"):
        if k not in mf:
            err("manifest lacks v1 key " + k)
    if mf.get("version") != 2:
        err("manifest.version != 2")
    ent = [x for x in mf.get("regions", []) if x["id"] == rid]
    if not ent:
        err("region not listed in manifest.regions")
    elif os.path.getsize(rp) != ent[0]["bytes"] or ent[0]["file"] != "regions/%s/region.json" % rid:
        err("manifest.regions entry stale (run python pipeline/write_manifest.py)")
    if mf.get("defaultRegion") != rid and ent:
        WARN.append("defaultRegion = " + str(mf.get("defaultRegion")))
    if "materials" not in mf.get("shared", {}):
        err("manifest.shared.materials missing")
    cells = sorted(set(seen["Bldg"]) | set(seen["Ground"]) | set(seen["Detail"]) | set(seen["Near"]))
    print("region %s: %d tiles, %d files, %d cells (Bldg %d Ground %d Detail %d Near %d), props %d, trees %d" %
          (rid, len(reg["tiles"]), n_files, len(cells), len(seen["Bldg"]), len(seen["Ground"]), len(seen["Detail"]), len(seen["Near"]), pn, tn))
    print("tris city %d (+features) near %d | bytes city %d near %d | v1 %s | region bytes %d" % (tot["city"][0], tot["near"][0], tot["city"][1], tot["near"][1], v1, reg["totalBytes"]))
    for w in WARN[:10]:
        print("warn:", w)
    for e in ERR[:30]:
        print("ERROR:", e)
    print("check_tiles:", "FAIL (%d errors)" % len(ERR) if ERR else "PASS")
    sys.exit(1 if ERR else 0)


main()
