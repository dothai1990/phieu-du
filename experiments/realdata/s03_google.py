"""Google Open Buildings v3 (footprints, confidence) + 2.5D Temporal (heights) probe for Hanoi."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import s2sphere
ll_ = s2sphere.LatLng.from_degrees(21.0288, 105.8525)
cid = s2sphere.CellId.from_lat_lng(ll_)
for lvl in (4, 6, 8):
    print("level", lvl, cid.parent(lvl).to_token())
B = "https://storage.googleapis.com/storage/v1/b/open-buildings-data/o"
for pre in ("", "v3/", "v1/", "v3/polygons_s2_level_6_gzip/"+cid.parent(6).to_token()):
    st, b = http(f"{B}?prefix={pre}&delimiter=/&maxResults=40", timeout=40)
    print("LIST", repr(pre), st)
    try:
        j = json.loads(b)
        print("  prefixes", j.get("prefixes"))
        print("  items", [(i["name"], i.get("size")) for i in j.get("items", [])][:8])
    except Exception as e:
        print("  ", b[:200])
