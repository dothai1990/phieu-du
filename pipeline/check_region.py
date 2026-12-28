"""D18 / P2 identity checks (pure Python, no Blender, no network): python pipeline/check_region.py [--region <id>] [--stage ROOT]

 --region <id> (default ha-noi), --stage ROOT = read ROOT/regions/<id>/region.json (a staged build, makeregion) instead of web/assets.
 ha-noi: checks 1-4 below, with the v1 numbers (72 tiles, base_20261217 ...), unchanged. Any other region: the same checks with the numbers taken from its config,
 + (5) the staged files: region.json tiles == built area tiles, every file exists with its bytes + sha256, tile.json per tile, an ownership ledger per tile,
 region.json origin == config origin.

 1. geo.Region('ha-noi' origin) == the module-level geo functions (bit-exact) on a grid of points + corners; inverse round-trips.
 2. region.py grid maths == tiles.py, and every tile of web/assets/regions/<id>/region.json (72 for ha-noi) is found at the same index/rect.
 3. every area tile is covered by the base snapshot (ha-noi: nothing to refetch) and the base snapshot files exist; ledger.json agrees.
 4. region config validation rejects a wrong grid (cell/tile/block).
"""
import json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo, region as R, tiles as T  # noqa: E402

fails = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


a = sys.argv[1:]
RID = a[a.index("--region") + 1] if "--region" in a else "ha-noi"
ROOT_ASSETS = os.path.abspath(a[a.index("--stage") + 1]) if "--stage" in a else T.ASSETS
HOME = RID == T.REGION_ID
rc = R.load(RID)
SAME_FRAME = (rc.geo.lat0, rc.geo.lon0) == (geo.ORIGIN_LAT, geo.ORIGIN_LON)     # module-level geo functions are the ha-noi frame
# 1 geo
reg = geo.Region((geo.ORIGIN_LAT, geo.ORIGIN_LON))
rnd = random.Random(7)
pts = [(geo.BBOX[0] + rnd.random() * (geo.BBOX[2] - geo.BBOX[0]), geo.BBOX[1] + rnd.random() * (geo.BBOX[3] - geo.BBOX[1])) for _ in range(2000)]
pts += [(geo.BBOX[0], geo.BBOX[1]), (geo.BBOX[2], geo.BBOX[3]), (geo.ORIGIN_LAT, geo.ORIGIN_LON)]
same = all(reg.to_scene(a, b, 1.5) == geo.to_scene(a, b, 1.5) and reg.to_blender(a, b, 2.5) == geo.to_blender(a, b, 2.5)
           and reg.east_north(a, b) == geo.east_north(a, b) and reg.from_scene(*geo.to_scene(a, b)[::2]) == geo.from_scene(*geo.to_scene(a, b)[::2]) for a, b in pts)
check(same, "geo.Region(origin) == module functions on %d points (bit-exact)" % len(pts))
if SAME_FRAME:
    check(rc.geo.to_scene(*pts[0]) == geo.to_scene(*pts[0]) and (rc.geo.m_per_deg_lat, rc.geo.m_per_deg_lon) == (geo.M_PER_DEG_LAT, geo.M_PER_DEG_LON), "%s.json origin == geo.ORIGIN_* (shared frame)" % RID)
else:
    check(not HOME, "ha-noi.json origin == geo.ORIGIN_*")
    print("skip  %s has its own origin: no comparison with the module-level geo functions" % RID)
e = max(abs(a - c) + abs(b - d) for (a, b) in pts for (c, d) in [reg.from_scene(*reg.to_scene(a, b)[::2])])
check(e < 1e-9, "from_scene(to_scene(p)) round trip (max err %.2e deg)" % e)
ne = geo.Region((21.0, 105.0))
check(ne.to_scene(21.0, 105.0) == (0.0, 0.0, -0.0) and ne.to_scene(21.0288, 105.8525) != geo.to_scene(21.0288, 105.8525), "another origin = another plane")

# 2 grid maths vs tiles.py and the existing region.json
reg_json = os.path.join(ROOT_ASSETS, "regions", RID, "region.json")
if not os.path.exists(reg_json):
    print("FAIL no region.json at", reg_json, "(a staged region: --stage ROOT)"); sys.exit(1)
rj = json.load(open(reg_json, encoding="utf8"))
check((rj["cell"], rj["tile"], rj["block"]) == (rc.cell, rc.tile, rc.block), "region.json cell/tile/block == %s.json" % RID)
bad = 0
for row in rj["tiles"]:
    t = tuple(row["t"])
    r = row["rect"]
    cx, cz = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    if rc.tile_of_xz(cx, cz) != t or rc.rect_of(t) != r or rc.tkey(t) != "%d_%d" % t:
        bad += 1
    for ix, iz in rc.cells_of(t):
        if rc.tile_of_cell(ix, iz) != t:
            bad += 1
check(bad == 0 and (len(rj["tiles"]) == 72 or not HOME), "%d tiles of region.json: index/rect/cells identical to region.py (bad=%d)" % (len(rj["tiles"]), bad))
rr = [rc.tile_of_cell(ix, iz) == (ix // 2, iz // 2) for ix in range(-9, 9) for iz in range(-9, 9)]
check(all(rr), "tile_of_cell floor division incl. negative cells")
check(sorted(map(tuple, (r["t"] for r in rj["tiles"]))) == rc.area_tiles(), "area tiles == the %d tiles of region.json" % len(rj["tiles"]))
# tile bbox round trip: tile rect + margin -> lat/lon -> scene
t = (-1, 2)
s, w, n, e2 = rc.tile_bbox(t, 0)
x0, z0, x1, z1 = rc.scene_rect_of_bbox((s, w, n, e2))
check(all(abs(a - b) < 0.2 for a, b in zip([x0, z0, x1, z1], rc.rect_of(t))), "tile_bbox(t, 0) maps back to the tile rect (<0.2 m, 6-decimal rounding)")
sm, wm, nm, em = rc.tile_bbox(t)
check(sm < s and wm < w and nm > n and em > e2, "tile_bbox adds the %s m margin on every side" % rc.margin)

# 3 snapshots
src = {rc.osm_source(t)[0] for t in rc.area_tiles()}
if HOME:
    check(src == {"snapshot"} and rc.missing_tiles() == [], "every area tile is served by the base snapshot; nothing missing")
    check(rc.base_snapshot((4, 0)) is None and rc.base_snapshot((3, 0)) == "base_20261217" and rc.base_snapshot((-5, 0)) is None,
          "snapshot rule: 3_0 base, 4_0 and -5_0 outside the old bbox")
    d = rc.base_osm_dir()
    check(all(os.path.exists(os.path.join(d, n + ".json")) for n in R.LAYERS) and d.endswith("base_20261217"), "base snapshot files exist in " + os.path.relpath(d, R.ROOT))
    check(T.osm_snapshot_id() == "0e3032c1", "tiles.osm_snapshot_id() unchanged by the move (0e3032c1)")
    lp = rc.ledger_path()
    if os.path.exists(lp):
        led = json.load(open(lp, encoding="utf8"))
        ok = all(led["tiles"].get(rc.tkey(t), {}).get("snapshot") == "base_20261217" for t in rc.area_tiles())
        check(ok and "owners" in led, "ledger.json has a base_20261217 row for every area tile + owners placeholder")
        for k, row in led["tiles"].items():
            if row.get("snapshot") == "tile":
                p = rc.tile_file(rc.parse_tkey(k))
                check(os.path.exists(p) and os.path.getsize(p) == row.get("bytes"), "ledger tile %s file present, bytes match" % k)
    else:
        check(False, "ledger.json missing (python pipeline/fetch_osm.py --ledger)")
else:
    check(rc.missing_tiles() == [], "every area tile has OSM data (snapshot or tile file)")
    d = rc.base_osm_dir()
    check(all(os.path.exists(os.path.join(d, n + ".json")) for n in R.LAYERS), "base snapshot files exist in " + os.path.relpath(d, R.ROOT))

# 4 validation
bad_cfg = dict(rc.raw, tile=300)
try:
    R.RegionConfig(bad_cfg)
    check(False, "config with tile=300 must be rejected")
except R.RegionError:
    check(True, "config with tile != tiles.TILE is rejected")

# 5 staged files of a region built by makeregion (ha-noi keeps its own check_tiles.py / manifest checks)
if not HOME:
    import tilebuild as TB
    rdir = os.path.join(ROOT_ASSETS, "regions", RID)
    built = {tuple(r["t"]) for r in rj["tiles"]}
    check(built == {t for t in rc.area_tiles() if TB.is_done(T.work_dir(t, RID), "tile")} and not set(rc.area_tiles()) - built, "region.json tiles == built area tiles (none missing)")
    check(abs(rj["origin"]["lat"] - rc.geo.lat0) < 1e-9 and abs(rj["origin"]["lon"] - rc.geo.lon0) < 1e-9, "region.json origin == config origin")
    nf, badf = 0, []
    for row in list(rj["tiles"]) + [{"files": rj.get("features", {})}]:
        for f in row["files"].values():
            p = os.path.join(rdir, f["file"]); nf += 1
            if not os.path.isfile(p):
                badf.append("missing " + f["file"])
            elif (f.get("bytes") is not None and os.path.getsize(p) != f["bytes"]) or (f.get("sha256") and T.sha256_file(p) != f["sha256"]):
                badf.append("bytes/sha256 differ " + f["file"])
        if "t" in row and not os.path.isfile(os.path.join(rdir, "tiles", rc.tkey(tuple(row["t"])), "tile.json")):
            badf.append("missing tile.json of %s" % rc.tkey(tuple(row["t"])))
    check(not badf, "%d files of region.json present with bytes + sha256 %s" % (nf, badf[:3] or ""))
    led = TB.ledger_dir(RID)
    noled = [rc.tkey(t) for t in sorted(built) if not os.path.isfile(os.path.join(led, rc.tkey(t) + ".json"))]
    check(not noled, "an ownership ledger for every built tile %s" % (noled[:3] or ""))

print("check_region:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(1 if fails else 0)
