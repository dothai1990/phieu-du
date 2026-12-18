"""Download Wikimedia Commons reference photos of Hanoi buildings into data/raw/buildings/refs/<group>/ + refs.json (URL, author, licence).
Reference only (we never copy pixels into assets). Re-run safe: skips groups that already have enough photos."""
import json, os, re, ssl, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "buildings", "refs")
CTX = ssl.create_default_context()
UA = "hoguom3d-pipeline/1.0 (research; building references)"
# group -> (queries, photos wanted)
Q = {
    "oq_aerial": (["Hanoi Old Quarter aerial view", "Hanoi Old Quarter rooftops", "Hanoi old quarter from above", "Hoan Kiem Lake aerial Hanoi", "Hanoi skyline Hoan Kiem Lake", "Hanoi roofs panorama old town", "Hà Nội phố cổ nhìn từ trên cao", "Hanoi drone Hoan Kiem"], 4),
    "oq_street": (["Hanoi Old Quarter tube houses street", "Hàng Bạc street Hanoi", "Hanoi Old Quarter shophouses", "Hang Gai Hanoi street"], 4),
    "french": (["Tràng Tiền street Hanoi", "Hanoi French colonial architecture shutters", "Lý Thái Tổ street Hanoi", "Hanoi French quarter villa"], 4),
    "modern": (["Hoan Kiem district Hanoi hotel building", "Hanoi tập thể apartment block cages", "Hanoi khu tập thể", "Hanoi communal housing apartment", "Hanoi hotel Hoan Kiem skyscraper", "Hanoi Tràng Thi street"], 3),
}

def get(u, binary=False):
    for i in range(4):
        try:
            d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=CTX, timeout=60).read()
            return d if binary else json.loads(d)
        except Exception as e:
            print("  retry", i, str(e)[:70]); time.sleep(3 * (i + 1))
    return None

def search(q, n=15):
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": q + " filetype:bitmap", "gsrnamespace": 6, "gsrlimit": n,
         "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1200}
    d = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p))
    return list((d or {}).get("query", {}).get("pages", {}).values())

def main():
    meta_path = os.path.join(OUT, "refs.json")
    os.makedirs(OUT, exist_ok=True)
    meta = json.load(open(meta_path, encoding="utf8")) if os.path.exists(meta_path) else {}
    for grp, (qs, want) in Q.items():
        d = os.path.join(OUT, grp); os.makedirs(d, exist_ok=True)
        have = meta.setdefault(grp, [])
        for q in qs:
            if len(have) >= want:
                break
            for pg in sorted(search(q), key=lambda p: p.get("index", 0)):
                ii = (pg.get("imageinfo") or [{}])[0]
                em = ii.get("extmetadata", {})
                lic = em.get("LicenseShortName", {}).get("value", "")
                if not re.search(r"CC0|CC BY|Public domain|PD", lic, re.I) or ii.get("width", 0) < 1200:
                    continue
                title = pg["title"]
                if any(h["title"] == title for h in have) or len(have) >= want:
                    continue
                fn = "%d.jpg" % (len(have) + 1)
                data = get(ii.get("thumburl") or ii["url"], binary=True)
                if not data:
                    continue
                open(os.path.join(d, fn), "wb").write(data)
                have.append({"file": fn, "title": title, "page": ii.get("descriptionurl"), "url": ii.get("thumburl"), "licence": lic,
                             "author": re.sub("<[^>]+>", "", em.get("Artist", {}).get("value", ""))[:120], "query": q})
                print(grp, fn, title, lic, flush=True)
                time.sleep(3)
        json.dump(meta, open(meta_path, "w", encoding="utf8"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    main()
