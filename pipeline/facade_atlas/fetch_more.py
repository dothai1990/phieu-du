"""Second fetch round (2026-12-21): more Commons photos for window_modern / balcony / shopfront / tube windows.
Polite: <=1 request / 2 s, exponential backoff on HTTP 429/5xx, resumes from refs.json (+ cache _cand2.json).
Only CC0 / PD / CC BY / CC BY-SA. Run: python -I pipeline/facade_atlas/fetch_more.py [max_new]. Fresh clone (photos missing): restore_refs.py"""
import json, os, re, ssl, sys, time, urllib.parse, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "raw", "facade_refs")
CTX = ssl.create_default_context()
UA = "hoguom3d-facade-atlas/1.1 (non-commercial game research; Commons reader)"
GAP = 2.2
CATS = ["Hàng Bông Street", "Tạ Hiện Street", "Hàng Bạc Street", "Hàng Gai Street", "Hàng Đào Street", "Hàng Mã Street", "Lương Văn Can Street",
        "Balconies in Vietnam", "Shophouses in Vietnam", "Tube houses", "Old Quarter, Hanoi", "Hoàn Kiếm District", "Nam Định",
        "Streets in Hải Phòng", "Buildings in Hải Phòng", "Streets in Nam Định", "Shopfronts in Vietnam", "Windows in Vietnam",
        "Roller shutters", "Houses in Hanoi", "Residential buildings in Hanoi", "Buildings in Hanoi"]
QUERIES = ["Hanoi Hàng Bông street houses", "Hanoi Tạ Hiện street building", "Hanoi balcony railing house", "Hanoi balcony facade",
           "Vietnam tube house aluminium window", "Hanoi narrow house facade", "Hanoi shop shutters closed", "Hanoi roller shutter shop",
           "Hải Phòng shophouse facade", "Nam Định street houses", "Hanoi house balcony iron grille", "Hanoi residential house front",
           "Vietnam townhouse facade windows", "Hanoi alley house windows", "Hanoi Hàng Bạc street", "Hanoi Hàng Gai street shops"]
_last = [0.0]

def get(u, binary=False):
    for i in range(7):
        dt = time.time() - _last[0]
        if dt < GAP:
            time.sleep(GAP - dt)
        try:
            _last[0] = time.time()
            d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=CTX, timeout=90).read()
            return d if binary else json.loads(d)
        except urllib.error.HTTPError as e:
            w = 30 * (2 ** i) if e.code in (429, 503) else 10 * (i + 1)
            print("  http", e.code, "wait", w, flush=True); time.sleep(w)
        except Exception as e:
            print("  retry", i, str(e)[:60], flush=True); time.sleep(15 * (i + 1))
    return None

API = "https://commons.wikimedia.org/w/api.php?"
INFO = {"prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 2000}

def save_json(path, obj, **kw):
    tmp = path + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf8"), **kw)
    os.replace(tmp, path)

def listing(kind, key, n=50):
    if kind == "cat":
        p = dict(action="query", format="json", generator="categorymembers", gcmtitle="Category:" + key, gcmtype="file", gcmlimit=n, **INFO)
    else:
        p = dict(action="query", format="json", generator="search", gsrsearch=key + " filetype:bitmap", gsrnamespace=6, gsrlimit=n, **INFO)
    d = get(API + urllib.parse.urlencode(p))
    if d is None:
        return None                      # request failed: caller must not mark the tag done
    return list((d.get("query", {}).get("pages", {})).values())

def ok_lic(lic):
    return bool(re.search(r"^(CC0|CC[ -]BY|Public domain|PD)", lic.strip(), re.I)) and not re.search(r"\bND\b|\bNC\b", lic)

def main():
    maxnew = int(sys.argv[1]) if len(sys.argv) > 1 else 70
    mp = os.path.join(OUT, "refs.json")
    refs = json.load(open(mp, encoding="utf8"))
    have = {r["title"] for r in refs}
    cp = os.path.join(OUT, "_cand2.json")
    cands = json.load(open(cp, encoding="utf8")) if os.path.exists(cp) else {"done": [], "items": []}
    for kind, lst in (("cat", CATS), ("q", QUERIES)):
        for k in lst:
            tag = kind + ":" + k
            if tag in cands["done"]:
                continue
            pgs = listing(kind, k)
            if pgs is None:
                print("listing failed, retry next run:", ascii(tag), flush=True); continue
            for pg in pgs:
                cands["items"].append([pg, tag])
            cands["done"].append(tag)
            save_json(cp, cands)
            print("listed", ascii(tag), len(cands["items"]), flush=True)
    items = cands["items"]
    items.sort(key=lambda t: -(((t[0].get("imageinfo") or [{}])[0].get("width", 0)) * ((t[0].get("imageinfo") or [{}])[0].get("height", 0))))
    new = 0
    for pg, src in items:
        if new >= maxnew:
            break
        title = pg.get("title", "")
        ii = (pg.get("imageinfo") or [{}])[0]
        if not ii or title in have:
            continue
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "")
        if ii.get("mime") != "image/jpeg" or not ok_lic(lic) or ii.get("width", 0) < 1800:
            continue
        low = (title + " " + src + " " + em.get("ImageDescription", {}).get("value", "")).lower()
        if not re.search(r"vi[eệ]t|hanoi|hà nội|ha noi|hoan kiem|hoàn kiếm|hàng|hang |tạ hiện|nam định|nam dinh|hải phòng|hai phong|saigon|sài gòn", low):
            continue
        if re.search(r"portrait|temple|pagoda|chùa|lake|hồ |food|phở|market|chợ|motorbike|train|plane|airport|flag|map|logo|diagram", title.lower()):
            continue
        fn = "%03d.jpg" % (len(refs) + 1)
        data = get(ii.get("thumburl") or ii["url"], binary=True)
        if not data or len(data) < 30000:
            have.add(title); continue
        open(os.path.join(OUT, fn) + ".tmp", "wb").write(data); os.replace(os.path.join(OUT, fn) + ".tmp", os.path.join(OUT, fn))
        refs.append({"file": fn, "title": title, "page": ii.get("descriptionurl"), "url": ii.get("thumburl"),
                     "orig_size": [ii.get("width"), ii.get("height")], "licence": lic,
                     "licence_url": em.get("LicenseUrl", {}).get("value", ""),
                     "author": re.sub(r"\s+", " ", re.sub("<[^>]+>", "", em.get("Artist", {}).get("value", "")))[:160], "source": src})
        have.add(title); new += 1
        save_json(mp, refs, indent=1, ensure_ascii=False)
        print(len(refs), fn, ascii(title)[:70], lic, flush=True)
    print("done", len(refs), "new", new)

if __name__ == "__main__":
    main()
