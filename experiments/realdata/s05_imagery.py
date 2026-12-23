"""Street-level imagery coverage for the study bbox: Mapillary (token?), KartaView, Panoramax. Writes cache/imagery.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
res = {}
tok = os.environ.get("MAPILLARY_TOKEN")
res["mapillary_token_present"] = bool(tok)
st, b = http(f"https://graph.mapillary.com/images?bbox={W},{S},{E},{N}&fields=id,captured_at,compass_angle&limit=5", timeout=30, retries=1)
res["mapillary_no_token"] = [st, b[:200].decode("utf8", "ignore")]
# Panoramax public instance
st, b = http(f"https://api.panoramax.xyz/api/search?bbox={W},{S},{E},{N}&limit=100", timeout=60, retries=2)
res["panoramax_status"] = st
try:
    j = json.loads(b)
    feats = j.get("features", [])
    res["panoramax_n"] = len(feats)
    res["panoramax_dates"] = sorted(f["properties"].get("datetime", "")[:10] for f in feats)[:3] + sorted(f["properties"].get("datetime", "")[:10] for f in feats)[-3:]
    res["panoramax_hours"] = sorted({f["properties"].get("datetime", "")[11:13] for f in feats})
except Exception as e:
    res["panoramax_err"] = str(e) + b[:200].decode("utf8", "ignore")
# KartaView (OpenStreetCam) v2
for url in (f"https://api.openstreetcam.org/2.0/photo/?bbTopLeft={N},{W}&bbBottomRight={S},{E}&join=sequence&itemsPerPage=100",
            f"https://api.openstreetcam.org/1.0/list/nearby-photos/?lat=21.0288&lng=105.8538&distance=300"):
    st, b = http(url, timeout=60, retries=1)
    res[url.split("?")[0][-40:]] = [st, b[:400].decode("utf8", "ignore")]
json.dump(res, open(os.path.join(CACHE, "imagery.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False)[:3500])
