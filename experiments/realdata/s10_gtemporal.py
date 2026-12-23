"""Google Open Buildings 2.5D Temporal (2023): locate the 0.5 m GeoTIFF tile for the study bbox, read a window by HTTP range (rasterio /vsicurl/), save npy."""
import json, os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32648, always_xy=True)
S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
x0, y0 = tr.transform(W, S); x1, y1 = tr.transform(E, N)
print("utm bbox", x0, y0, x1, y1)
man = json.load(open(os.path.join(CACHE, "gt_manifest_32648_2023.json")))
cand = []
for ts in man["tilesets"]:
    for s in ts["sources"]:
        a = s["affineTransform"]; w, h = s["dimensions"]["width"], s["dimensions"]["height"]
        tx, ty = a["translateX"], a["translateY"]
        if tx <= x0 and x1 <= tx + w * 0.5 and ty - h * 0.5 <= y0 and y1 <= ty:
            cand.append((ts["id"], s["uris"][0], tx, ty))
print("cand", cand, "bands", man.get("bands"))
json.dump({"cand": cand, "bands": man.get("bands"), "prefix": man["uriPrefix"]}, open(os.path.join(CACHE, "gt_tile.json"), "w"))
