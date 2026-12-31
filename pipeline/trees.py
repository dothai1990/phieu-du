"""Tree placement with species (D18 P3b: order independent, tile-local): OSM tree nodes + lakeshore row + park scatter + street infill (avoid roads/buildings/water),
species by zone rules. Species ids = pipeline/treegen.py library (lieu, locvung, si, sau, xacu, phuong, bang, sua, banglang). Pure Python.
Rules come from docs/research/trees.md (OSM has no species tags here: only leaf_type + denotation=avenue); the numbers live in pipeline/styles/<style>.py.

Why it can be built tile by tile (docs/D18_PLAN.md 2.5): no shared random stream and no "first come, first served" spacing.
  1. Candidates are a pure function of the OSM data around them: OSM node position, lake-ring segment, park-grid node (park id, i, j), road sample (way id, k).
  2. Spacing = hash priority: category rank (osm > shore > park > infill), then a hash of the position (high wins); a candidate stays when no kept higher-priority
     tree lies within its category radius (greedy over the sorted list, the same answer in any window that sees the neighbourhood).
  3. place_trees(bounds, pad) generates and sorts everything in bounds+pad and returns only the trees whose trunk is inside bounds; a tile asks with pad = TREE_PAD, so two tiles
     agree on every tree near their shared edge. `occupied` (trees of built neighbours) are kept as top priority; place_trees.LAST["occupied_changed"] counts how often they changed the result (expected 0).
Species / height / yaw draws are seeded by the trunk position."""
import hashlib, math, random
import osmdata as O
import numpy as np
import roadmask as RM
import treelow as TLW
from groundgen import ROADS, on_water, KERB_W, road_w
import styles

TREE_PAD = 48.0        # m beyond the tile rect where candidates are still generated (needs OSM context >= TREE_PAD + 6 m: tilebuild.CTX = 64)
ST = None
HRANGE = NVAR = CROWN_R = STREETS = DEFAULT_STREET = LAKE_MIX = LAKE_EDGE = PARK_MIX = BIG_CROWN = None


def use_style(name):
    """Bind the species / spacing tables of pipeline/styles/<name>.py (default hanoi = the v1 constants)."""
    global ST, HRANGE, NVAR, CROWN_R, STREETS, DEFAULT_STREET, LAKE_MIX, LAKE_EDGE, PARK_MIX, BIG_CROWN
    ST = styles.load(name)
    HRANGE, NVAR, CROWN_R, STREETS, DEFAULT_STREET = ST.HRANGE, ST.NVAR, ST.CROWN_R, ST.STREETS, ST.DEFAULT_STREET
    LAKE_MIX, LAKE_EDGE, PARK_MIX, BIG_CROWN = ST.LAKE_MIX, ST.LAKE_EDGE, ST.PARK_MIX, ST.BIG_CROWN


use_style("hanoi")


def hkey(*parts):
    """Stable 64-bit hash of the parts (same in every process; not Python's hash())."""
    return int.from_bytes(hashlib.blake2b("|".join(str(p) for p in parts).encode(), digest_size=8).digest(), "big")


def xyk(x, y):
    return "%.3f,%.3f" % (x, y)


def landmark_zones():
    """Clearance zones from the OSM landmark ways (x, y in the build frame, y = north): Đắc Nguyệt Lâu gate + the Thê Húc axis, Tháp Rùa.
    Returns None when the OSM cache is missing (trees then follow the plain rules)."""
    import json, os
    import geo
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "landmarks", "osm.json")
    if not os.path.exists(path):
        return None
    el = {(e["type"], e["id"]): e for e in json.load(open(path, encoding="utf-8"))["elements"]}

    def way(i):
        g = [geo.to_blender(p["lat"], p["lon"])[:2] for p in el[("way", i)]["geometry"]]
        return g[:-1] if g[0] == g[-1] else g
    (ax, ay), (bx, by) = way(9566542)                      # bridge: shore end -> islet end
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    gate = (bx + ux * 2.8, by + uy * 2.8)
    end = (gate[0] + ux * 30.0, gate[1] + uy * 30.0)       # view line continues past the gate into the temple yard
    tr = way(178995269)
    return {"axis": ((ax, ay), end), "gate": gate, "thaprua": (sum(p[0] for p in tr) / len(tr), sum(p[1] for p in tr) / len(tr))}


GATE_CLEAR, AXIS_CLEAR, AXIS_CAP, AXIS_CAP_H = 11.0, 8.0, 24.0, 9.0   # m: no tree / no tree / small trees only / max height
TR_CLEAR, TR_CAP, TR_CAP_H = 14.0, 40.0, 9.5


def clearance(Z, x, y):
    """(blocked, hmax or None, small_only) for a tree at (x, y)."""
    if not Z:
        return False, None, False
    gx, gy = Z["gate"]
    d_axis = O.seg_dist((x, y), *Z["axis"])[0]
    if math.hypot(x - gx, y - gy) < GATE_CLEAR or d_axis < AXIS_CLEAR:
        return True, None, False
    tx, ty = Z["thaprua"]
    d_tr = math.hypot(x - tx, y - ty)
    if d_tr < TR_CLEAR:
        return True, None, False
    if d_axis < AXIS_CAP:
        return False, AXIS_CAP_H, True
    if d_tr < TR_CAP:
        return False, TR_CAP_H, True
    return False, None, False


# 2026-12-30 sightlines: the city's own trees must not hide these landmarks (Hà Nội only). Size is pruned, mapped OSM trees are never dropped;
# planted trees may also get a wider spacing. `at` = one (lat, lon) point or two (a facade line); rings = (distance m, max height m), nearest first.
SIGHTS = (
    # Tháp Hòa Phong (about 10 m tall): the willows / lộc vừng of the promenade stay young around it
    dict(at=((21.026336, 105.853313),), rings=((10.0, 5.5), (18.0, 7.0)), small=True),
    # Metropole 1901 wing, Ngô Quyền facade line: smaller sấu in the kerb row, every second planted one left out by the spacing
    dict(at=((21.025223, 105.855405), (21.026027, 105.855655)), rings=((14.0, 11.0), (22.0, 13.0)), small=False, spacing=18.0),
)


def sight_zones():
    """SIGHTS in the build frame: [(a, b, spec)]; empty outside Hà Nội (the lat/lon would land on another region's local frame)."""
    if not ST.__name__.endswith("hanoi"):
        return []
    import geo
    out = []
    for sp in SIGHTS:
        pts = [geo.to_blender(*p)[:2] for p in sp["at"]]
        out.append((pts[0], pts[-1], sp))
    return out


def sight_cap(S, x, y):
    """(hmax or None, small_only, min spacing or 0) of the landmark sightlines at (x, y)."""
    hmax, small, spc = None, False, 0.0
    for a, b, sp in S:
        d = math.hypot(x - a[0], y - a[1]) if a == b else O.seg_dist((x, y), a, b)[0]
        for r, h in sp["rings"]:
            if d < r:
                hmax = h if hmax is None else min(hmax, h)
                small = small or sp["small"]
                spc = max(spc, sp.get("spacing", 0.0))
                break
    return hmax, small, spc


def _pick(rng, weights):
    ks = [k for k, w in weights.items() if w > 0 and k in HRANGE]
    return rng.choices(ks, [weights[k] for k in ks])[0]


def _nearest_on_ring(p, ring):
    best = (1e9, None)
    n = len(ring)
    for i in range(n):
        d, q = O.seg_dist(p, ring[i], ring[(i + 1) % n])
        if d < best[0]:
            best = (d, q)
    return best

# D31 street rows (placement only): class -> ((step min, max) m, share kept, min trunk-to-facade m)
ROW_CLASS = {"primary": ((8.0, 12.0), 0.85, 2.0), "primary_link": ((9.0, 13.0), 0.6, 2.0), "secondary": ((8.0, 12.0), 0.85, 2.0),
             "tertiary": ((9.0, 14.0), 0.65, 2.2), "unclassified": ((12.0, 18.0), 0.35, 2.8), "residential": ((12.0, 18.0), 0.3, 2.8)}
ROW_OFFSET = KERB_W + 0.7    # 1228: trunk >= 0.6 m behind the kerb outer edge (kerb 0.18 + pit), i.e. on the pavement apron, never at the kerb line
LEAN_OK = 0.2                # 1228: m of bark below RM.CAP (4.5 m) that may reach over the asphalt
LEAN_YAWS = tuple(sorted(range(1, 16), key=lambda n: (min(n, 16 - n), n)))     # yaw steps of pi/8 tried around the drawn yaw, nearest first
LEAN_FALLBACK = ("sau", "banglang", "lieu")    # low-reaching species tried when no yaw / variant of the drawn species clears the road
ROW_SPACING = 7.0
LAMP_CLEAR = 1.0             # m from a street lamp post to a planted trunk (2026-12-30)
CROWN_CAP = 4.5              # 1229: no foliage lower than this (m) over the carriageway (street trees are limbed up to 4.5-5 m in Hà Nội)
CROWN_OK = 0.5               # m of low foliage (< CROWN_CAP) allowed past the kerb line
CROWN_N, CROWN_G = 25, 0.8   # local carriageway-depth grid: (2N+1)^2 cells of G m around the trunk (2026-12-30: 12 -> 20 m, si / xà cừ crowns reach past 12 m)
CROWN_RMAX = 40.0            # fixed road search radius of the "any carriageway near?" test: the default follows the widest road LOADED, which differs between v1 and tile builds
CROWN_SWAP = 0.35            # score penalty for changing the species to get the crown off the road


def place_trees(lake, roads, buildings, green, bounds, occupied=(), pad=0.0):
    """-> (trees owned by `bounds`, number of OSM-node trees). bounds = (xmin, ymin, xmax, ymax) in Blender metres (x east, y north); trunk owner is half-open on the
    rounded scene position [xmin, xmax) x [-ymax, -ymin). Candidates come from bounds+pad; `occupied` = [(x, y)] Blender-frame trunks of already built neighbours."""
    xmin, ymin, xmax, ymax = bounds
    wx0, wy0, wx1, wy1 = xmin - pad, ymin - pad, xmax + pad, ymax + pad
    outer, isl = lake
    ZONES = landmark_zones()
    SIGHT = sight_zones()
    rank, spacing = dict(ST.RANK), dict(ST.SPACING)
    rank.setdefault("row", 2.5); spacing.setdefault("row", ROW_SPACING)    # D31 street rows: after parks, before the small infill

    def inwin(x, y):
        return wx0 <= x <= wx1 and wy0 <= y <= wy1

    def owned(x, y):                      # trunk owner on the rounded scene position
        sx, sz = round(x, 2), round(-y, 2)
        return xmin <= sx < xmax and -ymax <= sz < -ymin

    rm = RM.RoadMask(roads)       # 1228: carriageway bands for the lean test
    rg = O.SegGrid(25.0)          # road half-widths
    ng = O.SegGrid(40.0)          # named streets
    for r in roads:
        if r["hw"] in ROADS:
            rg.add_line(r["pts"], road_w(r) / 2)
        if r["name"] and r["hw"] in ("primary", "secondary", "tertiary", "residential", "living_street", "unclassified", "primary_link"):
            ng.add_line(r["pts"], r["name"])
    bg = {}
    for b in buildings:
        xs = [p[0] for p in b["ring"]]; ys = [p[1] for p in b["ring"]]
        for i in range(int(min(xs) // 20), int(max(xs) // 20) + 1):
            for j in range(int(min(ys) // 20), int(max(ys) // 20) + 1):
                bg.setdefault((i, j), []).append(b["ring"])
    parks = [g for g in green if g["kind"] == "park" and abs(O.area(g["ring"])) > 150]

    def near_rings(x, y):                 # buildings in the 3x3 cells of 20 m around the point
        cx, cy = int(x // 20), int(y // 20)
        seen = []
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for ring in bg.get((i, j), ()):
                    if not any(ring is r for r in seen):
                        seen.append(ring)
        return seen

    def blocked(x, y, pad_=1.2, roads_=True):
        if on_water((x, y), lake):
            return True
        if roads_ and any(d < hw + pad_ for d, hw in rg.within((x, y), 16.0 + pad_)):      # 1228: ANY road (nearest() hid a wide road behind a closer footway)
            return True
        for ring in near_rings(x, y):
            if O.pip((x, y), ring) or O.ring_dist((x, y), ring) < 1.5:
                return True
        return False

    def off_road(x, y):
        """Nearest pavement spot (<= 5 m away, kerb + 0.8 m) of a point on the carriageway, or None (also when it lands in another road / a building)."""
        best = None
        for dd, (hw_, rid, sa, sb, _u) in rm.cg.within((x, y), rm.maxhw + 6.0):
            if dd < hw_ and (best is None or dd - hw_ < best[0]):
                best = (dd - hw_, hw_, O.seg_dist((x, y), sa, sb)[1])
        if best is None:
            return None
        hw, qq = best[1], best[2]
        ux, uy = x - qq[0], y - qq[1]
        n = math.hypot(ux, uy)
        if n < 1e-6:
            return None
        for extra in (0.8, 1.4, 2.0, 2.6):                  # first pavement spot outside the kerb that is free of water / buildings / carriageway (a footway there is fine)
            k = (hw + KERB_W + extra) / n
            nx, ny = qq[0] + ux * k, qq[1] + uy * k
            if math.hypot(nx - x, ny - y) > 5.0:
                return None
            if not blocked(nx, ny, 0.3, roads_=False) and rm.edge(nx, ny)[0] >= 0.6:
                return round(nx, 2), round(ny, 2)
        return None

    def lean_depth(x, y, sp, v, h, yaw):
        """m of the bark below 4.5 m (trunk + low limbs) over the asphalt for a tree of species sp, variant v, height h, yaw."""
        return max((-rm.edge(x + dx, y - dz)[0] for dx, dz in RM.lean_points(sp, v, h, yaw)), default=0.0)

    def crown_grid(x, y):
        """1229: depth (m, >= 0) of the asphalt under each cell of a (2N+1)^2 grid (CROWN_G m) around the trunk, indexed [dx, dz scene]; None = no carriageway within reach."""
        if rm.edge(x, y, CROWN_RMAX)[0] > CROWN_N * CROWN_G:
            return None
        g = np.zeros((2 * CROWN_N + 1, 2 * CROWN_N + 1))
        for i in range(-CROWN_N, CROWN_N + 1):
            for j in range(-CROWN_N, CROWN_N + 1):
                e = rm.edge(x + i * CROWN_G, y - j * CROWN_G)[0]
                if e < 0:
                    g[i + CROWN_N, j + CROWN_N] = -e
        return g

    def crown_score(grid, sp, v, h, yaw):
        """(deepest m, cells) of the foliage below CROWN_CAP over the asphalt (treelow.crown_cells = the real leaf cards of the library model)."""
        if grid is None:
            return 0.0, 0
        c = TLW.crown_cells(sp, v, h, yaw, CROWN_CAP)
        if not len(c):
            return 0.0, 0
        ix = np.rint(c / CROWN_G).astype(int) + CROWN_N
        ok = (ix >= 0).all(axis=1) & (ix <= 2 * CROWN_N).all(axis=1)
        d = grid[ix[ok, 0], ix[ok, 1]]
        return (float(d.max()), int((d > 0).sum())) if len(d) else (0.0, 0)

    def fit_lean(x, y, sp, v, h, yaw, hmax=None):
        """1228: keep trunk + low limbs off the carriageway: first other yaws (nearest to the drawn one), then the other variants, then the low-reaching species.
        1229: same search also keeps the CROWN (leaf cards < 4.5 m) off the carriageway: yaw / variant / taller within the species range, then another species. -> (sp, v, h, yaw) or None."""
        grid = crown_grid(x, y)
        own = [(sp, vv) for vv in [v] + [i for i in range(NVAR[sp]) if i != v]]
        alt = [(s2, vv) for s2 in LEAN_FALLBACK if s2 != sp and s2 in HRANGE for vv in range(NVAR[s2])]
        best = None
        for group in (own, alt):
            for s2, vv in group:
                lo, hi = HRANGE[s2]
                if hmax:                                          # landmark views / sightlines: the taller retry must not undo the cap
                    hi = min(hi, hmax)
                h2 = min(max(h, lo), hi) if s2 != sp else h
                for hh in ((h2,) if grid is None or abs(hi - h2) < 0.3 else (h2, hi)):
                    for n in (0,) + LEAN_YAWS:
                        y2 = (yaw + n * math.pi / 8) % (2 * math.pi)
                        if lean_depth(x, y, s2, vv, hh, y2) > LEAN_OK:
                            continue
                        d, cnt = crown_score(grid, s2, vv, hh, y2)
                        sc = d + 0.01 * cnt + (CROWN_SWAP if s2 != sp else 0.0) + 0.002 * abs(hh - h)
                        if best is None or sc < best[0]:
                            best = (sc, d, s2, vv, hh, y2)
                        if d <= CROWN_OK and n == 0 and (s2, vv, hh) == (sp, v, h):
                            return sp, v, h, y2                    # the drawn tree already fits
            if best is not None and best[1] <= CROWN_OK:
                break                                              # an own-species variant / yaw fits: keep the species
        if best is None:
            return None
        place_trees.LAST.setdefault("crown_depth", []).append(round(best[1], 2))
        return best[2:]

    def building_dist(x, y):
        best = 99.0
        for ring in near_rings(x, y):
            best = min(best, O.ring_dist((x, y), ring))
        return best

    def in_park(x, y):
        return any(O.pip((x, y), g["ring"]) for g in parks)

    def street_of(x, y):
        d, q, name = ng.nearest((x, y), 30.0)
        return name, d

    def choose(x, y, rs):
        """species + lean-toward-water yaw for a tree at (x, y)."""
        dl, near = _nearest_on_ring((x, y), outer)
        name, ds = street_of(x, y)
        rule = "street"
        if dl < 6.5:
            sp, rule = _pick(rs, LAKE_EDGE), "lake-edge"
        elif dl < 15.0 and (name is None or ds > 9 or "Hồ" in (name or "") or dl < 9):
            sp, rule = _pick(rs, LAKE_MIX), "lake"
        elif in_park(x, y):
            sp, rule = _pick(rs, PARK_MIX), "park"
        else:
            w = DEFAULT_STREET
            for key, ww in STREETS:
                if name and key in name:
                    w = ww
                    break
            # one street = mostly its first two species (consistent look along a street), a few others
            sp = _pick(rs, w)
        yaw = None
        if sp in ("lieu", "locvung", "banglang") and near is not None and dl < 16:
            wx, wz = near[0] - x, -(near[1] - y)       # scene z = -y
            if sp != "lieu" or dl < 8:
                yaw = math.atan2(-wz, wx)               # model leans along +X; rotate +X toward the water
        return sp, yaw, rule, dl

    def small_pick(x, y, rs):
        name, ds = street_of(x, y)
        w = DEFAULT_STREET
        for key, ww in STREETS:
            if name and key in name:
                w = ww
                break
        w2 = {k: v for k, v in w.items() if CROWN_R.get(k, 9.0) <= 5.0 and k != "lieu"}
        return _pick(rs, w2 or {"banglang": 2, "sua": 2, "locvung": 1})

    # ---------------------------------------------------------------- candidates (position + category; static filters only, no dependence on other trees)
    cands = []

    import wires as W                                      # 2026-12-30: planted trunks keep off the street lamp posts (mapped OSM trees stay)
    lg = O.SegGrid(20.0)
    for n, l in enumerate(W.lamp_points(roads, buildings, (wx0, wy0, wx1, wy1), lake)):
        lg.add_line([(l["x"], l["y"]), (l["x"] + 1e-3, l["y"])], n)

    def cand(x, y, src, **kw):
        blocked_z, hmax, small = clearance(ZONES, x, y)
        if blocked_z or (src != "osm" and lg.within((x, y), LAMP_CLEAR)):
            return
        smax, ssmall, sspc = sight_cap(SIGHT, x, y)
        if smax:
            hmax, small = min(hmax or smax, smax), small or ssmall
        d = spacing[src] if src == "osm" else max(spacing[src], sspc)
        cands.append(dict(x=x, y=y, src=src, d=d, hmax=hmax, small=small, h=hkey("tree", src, xyk(x, y)), **kw))

    # 1) OSM tree nodes
    for x, y, t in O.load_trees():
        if inwin(x, y) and not on_water((x, y), lake):
            if rm.on_road(x, y):                                   # 1228: an OSM tree mapped on the asphalt (GPS error) steps to the pavement; a median stays (no band there)
                q = off_road(x, y)
                if q is None:
                    continue
                x, y = q
                if inwin(x, y) and on_water((x, y), lake):
                    continue
            cand(x, y, "osm")
    # 2) lakeshore row a few metres inland of the embankment: every ring segment walks on its own seed (no carry between segments)
    n = len(outer)
    for i in range(n):
        a, b = outer[i], outer[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-6 or not (min(a[0], b[0]) - 6 <= wx1 and max(a[0], b[0]) + 6 >= wx0 and min(a[1], b[1]) - 6 <= wy1 and max(a[1], b[1]) + 6 >= wy0):
            continue
        rng = random.Random(hkey("shore", xyk(*a), xyk(*b)))
        t = rng.uniform(0.0, ST.SHORE_STEP[1])
        while t < L:
            x = a[0] + (b[0] - a[0]) * t / L; y = a[1] + (b[1] - a[1]) * t / L
            nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
            off = rng.uniform(*ST.SHORE_OFFSET)
            px, py = x + nx * off, y + ny * off
            t += rng.uniform(*ST.SHORE_STEP)
            if inwin(px, py) and not blocked(px, py, 0.8):
                cand(px, py, "shore")
    # 3) parks / grass patches near the lake: grid nodes of the ring bbox, each jittered by its own seed
    for g in green:
        ring = g["ring"]
        a = abs(O.area(ring))
        c = O.centroid(ring)
        if a < 150 or O.ring_dist(c, outer) > ST.PARK_MAX_LAKE:
            continue
        step = ST.PARK_STEP[g["kind"]]
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        x0, y0 = min(xs), min(ys)
        if max(xs) < wx0 - step or x0 > wx1 + step or max(ys) < wy0 - step or y0 > wy1 + step:
            continue
        gk = "%s|%s" % (g["id"], xyk(x0, y0))
        i = 0
        while x0 + i * step < max(xs):
            j = 0
            while y0 + j * step < max(ys):
                gx, gy = x0 + i * step, y0 + j * step
                if wx0 - step <= gx <= wx1 + step and wy0 - step <= gy <= wy1 + step:
                    rng = random.Random(hkey("park", gk, i, j))
                    px, py = gx + rng.uniform(-step * .4, step * .4), gy + rng.uniform(-step * .4, step * .4)
                    if inwin(px, py) and O.pip((px, py), ring) and O.ring_dist((px, py), ring) > 1.0 and not blocked(px, py):
                        cand(px, py, "park")
                j += 1
            i += 1
    # 4) D28 street infill: SMALL street trees in gaps along named streets: kerb side, >= 2.6 m clear of every facade (never at doors / shopfronts), outside lake / park zones.
    #    Samples walk the whole way (so the sequence is the same in every window); a stateless hash keeps INFILL_KEEP of them.
    for r in roads:
        if not r["name"] or r["hw"] not in ("primary", "secondary", "tertiary", "residential", "living_street", "unclassified"):
            continue
        hw = road_w(r) / 2
        rr = random.Random(r["id"] * 17 + 4)
        pts = r["pts"]; acc = rr.uniform(0, 14.0); side = rr.choice((-1, 1)); k = 0
        for i in range(len(pts) - 1):
            ax, ay = pts[i]; bx, by = pts[i + 1]
            L = math.hypot(bx - ax, by - ay)
            if L < 1e-6:
                continue
            tx, ty = (bx - ax) / L, (by - ay) / L
            t = acc
            while t < L:
                x, y = ax + tx * t, ay + ty * t
                px, py = x - ty * side * (hw + rr.uniform(0.9, 1.4)), y + tx * side * (hw + rr.uniform(0.9, 1.4))
                t += rr.uniform(*ST.INFILL_STEP); side = -side; k += 1
                if not inwin(px, py) or hkey("infill", r["id"], k) % 10000 >= ST.INFILL_KEEP * 10000:
                    continue
                if blocked(px, py, 0.5) or building_dist(px, py) < 2.6 or in_park(px, py):
                    continue
                if _nearest_on_ring((px, py), outer)[0] < 16.0:
                    continue
                cand(px, py, "infill")
            acc = t - L

    # 5) D31 street rows: real Hà Nội streets are lined with trees (sấu, xà cừ, bằng lăng) at the kerb, both sides. OSM maps few of them, so walk
    #    named streets on both sides on the pavement apron (groundgen: kerb + 1.4 m apron, trunk ~0.95 m behind the road edge). Arterials: dense,
    #    most kept; narrow residential lanes (Old Quarter): sparse, only where the pavement is wide (ROW_CLASS min facade distance).
    for r in roads:
        cls = ROW_CLASS.get(r["hw"]) if r["name"] else None
        if not cls:
            continue
        step, keep, fmin = cls
        hw = road_w(r) / 2
        pts = r["pts"]
        for side in (-1, 1):
            rr = random.Random(r["id"] * 31 + (7 if side > 0 else 3))
            acc = rr.uniform(0, step[1]); k = 0
            for i in range(len(pts) - 1):
                ax, ay = pts[i]; bx, by = pts[i + 1]
                L = math.hypot(bx - ax, by - ay)
                if L < 1e-6:
                    continue
                tx, ty = (bx - ax) / L, (by - ay) / L
                t = acc
                while t < L:
                    x, y = ax + tx * t, ay + ty * t
                    off = hw + ROW_OFFSET + rr.uniform(-0.15, 0.15)
                    px, py = x - ty * side * off, y + tx * side * off
                    t += rr.uniform(*step); k += 1
                    if not inwin(px, py) or hkey("row", r["id"], side, k) % 10000 >= keep * 10000:
                        continue
                    if blocked(px, py, 0.5) or building_dist(px, py) < fmin or in_park(px, py):
                        continue
                    cand(px, py, "row", narrow=r["hw"] in ("residential", "unclassified"))
                acc = t - L

    # ---------------------------------------------------------------- spacing by hash priority
    cs = 12.0

    def select(occ):
        grid = {}
        for (x, y) in occ:
            grid.setdefault((int(x // cs), int(y // cs)), []).append((x, y))
        kept = []
        for c in sorted(cands, key=lambda c: (rank[c["src"]], -c["h"], c["x"], c["y"])):
            x, y, d = c["x"], c["y"], c["d"]
            cx, cy, k = int(x // cs), int(y // cs), int(d // cs) + 1
            if any((px - x) ** 2 + (py - y) ** 2 < d * d for i in range(cx - k, cx + k + 1) for j in range(cy - k, cy + k + 1) for (px, py) in grid.get((i, j), ())):
                continue
            kept.append(c)
            grid.setdefault((cx, cy), []).append((x, y))
        return kept

    occ = [(x, y) for (x, y) in occupied if inwin(x, y)]
    kept = select(())
    place_trees.LAST = {"candidates": len(cands), "occupied": len(occ), "occupied_changed": 0}
    if occ:
        kept2 = select(occ)
        ids = lambda ks: {(c["x"], c["y"]) for c in ks if owned(c["x"], c["y"])}
        place_trees.LAST["occupied_changed"] = len(ids(kept) ^ ids(kept2))
        kept = kept2

    # ---------------------------------------------------------------- records
    out = []
    for c in kept:
        if not owned(c["x"], c["y"]):
            continue
        x, y, src = c["x"], c["y"], c["src"]
        rs = random.Random(int(x * 73.1 + y * 131.7) & 0xFFFFFF)
        sp, yaw, rule, dl = choose(x, y, rs)
        hscale, hcap = 1.0, None
        if src == "infill":
            sp = small_pick(x, y, random.Random(int(x * 41.3 + y * 97.1) & 0xFFFFFF))
            hscale, hcap = 0.75, 10.5
        elif src == "row" and (c.get("narrow") or building_dist(x, y) < 3.5):
            sp = small_pick(x, y, random.Random(int(x * 41.3 + y * 97.1) & 0xFFFFFF))
            hscale, hcap = 0.85, 12.0                    # narrow street / close facade: smaller species, lower crown
        small, hmax = c["small"], c["hmax"]
        if small and sp in BIG_CROWN:
            sp = "locvung" if rs.random() < 0.5 else "lieu"
            yaw = None
        lo, hi = HRANGE[sp]
        h = rs.uniform(lo, hi) * hscale
        if hcap:
            h = min(h, hcap * rs.uniform(0.85, 1.0))
        if hmax:
            h = min(h, hmax * rs.uniform(0.85, 1.0))
        if building_dist(x, y) < 6.0:
            h *= 0.88                                   # squeezed between houses: smaller crown
        v = rs.randrange(NVAR[sp])
        if sp == "si" and rule in ("lake", "lake-edge") and rs.random() < 0.5 and not hmax:
            v = 2; h = rs.uniform(17.0, 20.5)           # old giant si / da on the promenade
        if yaw is None:
            yaw = rs.uniform(0, 2 * math.pi)
        fit = fit_lean(x, y, sp, v, h, yaw, hmax)
        if fit is None:
            continue                                            # no direction keeps the low bark off the asphalt: no tree here
        sp, v, h, yaw = fit
        rad = CROWN_R[sp] * h / (sum(HRANGE[sp]) / 2)
        out.append({"x": round(x, 2), "y": 0.0, "z": round(-y, 2), "h": round(h, 1), "r": round(rad, 1), "s": sp, "v": v, "yaw": round(yaw, 3), "src": src, "rule": rule})
    out.sort(key=lambda t: (t["x"], t["z"]))
    return out, sum(1 for t in out if t["src"] == "osm")
