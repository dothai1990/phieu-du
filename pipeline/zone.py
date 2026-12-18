"""Building heights (SPEC D4), landmark exclusion and detail-zone classification. Pure Python, deterministic (seed = OSM id)."""
import math, random
import osmdata as O

FLOOR_H = 3.3
GROUND_H = 3.9  # shopfront floor
# streets whose frontage gets full tube-house facades (OSM spells Lê/Lý Thái Tổ both ways)
STREETS = ("Đinh Tiên Hoàng", "Lê Thái Tổ", "Lý Thái Tổ", "Hàng Khay", "Cầu Gỗ", "Lò Sũ", "Hàng Dầu", "Tràng Tiền", "Đinh Lễ", "Hồ Hoàn Kiếm", "Báo Khánh")
LAKE_NEAR = 110.0   # building centroid max distance to the lake shore
FACE_DIST = 20.0   # facade edge midpoint max distance to the street centreline
# landmark footprints are built by landmarks.glb: drop OSM buildings near these (x, y metres, radius)
LANDMARK_CUT = [("Tháp Bút", 92, 203, 22), ("Đền Ngọc Sơn", -13, 213, 45), ("Cầu Thê Húc", 29, 218, 12), ("Tháp Rùa", -22, -103, 25)]


def levels_of(b):
    """-> (levels, height_m, source) per D4: height tag, then levels*3.3, then seeded guess by footprint."""
    t = b["tags"]
    rnd = random.Random(b["id"])
    a = abs(O.area(b["ring"]))
    try:
        if "height" in t:
            h = float(str(t["height"]).split()[0].replace(",", "."))
            if 2 <= h <= 150:
                return max(1, round((h - 0.6) / FLOOR_H)), h, "height"
    except ValueError:
        pass
    try:
        if "building:levels" in t:
            n = int(float(t["building:levels"]))
            if 1 <= n <= 40:
                return n, n * FLOOR_H + 0.6, "levels"
    except ValueError:
        pass
    if a < 150:
        n = rnd.choices([2, 3, 4, 5], [2, 4, 4, 2])[0]      # nhà ống
    elif a < 600:
        n = rnd.choices([3, 4, 5, 6], [2, 4, 3, 1])[0]
    elif a < 2000:
        n = rnd.choices([4, 5, 6, 8], [2, 3, 3, 2])[0]
    else:
        n = rnd.choices([5, 7, 9, 11], [2, 3, 2, 1])[0]
    return n, n * FLOOR_H + 0.6, "guess"


def prepare(buildings, lake):
    """Drop landmark/lake buildings and parts; fold explicit part heights into the parent. -> kept list with levels/height."""
    outer, islands = lake
    parts = [b for b in buildings if b["part"]]
    kept = []
    for b in buildings:
        if b["part"]:
            continue
        c = O.centroid(b["ring"])
        if O.pip(c, outer) and not any(O.pip(c, i) for i in islands):
            continue  # inside the water
        if any(O.pip(c, i) for i in islands):
            continue  # island = landmarks.glb
        if any(math.hypot(c[0] - x, c[1] - y) < r for _, x, y, r in LANDMARK_CUT):
            continue
        b["c"] = c
        kept.append(b)
    for p in parts:
        c = O.centroid(p["ring"])
        if "height" in p["tags"] or "building:levels" in p["tags"]:
            for b in kept:
                if O.pip(c, b["ring"]) and "height" not in b["tags"] and "building:levels" not in b["tags"]:
                    b["tags"] = dict(b["tags"], **{k: v for k, v in p["tags"].items() if k in ("height", "building:levels")})
                    break
    for b in kept:
        b["levels"], b["height"], b["hsrc"] = levels_of(b)
    return kept


def street_grid(roads):
    g = O.SegGrid(30.0)
    for r in roads:
        if any(s in r["name"] for s in STREETS):
            g.add_line(r["pts"], r["name"])
    return g


def classify(kept, lake, roads):
    """Set b['detail'] = list of facade edge indices (edge i: ring[i] -> ring[i+1]); empty list = plain block."""
    outer, _ = lake
    sg = street_grid(roads)
    n = 0
    for b in kept:
        b["detail"] = []
        c = b["c"]
        if abs(c[0]) > 700 or abs(c[1]) > 800:
            continue
        if O.ring_dist(c, outer) > LAKE_NEAR:
            continue
        r = b["ring"]
        for i in range(len(r)):
            a, bb = r[i], r[(i + 1) % len(r)]
            L = math.hypot(bb[0] - a[0], bb[1] - a[1])
            if L < 3.0:
                continue
            m = ((a[0] + bb[0]) / 2, (a[1] + bb[1]) / 2)
            nx, ny = (bb[1] - a[1]) / L, -(bb[0] - a[0]) / L  # outward normal for CCW rings
            d, q, _ = sg.nearest(m, FACE_DIST)
            if q is None:
                continue
            if (q[0] - m[0]) * nx + (q[1] - m[1]) * ny > 0.3 * d:
                b["detail"].append(i)
        n += bool(b["detail"])
    return n
