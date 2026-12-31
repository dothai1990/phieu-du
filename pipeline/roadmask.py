"""Road masks shared by tree / bike placement and check_onroad.py (1228 'vật giữa đường'). Pure Python, no Blender.

RoadMask(roads): carriageway = the kerbed asphalt roads, half width groundgen.road_w(r)/2 (D32: OSM width / lanes / class) around the centreline (+ KERB_W outer kerb edge);
zebra = footway=crossing ways (groundgen.is_crossing). Pedestrian / footway / path are NOT carriageway. A median or island between two one-way
ways is not covered by any carriageway band, so a tree there is legitimate and never counts as on-road.
Coordinates are Blender metres (x east, y north); scene z = -y.

lean_points(sp, v, h, yaw, cap): points (dx, dz scene metres from the trunk base) of the TRUNK of one tree below `cap` m of height (analytic: treegen trunk_path).
Trees lean along model +X, rotated by `yaw` about +Y (web/src/trees.js), so the lean direction in the scene is (cos yaw, -sin yaw).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import groundgen as G  # noqa: E402
import osmdata as O  # noqa: E402

CAP = 4.5            # m: trunk / limbs below this height must stay off the carriageway (vehicles, buses)


class RoadMask:
    def __init__(self, roads):
        self.cg, self.xg = O.SegGrid(30.0), O.SegGrid(30.0)
        self.maxhw = 0.0
        for r in roads:
            if r["hw"] not in G.ROADS:
                continue
            if G.is_crossing(r):
                self.xg.add_line(r["pts"], r["id"])
            elif r["hw"] in G.KERBED:
                hw = G.road_w(r) / 2
                self.maxhw = max(self.maxhw, hw)
                for a, b in zip(r["pts"], r["pts"][1:]):
                    L = math.hypot(b[0] - a[0], b[1] - a[1])
                    if L > 1e-6:
                        self.cg.add_line([a, b], (hw, r["id"], a, b, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)))

    def edge(self, x, y, rmax=None):
        """Signed distance (m) from (x, y) to the nearest carriageway edge: < 0 on the asphalt, 0 at the kerb line; (big, None) if none near.
        A point inside two parallel ways' overlapping bands that lies BETWEEN their centrelines is a median / island (dual carriageway drawn as two one-way ways): returns +0.01."""
        rmax = rmax or (self.maxhw + 6.0)
        cand = []
        for d, (hw, rid, a, b, u) in self.cg.within((x, y), rmax):
            cand.append((d - hw, rid, a, b, u))
        if not cand:
            return 99.0, None
        best = min(cand, key=lambda c: c[0])
        if best[0] < 0:
            qa = O.seg_dist((x, y), best[2], best[3])[1]
            for e, rid, a, b, u in cand:
                if rid != best[1] and e < 3.0 and abs(u[0] * best[4][0] + u[1] * best[4][1]) > 0.85:
                    qb = O.seg_dist((x, y), a, b)[1]
                    if (qa[0] - x) * (qb[0] - x) + (qa[1] - y) * (qb[1] - y) < 0:
                        return 0.01, best[1]
        return best[0], best[1]

    def on_road(self, x, y, pad=0.0):
        """True when (x, y) is on the carriageway (asphalt band) grown by `pad` m."""
        return self.edge(x, y)[0] < pad

    def zebra_dist(self, x, y, r=3.0):
        """Distance (m) to the nearest footway=crossing way centreline within r, else None."""
        d = [d for d, _ in self.xg.within((x, y), r)]
        return min(d) if d else None

    def on_zebra(self, x, y, r=1.6):
        """Zebra footprint: within r m (half stripe width 1.5 + object radius) of a crossing way AND on / next to the asphalt (<= 0.6 m outside the kerb line)."""
        zd = self.zebra_dist(x, y, r)
        return zd is not None and self.edge(x, y)[0] < 0.6


def load_all_roads(region="ha-noi", work=None):
    """Every road of the region: union (by id) of the roads in the prep.pkl of every tile under data/work/<region>/tiles."""
    import pickle
    work = work or os.path.join(os.path.dirname(HERE), "data", "work", region, "tiles")
    seen = {}
    for t in sorted(os.listdir(work)):
        p = os.path.join(work, t, "prep.pkl")
        if os.path.exists(p):
            with open(p, "rb") as f:
                for r in pickle.load(f)["roads"]:
                    seen.setdefault(r["id"], r)
    return list(seen.values())


# ---------------------------------------------------------------- trunk lean (pipeline/treegen.py build_* : trunk_path(H0=th, lean) = x = lean * (y / th)^2)
# species -> (lean m per variant at the trunk top, trunk height th m per variant, trunk radius m per variant); GLB_H = model height of trees_models.glb (web scale k = h / GLB_H)
TRUNK = {"lieu": ([0.9, 1.4, 0.4], [3.1, 3.5, 2.7], [0.3] * 3), "locvung": ([2.2, 2.8], [2.6, 2.6], [0.3] * 2), "si": ([0.5] * 3, [4.2, 3.2, 5.0], [0.78, 0.6, 0.95]),
         "sau": ([0.3] * 2, [11.8, 9.9], [0.36] * 2), "xacu": ([0.2] * 2, [7.6, 6.4], [0.4] * 2), "phuong": ([0.3] * 2, [3.2, 2.8], [0.3] * 2),
         "bang": ([0.15] * 2, [9.8, 8.4], [0.3] * 2), "sua": ([0.4] * 2, [5.0, 4.5], [0.3] * 2), "banglang": ([0.45, 0.85], [2.8, 2.8], [0.3] * 2)}
GLB_H = {"lieu": [10.097, 11.041, 9.671], "locvung": [7.493, 8.069], "si": [15.692, 13.394, 19.827], "sau": [16.558, 13.215], "xacu": [21.856, 18.341],
         "phuong": [12.677, 10.633], "bang": [11.537, 9.824], "sua": [10.657, 9.056], "banglang": [9.637, 9.009]}


def lean_points(sp, v, h, yaw, cap=CAP):
    """Trunk below `cap` m: [(dx, dz)] scene metres from the base for a tree of species sp, variant v, height h, rotated by yaw: the trunk axis every 0.5 m of height
    pushed out by the trunk radius (what the web draws; crown limbs above the trunk are not part of the rule)."""
    if sp not in TRUNK:
        return []
    v = max(0, min(v, len(GLB_H[sp]) - 1))
    lean, th, rad = TRUNK[sp][0][v], TRUNK[sp][1][v], TRUNK[sp][2][v]
    k = h / GLB_H[sp][v]
    c, s = math.cos(yaw), math.sin(yaw)
    out, y = [], 0.5
    while y <= min(cap, th * k) + 1e-9:
        off = lean * k * (y / (th * k)) ** 2 + rad * k
        out.append((off * c, -off * s)); y += 0.5
    top = min(cap, th * k)
    off = lean * k * (top / (th * k)) ** 2 + rad * k
    out.append((off * c, -off * s))
    return out


if __name__ == "__main__":
    for sp, (ls, ths, rs) in TRUNK.items():
        print(sp, "trunk reach at 4.5 m for h=mid: %s m" % [round(max(math.hypot(*p) for p in lean_points(sp, v, sum(GLB_H[sp][v:v + 1]), 0.0)), 2) for v in range(len(ls))])
