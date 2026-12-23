"""Overture buildings + places for the study bbox via pyarrow S3 (anonymous, predicate pushdown on bbox). Cache: cache/overture_*.json"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import pyarrow as pa, pyarrow.dataset as ds, pyarrow.fs as pafs
from shapely import wkb
pa.set_cpu_count(3); pa.set_io_thread_count(3)

S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
rel = cached("overture_release.json", lambda: "2026-12-16.0")
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
flt = (ds.field("bbox", "xmin") >= W) & (ds.field("bbox", "xmax") <= E) & (ds.field("bbox", "ymin") >= S) & (ds.field("bbox", "ymax") <= N)

def run(name, path, cols):
    p = os.path.join(CACHE, name)
    if os.path.exists(p):
        print("cached", name); return
    t = time.time()
    d = ds.dataset(f"overturemaps-us-west-2/release/{rel}/{path}", filesystem=fs, format="parquet")
    print(name, "schema fields:", [f.name for f in d.schema][:25])
    tb = d.to_table(columns=cols, filter=flt)
    rows = tb.to_pylist()
    for r in rows:
        g = wkb.loads(bytes(r["geometry"]))
        r["wkt"] = g.wkt
        del r["geometry"]
    json.dump(rows, open(p, "w", encoding="utf8"), ensure_ascii=False, default=str)
    print(name, len(rows), "rows", round(time.time() - t), "s")

run("overture_buildings.json", "theme=buildings/type=building/", ["id", "geometry", "height", "num_floors", "class", "subtype", "names", "sources", "roof_shape", "facade_color", "facade_material", "has_parts", "min_height"])
run("overture_places.json", "theme=places/type=place/", ["id", "geometry", "names", "confidence", "addresses", "websites", "phones", "sources", "operating_status", "basic_category", "taxonomy"])
