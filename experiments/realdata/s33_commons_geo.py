"""Round 3 / method 2: geotagged Wikimedia Commons photos inside the game bbox (list=geosearch on a grid, then imageinfo).
Out: cache/commons_geo.json [{title, lat, lon, heading?, thumb, licence, author, desc}], prints counts. ~1 req/s."""
import json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

API = "https://commons.wikimedia.org/w/api.php"
LAT0, LAT1, LON0, LON1 = 21.0202, 21.0359, 105.8449, 105.8592


def api(**q):
    q.update(format="json", formatversion="2")
    st, b = http(API + "?" + urllib.parse.urlencode(q)); time.sleep(1.0)
    return json.loads(b) if st == 200 else {}


def collect():
    files = {}
    for i in range(5):
        for j in range(5):
            lat = LAT0 + (i + .5) * (LAT1 - LAT0) / 5; lon = LON0 + (j + .5) * (LON1 - LON0) / 5
            j_ = api(action="query", list="geosearch", gscoord=f"{lat}|{lon}", gsradius="300", gslimit="500", gsnamespace="6", gsprop="type|name|dim")
            for g in j_.get("query", {}).get("geosearch", []):
                files[g["title"]] = {"title": g["title"], "lat": g["lat"], "lon": g["lon"]}
    titles = list(files)
    for k in range(0, len(titles), 40):
        j_ = api(action="query", titles="|".join(titles[k:k + 40]), prop="imageinfo|coordinates", iiprop="url|extmetadata|size",
                 iiurlwidth="1280", coprop="type|name|dim|country|region|globe", coprimary="all")
        for p in j_.get("query", {}).get("pages", []):
            f = files.get(p["title"])
            if not f or not p.get("imageinfo"):
                continue
            ii = p["imageinfo"][0]; em = ii.get("extmetadata", {})
            f.update(thumb=ii.get("thumburl"), w=ii.get("width"), h=ii.get("height"), page=ii.get("descriptionurl"),
                     licence=em.get("LicenseShortName", {}).get("value"), author=em.get("Artist", {}).get("value", "")[:200],
                     desc=em.get("ImageDescription", {}).get("value", "")[:300], date=em.get("DateTimeOriginal", {}).get("value", "")[:30])
            cs = p.get("coordinates", [])
            f["coords_all"] = cs
    return list(files.values())


if __name__ == "__main__":
    F = cached("commons_geo.json", collect)
    print("files", len(F), "with thumb", sum(1 for f in F if f.get("thumb")))
    for f in F:
        print(f["title"][5:90], round(f["lat"], 5), round(f["lon"], 5), (f.get("licence") or "")[:14], (f.get("date") or "")[:10])
