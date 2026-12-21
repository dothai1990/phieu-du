"""Tree placement with species: OSM tree nodes + lakeshore row + park scatter (avoid roads/buildings/water), species by zone rules.
Species ids = pipeline/treegen.py library (lieu, locvung, si, sau, xacu, phuong, bang, sua, banglang). Pure Python, deterministic (seeded by position).
Rules come from docs/research/trees.md (OSM has no species tags here: only leaf_type + denotation=avenue)."""
import math, random
import osmdata as O
from groundgen import ROADS, on_water

# natural height range of the model family (m) -> trees.json h; model H is read by the web from lib.json (scale = h / H)
HRANGE = {"lieu": (8.5, 11.5), "locvung": (6.5, 9.0), "si": (12.0, 19.0), "sau": (13.0, 19.0), "xacu": (15.0, 21.0),
          "phuong": (8.5, 11.5), "bang": (9.5, 13.0), "sua": (10.0, 14.0), "banglang": (7.5, 10.0)}
NVAR = {"lieu": 3, "locvung": 2, "si": 3, "sau": 2, "xacu": 2, "phuong": 2, "bang": 2, "sua": 2, "banglang": 2}
CROWN_R = {"lieu": 5.0, "locvung": 4.2, "si": 8.0, "sau": 4.2, "xacu": 8.0, "phuong": 6.5, "bang": 5.0, "sua": 3.4, "banglang": 4.2}

# street keyword (as in OSM name) -> weighted species. Official plan (Hà Nội 2026): Hàng Khay / Lê Thái Tổ / Đinh Tiên Hoàng = lộc vừng, sấu, bằng lăng;
# Trần Hưng Đạo sấu; Lý Thường Kiệt phượng; Quang Trung xà cừ; Bà Triệu sấu + lộc vừng. Others `verify` (rule of thumb from Hanoi street-tree studies).
STREETS = [
    ("Đinh Tiên Hoàng", {"sau": 4, "locvung": 3, "banglang": 2, "phuong": 1}),
    ("Lê Thái Tổ", {"locvung": 3, "sau": 3, "banglang": 3, "si": 1}),
    ("Hàng Khay", {"locvung": 4, "sau": 3, "banglang": 2}),
    ("Tràng Tiền", {"sau": 4, "bang": 3, "banglang": 1}),
    ("Tràng Thi", {"xacu": 4, "sau": 3, "bang": 1}),
    ("Hàng Bài", {"xacu": 3, "bang": 3, "sau": 2}),
    ("Trần Hưng Đạo", {"sau": 8, "xacu": 1}),
    ("Lý Thường Kiệt", {"phuong": 6, "xacu": 2, "sau": 1}),
    ("Quang Trung", {"xacu": 8, "sau": 1}),
    ("Bà Triệu", {"sau": 5, "locvung": 3, "bang": 1}),
    ("Phan Chu Trinh", {"sau": 4, "xacu": 3, "bang": 1}),
    ("Hai Bà Trưng", {"xacu": 4, "sau": 3, "bang": 1}),
    ("Lê Thánh Tông", {"sua": 3, "bang": 3, "sau": 2}),
    ("Ngô Quyền", {"sau": 4, "xacu": 2, "bang": 2}),
    ("Lý Thái Tổ", {"sua": 3, "banglang": 3, "locvung": 2, "si": 1, "phuong": 1}),
    ("Hàng Bông", {"bang": 4, "si": 2, "sau": 2}),
    ("Lê Lai", {"bang": 3, "sau": 3, "xacu": 2}),
    ("Hàng Trống", {"bang": 4, "si": 2, "sua": 1}),
    ("Cầu Gỗ", {"bang": 4, "si": 2, "sau": 1}),
    ("Hồ Hoàn Kiếm", {"lieu": 4, "locvung": 3, "phuong": 2, "banglang": 1}),
]
DEFAULT_STREET = {"bang": 4, "sau": 3, "xacu": 2, "si": 1, "phuong": 1, "sua": 1}
LAKE_MIX = {"lieu": 4, "locvung": 4, "sau": 3, "phuong": 2, "banglang": 2, "si": 1, "xacu": 1}      # shore promenade, d < ~14 m from the water edge
LAKE_EDGE = {"lieu": 5, "locvung": 4, "banglang": 1, "si": 1}                                            # right at the embankment (d < 6.5 m)
PARK_MIX = {"sua": 4, "phuong": 3, "bang": 3, "banglang": 3, "locvung": 2, "si": 1, "sau": 2, "lieu": 1}


BIG_CROWN = ("si", "xacu", "sau", "phuong", "bang")      # crowns > ~5 m radius: swapped for willow / lộc vừng near the landmark views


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


def place_trees(lake, roads, buildings, green, bounds):
    xmin, ymin, xmax, ymax = bounds
    outer, isl = lake
    rng = random.Random(20261218)
    out, hashg = [], {}
    cs = 5.0
    ZONES = landmark_zones()

    def free(x, y, d):
        cx, cy = int(x // cs), int(y // cs)
        k = int(d // cs) + 1                  # cells to scan so any spacing d is honoured
        for i in range(cx - k, cx + k + 1):
            for j in range(cy - k, cy + k + 1):
                for (px, py) in hashg.get((i, j), ()):
                    if (px - x) ** 2 + (py - y) ** 2 < d * d:
                        return False
        return True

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

    def blocked(x, y, pad=1.2):
        if on_water((x, y), lake):
            return True
        d, q, hw = rg.nearest((x, y), 14.0)
        if q is not None and d < hw + pad:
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

    def choose(x, y, src, rs):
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

    def add(x, y, src, jit_seed, hint=None, hscale=1.0, hcap=None):
        blocked_z, hmax, small = clearance(ZONES, x, y)
        if blocked_z:
            return
        rs = random.Random(int(x * 73.1 + y * 131.7) & 0xFFFFFF)
        sp, yaw, rule, dl = choose(x, y, src, rs)
        if hint:
            sp = hint
        if small and sp in BIG_CROWN:
            sp = "locvung" if rs.random() < 0.5 else "lieu"
            yaw = None
        lo, hi = HRANGE[sp]
        h = rs.uniform(lo, hi) * hscale
        if hcap:
            h = min(h, hcap * rs.uniform(0.85, 1.0))
        if hmax:
            h = min(h, hmax * rs.uniform(0.85, 1.0))
        bd = building_dist(x, y)
        if bd < 6.0:
            h *= 0.88                                   # squeezed between houses: smaller crown
        v = rs.randrange(NVAR[sp])
        if sp == "si" and rule in ("lake", "lake-edge") and rs.random() < 0.5 and not hmax:
            v = 2; h = rs.uniform(17.0, 20.5)           # old giant si / đa on the promenade
        if yaw is None:
            yaw = rs.uniform(0, 2 * math.pi)
        r = CROWN_R[sp] * h / (sum(HRANGE[sp]) / 2)
        out.append({"x": round(x, 2), "y": 0.0, "z": round(-y, 2), "h": round(h, 1), "r": round(r, 1), "s": sp, "v": v, "yaw": round(yaw, 3), "src": src, "rule": rule})
        hashg.setdefault((int(x // cs), int(y // cs)), []).append((x, y))

    # 1) OSM tree nodes (thin out near-duplicates)
    for x, y, t in O.load_trees():
        if not (xmin < x < xmax and ymin < y < ymax) or on_water((x, y), lake):
            continue
        if not free(x, y, 3.2):
            continue
        add(x, y, "osm", 0)
    n_osm = len(out)
    # 2) lakeshore row a few metres inland of the embankment
    n = len(outer)
    acc = 0.0
    for i in range(n):
        a, b = outer[i], outer[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        t = acc
        while t < L:
            x = a[0] + (b[0] - a[0]) * t / L; y = a[1] + (b[1] - a[1]) * t / L
            nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
            off = rng.uniform(2.2, 3.6)
            px, py = x + nx * off, y + ny * off
            if not blocked(px, py, 0.8) and free(px, py, 6.5):
                add(px, py, "shore", 1)
            t += rng.uniform(11, 16)
        acc = t - L
    # 3) parks / grass patches near the lake
    for g in green:
        ring = g["ring"]
        a = abs(O.area(ring))
        c = O.centroid(ring)
        if a < 150 or O.ring_dist(c, outer) > 400:
            continue
        step = 9.0 if g["kind"] == "park" else 16.0
        xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
        x = min(xs)
        while x < max(xs):
            y = min(ys)
            while y < max(ys):
                px, py = x + rng.uniform(-step * .4, step * .4), y + rng.uniform(-step * .4, step * .4)
                if O.pip((px, py), ring) and O.ring_dist((px, py), ring) > 1.0 and not blocked(px, py) and free(px, py, 7.0):
                    add(px, py, "park", 2)
                y += step
            x += step
    # 4) D28 street infill: a few SMALL street trees in gaps along named streets: kerb side, >= 2.6 m clear of every facade (never at doors / shopfronts),
    #    >= 12 m from any existing tree, outside lake / park zones, landmark clearance applied by add(). Species by the street rule, small crowns only.
    def small_pick(x, y, rs):
        name, ds = street_of(x, y)
        w = DEFAULT_STREET
        for key, ww in STREETS:
            if name and key in name:
                w = ww
                break
        w2 = {k: v for k, v in w.items() if CROWN_R.get(k, 9.0) <= 5.0 and k != "lieu"}
        return _pick(rs, w2 or {"banglang": 2, "sua": 2, "locvung": 1})

    n_inf, per = 0, {}
    for ri, r in enumerate(roads):
        if not r["name"] or r["hw"] not in ("primary", "secondary", "tertiary", "residential", "living_street", "unclassified"):
            continue
        hw = ROADS[r["hw"]][0] / 2
        rr = random.Random(r["id"] * 17 + 4)
        pts = r["pts"]; acc = rr.uniform(0, 14.0); side = rr.choice((-1, 1))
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
                t += rr.uniform(22.0, 32.0); side = -side
                if not (xmin < px < xmax and ymin < py < ymax) or per.get(r["name"], 0) >= 6 or n_inf >= 110:
                    continue
                if blocked(px, py, 0.5) or building_dist(px, py) < 2.6 or not free(px, py, 12.0) or in_park(px, py):
                    continue
                if _nearest_on_ring((px, py), outer)[0] < 16.0:
                    continue
                n0 = len(out)
                rs0 = random.Random(int(px * 41.3 + py * 97.1) & 0xFFFFFF)
                add(px, py, "infill", 3, hint=small_pick(px, py, rs0), hscale=0.75, hcap=10.5)
                if len(out) > n0:
                    n_inf += 1; per[r["name"]] = per.get(r["name"], 0) + 1
            acc = t - L
    return out, n_osm
