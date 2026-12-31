"""Place names + real photos for the "Phiêu Du" gallery (skill dung-dia-danh, step "Tên địa điểm + ảnh thật").

Run:  python pipeline/places/fetch_place_photos.py --region ha-noi [--list data/raw/landmarks/<region>/places_list.json]
          [--out web/assets/places] [--only id,id] [--refresh id,id] [--dry]
In:   the place list (id, node, name?, wikidata?, commons?, x/z/r0?) + data/raw/landmarks/<region>/inventory.json (scene x/z, bbox radius, OSM name).
Out:  <out>/<id>/NN.webp (max 1280 px) and <out>/places.json (id, name, position, radius, photos[...]).
Source: Wikimedia Commons only, CC0 / CC BY / CC BY-SA. Per place: 1 exterior + up to 9 interior photos (fewer when Commons has fewer).
Rerunnable + resumable: API answers are cached in <cache>/api, chosen photos in <cache>/place_<id>.json, existing .webp are skipped.
One thread, throttled (1.2 s between network calls, longer backoff on 429), generic User-Agent. TLS stays on (use urllib, not curl.exe).
"""
import argparse, hashlib, html, io, json, os, re, shutil, sys, time, urllib.parse, urllib.request
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UA = {"User-Agent": "phieu-du-client/1.0"}
COMMONS = "https://commons.wikimedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
THROTTLE = 1.2
_last = [0.0]

LIC_OK = re.compile(r"^(CC0|CC[ -]BY([ -]SA)?)[ -]?([0-9.]+)?( .*)?$", re.I)
LIC_BAD = re.compile(r"\b(NC|ND)\b", re.I)
INT_CAT = re.compile(r"interior|inside|nội thất|noi that|auditorium|altar|lobby|hall of|inner", re.I)
INT_FN = re.compile(r"interior|inside|nội thất|noi that|auditorium|altar|lobby|corridor|ceiling|stage|exhibit|inner|bên trong|chính điện|ban thờ", re.I)
BAD_EXT = re.compile(r"night|đêm|evening|dusk|sunset|festival|lantern|\btet\b|tết|decor|christmas|noel|parade|ceremony|aerial|drone|flycam|from above|detail|close|crop|plan|map|logo|sign|ticket|model|painting|stamp|postcard|1900|1910|1920|1930|old", re.I)
BAD_CATS = re.compile(r"night|aerial|detail|festival|christmas|lantern|drone|panoramas of|paintings|postcards|maps|plans", re.I)


def throttle():
    d = THROTTLE - (time.time() - _last[0])
    if d > 0:
        time.sleep(d)
    _last[0] = time.time()


def http(url, binary=False, tries=5):
    for i in range(tries):
        throttle()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                b = r.read()
                return b if binary else json.loads(b.decode("utf8"))
        except Exception as e:  # 429 / 5xx / reset: back off and retry
            wait = 12 * (i + 1)
            print("  retry %d (%s) %s" % (i + 1, str(e)[:60], url[:90]), flush=True)
            time.sleep(wait)
    raise RuntimeError("failed: " + url)


class Api:
    def __init__(self, cache):
        self.dir = os.path.join(cache, "api")
        os.makedirs(self.dir, exist_ok=True)

    def get(self, base, **p):
        p.setdefault("format", "json")
        p.setdefault("formatversion", "2")
        q = urllib.parse.urlencode(sorted(p.items()))
        path = os.path.join(self.dir, hashlib.sha1((base + q).encode()).hexdigest() + ".json")
        if os.path.exists(path):
            return json.load(open(path, encoding="utf8"))
        d = http(base + "?" + q)
        tmp = path + ".tmp"
        json.dump(d, open(tmp, "w", encoding="utf8"))
        os.replace(tmp, path)
        return d


def clean(s, n=80):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    return s[:n]


def lic_norm(short):
    s = (short or "").strip()
    if not s or LIC_BAD.search(s) or not LIC_OK.match(s):
        return None
    s = s.replace("-", " ").replace("  ", " ").upper().replace("CC BY SA", "CC BY-SA")
    return s


def wikidata_info(api, qid):
    d = api.get(WIKIDATA, action="wbgetentities", ids=qid, props="labels|claims", languages="vi|en")
    e = d.get("entities", {}).get(qid, {})
    cl = e.get("claims", {})

    def vals(pid):
        return [c["mainsnak"]["datavalue"]["value"] for c in cl.get(pid, []) if c.get("mainsnak", {}).get("datavalue")]
    lab = e.get("labels", {})
    return {"vi": (lab.get("vi") or {}).get("value"), "en": (lab.get("en") or {}).get("value"), "p18": [v for v in vals("P18") if isinstance(v, str)], "p373": [v for v in vals("P373") if isinstance(v, str)]}


def cat_members(api, cat, kind, limit=200):
    out, cont = [], {}
    while len(out) < limit:
        d = api.get(COMMONS, action="query", list="categorymembers", cmtitle="Category:" + cat, cmtype=kind, cmlimit="200", **cont)
        out += [m["title"] for m in d.get("query", {}).get("categorymembers", [])]
        cont = d.get("continue") or {}
        if not cont:
            break
    return out[:limit]


def collect(api, wd, hints, search=None):
    """-> ({file title: {src flags}}, interior category names)"""
    cands = {}
    cats = list(dict.fromkeys(hints + wd["p373"]))
    for q in search or []:  # opt-in ("search": [...] in the place list): Commons category search; the first hit with files wins. Check the result by eye.
        if any(cat_members(api, c, "file", 1) for c in cats):
            break
        d = api.get(COMMONS, action="query", list="search", srsearch=q, srnamespace="14", srlimit="3")
        for h in d.get("query", {}).get("search", []):
            f = h["title"].split(":", 1)[1]
            if not INT_CAT.search(f) and cat_members(api, f, "file", 1):
                cats = [f]
                print("  search ->", f, flush=True)
                break
    for f in wd["p18"]:
        cands.setdefault("File:" + f.replace("_", " "), set()).add("p18")
    interior_cats, seen = [], set()
    for c in cats:
        for t in cat_members(api, c, "file"):
            cands.setdefault(t, set()).add("main")
        stack = [(c, 0)]
        while stack:
            cat, depth = stack.pop()
            if cat in seen or depth > 2:
                continue
            seen.add(cat)
            for s in cat_members(api, cat, "subcat", 80):
                name = s.split(":", 1)[1]
                if INT_CAT.search(name):
                    interior_cats.append(name)
                    for t in cat_members(api, name, "file", 120):
                        cands.setdefault(t, set()).add("int")
                    stack.append((name, depth + 1))
                elif depth == 0 and re.search(r"exterior|facade|mặt tiền|view", name, re.I):
                    for t in cat_members(api, name, "file", 80):
                        cands.setdefault(t, set()).add("main")
    return cands, interior_cats


def info(api, titles):
    out = {}
    titles = list(titles)
    for i in range(0, len(titles), 40):
        d = api.get(COMMONS, action="query", prop="imageinfo|coordinates", titles="|".join(titles[i:i + 40]), iiprop="url|size|mime|extmetadata", iiurlwidth="1280", coprimary="primary")
        for p in d.get("query", {}).get("pages", []):
            ii = (p.get("imageinfo") or [None])[0]
            if ii:
                ii["_coord"] = (p.get("coordinates") or [None])[0]
                out[p["title"]] = ii
    return out


def year_of(md):
    for k in ("DateTimeOriginal", "DateTime"):
        m = re.search(r"(19|20)\d\d", (md.get(k) or {}).get("value", ""))
        if m:
            return int(m.group(0))
    return None


def prep(title, ii, flags):
    md = ii.get("extmetadata", {})
    lic = lic_norm((md.get("LicenseShortName") or {}).get("value"))
    if not lic or not ii.get("mime", "").startswith("image/jpeg") and not ii.get("mime", "").startswith("image/png"):
        return None
    w, h = ii.get("width", 0), ii.get("height", 0)
    return {"title": title, "flags": sorted(flags), "w": w, "h": h, "lic": lic, "licUrl": (md.get("LicenseUrl") or {}).get("value"),
            "author": clean((md.get("Artist") or {}).get("value")) or "—", "year": year_of(md), "date": clean((md.get("DateTimeOriginal") or {}).get("value"), 24),
            "cats": (md.get("Categories") or {}).get("value", ""), "url": ii.get("thumburl") or ii.get("url"), "page": ii.get("descriptionurl"), "coord": ii.get("_coord")}


def score_ext(c):
    s = 0.0
    fn = c["title"]
    if "p18" in c["flags"]:
        s += 3
    if "main" in c["flags"]:
        s += 1
    if c["w"] < 1000:
        s -= 5
    r = c["w"] / max(1, c["h"])
    s += 2 if 1.2 <= r <= 2.0 else (-2 if r < 0.9 else 0)
    y = c["year"]
    s += 3 if y and y >= 2018 else 2 if y and y >= 2012 else 1 if y and y >= 2005 else -2 if y and y < 2000 else 0
    if BAD_EXT.search(fn):
        s -= 5
    if BAD_CATS.search(c["cats"]):
        s -= 4
    return s


def score_int(c):
    s = 0.0
    s += 1 if c["w"] >= 1000 else -3 if c["w"] < 700 else 0
    y = c["year"]
    s += 2 if y and y >= 2012 else 0
    if BAD_CATS.search(c["cats"]):
        s -= 3
    if re.search(r"night|detail|close|map|plan|logo", c["title"], re.I):
        s -= 3
    return s


def stem(t):
    return re.sub(r"[\d_\- ]+", "", t.rsplit(".", 1)[0].lower())[:25]


def brightness(img):
    return sum(img.convert("L").resize((64, 64)).getdata()) / 4096.0


def fetch_image(c):
    b = http(c["url"], binary=True)
    img = Image.open(io.BytesIO(b))
    img.load()
    return img.convert("RGB")


def save_webp(img, path):
    img.thumbnail((1280, 1280), Image.LANCZOS)
    for q in (78, 70, 62):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q, method=6)
        if len(buf.getvalue()) <= 170000:
            break
    tmp = path + ".tmp"
    open(tmp, "wb").write(buf.getvalue())
    os.replace(tmp, path)


def wikitext_cam(api, title):
    d = api.get(COMMONS, action="query", prop="revisions", titles=title, rvprop="content", rvslots="main")
    try:
        t = d["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    except Exception:
        return None
    m = re.search(r"\{\{\s*Location(?:\s+dec)?\s*\|\s*(-?[\d.]+)\s*\|\s*(-?[\d.]+)([^}]*)\}\}", t, re.I)
    kind = "camera"
    if not m:
        m = re.search(r"\{\{\s*Object location(?:\s+dec)?\s*\|\s*(-?[\d.]+)\s*\|\s*(-?[\d.]+)([^}]*)\}\}", t, re.I)
        kind = "object"
    if not m:
        return None
    hd = re.search(r"heading\s*[:=]\s*(-?[\d.]+)", m.group(3))
    return {"lat": float(m.group(1)), "lon": float(m.group(2)), "heading": float(hd.group(1)) if hd else None, "kind": kind}


def process(api, pl, inv, out_dir, cache, refresh):
    """--refresh keeps the old photos in <id>.old until the new record is written; any failure puts them back."""
    d = os.path.join(out_dir, pl["id"])
    old = d + ".old"
    if not refresh or not (os.path.isdir(d) or os.path.isdir(old)):
        return _process(api, pl, inv, out_dir, cache, refresh)
    if os.path.isdir(old):  # a killed run left it: it holds the good photos, the folder is partial
        shutil.rmtree(d, ignore_errors=True)
    else:
        os.replace(d, old)
    try:
        res = _process(api, pl, inv, out_dir, cache, refresh)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        os.replace(old, d)
        raise
    shutil.rmtree(old, ignore_errors=True)
    return res


def _process(api, pl, inv, out_dir, cache, refresh):
    pid = pl["id"]
    rpath = os.path.join(cache, "place_%s.json" % pid)
    res = json.load(open(rpath, encoding="utf8")) if os.path.exists(rpath) and not refresh else None
    if res and not res.get("photos"):
        res = None  # an empty result is retried on every run
    if res is None:
        it = inv.get(pl.get("node", pid), {})
        qid = pl.get("wikidata") or it.get("wikidata")
        wd = wikidata_info(api, qid) if qid else {"vi": None, "en": None, "p18": [], "p373": []}
        hints = pl.get("commons", [])
        print("[%s] qid=%s p373=%s hints=%s" % (pid, qid, wd["p373"], hints), flush=True)
        cands, icats = collect(api, wd, hints, pl.get("search"))
        meta = info(api, sorted(cands))
        pre = [prep(t, meta[t], cands[t]) for t in meta]
        pre = [c for c in pre if c]
        ext = [c for c in pre if "int" not in c["flags"] and not INT_FN.search(c["title"])]
        intr = [c for c in pre if "int" in c["flags"] or INT_FN.search(c["title"])]
        ext.sort(key=score_ext, reverse=True)
        pref = pl.get("exterior")  # hand-picked exterior ("File:..."), may come from outside the candidates (geosearch)
        if pref:
            pc = [c for c in pre if c["title"] == pref]
            if not pc:
                m = info(api, [pref])
                pc = [c for c in [prep(pref, m[pref], {"pick"})] if c] if pref in m else []
            if pc:
                pc[0]["pick"] = True
            ext = pc + [c for c in ext if c["title"] != pref]
        drop = pl.get("int_drop", [])  # interior titles that are not this place's interior (checked by eye)
        intr = [c for c in intr if not any(d in c["title"] for d in drop)] if drop != "all" else []
        intr.sort(key=score_int, reverse=True)
        picked_int, stems = [], set()
        for c in intr:
            if len(picked_int) >= 9 or c["w"] < 600:
                break
            if stem(c["title"]) in stems:
                continue
            stems.add(stem(c["title"]))
            picked_int.append(c)
        res = {"id": pid, "name": pl.get("name") or wd["vi"] or it.get("name") or wd["en"] or pid, "wikidata": qid, "category": (wd["p373"] or hints or [None])[0],
               "ext_ranked": [(c["title"], round(score_ext(c), 1)) for c in ext[:6]], "n_cands": len(pre), "n_int": len(intr),
               "ext": ext[:4], "int": picked_int, "done": False}
    os.makedirs(os.path.join(out_dir, pid), exist_ok=True)
    photos = []
    # exterior: first of the ranked list that is bright enough (daylight)
    chosen = None
    for c in res["ext"]:
        p = os.path.join(out_dir, pid, "01.webp")
        if res.get("ext_file") and res["ext_file"] != c["title"]:
            continue  # the exterior of an earlier run stays (--refresh <id> to choose again)
        if os.path.exists(p) and res.get("ext_file") == c["title"]:
            chosen = c
            break
        img = fetch_image(c)
        if brightness(img) < 85 and not c.get("pick"):
            print("  dark, skip", c["title"], flush=True)
            continue
        save_webp(img, p)
        res["ext_file"] = c["title"]
        chosen = c
        break
    if chosen:
        cam = wikitext_cam(api, chosen["title"])
        if not cam and chosen.get("coord"):
            cam = {"lat": chosen["coord"]["lat"], "lon": chosen["coord"]["lon"], "heading": None, "kind": "file"}
        photos.append(photo(pid, 1, "exterior", chosen, cam))
    n = 1
    for c in res["int"]:
        n += 1
        p = os.path.join(out_dir, pid, "%02d.webp" % n)
        if not os.path.exists(p):
            img = fetch_image(c)
            if brightness(img) < 25:
                n -= 1
                continue
            save_webp(img, p)
        photos.append(photo(pid, n, "interior", c, None))
    res["photos"] = photos
    res["done"] = True
    json.dump(res, open(rpath + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    os.replace(rpath + ".tmp", rpath)
    print("[%s] %s: %d photos (%d interior), %d candidates" % (pid, res["name"], len(photos), len(photos) - (1 if chosen else 0), res["n_cands"]), flush=True)
    return res


def photo(pid, n, kind, c, cam):
    return {"file": "%s/%02d.webp" % (pid, n), "kind": kind, "author": c["author"], "licence": c["lic"], "licenceUrl": c["licUrl"], "sourceUrl": c["page"],
            "title": c["title"].replace("File:", ""), "date": c["date"] or None, "cam": cam}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--list")
    ap.add_argument("--out", default=os.path.join(ROOT, "web", "assets", "places"))
    ap.add_argument("--cache", default=os.path.join(ROOT, "data", "work", "places_1228", "cache"))
    ap.add_argument("--only", default="")
    ap.add_argument("--refresh", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    lst = a.list or os.path.join(ROOT, "data", "raw", "landmarks", a.region, "places_list.json")
    places = json.load(open(lst, encoding="utf8"))["places"]
    inv = {i["node"]: i for i in json.load(open(os.path.join(ROOT, "data", "raw", "landmarks", a.region, "inventory.json"), encoding="utf8"))["items"]}
    only = set(filter(None, a.only.split(",")))
    refresh = set(filter(None, a.refresh.split(",")))
    os.makedirs(a.cache, exist_ok=True)
    api = Api(a.cache)
    out = []
    for pl in places:
        if only and pl["id"] not in only:
            continue
        it = inv.get(pl.get("node", pl["id"]), {})
        res = None
        try:
            res = process(api, pl, inv, a.out, a.cache, pl["id"] in refresh) if not a.dry and not pl.get("manual") else None  # "manual": never re-pick or delete
        except Exception as e:
            print("[%s] FAILED %s" % (pl["id"], e), flush=True)
        if res is None:
            continue
        x = pl.get("x", it.get("x"))
        z = pl.get("z", it.get("z"))
        r0 = pl.get("r0", it.get("radius") or 0)
        out.append({"id": pl["id"], "name": res["name"], "position": {"x": x, "z": z}, "radius": round(r0 + 40), "wikidata": res["wikidata"], "photos": res["photos"]})
    # places.json = every place of the list that has a finished cache record and at least one photo (so --only reruns keep the others)
    final = []
    for pl in places:
        rp = os.path.join(a.cache, "place_%s.json" % pl["id"])
        man = pl.get("manual")  # hand-added photo entries for licences the picker rejects (public domain); files already under <out>/<id>/
        if not man and not os.path.exists(rp):
            continue
        res = json.load(open(rp, encoding="utf8")) if os.path.exists(rp) else {}
        it = inv.get(pl.get("node", pl["id"]), {})
        if res.get("done") and res.get("photos") or pl.get("skip") or man:  # "skip": the photos are not right yet (reason in the list): the name stays, the photos do not
            final.append({"id": pl["id"], "name": res["name"] if res.get("name") else pl["name"], "position": {"x": pl.get("x", it.get("x")), "z": pl.get("z", it.get("z"))},
                          "radius": round(pl.get("r0", it.get("radius") or 0) + 40), "wikidata": res.get("wikidata"), "photos": man or ([] if pl.get("skip") else res["photos"])})
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "places.json"), "w", encoding="utf8") as f:
        json.dump({"region": a.region, "places": final}, f, ensure_ascii=False, indent=1)
    print("places.json: %d places, %d photos" % (len(final), sum(len(p["photos"]) for p in final)), flush=True)


if __name__ == "__main__":
    main()
