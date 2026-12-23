"""Round 3 / step 1: Esri World Imagery source metadata (date, resolution, sensor) at a few points of the game bbox.
Out: cache/esri_meta.json, prints a summary. Polite: a handful of requests."""
import json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

PTS = {"hoan_kiem": (21.0287, 105.8524), "old_quarter_n": (21.0345, 105.8500), "hang_bac": (21.0340, 105.8530),
       "trang_tien": (21.0245, 105.8560), "sw": (21.0230, 105.8470)}
URLS = [
    "https://metadata.maptiles.arcgis.com/arcgis/rest/services/World_Imagery_Metadata/MapServer/identify",
    "https://services.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/identify",
]


def ident(base, lat, lon, zoomish):
    d = 0.002
    q = {"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "sr": "4326", "layers": "all", "tolerance": "2",
         "mapExtent": f"{lon - d},{lat - d},{lon + d},{lat + d}", "imageDisplay": f"{zoomish},{zoomish},96", "returnGeometry": "false", "f": "json"}
    st, b = http(base + "?" + urllib.parse.urlencode(q))
    try:
        return st, json.loads(b)
    except Exception:
        return st, b[:300].decode("utf8", "replace")


def run():
    out = {}
    for name, (lat, lon) in PTS.items():
        for u in URLS:
            st, j = ident(u, lat, lon, 1600)
            out[f"{name}|{u.split('/services/')[1].split('/')[0]}"] = {"status": st, "resp": j}
    return out


if __name__ == "__main__":
    M = cached("esri_meta.json", run)
    for k, v in M.items():
        r = v["resp"]
        if isinstance(r, dict) and r.get("results"):
            for x in r["results"][:6]:
                a = x.get("attributes", {})
                keep = {kk: a[kk] for kk in a if kk.upper() in ("SRC_DATE", "SRC_DATE2", "SRC_RES", "SRC_ACC", "SRC_DESC", "NICE_NAME", "NICE_DESC", "MINMAP", "MAXMAP", "SAMP_RES", "LAYERNAME")}
                print(k, x.get("layerName"), json.dumps(keep, ensure_ascii=False))
        else:
            print(k, v["status"], str(r)[:200])
