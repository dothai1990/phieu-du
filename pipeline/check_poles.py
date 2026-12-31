"""1228 check: utility poles must not stand on a carriageway or a zebra; street lamp posts not on a carriageway / zebra / OSM tree trunk (pure Python, no Blender).
usage: python pipeline/check_poles.py [--region ha-noi] [--work DIR] [--tiles 0_0,-1_0] [--before] [--near x,z[,r]] [--out file.json]

For every tile with a prep.pkl in DIR/<region>/tiles (default data/work): runs wires.build (same window / own rect as tilebuild.step_wires),
takes the poles it WRITES (poles_out) and tests each against the roads of that tile's prep (64 m context):
  - carriageway: distance to a kerbed road centreline < half width (groundgen.ROADS; the asphalt, without kerb);
  - zebra: distance to a footway=crossing way < 1.2 m.
  - lamps (2026-12-30): written street lamps tested the same way, plus an OSM tree node closer than 0.8 m.
Prints per-tile and total counts; exit 1 when the total is > 0. --before = wires.KERB_FIX False (the old placement), for the before/after numbers.
--near x,z[,r] lists poles within r (default 12) of a scene point (x east, z south) with the offending roads (diagnosis of a screenshot).
"""
import json, os, pickle, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import osmdata as O, zone as Z, groundgen as G, tiles as TL, region as R, wires as W  # noqa: E402

XING_HALF = 1.2


def rect_b(t):
    x0, z0, x1, z1 = TL.rect_of(t)
    return (float(x0), float(-z1), float(x1), float(-z0))


def offenders(roads, x, y):
    """-> [(kind, road id, name, distance, limit)] of what the pole point (Blender x, y) stands on."""
    out = []
    for r in roads:
        pts = r["pts"]
        if len(pts) < 2:
            continue
        d = min(O.seg_dist((x, y), a, b)[0] for a, b in zip(pts, pts[1:]))
        if G.is_crossing(r):
            if d < XING_HALF:
                out.append(("zebra", r["id"], r["name"], round(d, 2), XING_HALF))
        elif r["hw"] in G.KERBED and r["hw"] in G.ROADS and d < G.road_w(r) / 2:
            out.append(("road", r["id"], r["name"], round(d, 2), G.road_w(r) / 2))
    return out


TRUNK_D = 0.8


def tile_poles(rc, t, wd):
    with open(os.path.join(wd, "prep.pkl"), "rb") as f:
        P = pickle.load(f)
    x0, y0, x1, y1 = rect_b(t)
    pad = 42.0                                              # tilebuild.WIRE_PAD
    poles, lamps = [], []
    W.build(P["roads"], P["buildings"], (x0 - pad, y0 - pad, x1 + pad, y1 + pad), P["lake"], own=TL.rect_of(t), spans_out=[], near_out={}, poles_out=poles,
            lamps_out=lamps)
    return P, poles, lamps


def main():
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d      # noqa: E731
    rid = arg("--region", "ha-noi")
    work = arg("--work", TL.WORK)
    only = set(arg("--tiles", "").split(",")) - {""}
    near = [float(v) for v in arg("--near", "").split(",") if v]
    W.KERB_FIX = "--before" not in a
    rc = R.load(rid)
    Z.configure(rc)
    tdir = os.path.join(work, rid, "tiles")
    tot = {"poles": 0, "road": 0, "zebra": 0, "lamps": 0, "lamp_road": 0, "lamp_tree": 0}
    trunks = [p[:2] for p in O.load_trees()]
    bad_all = []
    for name in sorted(os.listdir(tdir)):
        wd = os.path.join(tdir, name)
        if (only and name not in only) or not os.path.exists(os.path.join(wd, "prep.pkl")):
            continue
        t = tuple(int(v) for v in name.split("_"))
        P, poles, lamps = tile_poles(rc, t, wd)
        tot["lamps"] += len(lamps)
        for l in lamps:
            off = offenders(P["roads"], l["x"], l["y"])
            tree = any(abs(l["x"] - a) < TRUNK_D and (l["x"] - a) ** 2 + (l["y"] - b) ** 2 < TRUNK_D ** 2 for a, b in trunks)
            tot["lamp_road"] += bool(off); tot["lamp_tree"] += tree
            if off or tree:
                bad_all.append({"tile": name, "lamp": l["kind"], "scene": [l["x"], -l["y"]], "on": off, "tree": tree})
        nr = nz = 0
        for rid_, k, x, y, lane in poles:
            off = offenders(P["roads"], x, y)
            if off:
                nr += any(o[0] == "road" for o in off); nz += any(o[0] == "zebra" for o in off)
                bad_all.append({"tile": name, "road": rid_, "k": k, "scene": [x, -y], "lane": lane, "on": off})
            if near and (x - near[0]) ** 2 + (-y - near[1]) ** 2 < (near[2] if len(near) > 2 else 12.0) ** 2:
                print("near %s road %d k %d scene (%.1f, %.1f) lane %s on %s" % (name, rid_, k, x, -y, lane, off))
        tot["poles"] += len(poles); tot["road"] += nr; tot["zebra"] += nz
        print("tile %-8s poles %4d on carriageway %3d on zebra %3d" % (name, len(poles), nr, nz))
    print("TOTAL mode=%s poles %d on carriageway %d on zebra %d" % ("old" if "--before" in a else "kerb-fix", tot["poles"], tot["road"], tot["zebra"]))
    print("TOTAL lamps %d on carriageway/zebra %d within %.1f m of an OSM tree %d" % (tot["lamps"], tot["lamp_road"], TRUNK_D, tot["lamp_tree"]))
    if arg("--out"):
        with open(arg("--out"), "w", encoding="utf8") as f:
            json.dump({"total": tot, "bad": bad_all}, f, ensure_ascii=False)
    return 1 if tot["road"] + tot["zebra"] + tot["lamp_road"] + tot["lamp_tree"] else 0


if __name__ == "__main__":
    sys.exit(main())
