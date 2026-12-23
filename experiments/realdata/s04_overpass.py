"""OSM POIs (shop/amenity/craft/office/tourism/name) + building tags with meta (timestamp/version) for the study bbox. Cache: cache/osm_pois.json"""
import json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
Q = f"""[out:json][timeout:90];
(nwr["shop"]({S},{W},{N},{E}); nwr["amenity"]({S},{W},{N},{E}); nwr["craft"]({S},{W},{N},{E}); nwr["office"]({S},{W},{N},{E});
 nwr["tourism"]({S},{W},{N},{E}); nwr["name"]["building"]({S},{W},{N},{E}); nwr["addr:housenumber"]({S},{W},{N},{E}););
out center meta;"""
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
def fetch():
    for m in MIRRORS:
        st, b = http(m, data=urllib.parse.urlencode({"data": Q}).encode(), timeout=120, retries=2)
        print(m, st, len(b))
        if st == 200:
            return json.loads(b)
        time.sleep(5)
    raise SystemExit("all mirrors failed")
d = cached("osm_pois.json", fetch)
print("elements", len(d["elements"]), d.get("osm3s", {}).get("timestamp_osm_base"))
