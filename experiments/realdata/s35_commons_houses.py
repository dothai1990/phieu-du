"""Round 3 / method 2: Commons photos titled "<shop>, <no> <street>, Hà Nội" (geotagged, CC BY-SA, 2015) -> OSM footprint.
Locate via (a) POI with the same shop name or address (OSM / Overture) within 120 m of the camera, else (b) footprints within 25 m
of the camera on the far side. Downloads 1280px thumbs to cache/commons_photos/. Out: out/v3_commons_match.json (candidates to check by eye)."""
import json, os, re, sys, time, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

PD = os.path.join(CACHE, "commons_photos")
F = json.load(open(os.path.join(CACHE, "commons_geo.json"), encoding="utf8"))
RX = re.compile(r"^File:(.+?), (?:số )?(\d{1,3}[A-Za-z]?(?:-\d+)?) ([^,]+), Hà Nội (\d{3})\.(?:jpg|JPG)$")
SKIP = ("Quang Trung", "Bà Triệu", "Tràng Tiền", "Lý Thường Kiệt", "Trần Hưng Đạo", "Lê Thánh Tông", "Hàng Bài")


def norm(s):
    s = unicodedata.normalize("NFD", s or "").replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn").lower()).strip()


def main():
    os.makedirs(PD, exist_ok=True)
    B = load_osm_buildings()
    for b in B:
        b["c"] = centroid(b["ring"]); b["A"] = abs(area(b["ring"]))
    osm = [(e["tags"].get("name"), e["lat"], e["lon"], e["tags"]) for e in json.load(open(os.path.join(CACHE, "osm_pois_full.json"), encoding="utf8"))["elements"] if "lat" in e]
    ov = []
    for p in json.load(open(os.path.join(CACHE, "overture_places_full.json"), encoding="utf8")):
        m = re.match(r"POINT \(([\d.]+) ([\d.]+)\)", p.get("wkt", ""))
        if m:
            ov.append((p["names"]["primary"], float(m.group(2)), float(m.group(1)), p.get("addresses")))
    out = []
    for f in F:
        m = RX.match(f["title"])
        if not m or any(s in m.group(3) for s in SKIP) or not f.get("thumb"):
            continue
        shop, no, street, k = m.groups()
        fn = os.path.join(PD, norm(f["title"][5:-4]).replace(" ", "_")[:80] + ".jpg")
        if not os.path.exists(fn):
            st, b = http(f["thumb"]); time.sleep(1)
            if st == 200:
                open(fn + ".tmp", "wb").write(b); os.replace(fn + ".tmp", fn)
        ce, cn = en(f["lat"], f["lon"])
        hits = []
        for src, L in (("osm", osm), ("ovt", ov)):
            for nm, la, lo, extra in L:
                e, n = en(la, lo)
                d = math.hypot(e - ce, n - cn)
                if d > 120:
                    continue
                addr_ok = no in json.dumps(extra, ensure_ascii=False) and norm(street).split()[-1] in norm(json.dumps(extra, ensure_ascii=False))
                if (len(norm(shop)) >= 3 and norm(shop) in norm(nm)) or addr_ok:
                    hits.append({"src": src, "name": nm, "d_cam": round(d, 1), "e": e, "n": n, "addr_ok": addr_ok})
        cands = []
        for h in hits or [{"src": "camera", "e": ce, "n": cn}]:
            near = sorted(B, key=lambda b: (0 if pip((h["e"], h["n"]), b["ring"]) else 1, math.hypot(b["c"][0] - h["e"], b["c"][1] - h["n"])))[:3]
            cands.append({"via": h, "osm": [(b["id"], round(b["A"]), b["tags"].get("building:levels"), round(math.hypot(b["c"][0] - h["e"], b["c"][1] - h["n"]), 1)) for b in near]})
        out.append({"title": f["title"], "page": f.get("page"), "licence": f.get("licence"), "author": re.sub("<[^>]+>", "", f.get("author") or ""),
                    "date": f.get("date"), "shop": shop, "addr": f"{no} {street}", "cam": [round(ce, 1), round(cn, 1)], "photo": os.path.relpath(fn, ROOT).replace("\\", "/"), "cands": cands})
    json.dump(out, open(os.path.join(OUT, "v3_commons_match.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    for o in out:
        print(o["addr"], "|", o["shop"], "|", [(c["via"].get("src"), c["via"].get("name"), c["osm"][0]) for c in o["cands"]][:3])


if __name__ == "__main__":
    main()
