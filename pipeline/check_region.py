"""D18 / P2 identity checks (pure Python, no Blender, no network): python pipeline/check_region.py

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


rc = R.load("ha-noi")
# 1 geo
reg = geo.Region((geo.ORIGIN_LAT, geo.ORIGIN_LON))
rnd = random.Random(7)
pts = [(geo.BBOX[0] + rnd.random() * (geo.BBOX[2] - geo.BBOX[0]), geo.BBOX[1] + rnd.random() * (geo.BBOX[3] - geo.BBOX[1])) for _ in range(2000)]
pts += [(geo.BBOX[0], geo.BBOX[1]), (geo.BBOX[2], geo.BBOX[3]), (geo.ORIGIN_LAT, geo.ORIGIN_LON)]
same = all(reg.to_scene(a, b, 1.5) == geo.to_scene(a, b, 1.5) and reg.to_blender(a, b, 2.5) == geo.to_blender(a, b, 2.5)
           and reg.east_north(a, b) == geo.east_north(a, b) and reg.from_scene(*geo.to_scene(a, b)[::2]) == geo.from_scene(*geo.to_scene(a, b)[::2]) for a, b in pts)
check(same, "geo.Region(origin) == module functions on %d points (bit-exact)" % len(pts))
check(rc.geo.to_scene(*pts[0]) == geo.to_scene(*pts[0]) and (rc.geo.m_per_deg_lat, rc.geo.m_per_deg_lon) == (geo.M_PER_DEG_LAT, geo.M_PER_DEG_LON), "ha-noi.json origin == geo.ORIGIN_*")
e = max(abs(a - c) + abs(b - d) for (a, b) in pts for (c, d) in [reg.from_scene(*reg.to_scene(a, b)[::2])])
check(e < 1e-9, "from_scene(to_scene(p)) round trip (max err %.2e deg)" % e)
ne = geo.Region((21.0, 105.0))
check(ne.to_scene(21.0, 105.0) == (0.0, 0.0, -0.0) and ne.to_scene(21.0288, 105.8525) != geo.to_scene(21.0288, 105.8525), "another origin = another plane")

# 2 grid maths vs tiles.py and the existing region.json
reg_json = os.path.join(T.region_dir("ha-noi"), "region.json")
rj = json.load(open(reg_json, encoding="utf8"))
check((rj["cell"], rj["tile"], rj["block"]) == (rc.cell, rc.tile, rc.block), "region.json cell/tile/block == ha-noi.json")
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
check(bad == 0 and len(rj["tiles"]) == 72, "%d tiles of region.json: index/rect/cells identical to region.py (bad=%d)" % (len(rj["tiles"]), bad))
rr = [rc.tile_of_cell(ix, iz) == (ix // 2, iz // 2) for ix in range(-9, 9) for iz in range(-9, 9)]
check(all(rr), "tile_of_cell floor division incl. negative cells")
check(sorted(map(tuple, (r["t"] for r in rj["tiles"]))) == rc.area_tiles(), "area tiles (old bbox) == the 72 tiles of region.json")
# tile bbox round trip: tile rect + margin -> lat/lon -> scene
t = (-1, 2)
s, w, n, e2 = rc.tile_bbox(t, 0)
x0, z0, x1, z1 = rc.scene_rect_of_bbox((s, w, n, e2))
check(all(abs(a - b) < 0.2 for a, b in zip([x0, z0, x1, z1], rc.rect_of(t))), "tile_bbox(t, 0) maps back to the tile rect (<0.2 m, 6-decimal rounding)")
sm, wm, nm, em = rc.tile_bbox(t)
check(sm < s and wm < w and nm > n and em > e2, "tile_bbox adds the %s m margin on every side" % rc.margin)

# 3 snapshots
src = {rc.osm_source(t)[0] for t in rc.area_tiles()}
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

# 4 validation
bad_cfg = dict(rc.raw, tile=300)
try:
    R.RegionConfig(bad_cfg)
    check(False, "config with tile=300 must be rejected")
except R.RegionError:
    check(True, "config with tile != tiles.TILE is rejected")

print("check_region:", "PASS" if not fails else "FAIL (%d)" % len(fails))
sys.exit(1 if fails else 0)
