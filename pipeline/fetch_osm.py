"""Download OSM layers for the bbox from Overpass into data/raw/osm/<layer>.json (cached; skip if present)."""
import json, os, ssl, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from geo import BBOX

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "osm")
MIRRORS = ["https://overpass-api.de/api/interpreter",
           "https://overpass.private.coffee/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
B = "%s,%s,%s,%s" % BBOX
LAYERS = {
    "buildings": f'(way["building"]({B});relation["building"]({B});way["building:part"]({B});relation["building:part"]({B}););out geom;',
    "highways": f'(way["highway"]({B});way["railway"]({B}););out geom;',
    "water": f'(way["natural"="water"]({B});relation["natural"="water"]({B});way["waterway"]({B});way["water"]({B});way["natural"="coastline"]({B}););out geom;',
    "green": f'(way["leisure"~"park|garden|pitch|playground|recreation_ground"]({B});relation["leisure"~"park|garden"]({B});way["landuse"~"grass|forest|recreation_ground|village_green|meadow"]({B});way["natural"~"wood|scrub|grassland"]({B});way["barrier"~"wall|fence|retaining_wall"]({B});way["man_made"~"embankment|pier|bridge"]({B});way["natural"="tree_row"]({B}););out geom;',
    "trees": f'(node["natural"="tree"]({B}););out;',
    "landmarks": f'(nwr["tourism"]({B});nwr["historic"]({B});nwr["amenity"="place_of_worship"]({B});nwr["bridge"]({B});nwr["man_made"~"tower|obelisk|monument"]({B}););out geom;',
}
ctx = ssl.create_default_context()

def fetch(q):
    data = urllib.parse.urlencode({"data": "[out:json][timeout:120];" + q}).encode()
    for rnd in range(6):
        for url in MIRRORS:
            try:
                r = urllib.request.Request(url, data=data, headers={"User-Agent": "hoguom3d-pipeline/1.0 (personal project)"})
                body = urllib.request.urlopen(r, context=ctx, timeout=180).read()
                j = json.loads(body)
                if "elements" in j:
                    return body
            except Exception as e:
                print("  fail", url.split("/")[2], str(e)[:80], flush=True)
        time.sleep(10 * (rnd + 1))
    raise SystemExit("all mirrors failed")

os.makedirs(OUT, exist_ok=True)
for name, q in LAYERS.items():
    dest = os.path.join(OUT, name + ".json")
    if os.path.exists(dest):
        print("cached", name); continue
    body = fetch(q)
    with open(dest + ".part", "wb") as f:
        f.write(body)
    os.replace(dest + ".part", dest)
    print("ok", name, len(json.loads(body)["elements"]), "elements", flush=True)
