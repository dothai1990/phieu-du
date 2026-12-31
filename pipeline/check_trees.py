"""Check trees.
  python pipeline/check_trees.py                                     v1: infill trees of data/work/trees_debug.json vs data/work/prep.pkl: facade distance >= 2.6 m, spacing >= 12 m
  python pipeline/check_trees.py --tiles 2_3,0_0 | all-built [--region ha-noi] [--work DIR]    D18 P3b, per-tile staging (data/work/<id>/tiles/<t>/{trees_debug.json,prep.pkl}):
    - every trunk lies in its tile rect, no trunk is written by 2 tiles
    - spacing across the WHOLE union (tile edges included): two trees of categories a, b (osm < shore < park < infill in priority) are >= SPACING[lower priority] apart
    - infill trees >= 2.6 m from every facade, shore/park trees >= 1.5 m, D31 street-row trees ("row", trees.py ROW_CLASS) >= the smallest row limit (2.0 m)
      (prep.pkl of the owner tile = rect + 64 m of buildings)
Exit 1 on any failure."""
import json, math, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import osmdata as O

TOL = 0.05          # m: trunk positions are rounded to 1 cm in trees.json


def v1():
    d = json.load(open(os.path.join(ROOT, "data", "work", "trees_debug.json")))
    P = pickle.load(open(os.path.join(ROOT, "data", "work", "prep.pkl"), "rb"))
    rings = [b["ring"] for b in P["buildings"]]
    inf = [t for t in d if t["src"] == "infill"]
    md = min(min(O.ring_dist((t["x"], -t["z"]), r) for r in rings) for t in inf)   # scene z = -blender y
    sp = min(math.hypot(p["x"] - q["x"], p["z"] - q["z"]) for i, p in enumerate(inf) for q in inf[:i])
    print("infill", len(inf), "min facade %.2f m (>=2.6)" % md, "min spacing %.2f m (>=12)" % sp)
    return md >= 2.6 and sp >= 12


def staged(a):
    import tiles as TL, region as R, tilebuild as TB, trees as T
    import styles
    if "--work" in a:
        TL.WORK = os.path.abspath(a[a.index("--work") + 1])
    rid = a[a.index("--region") + 1] if "--region" in a else "ha-noi"
    rc = R.load(rid)
    st = styles.load(rc.style)
    spacing, rank = dict(st.SPACING), dict(st.RANK)
    spacing.setdefault("row", T.ROW_SPACING); rank.setdefault("row", 2.5)       # D31 street rows (trees.py)
    row_fmin = min(c[2] for c in T.ROW_CLASS.values())          # street rows keep >= 2.0-2.8 m from a facade depending on road class: the weakest limit is checked
    sel = a[a.index("--tiles") + 1]
    tiles = [t for t in rc.area_tiles() if TB.is_done(TL.work_dir(t, rid), "tile")] if sel == "all-built" else sorted({rc.parse_tkey(k) for k in sel.split(",") if k})
    errs, allt, owner = [], [], {}
    mind = {}
    sight, n_sight = T.sight_zones() if rid == "ha-noi" else [], 0          # 2026-12-30: height caps in the landmark sightlines (trees.SIGHTS)
    for t in tiles:
        wd = TL.work_dir(t, rid)
        dp, pp = os.path.join(wd, "trees_debug.json"), os.path.join(wd, "prep.pkl")
        if not (os.path.exists(dp) and os.path.exists(pp)):
            errs.append("tile %s: no trees_debug.json / prep.pkl (build it with P3b)" % TL.tkey(t))
            continue
        d = json.load(open(dp, encoding="utf8"))
        rings = [b["ring"] for b in pickle.load(open(pp, "rb"))["buildings"]]
        x0, z0, x1, z1 = TL.rect_of(t)
        with open(os.path.join(wd, "trees.json"), encoding="utf8") as f:
            for tr in json.load(f)["trees"]:
                cap = T.sight_cap(sight, tr["x"], -tr["z"])[0]
                n_sight += cap is not None
                if cap and tr["h"] > cap + 0.05:
                    errs.append("tile %s: tree at (%.2f, %.2f) h %.1f hides a landmark (cap %.1f)" % (TL.tkey(t), tr["x"], tr["z"], tr["h"], cap))
        for tr in d:
            if not (x0 <= tr["x"] < x1 and z0 <= tr["z"] < z1):
                errs.append("tile %s: trunk (%.2f, %.2f) outside its rect" % (TL.tkey(t), tr["x"], tr["z"]))
            k = (tr["x"], tr["z"])
            if k in owner and owner[k] != t:
                errs.append("trunk %s written by 2 tiles %s %s" % (k, TL.tkey(owner[k]), TL.tkey(t)))
            owner.setdefault(k, t)
            allt.append(tr)
            if tr["src"] in ("infill", "shore", "park", "row"):
                dd = min((O.ring_dist((tr["x"], -tr["z"]), r) for r in rings), default=99.0)
                lim = 2.6 if tr["src"] == "infill" else row_fmin if tr["src"] == "row" else 1.5       # row: trees.ROW_CLASS min facade distance of the class
                mind[tr["src"]] = min(mind.get(tr["src"], 99.0), dd)
                if dd < lim - 0.02:
                    errs.append("tile %s: %s tree at (%.2f, %.2f) is %.2f m from a facade (< %.1f)" % (TL.tkey(t), tr["src"], tr["x"], tr["z"], dd, lim))
    cs = 12.0
    grid = {}
    for i, tr in enumerate(allt):
        grid.setdefault((int(tr["x"] // cs), int(tr["z"] // cs)), []).append(i)
    worst, npair = 99.0, 0
    for i, p in enumerate(allt):
        cx, cz = int(p["x"] // cs), int(p["z"] // cs)
        for gi in range(cx - 1, cx + 2):
            for gj in range(cz - 1, cz + 2):
                for j in grid.get((gi, gj), ()):
                    if j <= i:
                        continue
                    q = allt[j]
                    d = math.hypot(p["x"] - q["x"], p["z"] - q["z"])
                    need = spacing[p["src"] if rank[p["src"]] >= rank[q["src"]] else q["src"]]
                    npair += 1
                    worst = min(worst, d - need)
                    if d < need - TOL:
                        errs.append("trees %s (%.2f, %.2f) and %s (%.2f, %.2f) are %.2f m apart (< %.1f)" % (p["src"], p["x"], p["z"], q["src"], q["x"], q["z"], d, need))
    print("trees: %d in %d tiles; near pairs checked %d, tightest margin to the spacing rule %+.2f m; min facade distance by category %s" % (
        len(allt), len(tiles), npair, worst, {k: round(v, 2) for k, v in sorted(mind.items())}))
    print("landmark sightlines: %d trees inside the capped rings" % n_sight)
    for m in errs[:30]:
        print("FAIL:", m)
    return not errs


if __name__ == "__main__":
    a = sys.argv[1:]
    ok = staged(a) if "--tiles" in a else v1()
    print("check_trees:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
