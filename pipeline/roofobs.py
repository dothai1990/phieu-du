"""Observed roofs (class + colour from licensed aerial imagery) applied to building lots. Pure Python, no rng, OFF unless env ROOFCOL is set.

  ROOFCOL=1            read data/raw/roofcol/<region>.json
  ROOFCOL=<file.json>  read that sidecar (pipeline/roof_colours.py output, e.g. the local Esri prototype)
  ROOFCOL_MIN=0.5      minimum per-lot confidence; below it the palette pick stays
Every function returns its `default` when the lot has no observation, so with the flag off the geometry is byte-identical.
Also the licence ship guard (nothing from a non-shippable sidecar reaches web/assets) and the per-build-dir mark that
makes a toggled flag / changed sidecar rebuild (roofcol.json; no mark = built without observed roofs).
Contract of the sidecar: pipeline/_docs/roof_colours.py.md."""
import hashlib, json, os

import osmdata as O

SPEC = os.environ.get("ROOFCOL", "").strip()
ON = SPEC not in ("", "0")
MIN_CONF = float(os.environ.get("ROOFCOL_MIN", "0.5"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "web", "assets")                 # what the public repo ships
NAMES = {"t": "tile_red", "r": "ton_red", "g": "ton_green", "b": "ton_blue", "c": "concrete", "w": "white", "d": "dark"}
RT_FLAT, RT_TON, RT_TILE, RT_GARDEN = 0, 1, 2, 3            # bldg.RT_* (bldg imports this module)
T_MOD = 3
TEX_GAIN = 1.45                                             # whole buildings: textured light-grey roof materials darken the vertex tint
MARK = "roofcol.json"                                       # in a build dir: what observed roofs its content was built with
_CACHE = {}                                                 # path -> (file stamp, lots, meta, signature)
_NONE = (None, {}, {}, "")


def path(rid):
    if SPEC == "1":
        return os.path.join(ROOT, "data", "raw", "roofcol", "%s.json" % rid)
    return SPEC if os.path.isabs(SPEC) else os.path.join(ROOT, SPEC)


def _read(rid):
    if not ON:
        return _NONE
    p = path(rid)
    try:
        st = os.stat(p)
        stamp_ = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp_ = None
    hit = _CACHE.get(p)
    if hit and hit[0] == stamp_:                             # re-read when the file changes (long-lived makeregion process)
        return hit
    if stamp_ is None:
        print("[roofobs] sidecar %s missing -> palette colours (python pipeline/roof_colours.py %s --source ...)" % (p, rid), flush=True)
        hit = (None, {}, {}, "")
    else:
        with open(p, "rb") as f:
            raw = f.read()
        d = json.loads(raw.decode("utf-8"))
        meta_ = d.pop("_meta", {})
        for e in d.values():
            e["cm"] = float(meta_.get("cell_m", 2.0))        # grid step of this sidecar (m)
        sg = hashlib.sha256(raw + ("|%r" % MIN_CONF).encode()).hexdigest()[:16] if d else ""
        hit = (stamp_, d, meta_, sg)
        print("[roofobs] %s: %d buildings, source %s" % (p, len(d), meta_.get("source")), flush=True)
        if d and not _shippable(meta_):
            print("[roofobs] WARNING: source licence does not allow publishing (%s). LOCAL PREVIEW ONLY." % meta_.get("licence"), flush=True)
    _CACHE[p] = hit
    return hit


def load(rid):
    """{osm_id(str): entry}; {} when off or the file is missing (the build then keeps the palette)."""
    return _read(rid)[1]


# ---------------------------------------------------------------- licence guard + rebuild mark
def _shippable(meta_):
    """Only an explicit ship=true; a sidecar that says nothing is treated as local, Esri is local whatever it says."""
    return meta_.get("ship") is True and str(meta_.get("source", "")).lower() != "esri"


def local_only(rid):
    """True when the active sidecar has data that may not be published."""
    _, d, meta_, _ = _read(rid)
    return bool(d) and not _shippable(meta_)


def sig(rid):
    """'' when off / no data (output = palette build), else a hash of the sidecar bytes + MIN_CONF."""
    return _read(rid)[3]


def read_mark(d):
    p = os.path.join(d, MARK)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"sig": "?", "ship": False, "source": "unreadable mark"}      # fail safe


def stale(rid, d):
    """Was build dir d made with other observed roofs than the active ones? Never-marked dir + flag off = False."""
    return read_mark(d).get("sig", "") != sig(rid)


def stamp(rid, d, keep=False):
    """Record in build dir d what its content is built with. keep=True: old content may survive next to the new one
    (a local-only mark stays, a different signature becomes 'mixed' so the dir reads as stale)."""
    old = read_mark(d) if keep else {}
    s, ship, source = sig(rid), not local_only(rid), _read(rid)[2].get("source")
    if keep:
        if old.get("sig", "") != s:
            s = "mixed"
        if old and old.get("ship") is not True:
            ship, source = False, old.get("source")
    p = os.path.join(d, MARK)
    if not s and ship:
        if os.path.exists(p):
            os.remove(p)
        return
    os.makedirs(d, exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"sig": s, "ship": ship, "source": source}, f)
    os.replace(p + ".tmp", p)


def blocked(rid, target, *dirs):
    """Reason why writing `target` would ship roof data we may not publish, or None. Only web/assets is restricted.
    dirs = build dirs the output is made from (their marks count even when the flag is off now)."""
    t, a = (os.path.normcase(os.path.realpath(x)) for x in (target, ASSETS))
    if t != a and not t.startswith(a + os.sep):
        return None
    why = []
    if local_only(rid):
        why.append("active ROOFCOL sidecar %s (source %s) is not shippable" % (path(rid), _read(rid)[2].get("source")))
    for d in dirs:
        m = read_mark(d)
        if m and m.get("ship") is not True:
            why.append("%s was built from a non-shippable sidecar (source %s)" % (d, m.get("source")))
    if not why:
        return None
    return ("REFUSED to write %s: %s. The source licence forbids publishing derived data. Unset ROOFCOL and rebuild, "
            "or build the local preview into data/work (--region <id> --stage <dir>)." % (target, "; ".join(why)))


def guard(rid, target, *dirs):
    why = blocked(rid, target, *dirs)
    if why:
        raise SystemExit("[roofobs] " + why)


# ---------------------------------------------------------------- applying to lots
def lot_vote(entry, ring):
    """Majority class of the sidecar cells whose centre lies in the lot ring. -> (letter, confidence) or (None, 0)."""
    x0, y0, nx, ny = entry["g"]
    k, q, step = entry["k"], entry["q"], entry.get("cm", 2.0)
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    i0, i1 = max(0, int((min(xs) - x0) / step)), min(nx - 1, int((max(xs) - x0) / step))
    j0, j1 = max(0, int((min(ys) - y0) / step)), min(ny - 1, int((max(ys) - y0) / step))
    votes, n_in, n_ok, qs = {}, 0, 0, {}
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            if not O.pip((x0 + (i + 0.5) * step, y0 + (j + 0.5) * step), ring):
                continue
            n_in += 1
            c = k[j * nx + i]
            if c == ".":
                continue
            n_ok += 1
            w = int(q[j * nx + i])
            votes[c] = votes.get(c, 0) + w
            qs.setdefault(c, []).append(w)
    if not votes or n_ok < min(2, n_in):
        return None, 0.0
    top = max(sorted(votes), key=lambda c: votes[c])
    share = votes[top] / sum(votes.values())
    purity = min(1.0, sum(qs[top]) / len(qs[top]) / 7.0)
    return top, share * min(1.0, (n_ok / n_in) / 0.6) * purity


def apply(lot, data):
    """Set lot['_obs'] when the sidecar is confident about this lot, and the roof TYPE it implies (rtype drives the web shading).
    Called after every rng draw of make_lots, so no other lot changes."""
    e = data.get(str(lot["b"]["id"]))
    if not e:
        return
    c, conf = lot_vote(e, lot["ring"])
    if c is None or c == "d" or conf < MIN_CONF or c not in e["rgb"]:      # "dark" is mostly shadow (QC 4/10): keep the palette
        return
    f = 1.0 + (((lot["seed"] * 7.31) % 1.0) - 0.5) * 0.12          # +-6 % between neighbours of one class, from the lot seed
    rgb = tuple(max(0, min(255, int(round(v * f)))) for v in e["rgb"][c])
    old = lot["rtype"]
    new = old
    can_pitch = not lot.get("whole") and lot["typ"] != T_MOD and lot["convex"] and lot["obb"][5] >= 2.6     # same limits as bldg.roof_choice
    if not lot.get("whole") and lot["typ"] != T_MOD:
        flat = old in (RT_FLAT, RT_GARDEN)
        if c == "t" and flat and can_pitch:            # colour cannot tell clay tile from red tôn: an already pitched roof keeps its type
            new = RT_TILE
        elif c == "r" and flat and can_pitch:
            new = RT_TON
        elif c in ("g", "b") and can_pitch:
            new = RT_TON
        elif c == "c":
            new = RT_FLAT
        elif c in ("w", "d") and old == RT_TILE:
            new = RT_FLAT
    lot["rtype"] = new
    lot["_obs"] = {"cls": NAMES[c], "rgb": rgb, "conf": round(conf, 2), "retyped": new != old}


def col(lot, default):
    """Roof colour of a lot: the observed one, else `default` (the palette pick, already drawn from the rng)."""
    o = lot.get("_obs")
    return o["rgb"] if o else default


def cls(lot):
    """Observed class name of a lot, None when off / unobserved."""
    o = lot.get("_obs") if lot else None
    return o["cls"] if o else None


def tint(lot, default):
    """Same for the textured roof materials of whole buildings (citygen): RGBA tint."""
    o = lot.get("_obs") if lot else None
    if not o:
        return default
    return tuple(min(255, int(v * TEX_GAIN)) for v in o["rgb"]) + (255,)
