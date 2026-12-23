"""Round 2 / step 7: geocoder tolerance test (D29). Nominatim (1 req/s, UA, cached) + Photon (komoot) + Wikipedia opensearch (as a possible fallback).
Out: cache/geocode.json (raw), out/v2_geocode.txt (summary)."""
import json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

QUERIES = [  # (query, expected substring in name/display, note)
    ("Hồ Hoàn Kiếm", "Hoàn Kiếm", "correct, with diacritics"),
    ("ho guom", "Hoàn Kiếm", "nickname, no diacritics"),
    ("ho hoan kiem", "Hoàn Kiếm", "no diacritics"),
    ("hoan kiem lak", "Hoàn Kiếm", "typo + English"),
    ("hoan kiem lake", "Hoàn Kiếm", "English"),
    ("hang chau tay ho", "Tây Hồ", "garbled: Hồ Tây / Hàng ... "),
    ("ho tay hanoi", "Tây", "West Lake"),
    ("pho co hoi an", "Hội An", "no diacritics"),
    ("hoi an ancient town", "Hội An", "English"),
    ("kyoto fushimi inri", "Fushimi", "typo Inari"),
    ("kyoto fushimi inari", "Fushimi", "correct"),
    ("sagrada familia barcelon", "Sagrada", "typo"),
    ("eifel towr", "Eiffel", "typo"),
    ("van mieu quoc tu giam", "Văn Miếu", "no diacritics"),
    ("chua mot cot", "Một Cột", "no diacritics"),
    ("nha tho lon ha noi", "Nhà thờ", "no diacritics"),
    ("dinh tien hoang ha noi", "Đinh Tiên Hoàng", "street"),
    ("shibuya crosing tokyo", "Shibuya", "typo"),
]
CP = os.path.join(CACHE, "geocode.json")
cache = json.load(open(CP, encoding="utf8")) if os.path.exists(CP) else {}
last = [0.0]


def get(key, url, gap=1.1):
    if key in cache:
        return cache[key]
    d = gap - (time.time() - last[0])
    if d > 0:
        time.sleep(d)
    s, b = http(url, timeout=40, retries=2)
    last[0] = time.time()
    try:
        v = {"status": s, "body": json.loads(b.decode("utf8"))} if s == 200 else {"status": s, "body": b.decode("utf8", "replace")[:200]}
    except Exception as e:
        v = {"status": s, "body": str(e)}
    cache[key] = v
    json.dump(cache, open(CP, "w", encoding="utf8"), ensure_ascii=False)
    return v


def nominatim(q):
    u = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 5, "accept-language": "vi,en", "addressdetails": 0})
    v = get("nom|" + q, u)
    if v["status"] != 200:
        return v["status"], []
    return 200, [(x.get("display_name", "")[:90], x.get("category", "") + "/" + x.get("type", ""), round(float(x["lat"]), 4), round(float(x["lon"]), 4)) for x in v["body"]]


def photon(q):
    u = "https://photon.komoot.io/api/?" + urllib.parse.urlencode({"q": q, "limit": 5})
    v = get("pho|" + q, u, gap=1.1)
    if v["status"] != 200:
        return v["status"], []
    out = []
    for f in v["body"].get("features", []):
        p = f["properties"]; c = f["geometry"]["coordinates"]
        out.append((", ".join(str(p.get(k)) for k in ("name", "city", "country") if p.get(k)), p.get("osm_key", "") + "/" + p.get("osm_value", ""), round(c[1], 4), round(c[0], 4)))
    return 200, out


def wiki(q):
    u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json", "srinfo": "suggestion"})
    v = get("wik|" + q, u, gap=0.3)
    if v["status"] != 200:
        return v["status"], []
    b = v["body"]["query"]
    return 200, [(x["title"], "", 0, 0) for x in b.get("search", [])] + ([("DID-YOU-MEAN: " + b["searchinfo"]["suggestion"], "", 0, 0)] if b.get("searchinfo", {}).get("suggestion") else [])


lines = []
score = {"nom": [0, 0], "pho": [0, 0], "wik": [0, 0]}
for q, exp, note in QUERIES:
    lines.append(f"## {q!r}  (expect '{exp}'; {note})")
    for tag, fn in (("nom", nominatim), ("pho", photon), ("wik", wiki)):
        st, res = fn(q)
        top1 = bool(res) and exp.lower() in (res[0][0]).lower()
        top5 = any(exp.lower() in r[0].lower() for r in res)
        if st == 200:
            score[tag][0] += top1; score[tag][1] += 1
        lines.append(f"  {tag} status={st} top1={'Y' if top1 else 'n'} top5={'Y' if top5 else 'n'}")
        for r in res[:3]:
            lines.append(f"      {r}")
lines.append("SCORE top1 (hits, answered): " + json.dumps(score))
open(os.path.join(OUT, "v2_geocode.txt"), "w", encoding="utf8").write("\n".join(lines))
print("\n".join(l for l in lines if l.startswith("##") or "status" in l or l.startswith("SCORE")))
