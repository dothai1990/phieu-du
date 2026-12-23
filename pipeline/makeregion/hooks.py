"""D29 makeregion workarounds around shared pipeline code that still assumes ha-noi (run as subprocesses by steps.py).

  python -m pipeline.makeregion.hooks poi <id>            poi_facade.build on THIS region's OSM (poi_facade reads osmdata's default = ha-noi)
  python -m pipeline.makeregion.hooks seam <id> [args]    seam_check without the v1 whole-region wire reference (data/work/prep.pkl is ha-noi)
  python -m pipeline.makeregion.hooks fixup <id> <root>   region.json under <root>/regions/<id>/: name/origin/bbox/spawns from the config,
                                                          drop the ha-noi landmarks copy and the placeholder water (tiles.build_region uses ha-noi constants)
  python -m pipeline.makeregion.hooks regioncheck <id>    staged region.json vs config: tiles, files, bytes, sha256 (check_region.py is ha-noi only)
  python -m pipeline.makeregion.hooks manifest            write_manifest.py with fixup applied to every region that is not ha-noi
Each workaround goes away when main adds the matching hook (see README "Hook cần từ main").
"""
import json, os, runpy, struct, sys

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
if PIPE not in sys.path:
    sys.path.insert(0, PIPE)
import region as R  # noqa: E402
import tiles as TL  # noqa: E402

HOME = TL.REGION_ID          # ha-noi: the region the shared code was written for; never patched


def placeholder_flag(rid):
    return os.path.join(ROOT, "data", "work", rid, "makeregion", "water_placeholder")


def has_lake(rc):
    """Same rule as osmdata.load_lake: a natural=water relation tagged water=lake in the base snapshot."""
    p = os.path.join(rc.base_osm_dir(), "water.json")
    if not os.path.exists(p):
        return False
    for e in json.load(open(p, encoding="utf-8")).get("elements", []):
        if e.get("type") == "relation" and (e.get("tags") or {}).get("water") == "lake":
            return True
    return False


def empty_glb():
    j = json.dumps({"asset": {"version": "2.0", "generator": "makeregion placeholder"}, "scene": 0, "scenes": [{"nodes": []}]},
                   separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    return struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(j)) + struct.pack("<I4s", len(j), b"JSON") + j


def prepare_water(rc, stage):
    """No lake -> build_city.tile_features would crash on water_embankment(None): give it a done marker + empty glb to skip."""
    if has_lake(rc):
        return False
    fdir = os.path.join(stage, "regions", rc.id, "features")
    fwd = os.path.join(ROOT, "data", "work", rc.id, "stage_features")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(fwd, exist_ok=True)
    TL.write_atomic(os.path.join(fdir, "water.glb"), empty_glb())
    TL.write_atomic(os.path.join(fwd, "water.done"), b"placeholder\n")
    os.makedirs(os.path.dirname(placeholder_flag(rc.id)), exist_ok=True)
    TL.write_atomic(placeholder_flag(rc.id), b"no lake relation in the base snapshot\n")
    return True


def fix_region(reg, rid):
    """Patch a region.json dict built by tiles.build_region (ha-noi constants) with the values of pipeline/regions/<rid>.json."""
    if rid == HOME:
        return reg
    rc = R.load(rid)
    feats = dict(reg.get("features") or {})
    if not (rc.landmarks or {}).get("nodes"):
        feats.pop("landmarks", None)
    if os.path.exists(placeholder_flag(rid)):
        feats.pop("water", None)
    bbs = [a["bbox"] for a in rc.areas if "bbox" in a]
    bb = {"south": min(b["south"] for b in bbs), "west": min(b["west"] for b in bbs),
          "north": max(b["north"] for b in bbs), "east": max(b["east"] for b in bbs)} if bbs else reg.get("bbox")
    attr = list(rc.attribution)      # config only: stage (build_city) and live (write_manifest) must give the same bytes
    reg.update({"name": rc.name, "origin": {"lat": rc.geo.lat0, "lon": rc.geo.lon0}, "bbox": bb, "style": rc.style,
                "spawns": rc.spawns, "features": feats, "attribution": attr})
    reg["totalBytes"] = sum(f["bytes"] for r in reg.get("tiles", []) for f in r["files"].values()) + sum(f["bytes"] for f in feats.values())
    return reg


def fixup(rid, root):
    p = os.path.join(root, "regions", rid, "region.json")
    reg = fix_region(json.load(open(p, encoding="utf-8")), rid)
    TL.write_atomic(p, TL.dump_json(reg, indent=1))
    print("fixup %s: name %r, features %s, %d tiles" % (p, reg["name"], sorted(reg["features"]), len(reg["tiles"])))


def regioncheck(rid, root):
    import tilebuild as TB
    rc = R.load(rid)
    errs = []
    rdir = os.path.join(root, "regions", rid)
    reg = json.load(open(os.path.join(rdir, "region.json"), encoding="utf-8"))
    built = {tuple(t) for t in rc.area_tiles() if TB.is_done(TL.work_dir(t, rid), "tile")}
    have = {tuple(r["t"]) for r in reg["tiles"]}
    if have != built:
        errs.append("region.json tiles %s != built area tiles %s" % (sorted(have - built), sorted(built - have)))
    if set(rc.area_tiles()) - built:
        errs.append("area tiles not built: %s" % [rc.tkey(t) for t in sorted(set(rc.area_tiles()) - built)])
    if abs(reg["origin"]["lat"] - rc.geo.lat0) > 1e-9 or abs(reg["origin"]["lon"] - rc.geo.lon0) > 1e-9:
        errs.append("region.json origin != config origin")
    n = 0
    for row in list(reg["tiles"]) + [{"files": reg.get("features", {})}]:
        for f in row["files"].values():
            p = os.path.join(rdir, f["file"])
            n += 1
            if not os.path.isfile(p):
                errs.append("missing " + f["file"]); continue
            if f.get("bytes") is not None and os.path.getsize(p) != f["bytes"]:
                errs.append("bytes differ " + f["file"])
            if f.get("sha256") and TL.sha256_file(p) != f["sha256"]:
                errs.append("sha256 differs " + f["file"])
        if "t" in row and not os.path.isfile(os.path.join(rdir, "tiles", rc.tkey(tuple(row["t"])), "tile.json")):
            errs.append("missing tile.json of %s" % rc.tkey(tuple(row["t"])))
    led = os.path.join(R.REGIONS_DIR, rid, "ledger")
    for t in built:
        if not os.path.isfile(os.path.join(led, rc.tkey(t) + ".json")):
            errs.append("no ownership ledger for tile %s" % rc.tkey(t))
    for e in errs[:30]:
        print("FAIL:", e)
    print("regioncheck %s: %d tiles, %d files: %s" % (rid, len(have), n, "PASS" if not errs else "FAIL (%d)" % len(errs)))
    return 1 if errs else 0


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = argv[0]
    if cmd == "poi":
        import osmdata as O
        import poi_facade as PF
        rc = R.load(argv[1])
        d = rc.base_osm_dir()
        if rc.id != HOME and not os.path.abspath(d).startswith(os.path.abspath(rc.osm_root())):
            raise SystemExit("no complete base snapshot for %s (got %s): run the osm step first" % (rc.id, d))
        O.use_source("snapshot", d)
        if rc.id != HOME and rc.snapshots:      # region_bbox reads areas[0].bbox; tile-list areas (shared frame) have none
            sb = next(iter(rc.snapshots.values()))["bbox"]
            PF.region_bbox = lambda _r, sb=sb: tuple(sb)
        bl, res = PF.build(rc.id, fetch=True)
        print("poi %s: %d buildings, %d with a shop class" % (rc.id, len(bl), len(res)))
        return 0
    if cmd == "seam":
        rid = argv[1]
        if rid != HOME:
            TL.ROOT = os.path.join(ROOT, "data", "work", rid, "makeregion", "no-v1-ref")   # hides data/work/prep.pkl (ha-noi v1)
        sys.argv = ["seam_check.py", "--region", rid] + argv[2:]
        runpy.run_path(os.path.join(PIPE, "seam_check.py"), run_name="__main__")
        return 0
    if cmd == "fixup":
        fixup(argv[1], argv[2])
        return 0
    if cmd == "regioncheck":
        return regioncheck(argv[1], argv[2])
    if cmd == "manifest":
        orig = TL.build_region

        def build_region(rid=HOME, attribution=None):
            reg = orig(rid, attribution=attribution)
            if rid == HOME:
                return reg
            reg = fix_region(reg, rid)
            TL.write_atomic(os.path.join(TL.region_dir(rid), "region.json"), TL.dump_json(reg, indent=1))
            return reg
        TL.build_region = build_region
        sys.argv = ["write_manifest.py"]
        runpy.run_path(os.path.join(PIPE, "write_manifest.py"), run_name="__main__")
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
