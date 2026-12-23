"""Round 2 / step 6b: POI (OSM + Overture conf>=0.8) -> broad facade class per building; coverage on the Dinh Tien Hoang segment and the whole bbox.
Classes: glass (glass shopfront), shutter (roller shutter / trade), eatery (open front eatery/cafe/bar), office (office/bank/gov), hotel, civic (school/worship/museum/hospital: no shop facade), none.
Out: out/v2_poi_facade.json (per building class), out/v2_poi_stats.json"""
import json, os, sys, collections as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from shapely import wkt as swkt
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree

OSM_SHOP = {"clothes": "glass", "shoes": "glass", "bag": "glass", "jewelry": "glass", "mobile_phone": "glass", "cosmetics": "glass", "beauty": "glass", "hairdresser": "glass", "massage": "glass",
            "gift": "glass", "books": "glass", "art": "glass", "photo": "glass", "optician": "glass", "department_store": "glass", "supermarket": "glass", "travel_agency": "glass", "perfumery": "glass",
            "florist": "glass", "electronics": "glass", "computer": "glass", "watches": "glass", "boutique": "glass", "tailor": "glass", "variety_store": "glass", "outdoor": "glass", "sports": "glass", "stationery": "glass",
            "convenience": "shutter", "motorcycle": "shutter", "hardware": "shutter", "laundry": "shutter", "copyshop": "shutter", "car_repair": "shutter", "bicycle": "shutter", "wholesale": "shutter", "mobile_phone_repair": "shutter",
            "bakery": "eatery", "coffee": "eatery", "confectionery": "eatery", "beverages": "eatery", "ice_cream": "eatery", "tea": "eatery", "deli": "eatery", "greengrocer": "shutter", "butcher": "shutter", "alcohol": "shutter"}
OSM_AMEN = {"restaurant": "eatery", "cafe": "eatery", "bar": "eatery", "pub": "eatery", "fast_food": "eatery", "ice_cream": "eatery", "food_court": "eatery", "biergarten": "eatery",
            "bank": "office", "bureau_de_change": "office", "post_office": "office", "police": "office", "townhall": "office", "courthouse": "office", "pharmacy": "glass", "clinic": "glass", "dentist": "glass", "doctors": "glass",
            "school": "civic", "kindergarten": "civic", "college": "civic", "university": "civic", "place_of_worship": "civic", "hospital": "civic", "theatre": "civic", "library": "civic", "marketplace": "shutter", "cinema": "civic",
            "bicycle_rental": "shutter", "language_school": "office"}
OSM_TOUR = {"hotel": "hotel", "hostel": "hotel", "guest_house": "hotel", "motel": "hotel", "apartment": "hotel", "museum": "civic", "gallery": "glass", "information": "glass"}
OSM_SKIP_AMEN = {"atm", "bench", "toilets", "drinking_water", "parking", "fountain", "parking_entrance", "waste_basket", "shelter", "taxi", "bicycle_parking", "motorcycle_parking", "charging_station", "fuel", "vending_machine"}
OV_BASIC = {"hotel": "hotel", "lodging": "hotel", "private_lodging": "hotel", "restaurant": "eatery", "coffee_shop": "eatery", "cafe": "eatery", "bar": "eatery", "casual_eatery": "eatery", "fast_food_restaurant": "eatery",
            "non_alcoholic_beverage_venue": "eatery", "smoothie_juice_bar": "eatery", "food_and_beverage_store": "shutter", "convenience_store": "shutter", "fashion_and_apparel_store": "glass", "personal_or_beauty_service": "glass",
            "wellness_service": "glass", "shopping": "glass", "electronics_store": "glass", "flowers_and_gifts_store": "glass", "books_music_and_video_store": "glass", "arts_crafts_and_hobby_store": "glass", "personal_care_and_beauty_store": "glass",
            "art_gallery": "glass", "travel_service": "glass", "hardware_home_and_garden_store": "shutter", "auto_dealer": "shutter", "professional_service": "office", "real_estate_service": "office", "bank_or_credit_union": "office",
            "financial_service": "office", "government_office": "office", "event_or_party_service": "office", "home_service": "shutter", "manufacturer": "shutter", "elementary_school": "civic", "specialty_school": "civic",
            "historic_site": "civic", "hospital": "civic", "music_venue": "eatery", "arts_and_entertainment": "civic"}


def cls_osm(t):
    if "shop" in t: return OSM_SHOP.get(t["shop"], "glass")
    a = t.get("amenity")
    if a:
        if a in OSM_SKIP_AMEN: return None
        return OSM_AMEN.get(a, "glass" if t.get("name") else None)
    if "tourism" in t: return OSM_TOUR.get(t["tourism"])
    if "office" in t: return "office"
    if "craft" in t: return "shutter"
    return None


def main():
    bl = []
    for b in json.load(open(os.path.join(OUT, "v2_table.json"), encoding="utf8")):
        bl.append((b["id"], Polygon(b["ring"]).buffer(0), b["area"]))
    tree = STRtree([p for _, p, _ in bl])
    pois = []
    for e in json.load(open(os.path.join(CACHE, "osm_pois_full.json"), encoding="utf8"))["elements"]:
        t = e.get("tags", {}); c = cls_osm(t)
        la, lo = (e["lat"], e["lon"]) if e["type"] == "node" else (e["center"]["lat"], e["center"]["lon"])
        pois.append({"src": "osm", "cls": c, "pt": Point(en(la, lo)), "named": "name" in t, "cat": next((k + "=" + t[k] for k in ("shop", "amenity", "tourism", "office", "craft") if k in t), "?")})
    for p in json.load(open(os.path.join(CACHE, "overture_places_full.json"), encoding="utf8")):
        g = swkt.loads(p["wkt"]); conf = p["confidence"] or 0
        bc = p.get("basic_category")
        pois.append({"src": "ov", "cls": OV_BASIC.get(bc), "pt": Point(en(g.y, g.x)), "conf": conf, "named": bool((p.get("names") or {}).get("primary")), "cat": str(bc),
                     "ok": conf >= 0.8})
    stats = {"pois_osm": sum(1 for p in pois if p["src"] == "osm"), "pois_ov": sum(1 for p in pois if p["src"] == "ov"), "ov_conf08": sum(1 for p in pois if p["src"] == "ov" and p["ok"]),
             "osm_with_class": sum(1 for p in pois if p["src"] == "osm" and p["cls"]), "ov08_with_class": sum(1 for p in pois if p["src"] == "ov" and p["ok"] and p["cls"]),
             "ov08_unmapped_cats": C.Counter(p["cat"] for p in pois if p["src"] == "ov" and p["ok"] and not p["cls"]).most_common(12)}
    per = {b[0]: [] for b in bl}
    for p in pois:
        if not p["cls"] or (p["src"] == "ov" and not p["ok"]):
            continue
        for j in tree.query(p["pt"].buffer(5)):
            bid, poly, _ = bl[j]
            if poly.distance(p["pt"]) <= 5:
                per[bid].append((p["src"], p["cls"]))
    res = {}
    for bid, lst in per.items():
        if not lst: continue
        cnt = C.Counter(c for _, c in lst)
        top = cnt.most_common(1)[0][0]
        srcs = {s for s, c in lst if c == top}
        res[bid] = {"cls": top, "n": len(lst), "both": len(srcs) == 2, "mixed": len(cnt) > 1}
    json.dump(res, open(os.path.join(OUT, "v2_poi_facade.json"), "w"))
    area = {b[0]: b[2] for b in bl}
    seg = json.load(open(os.path.join(OUT, "segment.json"), encoding="utf8"))
    segA = [o["id"] for o in seg if o["set"] == "A"]; segAll = [o["id"] for o in seg]
    shops = [b for b in area if 25 <= area[b] <= 300]   # plausible shophouses (exclude slivers and big blocks)

    def cov(ids):
        ids = list(ids)
        h = [i for i in ids if i in res]
        return {"n": len(ids), "with_class": len(h), "pct": round(100 * len(h) / max(1, len(ids)), 1), "classes": dict(C.Counter(res[i]["cls"] for i in h)),
                "both_sources": sum(1 for i in h if res[i]["both"]), "mixed": sum(1 for i in h if res[i]["mixed"])}
    stats["segment_A"] = cov(segA); stats["segment_A+B"] = cov(segAll); stats["bbox_all"] = cov(area); stats["bbox_25_300m2"] = cov(shops)
    stats["bbox_all_with_class_excl_civic"] = sum(1 for v in res.values() if v["cls"] != "civic")
    json.dump(stats, open(os.path.join(OUT, "v2_poi_stats.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(stats, indent=1, ensure_ascii=False))


main()
