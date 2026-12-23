"""Microsoft GlobalMLBuildingFootprints: find the level-9 quadkey of the study area, download that part (cached), clip to bbox."""
import csv, gzip, io, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
def quadkey(lat, lon, z=9):
    x = (lon + 180) / 360 * 2 ** z
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 2 ** z
    x, y = int(x), int(y); q = ""
    for i in range(z, 0, -1):
        m = 1 << (i - 1); d = (1 if x & m else 0) + (2 if y & m else 0); q += str(d)
    return q
qk = quadkey(21.0288, 105.8525); print("quadkey", qk)
rows = [r for r in csv.DictReader(open(os.path.join(CACHE, "ms_links.csv"), encoding="utf8")) if r["QuadKey"] == qk]
print(rows)
S, W, N, E = 21.0250, 105.8520, 21.0325, 105.8570
out = []
for r in rows:
    p = os.path.join(CACHE, f"ms_{qk}_{os.path.basename(r['Url'])}")
    if not os.path.exists(p):
        st, b = http(r["Url"], timeout=300, retries=2)
        print("dl", st, len(b))
        if st != 200: continue
        open(p, "wb").write(b)
    n = 0; heights = []
    for line in gzip.open(p, "rt", encoding="utf8"):
        n += 1
        f = json.loads(line)
        xs = [c[0] for c in f["geometry"]["coordinates"][0]]; ys = [c[1] for c in f["geometry"]["coordinates"][0]]
        if W <= sum(xs) / len(xs) <= E and S <= sum(ys) / len(ys) <= N:
            out.append({"props": f.get("properties"), "ring": f["geometry"]["coordinates"][0]})
    print("part rows", n, "in bbox", len(out))
json.dump(out, open(os.path.join(CACHE, "ms_bbox.json"), "w"))
from collections import Counter
print("height values", Counter(str(o["props"].get("height")) for o in out).most_common(5))
print("sample", out[0]["props"] if out else None)
