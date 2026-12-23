"""D29 data-coverage hints for a candidate region (cheap checks only; sources tested in docs/research/realdata_feasibility.md).

hints(bbox, country_code) -> {"osm": {...counts...}, "sources": {height/poi/facade source -> yes/no/unknown}, "flags": [...],
                              "height_order": [...], "attribution": [...]}
Only ONE network request: an Overpass `out count` on the bbox (cached in data/raw/geocode_cache/overpass.json).
The rest is static knowledge: Google Open Buildings 2.5D covers Africa, South/South-East Asia, Latin America (`verify`
per country at sites.research.google/open-buildings); GlobalBuildingAtlas is global (CC BY-NC 4.0, D30: personal
non-commercial use only); Mapillary needs a token -> "unknown".
"""
import json, urllib.parse

from . import net

OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]

SE_ASIA = {"vn", "th", "kh", "la", "mm", "my", "sg", "id", "ph", "bn", "tl"}
S_ASIA = {"in", "bd", "lk", "np", "bt", "pk", "mv"}
AFRICA = set("dz ao bj bw bf bi cv cm cf td km cg cd ci dj eg gq er sz et ga gm gh gn gw ke ls lr ly mg mw ml mr mu ma "
             "mz na ne ng rw st sn sc sl so za ss sd tz tg tn ug zm zw eh re yt".split())
LATAM = set("mx gt bz sv hn ni cr pa co ve ec pe bo br py uy ar cl gy sr gf cu do ht jm pr tt bs bb lc vc gd ag dm kn".split())
GOOGLE_25D = SE_ASIA | S_ASIA | AFRICA | LATAM

COUNTRY_FLAGS = {
    "cn": "China: GCJ-02 offset on Chinese basemaps/imagery (OSM is WGS-84, mixing them shifts ~300-500 m); OSM buildings "
          "sparse; no Google 2.5D; Mapillary thin -> heights mostly GBA or guessed",
    "kp": "North Korea: almost no open building data",
    "kr": "South Korea: map-data export limits; OSM buildings fair, no Google 2.5D -> GBA for heights",
    "jp": "Japan: OSM buildings dense; PLATEAU LoD1/2 3D city models exist for major cities (verify licence/area); no Google 2.5D",
    "vn": "Viet Nam: OSM heights rare (~8 % of buildings); Google 2.5D calibration h = 1.81 + 0.80*g from round 2 applies",
}


def _overpass_query(b):
    s, w, n, e = b["south"], b["west"], b["north"], b["east"]
    return ("[out:json][timeout:25][bbox:%.5f,%.5f,%.5f,%.5f];"
            "way[building];out count;"
            "way[building][\"building:levels\"];out count;"
            "way[building][height];out count;"
            "nwr[shop];out count;"
            "nwr[amenity~\"^(restaurant|cafe|fast_food|bar|bank|pharmacy)$\"];out count;") % (s, w, n, e)


def _trim_counts(body):
    """None when Overpass timed out (HTTP 200 + `remark`, fewer than 5 counts): never cache a partial answer."""
    c = [int((el.get("tags") or {}).get("total", 0)) for el in body.get("elements", []) if el.get("type") == "count"]
    return None if body.get("remark") or len(c) < 5 else c


def osm_counts(bbox):
    """{"buildings", "with_levels", "with_height", "shops", "food_services"} for the bbox, or {"error": ...}."""
    q = _overpass_query(bbox)
    key = q
    v = None
    for url in OVERPASS:
        v = net.fetch_json("overpass", key, url, trim=_trim_counts, data=urllib.parse.urlencode({"data": q}).encode(), timeout=60)
        if v["status"] == 200 or v["status"] == "offline-miss":
            break
    if v["status"] != 200 or len(v["body"]) < 5:
        return {"error": str(v["status"])}
    b, lv, h, shop, food = v["body"][:5]
    return {"buildings": b, "with_levels": lv, "with_height": h, "shops": shop, "food_services": food,
            "height_tag_share": round((max(lv, h) / b) if b else 0.0, 3)}


def area_km2(b):
    import math
    lat = math.radians((b["south"] + b["north"]) / 2)
    return abs(b["north"] - b["south"]) * 111.2 * abs(b["east"] - b["west"]) * 111.3 * math.cos(lat)


def hints(bbox, country_code, query_osm=True):
    cc = (country_code or "").lower()
    osm = osm_counts(bbox) if query_osm else {"error": "skipped"}
    km2 = area_km2(bbox)
    flags = []
    if cc in COUNTRY_FLAGS:
        flags.append(COUNTRY_FLAGS[cc])
    if "buildings" in osm:
        dens = osm["buildings"] / km2 if km2 else 0
        osm["density_per_km2"] = round(dens)
        if dens < 300:
            flags.append("OSM buildings sparse here (%d/km2): many footprints missing -> Overture/GBA footprints needed" % dens)
        if osm["height_tag_share"] >= 0.3:
            flags.append("OSM height/levels tags common (%.0f %%): OSM heights first" % (100 * osm["height_tag_share"]))
    else:
        flags.append("Overpass count failed (%s): coverage unknown" % osm.get("error"))
    google = cc in GOOGLE_25D
    sources = {
        "osm_footprints": "yes" if osm.get("buildings") else ("unknown" if "error" in osm else "no"),
        "osm_heights": ("yes" if osm.get("height_tag_share", 0) >= 0.3 else "partial") if osm.get("buildings") else "unknown",
        "google_open_buildings_25d": "yes" if google else "no",
        "gba_lod1": "yes",
        "overture_buildings": "yes (footprints; heights copied from OSM)",
        "overture_places": "yes (use confidence >= 0.8)",
        "osm_pois": "yes" if osm.get("shops", 0) + osm.get("food_services", 0) > 0 else ("unknown" if "error" in osm else "no"),
        "mapillary": "unknown (needs token)",
        "copernicus_dem_30m": "yes (terrain only, too coarse for buildings)",
    }
    order = ["osm"] + (["google_25d"] if google else []) + ["gba", "guess"]
    attribution = ["© OpenStreetMap contributors (ODbL)"]
    if google:
        attribution.append("Google Open Buildings 2.5D Temporal (CC BY 4.0)")
    attribution.append("GlobalBuildingAtlas, TUM (CC BY-NC 4.0; non-commercial only, D30)")
    attribution.append("Overture Maps Foundation (Places: CDLA-Permissive-2.0, verify)")
    return {"area_km2": round(km2, 2), "osm": osm, "sources": sources, "height_order": order, "flags": flags,
            "attribution": attribution}


if __name__ == "__main__":
    import sys
    s, w, n, e = map(float, sys.argv[1:5])
    print(json.dumps(hints({"south": s, "west": w, "north": n, "east": e}, sys.argv[5] if len(sys.argv) > 5 else ""),
                     ensure_ascii=False, indent=1))
