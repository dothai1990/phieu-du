"""Download Wikimedia Commons street photos of Hanoi facades (2000 px thumbs) into data/raw/facade_refs/ + refs.json.
Only CC0 / Public domain / CC BY / CC BY-SA. <=1 request per second-ish (we sleep 2 s per download). Re-run safe (resumes)."""
import json, os, re, ssl, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "raw", "facade_refs")
CTX = ssl.create_default_context()
UA = "hoguom3d-facade-atlas/1.0 (non-commercial game research; Wikimedia Commons reader)"
WANT = 150
CATS = ["Old Quarter, Hanoi", "Streets in Hanoi", "Buildings in Hoàn Kiếm District", "Tube houses", "French colonial architecture in Hanoi",
        "Shophouses in Vietnam", "Hàng Bạc Street", "Hàng Bông Street", "Hàng Gai Street", "Tràng Tiền Street", "Tạ Hiện Street",
        "Houses in Hanoi", "Shops in Hanoi", "Doors in Vietnam", "Windows in Vietnam", "Balconies in Vietnam", "Hanoi street scenes"]
QUERIES = ["Hanoi Old Quarter shophouse facade", "Hanoi tube house facade", "Hanoi French colonial building shutters", "Hanoi window green shutters",
           "Hanoi old house door", "Hanoi shop front street", "Hanoi balcony laundry", "Hanoi street houses windows", "Hanoi colonial villa facade",
           "Hanoi Old Quarter street houses", "Vietnam shophouse window", "Hanoi apartment building balcony", "Hanoi alley houses", "Hanoi wooden door old"]

def get(u, binary=False):
    for i in range(5):
        try:
            d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=CTX, timeout=90).read()
            return d if binary else json.loads(d)
        except Exception as e:
            print("  retry", i, str(e)[:80], flush=True); time.sleep(20 * (i + 1))
    return None

API = "https://commons.wikimedia.org/w/api.php?"
INFO = {"prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 2000}

def q_cat(cat, n=60):
    p = dict(action="query", format="json", generator="categorymembers", gcmtitle="Category:" + cat, gcmtype="file", gcmlimit=n, **INFO)
    d = get(API + urllib.parse.urlencode(p)); time.sleep(1)
    return list(((d or {}).get("query", {}).get("pages", {})).values())

def q_search(q, n=40):
    p = dict(action="query", format="json", generator="search", gsrsearch=q + " filetype:bitmap", gsrnamespace=6, gsrlimit=n, **INFO)
    d = get(API + urllib.parse.urlencode(p)); time.sleep(1)
    return list(((d or {}).get("query", {}).get("pages", {})).values())

def ok_lic(lic):
    return bool(re.search(r"^(CC0|CC[ -]BY|Public domain|PD)", lic.strip(), re.I)) and not re.search(r"\bND\b|\bNC\b", lic)

def main():
    os.makedirs(OUT, exist_ok=True)
    mp = os.path.join(OUT, "refs.json")
    refs = json.load(open(mp, encoding="utf8")) if os.path.exists(mp) else []
    have = {r["title"] for r in refs}
    seen_bad = set()
    cp = os.path.join(OUT, "_candidates.json")  # cache: API listing is slow (429s)
    if os.path.exists(cp):
        cands = json.load(open(cp, encoding="utf8"))
    else:
        cands = []
        for c in CATS:
            cands += [(pg, "cat:" + c) for pg in q_cat(c)]
        for q in QUERIES:
            cands += [(pg, "q:" + q) for pg in q_search(q)]
        json.dump(cands, open(cp, "w", encoding="utf8"))
    print("candidates", len(cands), flush=True)
    def key(t):
        ii = (t[0].get("imageinfo") or [{}])[0]
        return -(ii.get("width", 0) * ii.get("height", 0))
    cands.sort(key=key)
    for pg, src in cands:
        if len(refs) >= WANT:
            break
        title = pg.get("title", "")
        ii = (pg.get("imageinfo") or [{}])[0]
        if not ii or title in have or title in seen_bad:
            continue
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "")
        if ii.get("mime") != "image/jpeg" or not ok_lic(lic) or ii.get("width", 0) < 2000:
            continue
        if not re.search(r"hanoi|hà nội|ha noi|hoan kiem|hoàn kiếm|phố|pho |old quarter|hàng|hang |tràng|trang tien", (title + " " + src).lower()):
            continue
        fn = "%03d.jpg" % (len(refs) + 1)
        data = get(ii.get("thumburl") or ii["url"], binary=True)
        time.sleep(7)
        if not data or len(data) < 30000:
            seen_bad.add(title); continue
        open(os.path.join(OUT, fn), "wb").write(data)
        refs.append({"file": fn, "title": title, "page": ii.get("descriptionurl"), "url": ii.get("thumburl"),
                     "orig_size": [ii.get("width"), ii.get("height")], "licence": lic,
                     "licence_url": em.get("LicenseUrl", {}).get("value", ""),
                     "author": re.sub(r"\s+", " ", re.sub("<[^>]+>", "", em.get("Artist", {}).get("value", "")))[:160], "source": src})
        have.add(title)
        json.dump(refs, open(mp, "w", encoding="utf8"), indent=1, ensure_ascii=False)
        print(len(refs), fn, ascii(title), lic, flush=True)
    print("done", len(refs))

if __name__ == "__main__":
    main()
