"""Shared helpers for the realdata feasibility study (no game code touched). Projection = pipeline/geo.py formulas (copied)."""
import json, math, os, ssl, sys, time, urllib.request, urllib.error, gzip
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
OUT = os.path.join(HERE, "out")
ROOT = os.path.dirname(os.path.dirname(HERE))
OSM_BLD = os.path.join(ROOT, "data", "raw", "osm", "ha-noi", "base_20261217", "buildings.json")
OSM_HWY = os.path.join(ROOT, "data", "raw", "osm", "ha-noi", "base_20261217", "highways.json")
UA = "ho-guom-3d-feasibility/0.1 (hobby 3D game research; low rate)"

ORIGIN_LAT, ORIGIN_LON = 21.0288, 105.8525
_A, _E2 = 6378137.0, 6.69437999014e-3
_phi = math.radians(ORIGIN_LAT)
_s = 1 - _E2 * math.sin(_phi) ** 2
M_LAT = math.radians(1) * _A * (1 - _E2) / _s ** 1.5
M_LON = math.radians(1) * _A * math.cos(_phi) / _s ** 0.5


def en(lat, lon):
    """metres east/north of the lake centre (same as geo.east_north)."""
    return (lon - ORIGIN_LON) * M_LON, (lat - ORIGIN_LAT) * M_LAT


def ll(e, n):
    return ORIGIN_LAT + n / M_LAT, ORIGIN_LON + e / M_LON


def area(r):
    return 0.5 * sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def centroid(r):
    a = area(r)
    if abs(a) < 1e-9:
        return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
    cx = cy = 0
    for i in range(len(r)):
        x0, y0 = r[i]; x1, y1 = r[(i + 1) % len(r)]
        c = x0 * y1 - x1 * y0
        cx += (x0 + x1) * c; cy += (y0 + y1) * c
    return cx / (6 * a), cy / (6 * a)


def pip(p, r):
    x, y = p; ins = False
    for i in range(len(r)):
        x0, y0 = r[i]; x1, y1 = r[(i + 1) % len(r)]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            ins = not ins
    return ins


def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def ring_dist(p, r):
    """0 if inside, else distance to the boundary."""
    if pip(p, r):
        return 0.0
    return min(seg_dist(p, r[i], r[(i + 1) % len(r)]) for i in range(len(r)))


def poly_iou(r1, r2, step=0.5):
    """raster IoU of two polygons (metres)."""
    xs = [p[0] for p in r1 + r2]; ys = [p[1] for p in r1 + r2]
    inter = uni = 0
    x = min(xs)
    while x < max(xs):
        y = min(ys)
        while y < max(ys):
            a = pip((x, y), r1); b = pip((x, y), r2)
            inter += a and b; uni += a or b
            y += step
        x += step
    return inter / uni if uni else 0.0


def http(url, data=None, headers=None, timeout=60, retries=3):
    ctx = ssl.create_default_context()
    h = {"User-Agent": UA}
    h.update(headers or {})
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 502, 503, 504):
                time.sleep(5 * (i + 1)); continue
            return e.code, e.read()
        except Exception as e:
            last = e
            time.sleep(3 * (i + 1))
    return -1, str(last).encode()


def cached(name, fn):
    """resumable cache: JSON file under cache/."""
    p = os.path.join(CACHE, name)
    if os.path.exists(p):
        return json.load(open(p, encoding="utf8"))
    v = fn()
    os.makedirs(CACHE, exist_ok=True)
    tmp = p + ".tmp"
    json.dump(v, open(tmp, "w", encoding="utf8"), ensure_ascii=False)
    os.replace(tmp, p)
    return v


def load_osm_buildings():
    d = json.load(open(OSM_BLD, encoding="utf8"))
    out = []
    for e in d["elements"]:
        if e["type"] != "way" or "geometry" not in e:
            continue
        ring = [en(g["lat"], g["lon"]) for g in e["geometry"]]
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        if len(ring) < 3:
            continue
        out.append({"id": e["id"], "tags": e.get("tags", {}), "ring": ring, "ll": e["geometry"]})
    return out
