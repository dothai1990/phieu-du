"""Round 2 / step 3: per-building height from the Google Open Buildings 2.5D Temporal (2023) window (cache/gt_full_window.npy, 0.5 m px, UTM48N).
Bands: 0 building_fractional_count, 1 building_height (m), 2 building_presence (0..1). Per building: median height over footprint pixels with presence>=0.5 (fallback: height>0).
Out: out/v2_google.json {id: {g_h, g_p90, g_pres, g_n}}"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely.geometry import Polygon
from shapely.ops import transform as stransform

arr = np.load(os.path.join(CACHE, "gt_full_window.npy"))
tf = Affine(*json.load(open(os.path.join(CACHE, "gt_full_window.json"))))
H, P = arr[1], arr[2]
T = Transformer.from_crs(4326, 32648, always_xy=True)
rows = json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8"))
res = {}
for r in rows:
    ring = [T.transform(*ll(x, y)[::-1]) for x, y in r["ring"]]
    poly = Polygon(ring).buffer(0)
    minx, miny, maxx, maxy = poly.bounds
    c0 = int((minx - tf.c) / tf.a) - 1; c1 = int((maxx - tf.c) / tf.a) + 2
    r0 = int((maxy - tf.f) / tf.e) - 1; r1 = int((miny - tf.f) / tf.e) + 2
    if c0 < 0 or r0 < 0 or c1 > H.shape[1] or r1 > H.shape[0]:
        continue
    ltf = tf * Affine.translation(c0, r0)
    m = rasterize([(poly, 1)], out_shape=(r1 - r0, c1 - c0), transform=ltf, fill=0, all_touched=False, dtype="uint8").astype(bool)
    if not m.any():
        m = rasterize([(poly, 1)], out_shape=(r1 - r0, c1 - c0), transform=ltf, fill=0, all_touched=True, dtype="uint8").astype(bool)
    h = H[r0:r1, c0:c1][m]; p = P[r0:r1, c0:c1][m]
    sel = h[(p >= 0.5) & (h > 0)]
    if len(sel) == 0:
        sel = h[h > 0]
    res[r["id"]] = {"g_h": round(float(np.median(sel)), 2) if len(sel) else None, "g_p90": round(float(np.percentile(sel, 90)), 2) if len(sel) else None,
                    "g_pres": round(float(p.mean()), 3), "g_n": int(m.sum()), "g_nsel": int(len(sel))}
json.dump({str(k): v for k, v in res.items()}, open(os.path.join(OUT, "v2_google.json"), "w"))
ok = sum(1 for v in res.values() if v["g_h"] is not None)
print("buildings", len(rows), "in window", len(res), "with height", ok)
