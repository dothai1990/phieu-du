"""D29 place-name resolver: typo / no-diacritics tolerant geocoding with ranked candidates.

resolve(text, country=None, limit=5) -> {"query", "candidates": [...], "ambiguous", "confidence", "routes"}

Chain (each step only when the previous one found nothing good):
  1. Nominatim on the raw text + rewritten variants (aliases / abbreviations, typo fix of generic words, Sino-Vietnamese
     exonyms -> English names).                                               one request per distinct variant
  2. Wikipedia search "did-you-mean" suggestion + top title (vi, en; ja/zh only for CJK input) -> Nominatim.
  3. Drop trailing words one by one (>= 2 words left) -> Nominatim.
Candidates are merged by OSM id and ranked by text match, Nominatim importance, place-type prior, country bias and a
small penalty per fallback step. Round 2 test (docs/research/realdata_feasibility.md R2.7): Nominatim alone 11/18,
this chain 18/18 in top-5. Policy: Nominatim <= 1 req/s, cached forever (net.py), on demand only (no autocomplete).
"""
import difflib, math, re, unicodedata, urllib.parse

from . import net

NOMINATIM = "https://nominatim.openstreetmap.org/search?"
GOOD_SCORE = 0.62         # best candidate at/above this -> stop the fallback chain
AMBIG_GAP = 0.08           # second candidate this close to the first and far away -> ambiguous
AMBIG_KM = 5.0

# ---------------------------------------------------------------- text normalisation


def fold(s):
    """Lower-case, strip Vietnamese (and other Latin) diacritics, đ->d, punctuation -> space, collapse spaces."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def has_cjk(s):
    return any("぀" <= c <= "ヿ" or "一" <= c <= "鿿" for c in s)


ABBREV = {"tp": "thanh pho", "tphcm": "thanh pho ho chi minh", "hcm": "ho chi minh", "hn": "ha noi", "sg": "sai gon",
          "q": "quan", "p": "phuong", "tx": "thi xa", "tt": "thi tran", "st": "saint", "mt": "mount"}
# Folded nickname -> canonical name Nominatim knows (kept tiny; Wikipedia covers the long tail).
ALIASES = {"ho guom": "Hồ Hoàn Kiếm", "bo ho": "Hồ Hoàn Kiếm", "lang bac": "Lăng Chủ tịch Hồ Chí Minh",
           "sai gon": "Thành phố Hồ Chí Minh", "saigon": "Thành phố Hồ Chí Minh", "sapa": "Sa Pa", "dalat": "Đà Lạt",
           "danang": "Đà Nẵng", "hanoi": "Hà Nội", "hoian": "Hội An"}
# Sino-Vietnamese / Vietnamese exonyms -> English (transliteration hints). "tay ho" -> West Lake only next to a Chinese city.
TRANSLIT = {"hang chau": "hangzhou", "bac kinh": "beijing", "thuong hai": "shanghai", "quang chau": "guangzhou",
            "tham quyen": "shenzhen", "nam kinh": "nanjing", "tay an": "xi'an", "to chau": "suzhou", "le giang": "lijiang",
            "dong kinh": "tokyo", "kinh do nhat ban": "kyoto", "dai phan": "osaka", "han thanh": "seoul", "ba le": "paris",
            "luan don": "london", "la ma": "rome", "nhat ban": "japan", "trung quoc": "china", "han quoc": "south korea",
            "thai lan": "thailand", "phap": "france", "tay ban nha": "spain", "dai loan": "taiwan", "campuchia": "cambodia"}
TRANSLIT_CN_CTX = {"tay ho": "west lake"}
CN_CITIES = {"hangzhou", "beijing", "shanghai", "guangzhou", "shenzhen", "nanjing", "xi'an", "suzhou", "lijiang"}
# Generic place words + big city names: a token within edit distance of one of these is corrected ("towr" -> "tower").
VOCAB = ("lake tower temple pagoda shrine street bridge park palace museum cathedral church basilica crossing station market "
         "beach bay island mountain ancient town old quarter castle square gate citadel imperial city river falls "
         "barcelona kyoto tokyo osaka paris london bangkok hangzhou beijing shanghai seoul singapore rome madrid "
         "hanoi saigon inari fushimi familia sagrada notre dame eiffel shibuya arun").split()
# Words that imply a country (ranking bias only, never a filter).
COUNTRY_WORDS = {"viet nam": "vn", "vietnam": "vn", "ha noi": "vn", "hanoi": "vn", "sai gon": "vn", "ho chi minh": "vn",
                 "hoi an": "vn", "hue": "vn", "da nang": "vn", "sa pa": "vn", "sapa": "vn", "da lat": "vn",
                 "nhat ban": "jp", "japan": "jp", "kyoto": "jp", "tokyo": "jp", "osaka": "jp",
                 "trung quoc": "cn", "china": "cn", "hang chau": "cn", "hangzhou": "cn", "bac kinh": "cn", "beijing": "cn",
                 "thuong hai": "cn", "shanghai": "cn", "thai lan": "th", "thailand": "th", "bangkok": "th",
                 "phap": "fr", "france": "fr", "paris": "fr", "ba le": "fr", "tay ban nha": "es", "spain": "es",
                 "barcelona": "es", "han quoc": "kr", "korea": "kr", "seoul": "kr"}
STOP = {"the", "of", "de", "la", "le", "va", "and"}
ADMIN_PREFIX = ("thanh pho", "thi xa", "thi tran", "phuong", "quan", "huyen", "xa", "tinh", "district", "ward")


def _phrase_sub(folded, table):
    out, hit = " " + folded + " ", []
    for k in sorted(table, key=len, reverse=True):
        if " " + k + " " in out:
            out = out.replace(" " + k + " ", " " + table[k] + " ")
            hit.append(k)
    return out.strip(), hit


def _spellfix(folded):
    toks, changed = folded.split(), False
    for i, t in enumerate(toks):
        if len(t) >= 3 and t not in VOCAB and not t.isdigit():
            m = difflib.get_close_matches(t, VOCAB, n=1, cutoff=0.8)
            if m and abs(len(m[0]) - len(t)) <= 2:
                toks[i], changed = m[0], True
    return " ".join(toks) if changed else None


def country_hint(folded):
    hits = [cc for k, cc in sorted(COUNTRY_WORDS.items(), key=lambda kv: -len(kv[0])) if (" " + k + " ") in (" " + folded + " ")]
    return hits[0] if hits else None


def variants(text):
    """[(query_string, route, penalty)] tried in step 1."""
    raw = re.sub(r"\s+", " ", text).strip()
    f = fold(raw)
    out = [(raw, "direct", 0.0)]
    exp = " ".join(ABBREV.get(t, t) for t in f.split())
    exp2, hits = _phrase_sub(exp, {k: fold(v) for k, v in ALIASES.items()})
    if hits:
        out.append((ALIASES[hits[0]] if exp2 == fold(ALIASES[hits[0]]) else exp2, "alias", 0.0))
    elif exp != f:
        out.append((exp, "abbrev", 0.0))
    tr, thits = _phrase_sub(f, TRANSLIT)
    if thits:
        if any(c in tr.split() for c in CN_CITIES):
            tr, _ = _phrase_sub(tr, TRANSLIT_CN_CTX)
        out.append((tr, "translit", 0.03))
    sp = _spellfix(f)
    if sp:
        out.append((sp, "spellfix", 0.02))
    seen, uniq = set(), []
    for q, r, p in out:
        if fold(q) not in seen:
            seen.add(fold(q)); uniq.append((q, r, p))
    return uniq

# ---------------------------------------------------------------- remote sources


def _trim_nom(body):
    keep_addr = ("city", "town", "village", "municipality", "county", "state", "province", "region", "country",
                 "country_code", "suburb", "city_district", "quarter", "district")
    keep_names = ("name", "name:vi", "name:en", "name:ja", "name:zh", "official_name", "alt_name", "old_name", "int_name")
    out = []
    for x in body:
        out.append({k: x.get(k) for k in ("osm_type", "osm_id", "lat", "lon", "category", "type", "place_rank",
                                         "importance", "addresstype", "name", "display_name", "boundingbox")}
                   | {"address": {k: v for k, v in (x.get("address") or {}).items() if k in keep_addr},
                      "namedetails": {k: v for k, v in (x.get("namedetails") or {}).items() if k in keep_names}})
    return out


def nominatim(q, countrycodes=None, limit=8):
    p = {"q": q, "format": "jsonv2", "limit": limit, "addressdetails": 1, "namedetails": 1, "accept-language": "vi,en"}
    if countrycodes:
        p["countrycodes"] = countrycodes
    key = "%s|%s|%d" % (q.strip().lower(), countrycodes or "", limit)
    v = net.fetch_json("nominatim", key, NOMINATIM + urllib.parse.urlencode(p), trim=_trim_nom)
    return v["body"] if v["status"] == 200 else []


def _trim_wiki(body):
    q = body.get("query", {})
    return {"suggestion": q.get("searchinfo", {}).get("suggestion"), "titles": [x["title"] for x in q.get("search", [])][:3]}


def wiki_search(q, lang="en"):
    """Wikipedia full-text search with spelling suggestion -> {"suggestion", "titles"}."""
    p = {"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json", "srinfo": "suggestion",
         "srprop": ""}
    url = "https://%s.wikipedia.org/w/api.php?%s" % (lang, urllib.parse.urlencode(p))
    v = net.fetch_json("wikipedia", "%s|%s" % (lang, q.strip().lower()), url, trim=_trim_wiki)
    return v["body"] if v["status"] == 200 else {"suggestion": None, "titles": []}

# ---------------------------------------------------------------- ranking


def type_info(cat, typ):
    """(prior 0..1, kind) where kind drives the region bbox size in propose.py."""
    if cat == "place":
        if typ in ("city", "town"):
            return 0.9, "city"
        if typ in ("suburb", "quarter", "neighbourhood", "village", "city_district", "district", "borough", "city_block"):
            return 0.7, "district"
        if typ in ("island", "islet"):
            return 0.75, "nature"
        return 0.5, "district"
    if cat == "boundary":
        return 0.75, "district"
    if cat == "historic":
        return 0.9, "landmark"
    if cat == "tourism":
        if typ in ("hotel", "guest_house", "hostel", "motel", "apartment"):
            return 0.15, "other"
        return 0.9, "landmark"
    if cat == "amenity" and typ == "place_of_worship":
        return 0.85, "temple"
    if cat in ("natural", "water", "waterway") or (cat == "landuse" and typ == "reservoir"):
        if typ in ("water", "lake", "reservoir", "pond", "lagoon"):
            return 0.85, "lake"
        return 0.8, "nature"
    if cat == "landuse" and typ in ("religious",):
        return 0.8, "temple"
    if cat == "leisure":
        return 0.7, "landmark"
    if cat == "highway":
        return (0.55, "street") if typ not in ("bus_stop", "crossing", "traffic_signals") else (0.3, "street")
    if cat == "man_made":
        return 0.6, "landmark"
    if cat in ("building",):
        return 0.5, "landmark"
    if cat in ("railway", "public_transport"):
        return 0.4, "landmark"
    if cat in ("amenity", "shop", "office", "craft"):
        return 0.15, "other"
    return 0.4, "other"


def _tokens(s):
    return [t for t in fold(s).split() if t not in STOP]


def _tok_sim(a, b):
    return 1.0 if a == b else difflib.SequenceMatcher(None, a, b).ratio()


def text_match(query, names, context):
    """0..1: how well the query words are found in the candidate (fuzzy per word, joined syllables like 'hanoi'
    match 'ha noi'), mixed with how much of the candidate's main name the query covers."""
    q = _tokens(query)
    if not q:
        return 0.0
    ctoks = set()
    for s in list(names) + [context]:
        t = _tokens(s or "")
        ctoks.update(t)
        ctoks.update(t[i] + t[i + 1] for i in range(len(t) - 1))   # 'ha noi' -> 'hanoi'
    qset = set(q) | {q[i] + q[i + 1] for i in range(len(q) - 1)}
    best = [max((_tok_sim(t, c) for c in ctoks), default=0.0) for t in q]
    qcov = sum(v if v >= 0.75 else 0.2 * v for v in best) / len(q)   # near-misses count only a little
    ncov = 0.0
    for nm in names[:4]:   # best of the main names (local, native, vi, en): "Basilica of the Holy Family" vs "Sagrada Família"
        main = _tokens(nm or "")
        if main:
            ncov = max(ncov, sum(1.0 for t in main if max((_tok_sim(t, c) for c in qset), default=0) >= 0.75) / len(main))
    return 0.7 * qcov + 0.3 * ncov


def _label(x):
    a, nd = x.get("address") or {}, x.get("namedetails") or {}
    name = x.get("name") or nd.get("name:vi") or nd.get("name") or (x.get("display_name") or "").split(",")[0]
    ctx = []
    for k in (("city", "town", "village", "municipality", "county"), ("state", "province", "region"), ("country",)):
        v = next((a[j] for j in k if a.get(j)), None)
        if v and v != name and v not in ctx:
            ctx.append(v)
    return name, ", ".join(ctx)


def haversine_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742.0 * math.asin(min(1.0, math.sqrt(h)))


def _score(x, user_q, sent_q, route, penalty, cc_hint):
    nd = x.get("namedetails") or {}
    name, ctx = _label(x)
    order = ("name", "name:vi", "name:en")
    names = [name] + [nd[k] for k in order if nd.get(k) and nd[k] != name] +             [v for k, v in sorted(nd.items()) if k not in order and v and v != name]
    m_user = text_match(user_q, names, x.get("display_name", ""))
    m_sent = text_match(sent_q, names, x.get("display_name", ""))
    imp = min(1.0, float(x.get("importance") or 0.0))
    prior, kind = type_info(x.get("category", ""), x.get("type", ""))
    cc = (x.get("address") or {}).get("country_code")
    bias = 0.15 if cc_hint and cc == cc_hint else (-0.05 if cc_hint else 0.0)
    fq = " " + fold(user_q) + " "
    pre = next((p for p in ADMIN_PREFIX if fold(name).startswith(p + " ")), None)
    if pre and (" " + pre + " ") not in fq:
        penalty += 0.05          # "Phường Văn Miếu" when the user typed "van mieu": the landmark should win
    if kind == "other" and prior <= 0.15:
        penalty += 0.10          # restaurants / shops / hotels that merely share the name ("Phở Cồ" for "pho co")
    s = 0.40 * m_user + 0.15 * m_sent + 0.25 * imp + 0.15 * prior + bias - penalty
    bb = x.get("boundingbox") or []
    return {"name": name, "context": ctx, "label": name + (" — " + ctx if ctx else ""),
            "name_en": nd.get("name:en"), "lat": round(float(x["lat"]), 6), "lon": round(float(x["lon"]), 6),
            "bbox": {"south": float(bb[0]), "north": float(bb[1]), "west": float(bb[2]), "east": float(bb[3])} if len(bb) == 4 else None,
            "osm": "%s/%s" % (x.get("osm_type"), x.get("osm_id")), "category": x.get("category"), "type": x.get("type"),
            "kind": kind, "country_code": cc, "importance": round(imp, 4), "route": route, "via": sent_q,
            "score": round(s, 4), "match": round(m_user, 3)}


def resolve(text, country=None, limit=5):
    """Resolve a typed place name. `country` (ISO-2, e.g. "vn") biases ranking; words like "ha noi"/"kyoto" do too."""
    f = fold(text)
    # country words in the text or in a rewritten variant ("dalat" -> "da lat", "barcelon" -> "barcelona")
    cc_hint = (country or "").lower() or next((h for h in (country_hint(fold(q)) for q, _, _ in variants(text)) if h), None)
    cands, routes = {}, []

    def run(q, route, penalty):
        res = nominatim(q)
        routes.append({"route": route, "q": q, "n": len(res)})
        for x in res:
            c = _score(x, text, q, route, penalty, cc_hint)
            if c["osm"] not in cands or cands[c["osm"]]["score"] < c["score"]:
                cands[c["osm"]] = c

    def best():
        return max((c["score"] for c in cands.values()), default=0.0)

    for q, r, p in variants(text):
        run(q, r, p)
    if best() < GOOD_SCORE and f:
        langs = ["ja", "zh"] if has_cjk(text) else ["en", "vi"]
        tried = {fold(q) for q, _, _ in variants(text)}
        for lang in langs:
            w = wiki_search(text, lang)
            for q, r, p in ([(w["suggestion"], "wiki-suggest-" + lang, 0.05)] if w["suggestion"] else []) + \
                           ([(w["titles"][0], "wiki-title-" + lang, 0.10)] if w["titles"] else []):
                if fold(q) not in tried:
                    tried.add(fold(q)); run(q, r, p)
            if best() >= GOOD_SCORE:
                break
    if best() < GOOD_SCORE:
        toks = re.sub(r"\s+", " ", text).strip().split()
        for k in range(len(toks) - 1, 1, -1):
            run(" ".join(toks[:k]), "trim-%d" % (len(toks) - k), 0.06 * (len(toks) - k))
            if best() >= GOOD_SCORE:
                break
    ranked = sorted(cands.values(), key=lambda c: (-c["score"], c["osm"]))
    # collapse near-duplicates (same folded name within 1 km: OSM node + way of one lake, etc.)
    out = []
    for c in ranked:
        if any(fold(o["name"]) == fold(c["name"]) and haversine_km((o["lat"], o["lon"]), (c["lat"], c["lon"])) < 1.0 for o in out):
            continue
        out.append(c)
    out = out[:limit]
    conf = max(0.0, min(1.0, out[0]["score"])) if out else 0.0
    ambiguous = False
    reason = None
    if len(out) > 1:
        a, b = out[0], out[1]
        far = haversine_km((a["lat"], a["lon"]), (b["lat"], b["lon"])) > AMBIG_KM
        if far and b["score"] >= a["score"] - AMBIG_GAP:
            ambiguous, reason = True, "two far-apart places score alike"
    if out and conf < 0.45:
        ambiguous, reason = True, reason or "low confidence"
    return {"query": text, "folded": f, "country_hint": cc_hint, "candidates": out, "ambiguous": ambiguous,
            "ambiguous_reason": reason, "confidence": round(conf, 3), "routes": routes}
