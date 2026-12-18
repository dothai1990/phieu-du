"""Download a few Wikimedia Commons reference photos per tree species into data/raw/trees/refs/<species>/ + refs.json (URL, author, licence).
Reference only (we never copy pixels into assets). Re-run safe: skips files that exist."""
import json, os, re, ssl, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "trees", "refs")
CTX = ssl.create_default_context()
UA = "hoguom3d-pipeline/1.0 (research; tree references)"
# species id -> (search queries, how many photos)
Q = {
    "lieu": ["Salix babylonica weeping willow lake", "Salix babylonica Hanoi"],
    "locvung": ["Barringtonia acutangula tree", "Barringtonia acutangula Hanoi lake"],
    "si": ["Ficus microcarpa aerial roots tree", "Ficus benjamina banyan Hanoi", "Ficus virens aerial roots"],
    "sau": ["Dracontomelon duperreanum tree", "Dracontomelon", "cây sấu Hà Nội"],
    "xacu": ["Khaya senegalensis tree street", "Khaya senegalensis Vietnam"],
    "phuong": ["Delonix regia tree crown", "Delonix regia", "flamboyant tree Vietnam"],
    "bang": ["Terminalia catappa tree", "Terminalia catappa Vietnam"],
    "sua": ["Dalbergia tonkinensis tree", "Dalbergia tonkinensis", "cây sưa Hà Nội"],
    "banglang": ["Lagerstroemia speciosa tree", "Lagerstroemia speciosa Hanoi"],
}

def get(u, binary=False):
    for i in range(4):
        try:
            d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=CTX, timeout=60).read()
            return d if binary else json.loads(d)
        except Exception as e:
            print("  retry", i, str(e)[:70]); time.sleep(3 * (i + 1))
    return None

def search(q, n=6):
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": q + " filetype:bitmap", "gsrnamespace": 6, "gsrlimit": n,
         "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 900}
    d = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p))
    return list((d or {}).get("query", {}).get("pages", {}).values())

def main():
    meta_path = os.path.join(OUT, "refs.json")
    meta = json.load(open(meta_path, encoding="utf8")) if os.path.exists(meta_path) else {}
    for sp, qs in Q.items():
        d = os.path.join(OUT, sp); os.makedirs(d, exist_ok=True)
        have = meta.setdefault(sp, [])
        if len(have) >= 3:
            continue
        for q in qs:
            for pg in search(q):
                ii = (pg.get("imageinfo") or [{}])[0]
                em = ii.get("extmetadata", {})
                lic = em.get("LicenseShortName", {}).get("value", "")
                if not re.search(r"CC0|CC BY|Public domain|PD", lic, re.I) or ii.get("width", 0) < 900:
                    continue
                title = pg["title"]
                if any(h["title"] == title for h in have) or len(have) >= 3:
                    continue
                fn = "%d.jpg" % (len(have) + 1)
                data = get(ii.get("thumburl") or ii["url"], binary=True)
                if not data:
                    continue
                open(os.path.join(d, fn), "wb").write(data)
                have.append({"file": fn, "title": title, "page": ii.get("descriptionurl"), "url": ii.get("thumburl"), "licence": lic,
                             "author": re.sub("<[^>]+>", "", em.get("Artist", {}).get("value", ""))[:120], "query": q})
                print(sp, fn, title, lic, flush=True)
                time.sleep(4)
        json.dump(meta, open(meta_path, "w", encoding="utf8"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    main()
