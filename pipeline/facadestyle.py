"""Real-building style per lot from the facade reference data (2026-12-24, "nhà quanh hồ đúng thật").

Reads data/raw/facades/<region>.json (pipeline/facade_ref.py) and gives bldg.py, per building / lot:
  style_typ(b, typ)        geometry typology from the reference style (French -> T_FR, shophouse -> T_TUBE, Soviet block -> T_TT, ...)
  lot_colour(b)            wall colour (OSM building:colour, else the style palette pick)
  finish_lot(lot)          lot["fkit"] = 1 French kit | 2 shophouse kit; arcade lots get a seed with fract(seed*0.731) < 0.4 (shader rule)
  shader_typ(lot, kind)    typ written to _BA.y: 6 French kit, 7 shophouse kit (web/src/frenchfacade.js remaps to 2 / 0), else lot typ
  french_trim(S, lot, edges, zlo, zhi)   real relief for French-kit lots: ground cornice, string courses, end + bay pilasters
Buildings listed in data/raw/landmarks/inventory.json are never touched (own models). Missing file / FACADES=0 = no change at all.
Hooks into bldg.py: data/work/facades/hooks.diff (main applies them before the next rebuild). Deterministic, no rng of bldg is used."""
import json
import random
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ON = os.environ.get("FACADES", "1") != "0"
REGION = os.environ.get("FACADE_REGION", "")   # "" = the region bldg.use_poi() was given (bldg.POI_REGION), any region
T_TUBE, T_OLD, T_FR, T_MOD, T_TT = 0, 1, 2, 3, 4
K_FRONT, K_TRIM = 0, 2
GH_FR = 4.5                      # shader French ground-floor height (buildingmat.js gh table)
MIN_CONF = 0.3                   # styles below this stay with bldg.typology
STYLE_TYP = {"french_villa": T_FR, "french_office": T_FR, "french_shophouse": T_FR, "indochine": T_FR, "soviet_block": T_TT,
             "tube_shop": T_TUBE, "old_house": T_OLD, "modern_tower": T_MOD, "modern_lowrise": T_MOD, "mall": T_MOD, "temple": T_OLD}
# kit per style, by the kit NAME the region's data file chose for its country/era (meta.kits, pipeline/facade_ref.py KITS):
# colonial kit "french" -> 1 (shader typ 6), shophouse kit "tube" -> 2 (typ 7); a kit name the shader lacks = no kit
KIT_CODE = {"french": 1, "tube": 2}
COLONIAL = ("french_villa", "french_office", "french_shophouse", "indochine")
_DB, _DBR, KIT = None, None, {}


def region():
    return REGION or getattr(sys.modules.get("bldg"), "POI_REGION", None) or "ha-noi"


def data_files():
    """Files whose content shapes the kit output (for a cell cache key)."""
    return [os.path.join(ROOT, "data", "raw", "facades", region() + ".json")]


def _landmarks(rg):
    import facade_ref as FR
    return FR.landmark_ids(rg)


def db():
    global _DB, _DBR, KIT
    rg = region()
    if _DB is None or _DBR != rg:
        _DB, _DBR, KIT = {}, rg, {}
        p = data_files()[0]
        if ON and os.path.exists(p):
            with open(p, encoding="utf8") as f:
                d = json.load(f)
            kits = d.get("meta", {}).get("kits") or {"colonial": "french", "shophouse": "tube"}   # files before meta.kits = Hanoi kits
            KIT = {s: KIT_CODE.get(kits.get("colonial")) for s in COLONIAL}
            KIT["tube_shop"] = KIT_CODE.get(kits.get("shophouse"))
            KIT = {s: k for s, k in KIT.items() if k}
            skip = _landmarks(rg)
            _DB = {int(k): v for k, v in d.get("buildings", {}).items() if int(k) not in skip}
    return _DB


def ref(bid):
    r = db().get(bid)
    return r if r and r["style"]["conf"] >= MIN_CONF else None


KIT_DETAIL = ("tube_shop", "old_house")   # styles the v1 lakefront bay kit (citygen.gen_building + kit.bay: shutters, AC boxes, cages) fits


def keep_detail(b):
    """False = take a detail-zone building OUT of the v1 bay kit so it becomes ordinary lots (style typ, colour, French kit, trim).
    The v1 kit draws every lakefront building as a tube house (pastel tint, green shutters, AC boxes): the real French and modern
    buildings round the lake read as old tập thể blocks (2026-12-25, view 'dth': w704153626, heritage French office with arcade)."""
    r = ref(b["id"])
    return not r or r["style"]["v"] in KIT_DETAIL


def style_typ(b, typ):
    r = ref(b["id"])
    if not r:
        return typ
    t = STYLE_TYP.get(r["style"]["v"], typ)
    lv = (r.get("levels") or {}).get("v")
    if t == T_TT and lv and lv <= 3:          # a 'block' of <= 3 levels reads as old houses, not a tập thể grid
        t = T_OLD
    return t


def _hex(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def lot_colour(b):
    r = ref(b["id"])
    if not r or not r.get("colour"):
        return None
    try:
        return _hex(r["colour"]["v"])
    except (ValueError, TypeError):
        return None


def frac32(seed, k):
    x = np.float32(np.float32(seed) * np.float32(k))
    return float(x - np.floor(x))


def fit_seed(seed, want):
    """Nearest grid seed (step 1/256, inside 0..16383/256) whose fract(seed*0.731) < 0.4 is `want` (arcade rule of frGround)."""
    for k in range(0, 256):
        for sg in (1, -1):
            s = seed + sg * k / 256.0
            if 0.0 <= s <= 16383.0 / 256.0 and (frac32(s, 0.731) < 0.4) == want:
                return s
    return seed


def oq_age(c):
    """2026-12-30 Old Quarter: a mapped / surveyed house colour as old paint (a little darker, greyer, warmer)."""
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return tuple(max(0, min(255, int((g + (v - g) * 0.9) * k))) for v, k in zip(c[:3], (0.90, 0.87, 0.83)))


def finish_lot(lot):
    if lot.get("whole"):
        return lot
    r = ref(lot["b"]["id"])
    if not r:
        return lot
    k = KIT.get(r["style"]["v"])
    if k == 1 and lot["typ"] != T_FR or k == 2 and lot["typ"] != T_TUBE:
        k = None                               # bldg overrode the typology (whole / size rules): no kit
    if k:
        lot["fkit"] = k
        if k == 1:
            lot["seed"] = fit_seed(lot["seed"], (r.get("ground") or {}).get("v") == "arcade")
    return lot


def shader_typ(lot, kind):
    k = lot.get("fkit")
    if k and kind in (0, 1):
        return 6 if k == 1 else 7
    return lot["typ"]


def _frame(a, t, nrm):
    return lambda u, w, z: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w, z)


def _box(S, P, t, nrm, u0, u1, w0, w1, z0, z1, col, ex):
    """Front + ends + top of a box in the edge frame (u along, w out, z up). Returns triangles."""
    S.quad("bfacade", P(u0, w1, z0), P(u1, w1, z0), P(u1, w1, z1), P(u0, w1, z1), (nrm[0], nrm[1], 0), [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], col, ex=ex)
    for u, sg in ((u0, -1), (u1, 1)):
        S.quad("bfacade", P(u, w0, z0), P(u, w1, z0), P(u, w1, z1), P(u, w0, z1), (t[0] * sg, t[1] * sg, 0), [(w0, z0), (w1, z0), (w1, z1), (w0, z1)], col, ex=ex)
    S.quad("bfacade", P(u0, w0, z1), P(u1, w0, z1), P(u1, w1, z1), P(u0, w1, z1), (0, 0, 1), [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, ex=ex)
    return 8


def _sh(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3]) + (255,)


def _runs(e, L, z):
    """Free wall runs [u0, u1] of the edge at height z (segs = (f0, f1, v0): free above v0)."""
    return [(s[0] * L, s[1] * L) for s in e["segs"] if s[2] <= z]


def french_trim(S, lot, edges, zlo, zhi):
    if not ON or lot.get("fkit") != 1 or lot.get("whole"):
        return 0
    seed, fh = lot["seed"], lot["floorH"]
    col = _sh(lot["col"], 1.1)
    tris = 0
    for e in edges:
        if e["kind"] != K_FRONT or e["L"] < 4.0 or not e["segs"]:
            continue
        L = e["L"]; t, nrm = e["t"], e["nrm"]; P = _frame(e["a"], t, nrm)
        ex = (seed, T_FR + 8 * K_TRIM, fh, min(L, 63.0))
        if zhi > GH_FR + 1.0:                                   # ground-floor cornice (shader band gh-0.34 .. gh)
            for u0, u1 in _runs(e, L, GH_FR):
                tris += _box(S, P, t, nrm, u0, u1, 0.0, 0.22, GH_FR - 0.34, GH_FR, col, ex)
        nfl = int(math.floor((zhi - GH_FR) / fh + 0.05))
        for fi in range(1, nfl):                                # string courses at the upper floor lines (shader fy < 0.2)
            z = GH_FR + fi * fh
            if z + 0.2 > zhi - 0.4 or z < zlo:
                continue
            for u0, u1 in _runs(e, L, z):
                tris += _box(S, P, t, nrm, u0, u1, 0.0, 0.08, z, z + 0.2, col, ex)
        bwid = max(L / max(2.0, math.floor(L / 3.5 + 0.5)), 2.6)        # = shader French bay layout
        nb = max(1, int(math.floor(L / bwid + 0.5)))
        bwid = L / nb
        cuts = [(0.0, 0.55), (L - 0.55, L)] + ([(k * bwid - 0.22, k * bwid + 0.22) for k in range(2, nb, 2)] if nb >= 4 else [])
        for u0, u1 in cuts:                                     # pilasters above the ground cornice
            if any(a <= u0 and u1 <= b for a, b in _runs(e, L, GH_FR)) and zhi - 0.3 > GH_FR + 0.5:
                tris += _box(S, P, t, nrm, u0, u1, 0.0, 0.07, GH_FR, zhi - 0.3, col, ex)
    return tris


# ------------------------------------------------------------------ shopfront fields (2026-12-28 "cua hang / bien / ban cong")
# Optional per-building fields of data/raw/facades/<region>.json (schema: data/work/shops_1228/README.md). Each is {"v": ..., "conf": 0..1, "src": ...}
# or a bare value. Unknown / invalid / low confidence -> the style default below (deterministic, own rng seeded by the OSM id + lot seed).
ENUM = {"balcony": ("none", "iron", "concrete", "caged"), "shutter": ("louvered", "panel", "none"), "awning": ("none", "fabric", "metal"),
        "signage": ("none", "board", "vertical", "lightbox"), "shop": ("open-goods", "closed-shutter", "cafe", "office", "none")}
COLOUR_KEYS = ("shutter_colour", "awning_colour", "sign_colour")
MIN_FIELD_CONF = 0.3             # enum fields below this are ignored (the old palette rules wrote 0.25-0.4: their values are not in ENUM anyway)
MIN_COLOUR_CONF = 0.2
POI_SHOP = {1: "open-goods", 2: "closed-shutter", 3: "cafe", 4: "office", 5: "none", 6: "none"}   # poi_facade classes -> shop
# goods by street ("Hang X" = the X trade street); keys are folded (no accents, lower case). Facts: Hang Dao / Hang Ngang / Hang Bong = clothes + cotton,
# Hang Vai / Hang Gai / Hang Chieu = cloth, silk, mats; Hang Bac = jewellery; Hang Ma = paper votive + festival goods; Hang Buom / Hang Muoi / Hang Duong /
# Hang Dieu / Hang Ga = food, spice, sugar; Hang Thiec / Hang Thung / Hang Phen / Hang Tre / Hang Bo / Hang Hom = tin, buckets, bamboo, baskets (household);
# Hang Da / Hang Giay / Hang Can / Hang Quat = leather, shoes, scales, fans (boxes / paper); Hang Khay / Hang Non = lacquer, souvenir, hats.
GOODS_BY_STREET = {"dao": "clothes", "ngang": "clothes", "bong": "clothes", "vai": "fabric", "gai": "fabric", "chieu": "fabric", "bac": "jewel",
                   "ma": "paper", "quat": "paper", "buom": "food", "muoi": "food", "duong": "food", "dieu": "food", "ga": "food", "mam": "food",
                   "thiec": "household", "thung": "household", "phen": "household", "tre": "household", "bo": "household", "hom": "household",
                   "can": "household", "da": "boxes", "giay": "boxes", "khay": "souvenir", "non": "souvenir", "dau": "boxes", "tong": "boxes"}
GOODS_ANY = ("clothes", "boxes", "household", "food", "souvenir", "paper", "fabric")
HOT_STREETS = ("ma may", "lan ong", "thuoc bac", "dao duy tu", "cau go", "to tich", "nguyen sieu", "hang")


def _fold(s):
    import unicodedata
    s = unicodedata.normalize("NFD", (s or "").replace("\u0111", "d").replace("\u0110", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower().strip()


def goods_for(street, rng):
    """Goods kind of a shop on `street` (a 'Hang X' name -> X's trade, else mixed)."""
    w = _fold(street).split()
    if len(w) >= 2 and w[0] == "hang":
        k = GOODS_BY_STREET.get(w[1])
        if k:
            return k
    return GOODS_ANY[rng.randrange(len(GOODS_ANY))]


def field(bid, key):
    """-> validated value of an optional facade field (or None): enum fields must be in ENUM, colours parse as #RRGGBB."""
    r = ref(bid)
    if not r or key not in r:
        return None
    rec = r[key]
    v, conf = (rec.get("v"), rec.get("conf", 0.5)) if isinstance(rec, dict) else (rec, 0.5)
    if key in ENUM:
        return v if v in ENUM[key] and conf >= MIN_FIELD_CONF else None
    if key in COLOUR_KEYS and conf >= MIN_COLOUR_CONF and isinstance(v, str):
        try:
            return _hex(v)
        except (ValueError, TypeError):
            return None
    return None


def _wchoice(rng, table):
    x = rng.random() * sum(w for _, w in table)
    for k, w in table:
        x -= w
        if x < 0:
            return k
    return table[-1][0]


def shop_spec(lot, street=None, oq=1.0):
    """Resolved shopfront spec of a lot (cached in lot["_fs"]): dict(balcony, shutter, shutter_colour, awning, awning_colour, signage, sign_colour,
    shop, goods, hot, explicit). `explicit` = keys that came from the data file. balcony / shutter / the three colours stay None when unknown
    (None = the renderer's per-lot default: neardetail's fvar balcony / cage rule, the shader-matching shutter palette, sign / awning palettes).
    shop / awning / signage / goods always get a concrete style default so that Old Quarter streets are lively:
      shop      goods street: open-goods 62 %, shutter 14, cafe 9, office 4, none 11   other streets: 38 / 14 / 14 / 14 / 20  (POI class decides when known)
      awning    open / closed shop: fabric 45, metal 15, none 40 (tap the: 20 / 10 / 70); cafe: fabric 90; office / none: none
      signage   shop: board 46, vertical 22, lightbox 17, none 15 (non-goods street: none 30); tube shops carry one on most ground floors"""
    c = lot.get("_fs")
    if c is not None:
        return c
    b = lot["b"]; typ = lot["typ"]
    r = ref(b["id"]) or {}
    street = r.get("street") or street or ""
    sf = _fold(street)
    hot = bool(sf.startswith("hang ") or sf in HOT_STREETS or oq >= 1.0)
    rng = random.Random(int(b["id"]) * 977 + int(lot.get("seed", 0) * 256) * 31 + 5)
    ex = {}
    for k in list(ENUM) + list(COLOUR_KEYS):
        v = field(b["id"], k)
        if v is not None:
            ex[k] = v
    pc = lot.get("poi", 0)
    tube = typ in (T_TUBE, T_TT)
    if "shop" in ex:
        shop = ex["shop"]
    elif pc in POI_SHOP:
        shop = POI_SHOP[pc]
    elif typ == T_TUBE:
        shop = _wchoice(rng, (("open-goods", 62), ("closed-shutter", 14), ("cafe", 9), ("office", 4), ("none", 11)) if hot else
                        (("open-goods", 38), ("closed-shutter", 14), ("cafe", 14), ("office", 14), ("none", 20)))
    elif typ == T_TT:
        shop = _wchoice(rng, (("open-goods", 25), ("closed-shutter", 15), ("cafe", 10), ("office", 10), ("none", 40)))
    else:
        shop = _wchoice(rng, (("open-goods", 15), ("closed-shutter", 10), ("cafe", 5), ("office", 10), ("none", 60)))
    if "awning" in ex:
        awning = ex["awning"]
    elif shop == "cafe":
        awning = _wchoice(rng, (("fabric", 90), ("none", 10)))
    elif shop in ("office", "none"):
        awning = "none"
    elif typ == T_TUBE:
        awning = _wchoice(rng, (("fabric", 45), ("metal", 15), ("none", 40)))
    elif typ == T_TT:
        awning = _wchoice(rng, (("fabric", 20), ("metal", 10), ("none", 70)))
    else:
        awning = "none"
    if "signage" in ex:
        sign = ex["signage"]
    elif shop == "none" and not tube:
        sign = "none"
    elif typ == T_TUBE:
        sign = _wchoice(rng, (("board", 46), ("vertical", 22), ("lightbox", 17), ("none", 15 if hot else 30)))
    elif typ == T_TT:
        sign = _wchoice(rng, (("board", 28), ("lightbox", 10), ("none", 62)))
    else:
        sign = _wchoice(rng, (("board", 30), ("none", 70)))
    spec = {"balcony": ex.get("balcony"), "shutter": ex.get("shutter"), "shutter_colour": ex.get("shutter_colour"), "awning": awning,
            "awning_colour": ex.get("awning_colour"), "signage": sign, "sign_colour": ex.get("sign_colour"), "shop": shop,
            "goods": goods_for(street, rng), "hot": hot, "explicit": frozenset(ex)}
    lot["_fs"] = spec
    return spec


def honour_levels(b):
    """Photo / survey `levels` (src not osm:*, conf >= 0.5) replace a GUESSED height of any style: levels and height are rewritten before lot_attrs, so
    every typology (tube, old, French, modern, whole detail-zone buildings) draws that many floors. A height from OSM / sidecar / GBA stays."""
    if b.get("hsrc") != "guess" or not ON:
        return
    r = ref(b["id"])
    rec = (r or {}).get("levels")
    if not isinstance(rec, dict) or not rec.get("v") or rec.get("conf", 0) < 0.5 or str(rec.get("src", "")).startswith("osm"):
        return
    try:
        lv = int(rec["v"])
    except (TypeError, ValueError):
        return
    if 1 <= lv <= 60:
        b["levels"] = lv
        b["height"] = 3.9 + (lv - 1) * 3.3 + 0.35 if lv > 1 else 4.6
        b["hsrc"] = "facade"
