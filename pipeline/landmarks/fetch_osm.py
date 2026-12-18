"""Fetch OSM geometry of the lake landmarks -> data/raw/landmarks/osm.json (cached; rerun is a no-op)."""
import json, os, ssl, sys, time, urllib.parse, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "raw", "landmarks", "osm.json")
BB = "21.0268,105.8500,21.0335,105.8555"  # S,W,N,E: Ngoc Son + Thap Rua area
NAMES = "Thê Húc|Ngọc Sơn|Rùa|Tháp Bút|Đài Nghiên|Trấn Ba|Đắc Nguyệt|Turtle|Huc|Ngoc Son|Hoàn Kiếm|Hoan Kiem|Tháp"
Q = f"""[out:json][timeout:90];
(
 nwr({BB})["name"~"{NAMES}",i];
 nwr({BB})["name:en"~"{NAMES}",i];
 way({BB})["bridge"];
 way({BB})["natural"~"water|wood|scrub"];
 way({BB})["place"="islet"];
 way({BB})["historic"];
 way({BB})["man_made"~"tower|bridge|pier"];
 way({BB})["building"];
 way({BB})["leisure"~"park|garden"];
 way({BB})["waterway"];
 relation({BB})["natural"="water"];
);
out geom tags;"""
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
if os.path.exists(OUT + ".done"):
    print("cached"); sys.exit(0)
ctx = ssl.create_default_context()
data = urllib.parse.urlencode({"data": Q}).encode()
for attempt in range(9):
    url = MIRRORS[attempt % len(MIRRORS)]
    try:
        req = urllib.request.Request(url, data, {"User-Agent": "hoguom-3d-landmarks/1.0"})
        raw = urllib.request.urlopen(req, context=ctx, timeout=120).read()
        js = json.loads(raw)
        tmp = OUT + ".tmp"
        with open(tmp, "wb") as f: f.write(raw)
        os.replace(tmp, OUT); open(OUT + ".done", "w").close()
        print("ok", url, len(js["elements"]), "elements"); break
    except Exception as e:
        print("retry", attempt, url, e); time.sleep(5 + attempt * 5)
else:
    sys.exit("failed")
