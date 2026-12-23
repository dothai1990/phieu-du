"""Round 2 / step 1: GBA LoD1 for the whole game bbox (21.0215,105.8455,21.0355,105.8585) with a small margin. Cache: cache/gba_full.json"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import pyarrow.dataset as ds, pyarrow.fs as pafs
from shapely import wkb
S, W, N, E = 21.0205, 105.8445, 21.0365, 105.8595
out = os.path.join(CACHE, "gba_full.json")
if os.path.exists(out):
    print("cached", len(json.load(open(out)))); sys.exit(0)
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
p = "us-west-2.opendata.source.coop/tge-labs/globalbuildingatlas-lod1/e105_n25_e110_n20.parquet"
t = time.time()
d = ds.dataset(p, filesystem=fs, format="parquet")
flt = (ds.field("bbox", "xmin") >= W) & (ds.field("bbox", "xmax") <= E) & (ds.field("bbox", "ymin") >= S) & (ds.field("bbox", "ymax") <= N)
rows = d.to_table(filter=flt).to_pylist()
for r in rows:
    r["wkt"] = wkb.loads(bytes(r["geometry"])).wkt; del r["geometry"]
json.dump(rows, open(out + ".tmp", "w"), ensure_ascii=False); os.replace(out + ".tmp", out)
print(len(rows), "rows", round(time.time() - t), "s"); print({k: v for k, v in rows[0].items() if k != "wkt"})
