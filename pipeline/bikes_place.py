"""Parked motorbikes of one tile (SPEC D28 update 2026-12-24) -> tiles/<tx>_<tz>/bikes.json {"bikes":[{t,x,y,z,ry,c}], "info"} (scene coords).

Pure Python (no Blender). Input = the tile's prep.pkl context (roads / buildings / lake / green, Blender metres: x east, y north), the POI facade
classes (data/raw/poi/<region>.json), and obstacles: tree trunks (trees.json of the tile + neighbours) and pole points (wires_debug.json spans).
Rules (pipeline/README.md "Xe máy dựng (2026-12-24)"):
  - only on the raised pavement of kerbed roads, in front of a facade of a DETAIL building (that is where the pavement is built: groundgen apron
    1.4 m + wires.sidewalk up to 4 m); no facade within 14 m (lake promenade, parks, squares) -> none; never on the carriageway, crossings,
    junction mouths, park lawns or the lake;
  - each road side is cut into 6 m blocks anchored at the way start; a block is filled or empty from its own seed (occupancy by POI class of the
    facade: eatery > shop > hotel/office > civic > none, and by road class), so the result does not depend on the tile window (seams agree)
    and every run ends with a 0.8-2 m gap (the pavement stays passable, doors reachable);
  - 70-90 deg to the kerb (12 % of blocks angled 55-72 deg), ~0.8 m apart, alternately pushed in/out 0.12 m (mirrors interleave), 70 % front to
    the shop; narrow pavement (<= 3.6 m): row from the kerb; wider: row 0.6 m off the facade, walkway on the kerb side (tree row stays clear);
  - single bikes are dropped (never shifted) when they hit a tree trunk, a pole, a building, another road, a crossing, green or water;
  - kept = bike centre inside the tile rect (half-open scene rect, as tiles.py), EDGE m in from its sides in tile mode (own obstacles only).
Deterministic: string seeds (random.Random(str) does not depend on PYTHONHASHSEED), rounded output, sorted.
"""
import json, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import groundgen as G          # noqa: E402
import osmdata as O            # noqa: E402
import bikes as BK             # noqa: E402

BLOCK = 6.0
PAVE_H = G.APRON_H                      # = wires.SIDEWALK_H (0.15)
SIDEWALK_MAX = 4.0                      # wires.sidewalk caps the strip behind the apron at 4 m
RAY = 14.0
POI_CODE = {1: "glass", 2: "shutter", 3: "eatery", 4: "office", 5: "hotel", 6: "civic"}
OCC_POI = {"eatery": .62, "shutter": .5, "glass": .42, "hotel": .32, "office": .24, "civic": .12}
OCC_ROAD = {"primary": .34, "primary_link": .1, "secondary": .4, "secondary_link": .1, "tertiary": .46, "tertiary_link": .1,
            "unclassified": .36, "residential": .3, "living_street": .2, "service": .1}
NMAX_POI = {"eatery": 6, "shutter": 6, "glass": 5}
KERB_OVER = .08                         # the rear tyre may rest on the kerb top (0.18 m wide), never past it onto the carriageway
MIX_BUSY = {"wave": .3, "vision": .22, "airblade": .2, "dream": .1, "vespa": .08, "delivery": .09}
MIX_LANE = {"wave": .33, "vision": .22, "airblade": .19, "dream": .14, "vespa": .05, "delivery": .07}
BUSY = {"primary", "secondary", "tertiary"}


class Grid:
    def __init__(self, cs=8.0):
        self.cs, self.d = cs, {}

    def add_seg(self, a, b, item):
        cs = self.cs
        for i in range(int(math.floor(min(a[0], b[0]) / cs)), int(math.floor(max(a[0], b[0]) / cs)) + 1):
            for j in range(int(math.floor(min(a[1], b[1]) / cs)), int(math.floor(max(a[1], b[1]) / cs)) + 1):
                self.d.setdefault((i, j), []).append(item)

    def near(self, p, r):
        cs, out, seen = self.cs, [], set()
        for i in range(int(math.floor((p[0] - r) / cs)), int(math.floor((p[0] + r) / cs)) + 1):
            for j in range(int(math.floor((p[1] - r) / cs)), int(math.floor((p[1] + r) / cs)) + 1):
                for it in self.d.get((i, j), ()):
                    if id(it) not in seen:
                        seen.add(id(it)); out.append(it)
        return out


def seg_d(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    u = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)


def ray_hit(o, d, a, b):
    """Distance along the ray o + t d to segment a-b (None if no hit)."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    den = d[0] * ey - d[1] * ex
    if abs(den) < 1e-9:
        return None
    t = ((a[0] - o[0]) * ey - (a[1] - o[1]) * ex) / den
    u = ((a[0] - o[0]) * d[1] - (a[1] - o[1]) * d[0]) / den
    return t if t > 0 and 0 <= u <= 1 else None


def poi_class(poi, b, p):
    e = poi.get(str(b["id"])) if poi else None
    if not e:
        return None
    if e.get("big"):
        best = None
        for q in e.get("pts", ()):
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d <= 8.0 and (best is None or d < best[0]):
                best = (d, POI_CODE.get(int(q[2])))
        return best[1] if best else None
    c = e.get("class")
    return POI_CODE.get(c) if isinstance(c, int) else c


def _pick(rng, w):
    x = rng.random() * sum(w.values())
    for k in sorted(w):
        x -= w[k]
        if x <= 0:
            return k
    return sorted(w)[-1]


EDGE = 1.5   # m kept clear inside the tile rect in tile mode: bike half-length (~1 m) + trunk / pole radius, so unseen neighbour obstacles cannot overlap


def place(prep, rect, poi=None, trees=(), poles=(), edge=0.0):
    """rect = scene [x0, z0, x1, z1] of the tile. trees / poles: [(x, y)] Blender coords. edge: m kept clear inside rect. Returns (bikes list, info dict)."""
    roads, blds, lake, green = prep["roads"], prep["buildings"], prep["lake"], prep.get("green", [])
    sx0, sz0, sx1, sz1 = rect
    win = (sx0 - 30, -sz1 - 30, sx1 + 30, -sz0 + 30)        # Blender window around the tile (bikes need 30 m of context)
    inwin = lambda p: win[0] <= p[0] <= win[2] and win[1] <= p[1] <= win[3]
    bg = Grid(8.0)
    for b in blds:
        r = b["ring"]
        for i in range(len(r)):
            a, c = r[i], r[(i + 1) % len(r)]
            if a != c:
                bg.add_seg(a, c, (a, c, b, i))
    rg, xg = Grid(10.0), Grid(10.0)
    for ri, r in enumerate(roads):
        if r["hw"] not in G.ROADS:
            continue
        hw = G.road_w(r) / 2
        g = xg if G.is_crossing(r) else rg
        for a, c in zip(r["pts"], r["pts"][1:]):
            g.add_seg(a, c, (a, c, ri, hw))
    pole_set = [(p[0], p[1], .42) for p in poles]
    tg2 = Grid(4.0)
    for p in trees:
        tg2.add_seg(p, p, (p, .48))
    for p in pole_set:
        tg2.add_seg(p, p, ((p[0], p[1]), p[2]))
    greens = [(g_["ring"], min(q[0] for q in g_["ring"]), max(q[0] for q in g_["ring"]), min(q[1] for q in g_["ring"]), max(q[1] for q in g_["ring"])) for g_ in green]

    def inside_bld(p):
        cand = {id(it[2]): it[2] for it in bg.near(p, 0.5)}
        return any(O.pip(p, b["ring"]) for b in cand.values()) or any(seg_d(p, it[0], it[1]) < .1 for it in bg.near(p, .2))

    def blocked(pts, axis, ri, kerb):
        for p in pts:
            for a, c, rj, hw in rg.near(p, 12.0):
                lim = (kerb - G.KERB_W - .02) if rj == ri else (hw + G.KERB_W + .35)
                if seg_d(p, a, c) < lim:
                    return "road"
            for a, c, rj, hw in xg.near(p, 4.0):
                if seg_d(p, a, c) < 2.0:
                    return "crossing"
            if inside_bld(p):
                return "building"
            if any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and O.pip(p, ring) for ring, x0, x1, y0, y1 in greens):
                return "green"
            if G.on_water(p, lake):
                return "water"
        for q, rad in tg2.near(axis[0], 3.0):
            if seg_d(q, axis[0], axis[1]) < rad:
                return "tree/pole"
        return None

    out, why = [], {}
    stats = {"blocks": 0, "filled": 0}
    for ri, r in enumerate(roads):
        if r["hw"] not in G.KERBED or G.is_crossing(r) or len(r["pts"]) < 2:
            continue
        pts = r["pts"]
        if not any(inwin(p) for p in pts) and not any(inwin(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)) for a, c in zip(pts, pts[1:])):
            continue
        hw = G.road_w(r) / 2
        kerb = hw + G.KERB_W
        cum = [0.0]
        for a, c in zip(pts, pts[1:]):
            cum.append(cum[-1] + math.hypot(c[0] - a[0], c[1] - a[1]))
        L = cum[-1]

        def at(s):
            i = max(0, min(len(pts) - 2, next((k for k in range(len(cum) - 1) if cum[k + 1] >= s), len(pts) - 2)))
            a, c = pts[i], pts[i + 1]
            l = (cum[i + 1] - cum[i]) or 1.0
            u = (s - cum[i]) / l
            return (a[0] + (c[0] - a[0]) * u, a[1] + (c[1] - a[1]) * u), ((c[0] - a[0]) / l, (c[1] - a[1]) / l)

        def facade(p, t, side):
            n = (-t[1] * side, t[0] * side)
            k = (p[0] + n[0] * kerb, p[1] + n[1] * kerb)
            best = None
            for a, c, b, ei in bg.near((k[0] + n[0] * RAY / 2, k[1] + n[1] * RAY / 2), RAY / 2 + 1):
                h = ray_hit(k, n, a, c)
                if h is not None and h <= RAY and (best is None or h < best[0]):
                    best = (h, b, (k[0] + n[0] * h, k[1] + n[1] * h), ei in b.get("detail", ()))
            return n, k, best

        for side in (1, -1):
            for kb in range(int(L // BLOCK) + 1):
                s0 = kb * BLOCK
                if s0 + 1.0 > L:
                    break
                pc, tc = at(min(L, s0 + BLOCK / 2))
                if not inwin(pc):
                    continue
                stats["blocks"] += 1
                rng = random.Random("bike|%s|%d|%d" % (r["id"], side, kb))
                n, k, hit = facade(pc, tc, side)
                if hit is None or hit[0] < 1.3:
                    w_ = "b_nofacade" if hit is None else "b_close"
                    why[w_] = why.get(w_, 0) + 1
                    continue
                cls = poi_class(poi, hit[1], hit[2])
                occ = OCC_POI.get(cls, OCC_ROAD.get(r["hw"], .15))
                if rng.random() >= occ:
                    continue
                stats["filled"] += 1
                angled = rng.random() < .12
                gap = rng.uniform(.8, 2.0)
                sp = rng.uniform(.76, .9)
                nmax = int((BLOCK - gap) / sp)
                nb = rng.randint(2, max(2, min(nmax, NMAX_POI.get(cls, 4))))
                o0 = rng.uniform(0, max(0.0, BLOCK - gap - nb * sp))
                front_shop = rng.random() < .7
                mix = MIX_BUSY if (r["hw"] in BUSY or cls in ("eatery", "shutter", "glass")) else MIX_LANE
                for i in range(nb):
                    br = random.Random("bike|%s|%d|%d|%d" % (r["id"], side, kb, i))
                    s = s0 + o0 + (i + .5) * sp
                    if s >= L - .5:
                        break
                    p, t = at(s)
                    n, kp, hit = facade(p, t, side)
                    if hit is None:
                        why["nofacade"] = why.get("nofacade", 0) + 1; continue
                    t_ = _pick(br, mix)
                    sp_ = BK.SPEC[t_]
                    blen, bw = sp_["len"], .36
                    walk = hit[3] and hit[0] - G.APRON_W >= .25        # wires.sidewalk: raised strip apron -> facade (detail facades only)
                    if walk:
                        lo, hi_, y = -KERB_OVER, min(hit[0], G.APRON_W + SIDEWALK_MAX) - .15, PAVE_H
                    else:                                                # plain facade: raised apron 1.4 m, then ground level (y 0) up to the facade
                        lo, hi_, y = -KERB_OVER, hit[0] - .15, None             # a bike across the apron edge gets a pitch (rear / front wheel heights)
                    depth = hi_ - lo
                    alpha = math.radians(br.uniform(55, 72) if angled else br.uniform(80, 98))
                    need = lambda a: blen * abs(math.sin(a)) + bw * abs(math.cos(a))
                    while need(alpha) > depth and abs(math.degrees(alpha) - 90) < 60:
                        alpha += math.radians(-6 if alpha <= math.pi / 2 else 6)
                    if need(alpha) > depth:
                        why["narrow"] = why.get("narrow", 0) + 1; continue
                    dn = lo + need(alpha) / 2 if depth <= 3.6 else hi_ - .45 - need(alpha) / 2
                    dn += (.12 if i % 2 else 0.0) * (1 if depth - need(alpha) > .3 else 0)
                    c = (kp[0] + n[0] * dn, kp[1] + n[1] * dn)
                    # forward axis: alpha from the kerb tangent, toward the shop (front_shop) or the road
                    f = (t[0] * math.cos(alpha) + n[0] * math.sin(alpha), t[1] * math.cos(alpha) + n[1] * math.sin(alpha))
                    if not front_shop:
                        f = (-f[0], -f[1])
                    hl = blen / 2 - .05
                    ax = ((c[0] - f[0] * hl, c[1] - f[1] * hl), (c[0] + f[0] * hl, c[1] + f[1] * hl))
                    lat = (-f[1] * .3, f[0] * .3)
                    probe = [ax[0], ax[1], c, (c[0] + lat[0], c[1] + lat[1]), (c[0] - lat[0], c[1] - lat[1])]
                    w_ = blocked(probe, ax, ri, kerb)
                    if w_:
                        why[w_] = why.get(w_, 0) + 1; continue
                    X, Z = c[0], -c[1]
                    pitch = 0.0
                    if y is None:                                        # wheel contact points ~0.6 m from the centre; apron = first APRON_W m behind the kerb line
                        hw_ = lambda q: PAVE_H if (q[0] - kp[0]) * n[0] + (q[1] - kp[1]) * n[1] <= G.APRON_W else 0.0
                        hr_ = hw_((c[0] - f[0] * .6, c[1] - f[1] * .6)); hf_ = hw_((c[0] + f[0] * .6, c[1] + f[1] * .6))
                        y, pitch = (hr_ + hf_) / 2, math.atan2(hf_ - hr_, 1.24)
                    if not (sx0 + edge <= X < sx1 - edge and sz0 + edge <= Z < sz1 - edge):
                        continue
                    col = sp_["pal"][br.randrange(len(sp_["pal"]))]
                    out.append({"t": t_, "x": round(X, 2), "y": round(y, 3), "z": round(Z, 2), "ry": round(math.atan2(f[1], f[0]) % (2 * math.pi), 3),
                                "c": "%02x%02x%02x" % col, "_cls": cls or "-", "_hw": r["hw"]})
                    if pitch:
                        out[-1]["p"] = round(pitch, 3)
    out.sort(key=lambda b: (b["x"], b["z"], b["t"]))
    by_t, by_cls = {}, {}
    for b in out:
        by_t[b["t"]] = by_t.get(b["t"], 0) + 1
        c_ = b.pop("_cls"); by_cls[c_] = by_cls.get(c_, 0) + 1
    info = {"n": len(out), "types": dict(sorted(by_t.items())), "poi": dict(sorted(by_cls.items())), "dropped": dict(sorted(why.items())), **stats}
    return out, info


def to_json(bikes, info):
    for b in bikes:
        b.pop("_hw", None)
    return {"bikes": bikes, "info": info}


def write_tile(rc, t, wd, td):
    """Tile-mode hook (build_city.tile_export): wd = data/work/<region>/tiles/<t> (prep.pkl, trees.json, wires_debug.json), td = staging tile dir.
    Only the tile's own trees / poles are used (neighbours may not be built yet: the result must not depend on build order), so bikes keep
    EDGE m inside the tile rect. Writes td/bikes.json (none when 0 bikes or BIKES=0). Returns the count."""
    import pickle
    if os.environ.get("BIKES") == "0":
        return 0
    tx, tz = t
    trees, poles = obstacles([wd])
    prep = pickle.load(open(os.path.join(wd, "prep.pkl"), "rb"))
    bikes, info = place(prep, (tx * 200.0, tz * 200.0, tx * 200.0 + 200.0, tz * 200.0 + 200.0), load_poi(rc.id), trees, poles, edge=EDGE)
    out = os.path.join(td, "bikes.json")
    if not bikes:
        if os.path.exists(out):
            os.remove(out)
        return 0
    tmp = out + ".tmp"
    open(tmp, "w", encoding="utf8").write(json.dumps(to_json(bikes, info), separators=(",", ":"), sort_keys=True))
    os.replace(tmp, out)
    return len(bikes)


def obstacles(tile_dirs):
    """Tree trunks (trees.json, scene x/z -> Blender) and pole points (wires_debug.json span ends) of the given tile work dirs."""
    trees, poles = [], []
    for d in tile_dirs:
        f = os.path.join(d, "trees.json")
        if os.path.exists(f):
            trees += [(t["x"], -t["z"]) for t in json.load(open(f, encoding="utf8"))["trees"]]
        f = os.path.join(d, "wires_debug.json")
        if os.path.exists(f):
            for sp in json.load(open(f, encoding="utf8")):
                poles += [(sp[2], sp[3]), (sp[4], sp[5])]
    for d in tile_dirs:                                     # 2026-12-30 street lamp posts are obstacles like poles
        f = os.path.join(d, "lamps_debug.json")
        if os.path.exists(f):
            poles += [(p[0], p[1]) for p in json.load(open(f, encoding="utf8"))]
    return trees, sorted(set(poles))


def load_poi(region):
    f = os.path.join(os.path.dirname(HERE), "data", "raw", "poi", "%s.json" % region)
    return json.load(open(f, encoding="utf8")) if os.path.exists(f) else {}


if __name__ == "__main__":
    # python pipeline/bikes_place.py <work tiles dir> <tx_tz> [<out.json>]   (offline test on an existing prep.pkl)
    import pickle
    tdir, key = sys.argv[1], sys.argv[2]
    tx, tz = map(int, key.split("_"))
    prep = pickle.load(open(os.path.join(tdir, key, "prep.pkl"), "rb"))
    nb = [os.path.join(tdir, "%d_%d" % (tx + i, tz + j)) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    trees, poles = obstacles([d for d in nb if os.path.isdir(d)])
    bikes, info = place(prep, (tx * 200.0, tz * 200.0, tx * 200.0 + 200.0, tz * 200.0 + 200.0), load_poi("ha-noi"), trees, poles)
    obj = to_json(bikes, info)
    print(key, json.dumps(info))
    if len(sys.argv) > 3:
        os.makedirs(os.path.dirname(os.path.abspath(sys.argv[3])), exist_ok=True)
        open(sys.argv[3], "w", encoding="utf8").write(json.dumps(obj, separators=(",", ":"), sort_keys=True))
