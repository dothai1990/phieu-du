import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import pyarrow.dataset as ds, pyarrow.fs as pafs
from shapely import wkb
S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
p = "us-west-2.opendata.source.coop/tge-labs/globalbuildingatlas-lod1/e105_n25_e110_n20.parquet"
t = time.time()
d = ds.dataset(p, filesystem=fs, format="parquet")
flt = (ds.field("bbox", "xmin") >= W) & (ds.field("bbox", "xmax") <= E) & (ds.field("bbox", "ymin") >= S) & (ds.field("bbox", "ymax") <= N)
tb = d.to_table(filter=flt)
rows = tb.to_pylist()
for r in rows:
    r["wkt"] = wkb.loads(bytes(r["geometry"])).wkt; del r["geometry"]
json.dump(rows, open(os.path.join(CACHE, "gba_bbox.json"), "w"), ensure_ascii=False)
print(len(rows), "rows", round(time.time() - t), "s"); print(rows[0] if rows else None)
