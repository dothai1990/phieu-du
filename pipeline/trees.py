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
from groundgen import ROADS, on_water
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
ROW_OFFSET = 0.6             # trunk behind the road edge: kerb 0.18 + a tree pit right behind it (as in Hà Nội)
ROW_SPACING = 7.0


def place_trees(lake, roads, buildings, green, bounds, occupied=(), pad=0.0):
    """-> (trees owned by `bounds`, number of OSM-node trees). bounds = (xmin, ymin, xmax, ymax) in Blender metres (x east, y north); trunk owner is half-open on the
    rounded scene position [xmin, xmax) x [-ymax, -ymin). Candidates come from bounds+pad; `occupied` = [(x, y)] Blender-frame trunks of already built neighbours."""
    xmin, ymin, xmax, ymax = bounds
    wx0, wy0, wx1, wy1 = xmin - pad, ymin - pad, xmax + pad, ymax + pad
    outer, isl = lake
    ZONES = landmark_zones()
    rank, spacing = dict(ST.RANK), dict(ST.SPACING)
    rank.setdefault("row", 2.5); spacing.setdefault("row", ROW_SPACING)    # D31 street rows: after parks, before the small infill

    def inwin(x, y):
        return wx0 <= x <= wx1 and wy0 <= y <= wy1

    def owned(x, y):                      # trunk owner on the rounded scene position
        sx, sz = round(x, 2), round(-y, 2)
        return xmin <= sx < xmax and -ymax <= sz < -ymin

    rg = O.SegGrid(25.0)          # road half-widths
    ng = O.SegGrid(40.0)          # named streets
    for r in roads:
        if r["hw"] in ROADS:
            rg.add_line(r["pts"], ROADS[r["hw"]][0] / 2)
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

    def blocked(x, y, pad_=1.2):
        if on_water((x, y), lake):
            return True
        d, q, hw = rg.nearest((x, y), 14.0)
        if q is not None and d < hw + pad_:
            return True
        for ring in near_rings(x, y):
            if O.pip((x, y), ring) or O.ring_dist((x, y), ring) < 1.5:
                return True
        return False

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

    def cand(x, y, src, **kw):
        blocked_z, hmax, small = clearance(ZONES, x, y)
        if blocked_z:
            return
        cands.append(dict(x=x, y=y, src=src, d=spacing[src], hmax=hmax, small=small, h=hkey("tree", src, xyk(x, y)), **kw))

    # 1) OSM tree nodes
    for x, y, t in O.load_trees():
        if inwin(x, y) and not on_water((x, y), lake):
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
        hw = ROADS[r["hw"]][0] / 2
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
        hw = ROADS[r["hw"]][0] / 2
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
        rad = CROWN_R[sp] * h / (sum(HRANGE[sp]) / 2)
        out.append({"x": round(x, 2), "y": 0.0, "z": round(-y, 2), "h": round(h, 1), "r": round(rad, 1), "s": sp, "v": v, "yaw": round(yaw, 3), "src": src, "rule": rule})
    out.sort(key=lambda t: (t["x"], t["z"]))
    return out, sum(1 for t in out if t["src"] == "osm")
