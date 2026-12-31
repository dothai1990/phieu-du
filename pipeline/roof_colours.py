"""Observed roof class + colour per OSM building from licensed (or local-prototype) aerial imagery -> sidecar JSON read by pipeline/roofobs.py.

  python pipeline/roof_colours.py ha-noi --source esri          LOCAL PROTOTYPE ONLY (Esri terms forbid derived data for this use; never ship)
  python pipeline/roof_colours.py ha-noi --source oam           OpenAerialMap drone scene, CC BY 4.0 (~270 x 270 m around 51 Tran Hung Dao)
  (Esri colours are calibrated on the OAM scene when data/work/t1231_roofcol/cache/oam/51thd.tif is there: run --source oam once first.)
  --qc DIR   also write the QC crop sheets    --out FILE   sidecar path (default data/work/t1231_roofcol/roof_<source>_<region>.json)

No imagery pixel is written to the sidecar: per building a coarse grid of roof CLASS letters + confidence digits and one colour per class.
Sources / licences: docs/research/roof_colour_sources.md. Pure CPU (numpy + OpenCV + rasterio), <= 3 threads."""
import argparse, json, math, os, random, ssl, sys, urllib.parse, urllib.request

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "GDAL_NUM_THREADS"):
    os.environ.setdefault(_k, "3")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

import geo
import region as RG
import heights_sidecar as HS

cv2.setNumThreads(3)
Image.MAX_IMAGE_PIXELS = None

WORK = os.path.join(ROOT, "data", "work", "t1231_roofcol")
ESRI_DIR = os.path.join(ROOT, "experiments", "realdata", "cache")
OAM_URL = "https://oin-hotosm-temp.s3.us-east-1.amazonaws.com/68b7e2223a3779100b1634fb/0/68b7e2223a3779100b1634fc.tif"
OAM_TIF = os.path.join(WORK, "cache", "oam", "51thd.tif")
OAM_BBOX = (21.019351, 105.850231, 21.021796, 105.852668)      # S, W, N, E (catalogue footprint)
UA = "roofcol-research/1.0"
SOURCES = {
    "esri": {"res": 0.34, "ship": False, "date": "2025-06-01", "licence": "Esri Master License Agreement: derived data NOT permitted for this use; local prototype only",
             "credit": "Esri, Vantor, Earthstar Geographics, and the GIS User Community"},
    "oam": {"res": 0.20, "ship": True, "date": "2025-09-03", "licence": "CC BY 4.0",
            "credit": "OpenAerialMap / Open Imagery Network contributors (house3d), CC BY 4.0"},
}

# classes: letter -> (name, game base RGB (sRGB, from the hanoi.py palettes), L* range allowed in game)
CLASSES = {
    "t": ("tile_red", (166, 90, 62), (38, 60)),
    "r": ("ton_red", (136, 66, 50), (28, 46)),
    "g": ("ton_green", (74, 118, 92), (38, 62)),
    "b": ("ton_blue", (70, 104, 142), (36, 62)),
    "c": ("concrete", (134, 132, 125), (44, 66)),
    "w": ("white", (184, 182, 175), (66, 80)),
    "d": ("dark", (92, 88, 84), (28, 42)),
}
ORDER = "trgbcwd"
CELL = 2.0          # sidecar grid step (m)


def log(*a):
    print("[roofcol]", *a, flush=True)


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- imagery -> metric raster (row 0 = north)
class Raster:
    def __init__(self, x0, y0, x1, y1, res, rgb, valid):
        self.x0, self.y0, self.x1, self.y1, self.res, self.rgb, self.valid = x0, y0, x1, y1, res, rgb, valid
        self.neutral = (0.0, 0.0)           # a*, b* that count as grey (set by normalise from the streets)

    def px(self, pts):
        """metres (east, north) -> float pixel (col, row)."""
        p = np.asarray(pts, np.float64)
        return np.stack([(p[:, 0] - self.x0) / self.res - 0.5, (self.y1 - p[:, 1]) / self.res - 0.5], 1)


def metric_grid(bbox, res):
    """bbox (S, W, N, E) -> x0, y0, x1, y1, lon array per column, lat array per row."""
    S, W, N, E = bbox
    x0, y0 = geo.east_north(S, W)
    x1, y1 = geo.east_north(N, E)
    w, h = int((x1 - x0) / res), int((y1 - y0) / res)
    xs = x0 + (np.arange(w) + 0.5) * res
    ys = y1 - (np.arange(h) + 0.5) * res
    mx = geo.east_north(geo.ORIGIN_LAT, geo.ORIGIN_LON + 1.0)[0]
    my = geo.east_north(geo.ORIGIN_LAT + 1.0, geo.ORIGIN_LON)[1]
    return x0, y1 - h * res, x0 + w * res, y1, geo.ORIGIN_LON + xs / mx, geo.ORIGIN_LAT + ys / my


def load_esri(bbox):
    meta = json.load(open(os.path.join(ESRI_DIR, "esri_z19_mosaic.json"), encoding="utf-8"))
    src = np.asarray(Image.open(os.path.join(ESRI_DIR, "esri_z19_mosaic.png")).convert("RGB"))
    res = SOURCES["esri"]["res"]
    x0, y0, x1, y1, lon, lat = metric_grid(bbox, res)
    n = 2.0 ** meta["z"] * 256.0
    u = (lon + 180.0) / 360.0 * n - meta["x0"] * 256.0 - 0.5
    v = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0 * n - meta["y0"] * 256.0 - 0.5
    mx = np.tile(u.astype(np.float32), (len(lat), 1))
    my = np.tile(v.astype(np.float32)[:, None], (1, len(lon)))
    rgb = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    valid = (mx >= 0) & (my >= 0) & (mx < src.shape[1] - 1) & (my < src.shape[0] - 1)
    return Raster(x0, y0, x1, y1, res, rgb, valid)


def ensure_oam():
    if not os.path.exists(OAM_TIF):
        os.makedirs(os.path.dirname(OAM_TIF), exist_ok=True)
        r = urllib.request.Request(OAM_URL, headers={"User-Agent": UA})
        b = urllib.request.urlopen(r, context=ssl.create_default_context(), timeout=300).read()
        with open(OAM_TIF + ".tmp", "wb") as f:
            f.write(b)
        os.replace(OAM_TIF + ".tmp", OAM_TIF)
        log("downloaded OAM scene", len(b), "bytes")
    return OAM_TIF


def load_oam(res=None):
    import rasterio
    from pyproj import Transformer
    res = res or SOURCES["oam"]["res"]
    with rasterio.open(ensure_oam()) as d:
        dec = max(1, int(res / d.res[0]))
        src = d.read(out_shape=(3, d.height // dec, d.width // dec), resampling=rasterio.enums.Resampling.average)
        sx, sy = d.width / src.shape[2], d.height / src.shape[1]
        inv = ~d.transform
        tr = Transformer.from_crs("EPSG:4326", d.crs, always_xy=True)
    src = np.moveaxis(src, 0, 2)
    x0, y0, x1, y1, lon, lat = metric_grid(OAM_BBOX, res)
    LO, LA = np.meshgrid(lon, lat)
    X, Y = tr.transform(LO, LA)
    col = inv.a * X + inv.b * Y + inv.c
    row = inv.d * X + inv.e * Y + inv.f
    mx = (col / sx - 0.5).astype(np.float32)
    my = (row / sy - 0.5).astype(np.float32)
    rgb = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    valid = (rgb.astype(int).sum(2) > 12)
    valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return Raster(x0, y0, x1, y1, res, rgb, valid)


# ---------------------------------------------------------------- buildings
def building_height(b, side):
    t = b["tags"]
    try:
        if "height" in t:
            return float(str(t["height"]).split()[0].replace(",", "."))
        if "building:levels" in t:
            return float(t["building:levels"]) * 3.3 + 0.6
    except ValueError:
        pass
    s = side.get(str(b["id"]))
    return float(s["h"]) if s else 12.0


def region_buildings(rid):
    rc = RG.load(rid)
    blds = HS.region_buildings(rc)
    side = {}
    p = os.path.join(ROOT, rc.raw.get("heightsSidecar") or "-")
    if os.path.exists(p):
        side = json.load(open(p, encoding="utf-8"))
    for b in blds:
        b["h"] = building_height(b, side)
    return blds


def oam_buildings():
    """OSM footprints of the OAM scene (most of it lies south of the region data) - one Overpass query, cached. ODbL."""
    out = []
    for e in overpass("oam_osm_buildings.json", "building", OAM_BBOX):
        if e["type"] != "way" or "geometry" not in e:
            continue
        ring = [geo.east_north(g["lat"], g["lon"]) for g in e["geometry"]]
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        if len(ring) >= 3:
            out.append({"id": e["id"], "tags": e.get("tags", {}), "ring": ring, "h": building_height({"id": e["id"], "tags": e.get("tags", {})}, {})})
    return out


# ---------------------------------------------------------------- registration (footprint edges <-> image gradients)
def grad_maps(R):
    g = cv2.cvtColor(R.rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.5 / R.res)
    out = []
    k = int(8.0 / R.res) | 1
    for dx, dy in ((1, 0), (0, 1)):
        a = np.abs(cv2.Sobel(g, cv2.CV_32F, dx, dy, ksize=3))
        a = np.minimum(a, np.percentile(a, 97))
        a = a - cv2.boxFilter(a, -1, (k, k))              # remove "textured area" bias (trees, clutter)
        a[~R.valid] = 0
        out.append(a)
    return out


def edge_template(R, blds):
    """Footprint boundaries split by orientation: tx weights |d/dx| (walls running north-south), ty weights |d/dy|."""
    H, W = R.valid.shape
    tx, ty = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    for b in blds:
        p = R.px(b["ring"])
        for i in range(len(p)):
            a, c = p[i], p[(i + 1) % len(p)]
            d = c - a
            L = float(np.hypot(*d))
            if L * R.res < 1.5:
                continue
            nx, ny = abs(d[1]) / L, abs(d[0]) / L
            for t, wgt in ((tx, nx), (ty, ny)):
                cv2.line(t, (int(round(a[0])), int(round(a[1]))), (int(round(c[0])), int(round(c[1]))), float(wgt), 1)
    return tx, ty


def match_offset(R, maps, blds, max_m=12.0, center=(0.0, 0.0)):
    """Best shift (dE, dN) in metres such that imagery at p + shift matches footprints at p. -> (dE, dN, peak z-score)."""
    tx, ty = edge_template(R, blds)
    r = int(max_m / R.res)
    sc = None
    for a, t in zip(maps, (tx, ty)):
        pad = cv2.copyMakeBorder(a, r, r, r, r, cv2.BORDER_CONSTANT, value=0)
        m = cv2.matchTemplate(pad, t, cv2.TM_CCORR)
        sc = m if sc is None else sc + m
    j, i = np.unravel_index(int(np.argmax(sc)), sc.shape)
    z = float((sc[j, i] - sc.mean()) / (sc.std() + 1e-9))

    def sub(v, k):                                            # parabolic sub-pixel
        if 0 < k < len(v) - 1:
            d = v[k - 1] - 2 * v[k] + v[k + 1]
            if d < 0:
                return k + 0.5 * (v[k - 1] - v[k + 1]) / d
        return float(k)
    ii, jj = sub(sc[j, :], i), sub(sc[:, i], j)
    return (ii - r) * R.res, -(jj - r) * R.res, z


def crop_raster(R, x0, y0, x1, y1):
    c0, c1 = max(0, int((x0 - R.x0) / R.res)), min(R.valid.shape[1], int((x1 - R.x0) / R.res))
    r0, r1 = max(0, int((R.y1 - y1) / R.res)), min(R.valid.shape[0], int((R.y1 - y0) / R.res))
    return Raster(R.x0 + c0 * R.res, R.y1 - r1 * R.res, R.x0 + c1 * R.res, R.y1 - r0 * R.res, R.res, R.rgb[r0:r1, c0:c1], R.valid[r0:r1, c0:c1]), (r0, r1, c0, c1)


def centroid(ring):
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


def register(R, blds, block=400.0, lean_bands=((0, 10), (10, 16), (16, 26), (26, 45), (45, 999))):
    """Offset model: off(b) = block_offset(centroid) + lean * height. -> (fn(b) -> (dE, dN, quality), report)."""
    maps = grad_maps(R)
    low = [b for b in blds if b["h"] <= 14]
    g = match_offset(R, maps, low)
    blocks = {}
    x = R.x0
    nx, ny = max(1, round((R.x1 - R.x0) / block)), max(1, round((R.y1 - R.y0) / block))
    sx, sy = (R.x1 - R.x0) / nx, (R.y1 - R.y0) / ny
    for i in range(nx):
        for j in range(ny):
            bx0, by0 = R.x0 + i * sx, R.y0 + j * sy
            sub, (r0, r1, c0, c1) = crop_raster(R, bx0, by0, bx0 + sx, by0 + sy)
            inside = [b for b in low if bx0 <= centroid(b["ring"])[0] < bx0 + sx and by0 <= centroid(b["ring"])[1] < by0 + sy]
            off = (g[0], g[1], 0.0, len(inside))
            if len(inside) >= 40:
                submaps = [m[r0:r1, c0:c1] for m in maps]
                e, n, z = match_offset(sub, submaps, inside)
                if math.hypot(e - g[0], n - g[1]) <= 3.0:            # a far-off block peak is a false match: keep the global one
                    off = (e, n, z, len(inside))
            blocks[(i, j)] = off
    bands = []
    for lo, hi in lean_bands:
        bb = [b for b in blds if lo < b["h"] <= hi]
        if len(bb) < 8:
            continue
        e, n, z = match_offset(R, maps, bb, max_m=18.0)
        bands.append({"h": [lo, hi], "n": len(bb), "mean_h": float(np.mean([b["h"] for b in bb])), "dE": e, "dN": n, "z": z})
    # lean per metre of height: weighted least squares through the low-band offset
    lean = (0.0, 0.0)
    if len(bands) >= 2:
        b0 = bands[0]
        num = np.zeros(2); den = 0.0
        for bd in bands[1:]:
            dh = bd["mean_h"] - b0["mean_h"]
            v = np.array([bd["dE"] - b0["dE"], bd["dN"] - b0["dN"]]) / dh
            if np.hypot(*v) > 1.0:
                continue
            w = bd["n"] * dh * dh
            num += w * v; den += w
        if den:
            lean = tuple(float(v) for v in num / den)
        if math.hypot(*lean) > 0.8:
            lean = (0.0, 0.0)
    h0 = bands[0]["mean_h"] if bands else 8.0
    rep = {"global": {"dE": g[0], "dN": g[1], "z": g[2], "n": len(low)}, "blocks": {"%d_%d" % k: [round(v, 2) for v in o] for k, o in blocks.items()},
           "bands": bands, "lean_per_m": lean, "ref_height": h0}

    def fn(b):
        cx, cy = centroid(b["ring"])
        i = min(nx - 1, max(0, int((cx - R.x0) / sx))); j = min(ny - 1, max(0, int((cy - R.y0) / sy)))
        e, n, _z, _c = blocks[(i, j)]
        dh = b["h"] - h0
        return e + lean[0] * dh, n + lean[1] * dh
    return fn, rep


# ---------------------------------------------------------------- colour normalisation (haze, cast, exposure)
ROAD_HW = ("primary", "secondary", "tertiary", "residential", "unclassified")
ASPHALT = 0.42          # target luma (0..1) of a sunlit street: puts both sources into the same exposure


def normalise(R, roads):
    """In place, luminance only (the hue stays: per-channel stretching turned green roofs grey and red ones magenta): remove the haze / black point,
    stretch to white, then a gamma on luma that puts sunlit asphalt at ASPHALT. Source-independent (Esri: lifted blacks; drone: very bright)."""
    W = np.float32([0.3, 0.59, 0.11])
    px = R.rgb[R.valid][::7].astype(np.float32) @ W
    black, white = float(np.percentile(px, 0.5)) * 0.8, float(np.percentile(px, 99.0))
    x = np.clip((R.rgb.astype(np.float32) - black) / (white - black), 0, 1)
    m = np.zeros(R.valid.shape, np.uint8)
    for r in roads:
        if r["hw"] in ROAD_HW:
            cv2.polylines(m, [np.round(R.px(r["pts"])).astype(np.int32)], False, 1, max(1, int(3.0 / R.res)))
    luma = x @ W
    road = luma[(m > 0) & R.valid]
    gamma = 1.0
    if len(road) > 500:
        a, b = np.percentile(road, [40, 80])                    # the sunlit part: below is shade, above cars and paint
        med = float(np.median(road[(road >= a) & (road <= b)]))
        gamma = float(np.clip(math.log(ASPHALT) / math.log(max(0.05, min(0.95, med))), 0.9, 2.4))
    k = np.power(np.maximum(luma, 1e-3), gamma - 1.0)
    R.rgb = (6.0 + 244.0 * np.clip(x * k[..., None], 0, 1)).astype(np.uint8)
    lab = to_lab(R.rgb)[(m > 0) & R.valid]
    lit = lab[(lab[:, 0] > 35) & (lab[:, 0] < 70)]
    R.neutral = tuple(float(v) for v in np.median(lit[:, 1:], axis=0)) if len(lit) > 500 else (0.0, 0.0)
    return {"black": round(black, 1), "white": round(white, 1), "gamma": round(gamma, 3), "neutral_ab": [round(v, 1) for v in R.neutral]}


def osm_roads(rid=None, bbox=None):
    """Road polylines: the region snapshot(s), or one cached Overpass query for the OAM scene."""
    import osmdata as O
    if bbox is None:
        rc = RG.load(rid)
        out, seen = [], set()
        for t in rc.area_tiles():
            kind, _sid, path = rc.osm_source(t)
            if kind != "missing" and path not in seen:
                seen.add(path)
                O.use_source("snapshot" if kind == "snapshot" else "tile", path)
                out += O.load_roads()
        O.use_source(None)
        return out
    els = overpass("oam_osm_highways.json", "highway", bbox)
    return [{"hw": e["tags"].get("highway"), "pts": [geo.east_north(g["lat"], g["lon"]) for g in e["geometry"]]} for e in els if "geometry" in e]


def overpass(name, key, bbox):
    p = os.path.join(WORK, "cache", name)
    if not os.path.exists(p):
        S, W, N, E = bbox
        q = f'[out:json][timeout:60];way["{key}"]({S},{W},{N},{E});out geom tags;'
        r = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
        atomic_write(p, urllib.request.urlopen(r, context=ssl.create_default_context(), timeout=120).read().decode("utf-8"))
    return json.load(open(p, encoding="utf-8"))["elements"]


# ---------------------------------------------------------------- per-pixel classes
def to_lab(rgb):
    return cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)


def classify_pixels(rgb, res, neutral=(0.0, 0.0)):
    """uint8 RGB -> int8 map: index into ORDER, -1 = rejected (shadow / tree canopy). Hue and chroma are measured from `neutral`
    (the streets): Esri's morning light makes asphalt warm, which otherwise turns teal tôn into "grey concrete". Also returns Lab."""
    lab = to_lab(cv2.medianBlur(rgb, 3))
    L = lab[..., 0]
    a, b = lab[..., 1] - neutral[0], lab[..., 2] - neutral[1]
    C = np.hypot(a, b)
    h = np.degrees(np.arctan2(b, a)) % 360.0
    k = max(3, int(1.6 / res) | 1)
    mean = cv2.boxFilter(L, -1, (k, k))
    std = np.sqrt(np.maximum(cv2.boxFilter(L * L, -1, (k, k)) - mean * mean, 0.0))

    out = np.full(L.shape, ORDER.index("c"), np.int8)
    out[L >= 72] = ORDER.index("w")
    out[L < 36] = ORDER.index("d")
    red = ((h < 70) | (h >= 330)) & (C >= 13)
    out[red & (L >= 45) & (C >= 16)] = ORDER.index("t")
    out[red & (L < 45)] = ORDER.index("r")
    out[(h >= 115) & (h < 250) & (C >= 8) & (a < -4)] = ORDER.index("g")
    out[(h >= 220) & (h < 320) & (C >= 14) & (b < -12)] = ORDER.index("b")

    shadow = (L < 22) | ((out == ORDER.index("d")) & (C >= 10))                  # deep shade; dim chromatic = shaded leaves, moss, walls
    # foliage is yellow-green (a* down, b* up) and saturated, rough or dim; green tôn is teal (b* <= 0) or a pale smooth sage
    canopy = (a < -6) & (b > 6) & ((C > 20) | (std > 6.0) | (L < 42))
    out[shadow | canopy] = -1
    return out, lab


# ---------------------------------------------------------------- footprint ownership (lean / occlusion aware)
def shifted(R, fn, b):
    e, n = fn(b)
    return R.px([(x + e, y + n) for x, y in b["ring"]])


def owner_raster(R, fn, blds, erode_m):
    """int32 raster: k (1-based index into blds) of the tallest building whose registered footprint covers the pixel; borders eroded."""
    own = np.zeros(R.valid.shape, np.int32)
    t = max(1, int(round(2 * erode_m / R.res)))
    for k in sorted(range(len(blds)), key=lambda i: blds[i]["h"]):
        p = np.round(shifted(R, fn, blds[k])).astype(np.int32)
        cv2.fillPoly(own, [p], k + 1)
        cv2.polylines(own, [p], True, 0, t)
    return own


def own_slice(R, fn, b):
    p = shifted(R, fn, b)
    c0, r0 = np.floor(p.min(0)).astype(int)
    c1, r1 = np.ceil(p.max(0)).astype(int) + 1
    c0, r0 = max(0, c0), max(0, r0)
    c1, r1 = min(R.valid.shape[1], c1), min(R.valid.shape[0], r1)
    if c1 - c0 < 2 or r1 - r0 < 2:
        return None
    return (slice(r0, r1), slice(c0, c1))


# ---------------------------------------------------------------- extraction
def lean_factor(h):
    """Oblique imagery: tall roofs are displaced and facades show; trust falls from 1 (<= 18 m) to 0.3 (>= 45 m)."""
    return 1.0 if h <= 18 else max(0.3, 1.0 - 0.7 * (h - 18) / 27.0)


def extract(R, fn, blds, lean=True):
    """-> {id: {"cells": (x0, y0, nx, ny, [class or '.'], [q]), "med": {letter: median observed RGB}, "share":, "cov":}}"""
    cls, _lab = classify_pixels(R.rgb, R.res, R.neutral)
    cls[~R.valid] = -1
    own = owner_raster(R, fn, blds, 0.6)
    out = {}
    for k, b in enumerate(blds, 1):
        sl = own_slice(R, fn, b)
        if sl is None:
            continue
        m = own[sl] == k
        n_own = int(m.sum())
        if n_own * R.res * R.res < 4.0:
            continue
        e, n = fn(b)
        rows, cols = np.nonzero(m)
        x = R.x0 + (cols + sl[1].start + 0.5) * R.res - e          # back to ground-footprint metres
        y = R.y1 - (rows + sl[0].start + 0.5) * R.res - n
        vals = cls[sl][m]
        rgb = R.rgb[sl][m]
        xs = [p[0] for p in b["ring"]]; ys = [p[1] for p in b["ring"]]
        x0, y0 = math.floor(min(xs) * 10) / 10, math.floor(min(ys) * 10) / 10
        nx, ny = int((max(xs) - x0) / CELL) + 1, int((max(ys) - y0) / CELL) + 1
        ci = np.clip(((x - x0) / CELL).astype(int), 0, nx - 1)
        cj = np.clip(((y - y0) / CELL).astype(int), 0, ny - 1)
        cid = cj * nx + ci
        K, Q = ["."] * (nx * ny), ["0"] * (nx * ny)
        lf = lean_factor(b["h"]) if lean else 1.0
        order = np.argsort(cid, kind="stable")
        uniq, start = np.unique(cid[order], return_index=True)
        for u, s0, s1 in zip(uniq, start, list(start[1:]) + [len(order)]):
            v = vals[order[s0:s1]]
            good = v[v >= 0]
            if len(good) < 6 or len(good) < 0.35 * len(v):
                continue
            cnt = np.bincount(good, minlength=len(ORDER))
            top = int(cnt.argmax())
            q = int(round(9 * (cnt[top] / len(good)) * math.sqrt(len(good) / len(v)) * lf))
            if q >= 1:
                K[u], Q[u] = ORDER[top], str(min(9, q))
        votes = {}
        for c, q in zip(K, Q):
            if c != ".":
                votes[c] = votes.get(c, 0) + int(q)
        if not votes:
            continue
        top = max(sorted(votes), key=lambda c: votes[c])
        share = votes[top] / sum(votes.values())
        cov = float((vals >= 0).sum()) / n_own
        med = {c: np.median(rgb[vals == ORDER.index(c)], axis=0) for c in votes if (vals == ORDER.index(c)).any()}
        out[b["id"]] = {"cells": (x0, y0, nx, ny, K, Q), "med": med, "top": top, "share": share, "cov": cov, "lf": lf, "n": n_own,
                        "obs": np.median(rgb[vals == ORDER.index(top)], axis=0)}
    return out


def game_colours(res):
    """Map observed per-building class medians into the game palette range: class base colour + damped relative deviation."""
    pool = {c: [] for c in ORDER}
    for v in res.values():
        for c, rgb in v["med"].items():
            pool[c].append(rgb)
    cmed = {c: np.median(to_lab(np.array(p, np.float32).reshape(1, -1, 3))[0], axis=0) for c, p in pool.items() if p}
    for v in res.values():
        v["game"] = {}
        for c, rgb in v["med"].items():
            base = to_lab(np.array(CLASSES[c][1], np.float32).reshape(1, 1, 3))[0, 0]
            obs = to_lab(np.array(rgb, np.float32).reshape(1, 1, 3))[0, 0]
            lo, hi = CLASSES[c][2]
            lab = base + np.array([0.6, 0.45, 0.45]) * np.clip(obs - cmed[c], -25, 25)
            lab[0] = min(hi, max(lo, lab[0]))
            out = cv2.cvtColor(lab.reshape(1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB)[0, 0]
            v["game"][c] = [int(round(float(max(0, min(1, x))) * 255)) for x in out]
    return {c: [round(float(x), 1) for x in m] for c, m in cmed.items()}


def sidecar_text(res, meta):
    out = {"_meta": meta}
    lines = [json.dumps("_meta") + ":" + json.dumps(meta, ensure_ascii=True, sort_keys=True)]
    for oid in sorted(res):
        v = res[oid]
        x0, y0, nx, ny, K, Q = v["cells"]
        conf = v["share"] * min(1.0, v["cov"] / 0.6) * v["lf"]
        e = {"cls": CLASSES[v["top"]][0], "conf": round(float(conf), 2), "g": [x0, y0, nx, ny], "k": "".join(K), "q": "".join(Q),
             "rgb": {c: v["game"][c] for c in sorted(v["game"])}}
        lines.append(json.dumps(str(oid)) + ":" + json.dumps(e, separators=(",", ":")))
    del out
    return "{\n" + ",\n".join(lines) + "\n}\n"


def low_priority():
    HS.low_priority()


def run(rid, source, out_path, qc_dir=None):
    low_priority()
    blds = region_buildings(rid)
    S, W, N, E = 21.0200, 105.8447, 21.0360, 105.8594
    if source == "esri":
        R = load_esri((S, W, N, E))
        fn, reg = register(R, blds)
        norm = normalise(R, osm_roads(rid))
    else:
        R = load_oam()
        x0, y0 = geo.east_north(*OAM_BBOX[:2]); x1, y1 = geo.east_north(*OAM_BBOX[2:])
        inside = [b for b in blds if x0 - 30 < centroid(b["ring"])[0] < x1 + 30 and y0 - 30 < centroid(b["ring"])[1] < y1 + 30]
        fn, reg = register(R, oam_buildings(), block=500.0)
        norm = normalise(R, osm_roads(bbox=OAM_BBOX))
        blds = inside
    log("registration", json.dumps(reg["global"]), "lean/m", reg["lean_per_m"], "normalise", norm)
    res = extract(R, fn, blds, lean=source == "esri")
    cmed = game_colours(res)
    from collections import Counter
    info = SOURCES[source]
    meta = {"region": rid, "source": source, "date": info["date"], "licence": info["licence"], "credit": info["credit"], "ship": info["ship"],
            "cell_m": CELL, "classes": {k: v[0] for k, v in CLASSES.items()}, "buildings": len(res), "of": len(blds),
            "registration": {"global": {k: round(float(v), 2) for k, v in reg["global"].items()}, "lean_per_m": [round(float(v), 4) for v in reg["lean_per_m"]]},
            "normalise": norm, "class_median_lab": cmed,
            "counts": dict(sorted(Counter(CLASSES[v["top"]][0] for v in res.values()).items()))}
    atomic_write(out_path, sidecar_text(res, meta))
    log("wrote", out_path, "buildings", len(res), "/", len(blds), meta["counts"])
    if qc_dir:
        qc_sheet(R, fn, blds, res, qc_dir, source)
    return R, fn, blds, res


def default_out(rid, source):
    return os.path.join(WORK, "roof_%s_%s.json" % (source, rid))


def qc_sheet(R, fn, blds, res, qc_dir, source, n=40, seed=7, per_sheet=20):
    """Sheets of random buildings: imagery crop | observed colour | class + confidence | game colour from the class | current palette pick."""
    picks = sorted(i for i, v in res.items() if v["n"] * R.res * R.res >= 25)
    random.Random(seed).shuffle(picks)
    picks = picks[:n]
    by = {b["id"]: b for b in blds}
    cur = current_picks(picks)
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    os.makedirs(qc_dir, exist_ok=True)
    rows = []
    for idx, oid in enumerate(picks):
        b, v = by[oid], res[oid]
        p = shifted(R, fn, b)
        c = p.mean(0)
        half = max(30, int(max(np.ptp(p[:, 0]), np.ptp(p[:, 1])) / 2 + 6 / R.res))
        x0, y0 = int(c[0] - half), int(c[1] - half)
        crop = Image.fromarray(R.rgb).crop((x0, y0, x0 + 2 * half, y0 + 2 * half)).resize((300, 300), Image.LANCZOS)
        d = ImageDraw.Draw(crop)
        q = [((x - x0) * 150 / half, (y - y0) * 150 / half) for x, y in p]
        d.line(q + [q[0]], fill=(255, 255, 0), width=1)
        row = Image.new("RGB", (880, 300), (255, 255, 255))
        row.paste(crop, (0, 0))
        d = ImageDraw.Draw(row)
        conf = v["share"] * min(1.0, v["cov"] / 0.6) * v["lf"]
        d.text((310, 8), "#%d  id %d  h %.0f m" % (idx + 1, oid, b["h"]), fill=(0, 0, 0), font=font)
        d.text((310, 32), "%s  conf %.2f" % (CLASSES[v["top"]][0], conf), fill=(0, 0, 0), font=font)
        for j, (label, col) in enumerate((("observed", v["obs"]), ("game (class)", v["game"][v["top"]]), ("palette now", cur.get(oid)))):
            x = 310 + j * 185
            d.text((x, 70), label, fill=(0, 0, 0), font=font)
            if col is not None:
                d.rectangle([x, 95, x + 170, 265], fill=tuple(int(t) for t in col))
        d.line([0, 299, 880, 299], fill=(0, 0, 0))
        rows.append(row)
    for s in range(0, len(rows), per_sheet):
        chunk = rows[s:s + per_sheet]
        sheet = Image.new("RGB", (1760, 300 * ((len(chunk) + 1) // 2)), (255, 255, 255))
        for i, r in enumerate(chunk):
            sheet.paste(r, ((i % 2) * 880, (i // 2) * 300))
        path = os.path.join(qc_dir, "qc_%s_%d.png" % (source, s // per_sheet + 1))
        sheet.save(path)
        log("sheet", path)


def current_picks(ids):
    """Roof colour the pipeline draws today (ROOFCOL off) for the largest lot of each building: record the first roof emit of gen_lot."""
    import bldg as BG
    import osmdata as O
    import massing as M
    blds = [dict(b) for b in HS.region_buildings(RG.load("ha-noi"))]
    want = set(ids)
    side = RG.load("ha-noi").raw.get("heightsSidecar")
    import zone as Z
    Z.configure(RG.load("ha-noi"))
    lake = O.load_lake() or O.NOLAKE
    near = Z.prepare([b for b in blds if b["id"] in want], lake)
    rg = BG.road_grid(O.load_roads())
    lots = BG.make_lots(near, rg)
    out, got = {}, []

    class Sink:
        tess = staticmethod(lambda ring, holes: (list(ring), [(0, i, i + 1) for i in range(1, len(ring) - 1)]))

        def __getattr__(self, name):
            return lambda *a, **k: None

    def rec(S, lot, z, rtype, col, ofs=0.0):
        got.append(col)

    def recp(S, lot, rtype, col, *a, **k):
        got.append(col)
    save = BG.roof_poly, BG.pitched, M.roof_pitched, M.raised_ton, M.tum, BG.parapet
    BG.roof_poly, BG.pitched = rec, recp
    M.roof_pitched = lambda S, lot, rtype, col, *a, **k: got.append(col)
    M.raised_ton = lambda S, lot, expo, rng, B, col, *a: got.append(col)
    M.tum = lambda *a: None
    BG.parapet = lambda *a, **k: None
    try:
        for l in sorted(lots, key=lambda l: -l["area"]):
            oid = l["b"]["id"]
            if oid in out:
                continue
            got.clear()
            BG.lot_roof(Sink(), l, [False] * len(l["ring"]))
            if got:
                out[oid] = tuple(got[0][:3])
    finally:
        BG.roof_poly, BG.pitched, M.roof_pitched, M.raised_ton, M.tum, BG.parapet = save
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("region", nargs="?", default="ha-noi")
    ap.add_argument("--source", choices=sorted(SOURCES), required=True)
    ap.add_argument("--out")
    ap.add_argument("--qc")
    a = ap.parse_args()
    out = a.out or default_out(a.region, a.source)
    # non-shippable sources (Esri) may only land in git-ignored work dirs: a tracked path would publish derived data
    if not SOURCES[a.source]["ship"] and "data/work/" not in os.path.abspath(out).replace("\\", "/"):
        sys.exit(f"refuse: --source {a.source} is not shippable; --out must be under data/work/ (got {out})")
    run(a.region, a.source, out, a.qc)


if __name__ == "__main__":
    main()
