"""Data-driven building heights (SPEC D4 + D30): writes data/raw/heights/<region>.json = {osm_id: {h, src, conf}} for buildings WITHOUT OSM height/levels.

Sources, best first (round 2 of docs/research/realdata_feasibility.md):
  google  Open Buildings 2.5D Temporal 2023 (CC BY 4.0, Sirko et al. 2023): median building_height of the 0.5 m raster pixels inside the OSM footprint with
          presence >= 0.5, kept when the footprint's mean presence >= 0.3; calibrated h = 1.81 + 0.80 g. Covers S/SE Asia, Africa, Latin America only.
  gba     GlobalBuildingAtlas LoD1 (CC BY-NC 4.0, TUM; usable per D30): footprint matched at IoU >= 0.4; h = 0.56 + 0.76 gba. Used where Google has no value.
  (none)  -> no entry: zone.levels_of falls back to its seeded guess.
Optional size-class correction from data/raw/heights/calib_*.json (hand-counted tube houses, see _docs). Clamp [1 floor = 3.9 m, 120 m].

Build-time code never needs the network: zone.configure(rc) only reads the JSON. This script is the only thing that downloads, and it resumes:
Google manifests + tile(s) -> data/raw/heights/google/ (LOCAL-ONLY, 1.6 GB per 12.5 km tile, fetched by pipeline/fetch_chunked.py in 32 MB ranges;
a tile already in experiments/realdata/cache/gt_tile/ is hard-linked instead), GBA cut -> data/raw/heights/gba/<region>.json (LOCAL-ONLY).

  python pipeline/heights_sidecar.py ha-noi            build/refresh the sidecar (idempotent; same inputs -> byte-identical file)
  python pipeline/heights_sidecar.py ha-noi --check    dry-run: sources share, floors before/after, round-2 hold-out MAE, sanity (no Blender)
  python pipeline/heights_sidecar.py ha-noi --no-gba   Google only
"""
import argparse, glob, json, math, os, shutil, ssl, subprocess, sys, urllib.parse, urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "GDAL_NUM_THREADS"):
    os.environ.setdefault(_k, "3")   # machine rule: <= 3 threads
import geo  # noqa: E402
import region as RG  # noqa: E402

HDIR = os.path.join(ROOT, "data", "raw", "heights")
GDIR = os.path.join(HDIR, "google")
BDIR = os.path.join(HDIR, "gba")
WORK = os.path.join(ROOT, "data", "work", "heights")
LEGACY_TILES = [os.path.join(ROOT, "experiments", "realdata", "cache", "gt_tile")]
# round-2 GBA cut (bbox S,W,N,E): reused instead of a new S3 read when it covers the region
LEGACY_GBA = (os.path.join(ROOT, "experiments", "realdata", "cache", "gba_full.json"), (21.0205, 105.8445, 21.0365, 105.8595))

GCS = "https://storage.googleapis.com"
BUCKET = "open-buildings-temporal-data"
EPOCH = "2023_06_30"
UA = "hoguom-heights/1.0"
CAL_G = (1.81, 0.80)          # round 2, coefs_full on 157 OSM-tagged buildings (out/v2_eval.json)
CAL_B = (0.56, 0.76)
PX_PRES, MEAN_PRES, GBA_IOU = 0.5, 0.3, 0.4
FLOOR_H = 3.3
H_MIN, H_MAX = FLOOR_H + 0.6, 120.0
CLS = (("small", 150.0), ("mid", 600.0), ("large", 1e18))   # same size classes as zone.levels_of / evallib.clsof
CAL_MIN_N, CAL_MAX_OFF = 8, 6.0


def log(*a):
    print(*a, flush=True)


def low_priority():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
        except Exception:
            pass


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def http_bytes(url, timeout=120):
    r = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(r, context=ssl.create_default_context(), timeout=timeout) as f:
        return f.read()


def osm_tagged(t):
    """True when zone.levels_of takes the OSM branch (same parse + ranges)."""
    try:
        if "height" in t and 2 <= float(str(t["height"]).split()[0].replace(",", ".")) <= 150:
            return True
    except ValueError:
        pass
    try:
        if "building:levels" in t and 1 <= int(float(t["building:levels"])) <= 40:
            return True
    except ValueError:
        pass
    return False


def cls_of(a):
    return next(n for n, lim in CLS if a < lim)


# ---------------------------------------------------------------- buildings
def region_buildings(rc):
    """All non-part OSM buildings of the region's area tiles (deduped by id) with ring (metres, osmdata frame) and ll ring (lat, lon).
    osmdata projects with the linear geo.east_north of the ha-noi origin, so the inverse below is exact for any region."""
    import osmdata as O
    srcs = []
    for t in rc.area_tiles():
        kind, _sid, path = rc.osm_source(t)
        if kind != "missing" and (kind, path) not in srcs:
            srcs.append((kind, path))
    out = {}
    O.use_view(None)
    for kind, path in srcs:
        O.use_source("snapshot" if kind == "snapshot" else "tile", path)
        for b in O.load_buildings():
            if b["part"] or b["id"] in out:
                continue
            b["ll"] = [(geo.ORIGIN_LAT + y / geo.M_PER_DEG_LAT, geo.ORIGIN_LON + x / geo.M_PER_DEG_LON) for x, y in b["ring"]]
            b["area"] = abs(O.area(b["ring"]))
            out[b["id"]] = b
    O.use_source(None)
    return [out[k] for k in sorted(out)]


def bbox_of(blds):
    la = [p[0] for b in blds for p in b["ll"]]
    lo = [p[1] for b in blds for p in b["ll"]]
    return min(la), min(lo), max(la), max(lo)


# ---------------------------------------------------------------- google 2.5D temporal
def utm_epsg(lat, lon):
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) + 1


def google_tiles(bbox, epsg):
    """-> [(url, local_path, (x0, y0, x1, y1) UTM extent)] of the 2023 tiles intersecting bbox (manifests cached in google/manifests/).
    Tiles of neighbouring S2 cells overlap (nodata outside their own cell), so several can intersect one region: see pick in build()."""
    from pyproj import Transformer
    mdir = os.path.join(GDIR, "manifests")
    os.makedirs(mdir, exist_ok=True)
    lst = os.path.join(mdir, "_list_%d_%s.json" % (epsg, EPOCH))
    if not os.path.exists(lst):
        names, tok = [], None
        while True:
            q = {"prefix": "v1/manifests/", "matchGlob": "v1/manifests/*_EPSG_%d_%s.json" % (epsg, EPOCH), "fields": "items(name),nextPageToken"}
            if tok:
                q["pageToken"] = tok
            d = json.loads(http_bytes("%s/storage/v1/b/%s/o?%s" % (GCS, BUCKET, urllib.parse.urlencode(q))))
            names += [i["name"] for i in d.get("items", [])]
            tok = d.get("nextPageToken")
            if not tok:
                break
        atomic_write(lst, json.dumps(sorted(names), indent=1))
    names = json.load(open(lst))
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    s, w, n, e = bbox
    xs, ys = zip(*[tr.transform(lo, la) for la, lo in ((s, w), (s, e), (n, w), (n, e))])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hits = []
    for nm in names:
        p = os.path.join(mdir, os.path.basename(nm))
        if not os.path.exists(p):
            atomic_write(p, http_bytes("%s/%s/%s" % (GCS, BUCKET, nm)).decode("utf-8"))
        m = json.load(open(p))
        pre = m["uriPrefix"].replace("gs://", GCS + "/")
        for ts in m["tilesets"]:
            for src in ts["sources"]:
                a, dm = src["affineTransform"], src["dimensions"]
                tx0, ty1 = a["translateX"], a["translateY"]
                tx1, ty0 = tx0 + dm["width"] * a["scaleX"], ty1 + dm["height"] * a["scaleY"]
                if tx0 < x1 and x0 < tx1 and ty0 < y1 and y0 < ty1:
                    url = pre + src["uris"][0]
                    hits.append((url, os.path.join(GDIR, os.path.basename(src["uris"][0])), (tx0, ty0, tx1, ty1)))
    return sorted(set(hits))


def tile_cached(dest):
    return any(os.path.exists(os.path.join(d, os.path.basename(dest))) and os.path.exists(os.path.join(d, os.path.basename(dest)) + ".done")
               for d in [os.path.dirname(dest)] + LEGACY_TILES)


def ensure_tile(url, dest):
    """Resumable fetch (fetch_chunked.py, 32 MB ranges, .done marker); reuse a finished copy from the round-2 cache by hard link."""
    if os.path.exists(dest) and os.path.exists(dest + ".done"):
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for d in LEGACY_TILES:
        src = os.path.join(d, os.path.basename(dest))
        if os.path.exists(src) and os.path.exists(src + ".done"):
            try:
                os.link(src, dest)
            except OSError:
                shutil.copyfile(src, dest + ".tmp")
                os.replace(dest + ".tmp", dest)
            open(dest + ".done", "w").close()
            log("tile reused from", src)
            return dest
    log("fetching", url, "->", dest, "(resumable; rerun the same command after a cut)")
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    r = subprocess.run([sys.executable, os.path.join(HERE, "fetch_chunked.py"), url, dest], creationflags=flags)
    if r.returncode != 0 or not os.path.exists(dest + ".done"):
        raise SystemExit("tile fetch failed: %s (rerun to resume)" % url)
    return dest


def google_raw(blds, tiles, epsg):
    """-> {id: (g_median_m, mean_presence, n_selected_px)} for buildings whose footprint lies inside a tile."""
    import numpy as np, rasterio
    from pyproj import Transformer
    from rasterio.features import rasterize
    from rasterio.windows import Window
    from shapely.geometry import Polygon
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    polys = {}
    for b in blds:
        xs, ys = tr.transform([p[1] for p in b["ll"]], [p[0] for p in b["ll"]])
        pg = Polygon(list(zip(xs, ys))).buffer(0)
        if not pg.is_empty:
            polys[b["id"]] = pg
    res = {}
    for path in tiles:
        with rasterio.open(path) as ds:
            tf = ds.transform
            groups = {}
            for i, pg in polys.items():
                if i in res:
                    continue
                minx, miny, maxx, maxy = pg.bounds
                c0, c1 = int((minx - tf.c) / tf.a) - 1, int((maxx - tf.c) / tf.a) + 2
                r0, r1 = int((maxy - tf.f) / tf.e) - 1, int((miny - tf.f) / tf.e) + 2
                if c0 < 0 or r0 < 0 or c1 > ds.width or r1 > ds.height:
                    continue
                groups.setdefault((r0 // 2048, c0 // 2048), []).append((i, pg, r0, r1, c0, c1))
            for key in sorted(groups):          # read one window per 1 km block: bounded memory, deterministic order
                g = groups[key]
                R0, R1 = min(x[2] for x in g), max(x[3] for x in g)
                C0, C1 = min(x[4] for x in g), max(x[5] for x in g)
                win = ds.read([2, 3], window=Window(C0, R0, C1 - C0, R1 - R0))   # building_height, building_presence
                H, P = win[0], np.where(win[1] < 0, 0, win[1])
                for i, pg, r0, r1, c0, c1 in g:
                    ltf = tf * rasterio.Affine.translation(c0, r0)
                    shp = (r1 - r0, c1 - c0)
                    m = rasterize([(pg, 1)], out_shape=shp, transform=ltf, fill=0, all_touched=False, dtype="uint8").astype(bool)
                    if not m.any():
                        m = rasterize([(pg, 1)], out_shape=shp, transform=ltf, fill=0, all_touched=True, dtype="uint8").astype(bool)
                    h = H[r0 - R0:r1 - R0, c0 - C0:c1 - C0][m]
                    p = P[r0 - R0:r1 - R0, c0 - C0:c1 - C0][m]
                    sel = h[(p >= PX_PRES) & (h > 0)]
                    if len(sel) == 0:
                        sel = h[h > 0]
                    if len(sel):
                        res[i] = (float(np.median(sel)), float(p.mean()) if len(p) else 0.0, int(len(sel)))
    return res


# ---------------------------------------------------------------- GBA LoD1
def _gba_parquets(bbox):
    s, w, n, e = bbox
    out = []
    for la0 in range(int(math.floor(s / 5) * 5), int(math.floor(n / 5) * 5) + 1, 5):
        for lo0 in range(int(math.floor(w / 5) * 5), int(math.floor(e / 5) * 5) + 1, 5):
            ew = lambda v: ("e%d" if v >= 0 else "w%d") % abs(v)
            ns = lambda v: ("n%d" if v >= 0 else "s%d") % abs(v)
            out.append("%s_%s_%s_%s.parquet" % (ew(lo0), ns(la0 + 5), ew(lo0 + 5), ns(la0)))   # e105_n25_e110_n20 (W/S spelling: verify)
    return out


def gba_rows(rid, bbox):
    """GBA polygons (lon/lat WKT) + height/var for bbox (+100 m), cached in data/raw/heights/gba/<rid>.json."""
    out = os.path.join(BDIR, rid + ".json")
    if os.path.exists(out):
        return json.load(open(out))
    s, w, n, e = bbox
    d = 0.001
    lp, lb = LEGACY_GBA
    if os.path.exists(lp) and lb[0] <= s - d and lb[1] <= w - d and lb[2] >= n + d and lb[3] >= e + d:
        rows = [{"height": r["height"], "var": r.get("var"), "wkt": r["wkt"]} for r in json.load(open(lp))]
        log("gba: reused", lp)
    else:
        import pyarrow.dataset as pds, pyarrow.fs as pafs
        from shapely import wkb
        fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
        rows = []
        for name in _gba_parquets(bbox):
            p = "us-west-2.opendata.source.coop/tge-labs/globalbuildingatlas-lod1/" + name
            log("gba: reading", p)
            ds = pds.dataset(p, filesystem=fs, format="parquet")
            f = ((pds.field("bbox", "xmin") >= w - d) & (pds.field("bbox", "xmax") <= e + d) &
                 (pds.field("bbox", "ymin") >= s - d) & (pds.field("bbox", "ymax") <= n + d))
            for r in ds.to_table(filter=f, columns=["height", "var", "geometry"]).to_pylist():
                rows.append({"height": r["height"], "var": r["var"], "wkt": wkb.loads(bytes(r["geometry"])).wkt})
    rows.sort(key=lambda r: r["wkt"])
    atomic_write(out, json.dumps(rows))
    return rows


def gba_raw(blds, rows):
    """-> {id: (gba_h, var, iou)} for OSM footprints matched at IoU >= GBA_IOU (IoU is invariant under the linear projection)."""
    from shapely import wkt as swkt
    from shapely.geometry import Polygon
    from shapely.ops import transform
    from shapely.strtree import STRtree
    gp = [transform(lambda x, y, z=None: geo.east_north(y, x), swkt.loads(r["wkt"])).buffer(0) for r in rows]
    tree = STRtree(gp)
    res = {}
    for b in blds:
        pg = Polygon(b["ring"]).buffer(0)
        if pg.is_empty or pg.area < 1:
            continue
        best, bi = 0.0, None
        for j in tree.query(pg):
            i = pg.intersection(gp[j]).area
            if i > 0:
                iou = i / (pg.area + gp[j].area - i)
                if iou > best:
                    best, bi = iou, int(j)
        if bi is not None and best >= GBA_IOU and rows[bi]["height"] is not None:
            res[b["id"]] = (float(rows[bi]["height"]), rows[bi].get("var"), best)
    return res


# ---------------------------------------------------------------- calibration
def load_calib():
    """data/raw/heights/calib_*.json (agent D / hand counts). Accepted shapes, merged over all files:
    {"buildings"|"houses"|"items"|"rows": [{"osm_id"|"id": int, "h"|"height"|"height_m"|"truth_h": m  or  "levels"|"floors": n}, ...]} or a bare list;
    optional {"classes": {"small": {"offset": m}}} = a ready offset per size class (wins over fitting)."""
    truth, fixed, files = {}, {}, []
    for p in sorted(glob.glob(os.path.join(HDIR, "calib_*.json"))):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError) as ex:
            log("calib: skip", p, ex)
            continue
        files.append(os.path.basename(p))
        items = d if isinstance(d, list) else next((d[k] for k in ("buildings", "houses", "items", "rows") if isinstance(d.get(k), list)), [])
        for it in items:
            if not isinstance(it, dict) or it.get("conf") == "low":   # agent D shadow guesses (LOO 3.8 m) are too noisy to shift a class
                continue
            i = it.get("osm_id", it.get("id"))
            h = next((it[k] for k in ("h", "height", "height_m", "truth_h") if isinstance(it.get(k), (int, float))), None)
            if h is None:
                n = next((it[k] for k in ("levels", "floors") if isinstance(it.get(k), (int, float))), None)
                h = n * FLOOR_H + 0.6 if n else None
            try:
                i = int(i)
            except (TypeError, ValueError):
                continue
            if h and 2 <= h <= 150:
                truth[i] = float(h)
        if isinstance(d, dict) and isinstance(d.get("classes"), dict):
            for c, v in d["classes"].items():
                if isinstance(v, dict) and isinstance(v.get("offset"), (int, float)):
                    fixed[c] = float(v["offset"])
    return truth, fixed, files


def class_offsets(blds, graw, truth, fixed):
    """Median residual (truth - calibrated google) per size class when >= CAL_MIN_N calib houses; clamped to +-CAL_MAX_OFF m."""
    area = {b["id"]: b["area"] for b in blds}
    res = {}
    for i, t in truth.items():
        if i in graw and i in area and graw[i][1] >= MEAN_PRES:
            res.setdefault(cls_of(area[i]), []).append(t - (CAL_G[0] + CAL_G[1] * graw[i][0]))
    off = {}
    for c, r in res.items():
        if len(r) >= CAL_MIN_N:
            r = sorted(r)
            off[c] = max(-CAL_MAX_OFF, min(CAL_MAX_OFF, r[len(r) // 2] if len(r) % 2 else 0.5 * (r[len(r) // 2 - 1] + r[len(r) // 2])))
    off.update(fixed)
    return off, {c: len(r) for c, r in res.items()}


def estimate(b, graw, braw, off):
    """-> {h, src, conf} or None. conf: google = mean presence x pixel support; gba = 1/(1 + var/4)."""
    g = graw.get(b["id"])
    if g and g[1] >= MEAN_PRES:
        h = CAL_G[0] + CAL_G[1] * g[0] + off.get(cls_of(b["area"]), 0.0)
        conf = min(1.0, g[1]) * min(1.0, g[2] / 16.0)
        src = "google"
    elif b["id"] in braw:
        gh, var, _iou = braw[b["id"]]
        h = CAL_B[0] + CAL_B[1] * gh
        conf = 1.0 / (1.0 + (var or 4.0) / 4.0)
        src = "gba"
    else:
        return None
    return {"h": round(min(max(h, H_MIN), H_MAX), 1), "src": src, "conf": round(conf, 2)}


def dump_sidecar(path, meta, entries):
    lines = ['  "_meta": ' + json.dumps(meta, ensure_ascii=False, sort_keys=True)]
    lines += ['  "%d": %s' % (i, json.dumps(entries[i], sort_keys=True)) for i in sorted(entries)]
    atomic_write(path, "{\n" + ",\n".join(lines) + "\n}\n")


def build(rid, use_gba=True, all_tiles=False):
    rc = RG.load(rid)
    blds = region_buildings(rc)
    bbox = bbox_of(blds)
    log("region", rid, "buildings", len(blds), "bbox", tuple(round(v, 5) for v in bbox))
    c = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    epsg = utm_epsg(*c)
    graw, tiles, used = {}, [], []
    try:
        tiles = google_tiles(bbox, epsg)
    except OSError as ex:
        log("google manifest unreachable:", ex)
    if tiles:
        from pyproj import Transformer
        tr = Transformer.from_crs(4326, epsg, always_xy=True)
        cen = {b["id"]: tr.transform(sum(p[1] for p in b["ll"]) / len(b["ll"]), sum(p[0] for p in b["ll"]) / len(b["ll"])) for b in blds}
        # cached tiles first; a tile still to download (~1-1.6 GB) only when it would serve >= 2 % of the region's still-empty buildings
        for url, p, (x0, y0, x1, y1) in sorted(tiles, key=lambda t: (not tile_cached(t[1]), t[1])):
            left = [b for b in blds if b["id"] not in graw and x0 <= cen[b["id"]][0] < x1 and y0 <= cen[b["id"]][1] < y1]
            if not left:
                continue
            if not tile_cached(p) and not all_tiles and len(left) < max(50, 0.02 * len(blds)):
                log("skip tile %s: only %d buildings left in it (use --all-tiles to fetch)" % (os.path.basename(p), len(left)))
                continue
            graw.update(google_raw(left, [ensure_tile(url, p)], epsg))
            used.append(p)
            log("tile", os.path.basename(p), "->", len(graw), "buildings with a Google value")
    if not tiles:
        log("no Google 2.5D tile for EPSG:%d (outside S/SE Asia, Africa, LatAm) -> GBA only" % epsg)
    braw = {}
    if use_gba:
        need = [b for b in blds if not (b["id"] in graw and graw[b["id"]][1] >= MEAN_PRES)]
        if need:
            braw = gba_raw(need, gba_rows(rid, bbox))
    truth, fixed, cfiles = load_calib()
    off, ncal = class_offsets(blds, graw, truth, fixed)
    side, tagged = {}, {}
    for b in blds:
        est = estimate(b, graw, braw, off)
        if est is None:
            continue
        (tagged if osm_tagged(b["tags"]) else side)[b["id"]] = est
    cnt = Counter(v["src"] for v in side.values())
    meta = {"region": rid, "epoch": EPOCH, "epsg": epsg, "tiles": [os.path.basename(p) for p in used], "calG": CAL_G, "calB": CAL_B,
            "classOffsets": {k: round(v, 2) for k, v in sorted(off.items())}, "calibFiles": cfiles, "calibN": ncal,
            "clamp": [H_MIN, H_MAX], "counts": dict(sorted(cnt.items())), "buildings": len(blds), "osmTagged": sum(osm_tagged(b["tags"]) for b in blds),
            "licence": {"google": "CC BY 4.0 (Sirko et al. 2023, Open Buildings 2.5D Temporal)", "gba": "CC BY-NC 4.0 (TUM GlobalBuildingAtlas, Zhu et al. 2025)"},
            "regen": "python pipeline/heights_sidecar.py %s" % rid}
    out = os.path.join(HDIR, rid + ".json")
    dump_sidecar(out, meta, side)
    dump_sidecar(os.path.join(WORK, rid + ".tagged.json"), dict(meta, note="estimates for OSM-tagged buildings: verification only (--check)"), tagged)
    log("wrote", out, "entries", len(side), dict(cnt), "| no data", len(blds) - len(side) - meta["osmTagged"], "| class offsets", meta["classOffsets"], "calib n", ncal)


# ---------------------------------------------------------------- dry-run check (no Blender)
def check(rid):
    import copy
    import osmdata as O
    import zone as Z
    rc = RG.load(rid)
    lake = O.load_lake() if rid == "ha-noi" else O.NOLAKE
    B0 = [b for b in O.load_buildings()]

    def run(with_side):
        Z.configure(rc)
        if not with_side:
            Z.HEIGHTS = {}
        return Z.prepare(copy.deepcopy(B0), lake)
    before, after = run(False), run(True)
    src_map = {"height": "osm", "levels": "osm"}
    n = len(after)
    sh = Counter(src_map.get(b["hsrc"], b["hsrc"]) for b in after)
    log("kept buildings", n, "| source share:", {k: "%d (%.1f%%)" % (v, 100 * v / n) for k, v in sorted(sh.items())})
    hist = lambda K: Counter(min(b["levels"], 12) for b in K)
    hb, ha = hist(before), hist(after)
    log("floors  before  after   (12 = 12+)")
    for f in sorted(set(hb) | set(ha)):
        log("  %2d   %6d  %6d" % (f, hb.get(f, 0), ha.get(f, 0)))
    mean = lambda K, k: sum(b[k] for b in K) / len(K)
    log("mean height %.1f -> %.1f m, mean floors %.2f -> %.2f" % (mean(before, "height"), mean(after, "height"), mean(before, "levels"), mean(after, "levels")))
    bid = {b["id"]: b for b in before}
    ch = [abs(b["levels"] - bid[b["id"]]["levels"]) for b in after]
    log("changed >=1 floor %.0f%%, >=2 floors %.0f%%" % (100 * sum(c >= 1 for c in ch) / n, 100 * sum(c >= 2 for c in ch) / n))
    bad = [b for b in after if b["height"] <= 0 or b["levels"] < 1 or b["height"] > 120.0001]
    tube_lo = [b for b in after if abs(O.area(b["ring"])) < 150 and b["hsrc"] in ("google", "gba") and b["levels"] < 2]
    big = sorted(after, key=lambda b: -b["height"])[:5]
    log("sanity: h<=0 / levels<1 / h>120:", len(bad), "| data-driven tube houses (<150 m2) under 2 floors:", len(tube_lo),
        "| tallest:", [(b["id"], b["hsrc"], round(b["height"], 1)) for b in big])
    # round-2 hold-out (42 OSM-tagged buildings, val = id hash < 30): tags stripped -> what the integrated levels_of returns
    tp = os.path.join(WORK, rid + ".tagged.json")
    tagged = {int(k): v for k, v in json.load(open(tp, encoding="utf-8")).items() if not k.startswith("_")} if os.path.exists(tp) else {}
    v2 = os.path.join(ROOT, "experiments", "realdata", "out", "v2_table.json")
    if os.path.exists(v2):
        val = {r["id"]: r["truth_h"] for r in json.load(open(v2, encoding="utf-8")) if r["truth_h"] and r["val"]}
    else:
        val = {}
        for b in B0:
            if not b["part"] and osm_tagged(b["tags"]) and b["id"] * 2654435761 % 100 < 30:
                val[b["id"]] = Z.levels_of(b)[1]
    Z.configure(rc)
    side = Z.HEIGHTS
    errs, errs_g, fl, srcs = [], [], [], Counter()
    by = {b["id"]: b for b in B0}
    for i, th in sorted(val.items()):
        b = by.get(i)
        if b is None:
            continue
        bb = {"id": i, "ring": b["ring"], "tags": {k: v for k, v in b["tags"].items() if k not in ("height", "building:levels")}}
        Z.HEIGHTS = {**side, **({i: tagged[i]} if i in tagged else {})}
        lv, h, s = Z.levels_of(bb)
        Z.HEIGHTS = {}
        lg, hg, _ = Z.levels_of(bb)
        srcs[s] += 1
        errs.append(h - th); errs_g.append(hg - th)
        ft = max(1, round((th - 0.6) / FLOOR_H))
        fl.append((abs(lv - ft), abs(lg - ft)))
    Z.HEIGHTS = side
    if errs:
        k = len(errs)
        log("hold-out n=%d sources %s" % (k, dict(srcs)))
        log("  integrated: MAE %.2f m, bias %+.2f m, MAE %.2f floors, within 1 floor %.0f%%" % (
            sum(map(abs, errs)) / k, sum(errs) / k, sum(a for a, _ in fl) / k, 100 * sum(a <= 1 for a, _ in fl) / k))
        log("  guess only: MAE %.2f m, bias %+.2f m, MAE %.2f floors, within 1 floor %.0f%%" % (
            sum(map(abs, errs_g)) / k, sum(errs_g) / k, sum(g for _, g in fl) / k, 100 * sum(g <= 1 for _, g in fl) / k))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("region", nargs="?", default="ha-noi")
    ap.add_argument("--check", action="store_true", help="dry-run report instead of building")
    ap.add_argument("--no-gba", action="store_true", help="skip the GBA fallback")
    ap.add_argument("--all-tiles", action="store_true", help="fetch every intersecting Google tile, even ones that add < 2 %% of buildings")
    a = ap.parse_args()
    low_priority()
    check(a.region) if a.check else build(a.region, use_gba=not a.no_gba, all_tiles=a.all_tiles)
