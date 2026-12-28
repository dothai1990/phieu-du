"""D18 / S1: split the existing per-cell outputs into 200 m load tiles (pure Python, no bpy: build_city.step_tiles does the Blender part).

Layout (docs/D18_PLAN.md 1.1; contract = pipeline/README.md "Hợp đồng D18 tile"):
  web/assets/regions/<id>/region.json
  web/assets/regions/<id>/tiles/<tx>_<tz>/{city.glb, near.glb, props.json, trees.json, tile.json}
  web/assets/regions/<id>/features/{water.glb, landmarks.glb}
  web/assets/materials.glb                      shared texture/material carrier (tile glb files carry NO images)
Cell = 100 m (names/seeds/owners unchanged), tile = 2x2 cells: tx = floor(ix/2). Scene metres: tile rect = [tx*200, tz*200, +200, +200] in (x, z).
"""
import hashlib, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo  # noqa: E402

ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "web", "assets")
WORK = os.path.join(ROOT, "data", "work")
CELL, TILE, BLOCK = 100, 200, 800
TILE_FORMAT = "s1-1"             # bump when the file layout/export recipe changes (part of `gen`)
REGION_ID = "ha-noi"
FEATURE_NODES = ("Ground_Base", "Water", "Embankment")     # region-wide meshes -> features/water.glb
CITY_RE = re.compile(r"^(Bldg|Ground|Detail)_(-?\d+)_(-?\d+)(_NoCol)?$")
NEAR_RE = re.compile(r"^Near_(-?\d+)_(-?\d+)_NoCol$")
_CSIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def tile_of_cell(ix, iz):
    return (ix // 2, iz // 2)                  # floor division: negative cells are right


def tile_of_xz(x, z):
    return (math.floor(x / TILE), math.floor(z / TILE))


def tkey(t):
    return "%d_%d" % tuple(t)


def rect_of(t):
    return [t[0] * TILE, t[1] * TILE, (t[0] + 1) * TILE, (t[1] + 1) * TILE]


def region_dir(rid=REGION_ID):
    return os.path.join(ASSETS, "regions", rid)


def tile_dir(t, rid=REGION_ID):
    return os.path.join(region_dir(rid), "tiles", tkey(t))


def work_dir(t, rid=REGION_ID):
    return os.path.join(WORK, rid, "tiles", tkey(t))


# ---------------------------------------------------------------- small io helpers
def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_atomic(path, data):
    """bytes -> path via .tmp + os.replace; returns True when the content changed (identical content is not rewritten)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and open(path, "rb").read() == data:
        return False
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    return True


def dump_json(obj, indent=None):
    s = json.dumps(obj, ensure_ascii=False, indent=indent, separators=(",", ":") if indent is None else None)
    return (s + "\n").encode("utf8")          # LF, like the rest of the repo


def fingerprint(paths, extra=""):
    """sha1 over names + content of input files (what a tile export reads) + a recipe string."""
    h = hashlib.sha1(extra.encode("utf8"))
    for p in paths:
        h.update(os.path.basename(p).encode("utf8"))
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
    return h.hexdigest()


def osm_snapshot_id(rid=REGION_ID):
    """sha8 of the OSM snapshot the cells were built from (the region's base snapshot <layer>.json files; same value as before the P2 move)."""
    import region as R                            # lazy: region.py imports this module for the grid constants
    d = R.load(rid).base_osm_dir()
    h = hashlib.sha256()
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".json"):
            h.update(f.encode()); h.update(sha256_file(os.path.join(d, f)).encode())
    return h.hexdigest()[:8]


# ---------------------------------------------------------------- GLB inspection (JSON chunk only)
def glb_json(path):
    with open(path, "rb") as f:
        head = f.read(20)
        n = int.from_bytes(head[12:16], "little")
        return json.loads(f.read(n).decode("utf8"))


def glb_stats(path):
    """tris, gpu (decoded attribute + index bytes, from accessor definitions), aabb [x0,y0,z0,x1,y1,z1], mesh node names + per-node tris, material names, scene root names."""
    j = glb_json(path)
    acc = j["accessors"]
    tris, gpu, per, lo, hi = 0, 0, {}, [1e18] * 3, [-1e18] * 3
    for nd in j.get("nodes", []):
        if "mesh" not in nd:
            continue
        nt = 0
        for pr in j["meshes"][nd["mesh"]]["primitives"]:
            for a in list(pr["attributes"].values()) + ([pr["indices"]] if "indices" in pr else []):
                A = acc[a]
                gpu += A["count"] * _NCOMP[A["type"]] * _CSIZE[A["componentType"]]
            if "indices" in pr and pr.get("mode", 4) == 4:
                nt += acc[pr["indices"]]["count"] // 3
            P = acc[pr["attributes"]["POSITION"]]
            if "min" in P:
                lo = [min(a, b) for a, b in zip(lo, P["min"])]; hi = [max(a, b) for a, b in zip(hi, P["max"])]
        per[nd.get("name", "")] = nt; tris += nt
    return {"tris": tris, "gpu": gpu, "aabb": (lo + hi) if lo[0] < 1e17 else None, "nodes": per,
            "materials": [m.get("name") for m in j.get("materials", [])], "images": len(j.get("images", [])),
            "roots": [j["nodes"][i].get("name", "") for i in j["scenes"][j.get("scene", 0)]["nodes"]]}


def out_round(v, up):
    return (math.ceil(v * 100) if up else math.floor(v * 100)) / 100.0


def union_aabb(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    lo = [min(b[i] for b in boxes) for i in range(3)]; hi = [max(b[i] for b in boxes) for i in range(3, 6)]
    return [out_round(v, False) for v in lo] + [out_round(v, True) for v in hi]


# ---------------------------------------------------------------- what to export (single source for build_city.step_export + step_tiles)
def export_names(cells_dir):
    """Node names of the v1 city.glb in export order: Bldg_/Ground_/Detail_<cell>(_NoCol), Ground_Base, Water, Embankment."""
    fs = sorted(os.listdir(cells_dir))
    names = sorted(f[:-4] for f in fs if f.endswith(".npz") and not f.startswith(("TreeModel", "Wire_", "Side_", "Near_")) and not f.endswith(".tmp.npz"))
    for f in fs:                                  # cells with sidewalks only still need a Ground_<cell>
        if f.startswith("Side_") and f.endswith(".npz") and "Ground_" + f[5:-4] not in names:
            names.append("Ground_" + f[5:-4])
    for f in fs:                                  # cells that only have wires/bikes get their own Detail_<cell>_NoCol
        if f.startswith("Wire_") and f.endswith(".npz"):
            nm = "Detail_" + f[5:-4] + "_NoCol"
            if nm not in names:
                names.append(nm)
    return names


def city_paths(cells_dir, nm):
    """npz files merged into node `nm` (Detail_ + Wire_, Ground_ + Side_)."""
    paths = [os.path.join(cells_dir, nm + ".npz")]
    if nm.startswith("Detail_"):
        paths = [p for p in paths + [os.path.join(cells_dir, "Wire_" + nm[7:-6] + ".npz")] if os.path.exists(p)]
    elif nm.startswith("Ground_") and nm != "Ground_Base":
        paths = [p for p in paths + [os.path.join(cells_dir, "Side_" + nm[7:] + ".npz")] if os.path.exists(p)]
    return paths


def split_city(names):
    """-> ({tile: [node names]}, [feature node names])."""
    per, feat = {}, []
    for nm in names:
        m = CITY_RE.match(nm)
        if not m:
            feat.append(nm)
            continue
        per.setdefault(tile_of_cell(int(m.group(2)), int(m.group(3))), []).append(nm)
    return per, [n for n in feat]


def split_near(cells_dir):
    per = {}
    for f in sorted(os.listdir(cells_dir)):
        m = NEAR_RE.match(f[:-4]) if f.endswith(".npz") and not f.endswith(".tmp.npz") else None
        if m:
            per.setdefault(tile_of_cell(int(m.group(1)), int(m.group(2))), []).append(f[:-4])
    return per


def split_props(cells_dir):
    """RoofProps_<ix>_<iz>.json (Blender coords) -> {tile of the lot's cell: [{t,x,y,z,ry,s}]}, same item recipe/order as build_city.step_props."""
    per = {}
    for f in sorted(os.listdir(cells_dir)):
        m = re.match(r"^RoofProps_(-?\d+)_(-?\d+)\.json$", f)
        if not m:
            continue
        t = tile_of_cell(int(m.group(1)), int(m.group(2)))
        for p in json.load(open(os.path.join(cells_dir, f))):
            per.setdefault(t, []).append({"t": p["t"], "x": p["x"], "y": p["z"], "z": -p["y"], "ry": p["ry"], "s": p["s"]})
    return per


PROPS_INFO = "x,z scene metres (+X east, -Z north), y = roof top, ry rotation about +Y (rad), s scale; t = node Prop_<t> in props.glb (shared). Tile = tile of the lot's cell"


def split_trees(trees_json):
    d = json.load(open(trees_json, encoding="utf8"))
    per = {}
    for tr in d["trees"]:
        per.setdefault(tile_of_xz(tr["x"], tr["z"]), []).append(tr)         # owner = trunk position (plan 2.3)
    return per, d.get("info", "")


# ---------------------------------------------------------------- tile.json / region.json
def file_row(path, rel, **extra):
    r = {"file": rel, "bytes": os.path.getsize(path), "sha256": sha256_file(path)}
    r.update(extra)
    return r


def write_tile_json(t, gen, osm, cells, rid=REGION_ID):
    """Collect the files of tile t, write tiles/<t>/tile.json (atomic, only when changed), return the row."""
    d = tile_dir(t, rid)
    files, boxes = {}, []
    for kind, fn in (("city", "city.glb"), ("near", "near.glb")):
        p = os.path.join(d, fn)
        if os.path.exists(p):
            st = glb_stats(p)
            files[kind] = file_row(p, "tiles/%s/%s" % (tkey(t), fn), tris=st["tris"], gpu=st["gpu"], nodes=len(st["nodes"]))
            boxes.append(st["aabb"])
    for kind, fn, key in (("props", "props.json", "props"), ("trees", "trees.json", "trees"), ("bikes", "bikes.json", "bikes")):
        p = os.path.join(d, fn)
        if os.path.exists(p):
            files[kind] = file_row(p, "tiles/%s/%s" % (tkey(t), fn), n=len(json.load(open(p, encoding="utf8"))[key]))
    box = union_aabb(boxes)
    if box is None:                                   # tile with only props/trees: flat box over the rect
        r = rect_of(t)
        box = [r[0], 0, r[1], r[2], 0, r[3]]
    row = {"t": list(t), "rect": rect_of(t), "aabb": box, "gen": gen, "osm": osm, "files": files}
    write_atomic(os.path.join(d, "tile.json"), dump_json(dict(row, version=2, region=rid, cells=cells), indent=1))
    return row


def feature_rows(rid=REGION_ID):
    out = {}
    for key, fn in (("water", "water.glb"), ("landmarks", "landmarks.glb")):
        p = os.path.join(region_dir(rid), "features", fn)
        if os.path.exists(p):
            st = glb_stats(p)
            out[key] = file_row(p, "features/" + fn, tris=st["tris"], gpu=st["gpu"], nodes=sorted(st["roots"]))
    return out


def region_bbox(rc):
    """{south, west, north, east} of a region config: union of its bbox areas; areas given as tile lists (shared frame) -> lat/lon of their tile rects."""
    bbs = [a["bbox"] for a in rc.areas if "bbox" in a]
    if bbs:
        return {"south": min(b["south"] for b in bbs), "west": min(b["west"] for b in bbs), "north": max(b["north"] for b in bbs), "east": max(b["east"] for b in bbs)}
    bb = [rc.tile_bbox(t, 0) for t in rc.area_tiles()]
    return ({"south": min(b[0] for b in bb), "west": min(b[1] for b in bb), "north": max(b[2] for b in bb), "east": max(b[3] for b in bb)} if bb else
            {"south": geo.BBOX[0], "west": geo.BBOX[1], "north": geo.BBOX[2], "east": geo.BBOX[3]})


def build_region(rid=REGION_ID, attribution=None, rc=None):
    """region.json from the tile.json files on disk (+ feature glbs). Returns the dict; writes it atomically.
    name / origin / bbox / style / spawns come from the region config `rc` (pipeline/regions/<rid>.json, loaded when None; ha-noi gives the same bytes as the old constants).
    attribution None: ha-noi = the manifest.json one (as before), any other region = its config's."""
    if rc is None:
        import region as R                            # lazy: region.py imports this module for the grid constants
        rc = R.load(rid)
    td = os.path.join(region_dir(rid), "tiles")
    rows, cells = [], []
    for d in sorted(os.listdir(td)) if os.path.isdir(td) else []:
        p = os.path.join(td, d, "tile.json")
        if not os.path.exists(p):
            continue
        r = json.load(open(p, encoding="utf8"))
        for c in r["cells"].get("city", []) + r["cells"].get("near", []):
            cells.append(c)
        rows.append({k: r[k] for k in ("t", "rect", "aabb", "gen", "osm", "files")})
    rows.sort(key=lambda r: (r["t"][0], r["t"][1]))
    ts = [r["t"] for r in rows]
    feats = feature_rows(rid)
    if attribution is None and rid == REGION_ID:
        mp = os.path.join(ASSETS, "manifest.json")
        attribution = json.load(open(mp, encoding="utf8")).get("attribution") if os.path.exists(mp) else None
    if attribution is None:
        attribution = list(rc.attribution)
    reg = {"version": 2, "id": rid, "name": rc.name,
           "origin": {"lat": rc.geo.lat0, "lon": rc.geo.lon0}, "projection": "tangent-v1", "axes": "+X east,+Y up,-Z north", "waterY": geo.WATER_Y,
           "cell": CELL, "tile": TILE, "block": BLOCK,
           "cellRange": ([min(c[0] for c in cells), min(c[1] for c in cells), max(c[0] for c in cells), max(c[1] for c in cells)] if cells else None),
           "tileRange": ([min(t[0] for t in ts), min(t[1] for t in ts), max(t[0] for t in ts), max(t[1] for t in ts)] if ts else None),
           "bbox": region_bbox(rc),
           "style": rc.style,
           "tiles": rows, "far": [], "features": feats, "spawns": rc.spawns,
           "totalBytes": sum(f["bytes"] for r in rows for f in r["files"].values()) + sum(f["bytes"] for f in feats.values()),
           "attribution": attribution or ["© OpenStreetMap contributors (ODbL)"]}
    write_atomic(os.path.join(region_dir(rid), "region.json"), dump_json(reg, indent=1))
    return reg


if __name__ == "__main__":      # python pipeline/tiles.py  -> rebuild region.json from the tile.json files (no Blender)
    r = build_region()
    print("region.json:", len(r["tiles"]), "tiles", r["totalBytes"], "bytes")
