"""Round 2 / step 6a: Overture Places + OSM POIs for the WHOLE game bbox. Cache: cache/overture_places_full.json, cache/osm_pois_full.json"""
import json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import pyarrow as pa, pyarrow.dataset as ds, pyarrow.fs as pafs
from shapely import wkb
pa.set_cpu_count(3); pa.set_io_thread_count(3)
S, W, N, E = 21.0215, 105.8455, 21.0355, 105.8585
rel = cached("overture_release.json", lambda: "2026-12-16.0")
p = os.path.join(CACHE, "overture_places_full.json")
if not os.path.exists(p):
    fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
    flt = (ds.field("bbox", "xmin") >= W) & (ds.field("bbox", "xmax") <= E) & (ds.field("bbox", "ymin") >= S) & (ds.field("bbox", "ymax") <= N)
    d = ds.dataset(f"overturemaps-us-west-2/release/{rel}/theme=places/type=place/", filesystem=fs, format="parquet")
    rows = d.to_table(columns=["id", "geometry", "names", "confidence", "sources", "operating_status", "basic_category", "taxonomy"], filter=flt).to_pylist()
    for r in rows:
        r["wkt"] = wkb.loads(bytes(r["geometry"])).wkt; del r["geometry"]
    json.dump(rows, open(p, "w", encoding="utf8"), ensure_ascii=False, default=str)
    print("overture places", len(rows))
Q = f"""[out:json][timeout:120];
(nwr["shop"]({S},{W},{N},{E}); nwr["amenity"]({S},{W},{N},{E}); nwr["craft"]({S},{W},{N},{E}); nwr["office"]({S},{W},{N},{E});
 nwr["tourism"]({S},{W},{N},{E}); nwr["leisure"]["name"]({S},{W},{N},{E}););
out center meta;"""
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]


def fetch():
    for m in MIRRORS:
        st, b = http(m, data=urllib.parse.urlencode({"data": Q}).encode(), timeout=150, retries=2)
        print(m, st, len(b))
        if st == 200:
            return json.loads(b)
        time.sleep(5)
    raise SystemExit("all mirrors failed")


d = cached("osm_pois_full.json", fetch)
print("osm pois", len(d["elements"]))
