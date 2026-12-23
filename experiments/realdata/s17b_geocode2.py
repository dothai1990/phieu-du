"""Round 2 / step 7b: 2-step geocoder (Wikipedia suggestion / top title -> Nominatim) on the queries Nominatim alone failed; Photon retry. Cached; 1 req/s."""
import json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s17_geocode as G  # noqa  (re-runs s17 from cache, no new requests except uncached)
from s17_geocode import cache, get, nominatim, photon

# drop failed Photon entries so they get retried once
for k in [k for k in cache if k.startswith("pho|") and cache[k]["status"] != 200]:
    del cache[k]
cases = [("ho guom", "Hoàn Kiếm"), ("hoan kiem lak", "Hoàn Kiếm"), ("kyoto fushimi inri", "Fushimi"), ("sagrada familia barcelon", "Sagrada"), ("eifel towr", "Eiffel"),
         ("shibuya crosing tokyo", "Shibuya"), ("nha tho lon ha noi", "Nhà thờ"), ("hang chau tay ho", "Tây Hồ")]
out = []


def wiki_title(q):
    """-> (suggestion or None, [top titles])"""
    u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json", "srinfo": "suggestion"})
    b = get("wik|" + q, u, gap=0.3)["body"]["query"]
    return b.get("searchinfo", {}).get("suggestion"), [x["title"] for x in b.get("search", [])]


for q, exp in cases:
    sug, titles = wiki_title(q)
    tries = []
    if sug: tries.append(("wiki-suggest", sug))
    if titles: tries.append(("wiki-top1", titles[0]))
    toks = q.split()
    if len(toks) > 1: tries.append(("trim-last", " ".join(toks[:-1])))
    for how, qq in tries:
        st, res = nominatim(qq)
        ok = bool(res) and exp.lower() in res[0][0].lower()
        out.append(f"{q!r:30s} -> {how:12s} {qq!r:36s} top1={'Y' if ok else 'n'}  {res[0][0][:70] if res else '(empty)'}")
# photon retry
ph = []
for q, exp in cases[:4] + [("hoan kiem lake", "Hoàn Kiếm")]:
    st, res = photon(q)
    ph.append(f"photon {q!r}: status={st} " + (str(res[0][:2])[:90] if res else ""))
txt = "\n".join(out + ph)
open(os.path.join(G.OUT, "v2_geocode2.txt"), "w", encoding="utf8").write(txt)
print(txt)
