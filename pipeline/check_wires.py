"""Overhead wires that cross a carriageway: angle, length, anchoring (pure Python, no Blender). Independent of the generator's own rule.
usage: python pipeline/check_wires.py [--region ha-noi] [--work DIR] [--tiles 0_-3,-1_-3] [--gen path/to/wires.py] [--out f.json] [--worst 10]

For every tile with a prep.pkl in DIR/<region>/tiles (default data/work): runs wires.build with the window / own rect / clip of tilebuild.step_wires and records every
wire polyline it draws (wires.cable = far layer, clutter.pline = near layer). --gen loads another wires.py (e.g. the backup that built the live tiles).
A wire "crosses" when its chord (first -> last point, seen from above, >= 2 m) cuts the centre line of a kerbed or pedestrian road. For each crossing:
  off    = angle between the wire and the street NORMAL (0 = straight across); angle to the street direction = 90 - off
  length = horizontal chord vs carriageway width (groundgen.road_w)
  anchored = both ends on a pole / wall bracket spot (<= 1.1 m) or on a building edge (<= 0.8 m)
A wire that runs along a street (parallel <= 20 deg, both ends beside it, without crossing it) and passes the mouth of a side street is NOT a crossing.
BAD = off > MAX_OFF, or length > (width + LEN_PAD) / cos(MAX_OFF), or an end not anchored. Exit 1 when any wire is BAD."""
import importlib.util, json, math, os, pickle, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MAX_OFF = 20.0          # degrees off the street normal
LEN_PAD = 7.0           # length over the carriageway width: ~3.5 m of pavement per side


class Grid:
    """Segments (a, b, payload) in square cells; query by bounding box."""

    def __init__(self, cell=20.0):
        self.c, self.d, self.items = cell, {}, []

    def add(self, a, b, payload):
        i = len(self.items)
        self.items.append((a, b, payload))
        for k in self._cells(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])):
            self.d.setdefault(k, []).append(i)

    def _cells(self, x0, y0, x1, y1):
        c = self.c
        return ((i, j) for i in range(int(x0 // c), int(x1 // c) + 1) for j in range(int(y0 // c), int(y1 // c) + 1))

    def near(self, x0, y0, x1, y1):
        seen = set()
        for k in self._cells(x0, y0, x1, y1):
            seen.update(self.d.get(k, ()))
        return [self.items[i] for i in sorted(seen)]


def seg_d(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def cuts(p, q, a, b):
    """Proper intersection of segments pq and ab."""
    s = lambda u, v, w: (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])      # noqa: E731
    return s(p, q, a) * s(p, q, b) < 0 and s(a, b, p) * s(a, b, q) <= 0


def unit(a, b):
    L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    return (b[0] - a[0]) / L, (b[1] - a[1]) / L


def road_grid(roads, G):
    g = Grid(25.0)
    for r in roads:
        if G.is_crossing(r) or not (r["hw"] in G.KERBED or r["hw"] == "pedestrian"):
            continue
        for a, b in zip(r["pts"], r["pts"][1:]):
            if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-6:
                g.add(a, b, (r["id"], G.road_w(r), r["name"]))
    return g


def along_road(rg, p, q, d, crossed_dir, crossed_name):
    """Id of a street (not the crossed one) the wire runs along: parallel, both ends beside it, its centre line not cut."""
    cand = rg.near(min(p[0], q[0]) - 20, min(p[1], q[1]) - 20, max(p[0], q[0]) + 20, max(p[1], q[1]) + 20)
    by = {}
    for a, b, (rid, w, name) in cand:
        by.setdefault(rid, []).append((a, b, w, name))
    for rid, segs in by.items():
        if segs[0][3] and segs[0][3] == crossed_name:
            continue
        if any(cuts(p, q, a, b) for a, b, _, _ in segs):
            continue
        ok = []
        for e in (p, q):
            dist, a, b, w = min((seg_d(e, a, b), a, b, w) for a, b, w, _ in segs)
            u = unit(a, b)
            ok.append(dist <= w / 2 + 8.0 and abs(u[0] * d[0] + u[1] * d[1]) >= math.cos(math.radians(20)) and abs(u[0] * crossed_dir[0] + u[1] * crossed_dir[1]) < math.cos(math.radians(35)))
        if all(ok):
            return rid
    return None


def classify(rg, p, q):
    """Worst crossing of the chord p-q: None, or dict(off, length, width, road, name)."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    if L < 2.0:
        return None
    d = unit(p, q)
    worst = None
    for a, b, (rid, w, name) in rg.near(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])):
        if not cuts(p, q, a, b):
            continue
        u = unit(a, b)
        off = math.degrees(math.asin(min(1.0, abs(u[0] * d[0] + u[1] * d[1]))))
        if worst is not None and off <= worst["off"]:
            continue
        if along_road(rg, p, q, d, u, name) is not None:
            continue
        worst = {"off": off, "length": L, "width": w, "road": rid, "name": name}
    return worst


def bad_reasons(c, anchored):
    out = []
    if c["off"] > MAX_OFF:
        out.append("diagonal")
    if c["length"] > (c["width"] + LEN_PAD) / math.cos(math.radians(MAX_OFF)):
        out.append("long")
    if not anchored:
        out.append("unanchored")
    return out


def load_wires(path):
    if path:
        spec = importlib.util.spec_from_file_location("wires", os.path.abspath(path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["wires"] = mod
        spec.loader.exec_module(mod)
        return mod
    import wires
    return wires


class Recorder:
    """Wraps the two drawing primitives of the generator and road_poles (anchor spots)."""

    def __init__(self, W):
        self.W, self.wires, self.spots, self.near = W, [], [], set()
        cable, pline, rp = W.cable, W.CL.pline, W.road_poles

        def src():
            f = sys._getframe(2)
            while f and f.f_code.co_name in ("cable", "run", "pline", "path", "rec_cable", "rec_pline"):
                f = f.f_back
            return f.f_code.co_name if f else "?"

        def rec_cable(S, p0, p1, sag, col, r=.012, seg=6):
            self.wires.append((src(), False, tuple(p0[:3]), tuple(p1[:3])))
            return cable(S, p0, p1, sag, col, r, seg)

        def rec_pline(S, pts, r, col, n=3, mat="paint"):
            self.wires.append((src(), True, tuple(pts[0][:3]), tuple(pts[-1][:3])))
            return pline(S, pts, r, col, n, mat)

        def rec_rp(*a, **k):
            out = rp(*a, **k)
            self.spots.extend((p[0], p[1]) for p in out)
            return out

        W.cable, W.CL.pline, W.road_poles = rec_cable, rec_pline, rec_rp

    def take(self):
        w, s = self.wires[:], self.spots[:]
        self.wires.clear(); self.spots.clear()
        return w, s


def main():
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d      # noqa: E731
    W = load_wires(arg("--gen"))
    import geo as GEO, groundgen as G, region as R, tiles as TL, zone as Z
    rid = arg("--region", "ha-noi")
    work = arg("--work", TL.WORK)
    only = set(arg("--tiles", "").split(",")) - {""}
    rc = R.load(rid)
    Z.configure(rc)
    clip = None
    if rc.id == "ha-noi":
        c0, c1 = GEO.to_blender(GEO.BBOX[0], GEO.BBOX[1])[:2], GEO.to_blender(GEO.BBOX[2], GEO.BBOX[3])[:2]
        clip = (c0[0], c0[1], c1[0], c1[1])
    rec = Recorder(W)
    tdir = os.path.join(work, rid, "tiles")
    tot = {"tiles": 0, "wires": 0, "spans": 0, "crossing": 0, "diagonal": 0, "long": 0, "unanchored": 0, "bad": 0, "spans_diagonal": 0, "tris_far": 0, "tris_near": 0}
    by_src, rows, spans_bad = {}, [], []
    for name in sorted(os.listdir(tdir)):
        wd = os.path.join(tdir, name)
        if (only and name not in only) or not os.path.exists(os.path.join(wd, "prep.pkl")):
            continue
        t = tuple(int(v) for v in name.split("_"))
        with open(os.path.join(wd, "prep.pkl"), "rb") as f:
            P = pickle.load(f)
        x0, z0, x1, z1 = TL.rect_of(t)
        rec.take()
        spans, nw = [], {}
        bk, _ = W.build(P["roads"], P["buildings"], (x0 - 42, -z1 - 42, x1 + 42, -z0 + 42), P["lake"], own=TL.rect_of(t), spans_out=spans, near_out=nw, clip=clip)
        wires, spots = rec.take()
        tot["tiles"] += 1
        tot["tris_far"] += sum(S.n_tris() for S in bk.values())
        tot["tris_near"] += sum(S.n_tris() for S in nw.values())
        rg = road_grid(P["roads"], G)
        eg, pg = Grid(10.0), Grid(10.0)
        for b in P["buildings"]:
            r = b["ring"]
            for i in range(len(r)):
                eg.add(r[i], r[(i + 1) % len(r)], None)
        for s in spots:
            pg.add(s, s, None)

        def anchored(p):
            return (any(seg_d(p, u, v) <= 1.1 for u, v, _ in pg.near(p[0] - 1.1, p[1] - 1.1, p[0] + 1.1, p[1] + 1.1))
                    or any(seg_d(p, u, v) <= .8 for u, v, _ in eg.near(p[0] - .8, p[1] - .8, p[0] + .8, p[1] + .8)))

        tot["wires"] += len(wires)
        for src, near, p, q in wires:
            c = classify(rg, p[:2], q[:2])
            if c is None:
                continue
            anc = anchored(p[:2]) and anchored(q[:2])
            why = bad_reasons(c, anc)
            tot["crossing"] += 1
            s = by_src.setdefault(src, {"crossing": 0, "bad": 0, "diagonal": 0})
            s["crossing"] += 1
            for k in why:
                tot[k] += 1
            tot["bad"] += bool(why)
            s["bad"] += bool(why); s["diagonal"] += "diagonal" in why
            rows.append({"tile": name, "src": src, "near": near, "a": [round(p[0], 1), round(-p[1], 1), round(p[2], 1)], "b": [round(q[0], 1), round(-q[1], 1), round(q[2], 1)],
                         "to_street_deg": round(90 - c["off"], 1), "off_deg": round(c["off"], 1), "len": round(c["length"], 1), "width": c["width"], "street": c["name"], "road": c["road"],
                         "anchored": anc, "bad": why})
        for r_id, k, ax, ay, bx, by in spans:
            tot["spans"] += 1
            c = classify(rg, (ax, ay), (bx, by))
            if c is not None and c["off"] > MAX_OFF:
                tot["spans_diagonal"] += 1
                spans_bad.append({"tile": name, "road": r_id, "k": k, "a": [ax, -ay], "b": [bx, -by], "off_deg": round(c["off"], 1), "len": round(c["length"], 1), "width": c["width"], "street": c["name"]})
    print("tiles %(tiles)d wires %(wires)d  crossing %(crossing)d  BAD %(bad)d (diagonal>%(m)g %(diagonal)d, long %(long)d, unanchored %(unanchored)d)  pole spans %(spans)d diagonal %(spans_diagonal)d  wire tris far %(tris_far)d near %(tris_near)d"
          % dict(tot, m=MAX_OFF))
    for k, v in sorted(by_src.items()):
        print("  %-14s crossing %5d  bad %5d  diagonal %5d" % (k, v["crossing"], v["bad"], v["diagonal"]))
    worst = sorted((r for r in rows if r["bad"]), key=lambda r: (-(r["off_deg"] > MAX_OFF), -r["len"] * math.sin(math.radians(r["off_deg"])), r["tile"], r["a"]))
    seen, n = [], int(arg("--worst", "10"))
    for r in worst:                                              # one line per spot
        m = ((r["a"][0] + r["b"][0]) / 2, (r["a"][1] + r["b"][1]) / 2)
        if any(math.hypot(m[0] - u[0], m[1] - u[1]) < 25 for u in seen):
            continue
        seen.append(m)
        print("  worst tile %-6s %-12s %-24s len %5.1f m (street %4.1f) %4.1f deg to street  scene (%.0f, %.0f)->(%.0f, %.0f) %s"
              % (r["tile"], r["src"], r["street"][:24], r["len"], r["width"], r["to_street_deg"], r["a"][0], r["a"][1], r["b"][0], r["b"][1], ",".join(r["bad"])))
        if len(seen) >= n:
            break
    if arg("--out"):
        with open(arg("--out"), "w", encoding="utf8") as f:
            json.dump({"total": tot, "by_src": by_src, "crossings": rows, "spans_diagonal": spans_bad}, f, ensure_ascii=False)
    return 1 if tot["bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
