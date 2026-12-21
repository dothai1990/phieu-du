"""Download OSM layers from Overpass (cached; skip if present, atomic writes, one request at a time).

  python pipeline/fetch_osm.py                                   restore mode: base snapshot of ha-noi (whole old bbox, 6 files <layer>.json) if missing + tile files listed in the ledger but gone
  python pipeline/fetch_osm.py --region ha-noi --base            same, explicit
  python pipeline/fetch_osm.py --region ha-noi --tiles missing   every tile of the region areas that has no OSM data yet
  python pipeline/fetch_osm.py --region ha-noi --tiles 4_-5,4_-4 given tiles (tx_tz)
  --dry-run  print what would be fetched    --ledger  only sync ledger.json (no network)    --sleep S  pause between requests (default 3)

Per tile (D18 plan 2.2): the same 6-layer query, bbox = tile rect + 100 m margin, `out geom;`, saved as
data/raw/osm/<region>/tiles/<tx>_<tz>.json.gz (.part -> os.replace). Tiles that a base snapshot covers (ha-noi: base_20261217) are never refetched.
data/raw/osm/<region>/ledger.json records the snapshot of every tile (+ a placeholder for the building owners that P3 fills).
"""
import argparse, datetime, gzip, hashlib, json, os, ssl, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import region as R  # noqa: E402
import tiles as T  # noqa: E402

MIRRORS = ["https://overpass-api.de/api/interpreter",
           "https://overpass.private.coffee/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
UA = "hoguom3d-pipeline/1.0 (personal project)"


def layer_queries(B):
    """6 layers for bbox string B = 'S,W,N,E'. `out geom;` is required (see docs/BUILD.md section 2); trees are nodes -> `out;`."""
    return {
        "buildings": f'(way["building"]({B});relation["building"]({B});way["building:part"]({B});relation["building:part"]({B}););out geom;',
        "highways": f'(way["highway"]({B});way["railway"]({B}););out geom;',
        "water": f'(way["natural"="water"]({B});relation["natural"="water"]({B});way["waterway"]({B});way["water"]({B});way["natural"="coastline"]({B}););out geom;',
        "green": f'(way["leisure"~"park|garden|pitch|playground|recreation_ground"]({B});relation["leisure"~"park|garden"]({B});way["landuse"~"grass|forest|recreation_ground|village_green|meadow"]({B});way["natural"~"wood|scrub|grassland"]({B});way["barrier"~"wall|fence|retaining_wall"]({B});way["man_made"~"embankment|pier|bridge"]({B});way["natural"="tree_row"]({B}););out geom;',
        "trees": f'(node["natural"="tree"]({B}););out;',
        "landmarks": f'(nwr["tourism"]({B});nwr["historic"]({B});nwr["amenity"="place_of_worship"]({B});nwr["bridge"]({B});nwr["man_made"~"tower|obelisk|monument"]({B}););out geom;',
    }


ctx = ssl.create_default_context()
_last = [0.0]


def fetch(q, gap=3.0, rounds=6):
    """POST one query; strictly sequential. 429/503/504 and Overpass 'runtime error' remarks back off (Retry-After honoured); mirrors rotate."""
    data = urllib.parse.urlencode({"data": "[out:json][timeout:120];" + q}).encode()
    for rnd in range(rounds):
        for url in MIRRORS:
            wait = gap - (time.time() - _last[0])
            if wait > 0:
                time.sleep(wait)
            delay = 0
            try:
                r = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
                body = urllib.request.urlopen(r, context=ctx, timeout=180).read()
                _last[0] = time.time()
                j = json.loads(body)
                if "elements" in j and "runtime error" not in str(j.get("remark", "")):
                    return body
                print("  partial/err", url.split("/")[2], str(j.get("remark", ""))[:80], flush=True)
                delay = 20
            except urllib.error.HTTPError as e:
                _last[0] = time.time()
                ra = e.headers.get("Retry-After") if e.headers else None
                delay = int(ra) if ra and ra.isdigit() else (30 * (rnd + 1) if e.code in (429, 503, 504) else 5)
                print("  http", e.code, url.split("/")[2], "wait", delay, "s", flush=True)
            except Exception as e:
                _last[0] = time.time()
                print("  fail", url.split("/")[2], str(e)[:80], flush=True)
                delay = 5
            time.sleep(min(delay, 300))
        time.sleep(10 * (rnd + 1))
    raise SystemExit("all mirrors failed")


def _atomic(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def _gz(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    import io
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as g:
        g.write(raw)
    return buf.getvalue()


# ---------------------------------------------------------------- ledger
def read_ledger(rc):
    p = rc.ledger_path()
    if os.path.exists(p):
        with open(p, encoding="utf8") as f:
            return json.load(f)
    return {"version": 1, "region": rc.id, "snapshots": {}, "tiles": {}, "owners": {
        "info": "P3 fills: OSM building id -> tile key that owns it (plan 2.3, filled at the first build of each tile); empty until then",
        "buildings": {}}}


def sync_ledger(rc, led, save=True):
    """Make sure every snapshot and every area tile covered by a snapshot has a row; per-tile rows are added by fetch_tile."""
    for sid, s in rc.snapshots.items():
        d = rc.snapshot_dir(sid)
        row = led["snapshots"].setdefault(sid, {})
        row.update({"dir": os.path.relpath(d, R.RAW_OSM).replace("\\", "/"), "fetched": s.get("fetched"), "bbox": list(s["bbox"]),
                    "layers": [n for n in R.LAYERS if os.path.exists(os.path.join(d, n + ".json"))]})
    for t in rc.area_tiles():
        sid = rc.base_snapshot(t)
        if sid:
            led["tiles"][rc.tkey(t)] = {"snapshot": sid}
        elif rc.tkey(t) not in led["tiles"] and os.path.exists(rc.tile_file(t)):
            led["tiles"][rc.tkey(t)] = {"snapshot": "tile", "file": "%s/%s.json.gz" % (rc.tiles_dir, rc.tkey(t))}
    led["tiles"] = dict(sorted(led["tiles"].items(), key=lambda kv: tuple(int(v) for v in kv[0].split("_"))))
    if save:
        T.write_atomic(rc.ledger_path(), T.dump_json(led, indent=1))
    return led


# ---------------------------------------------------------------- fetchers
def fetch_base(rc, gap, dry):
    sid = next(iter(rc.snapshots))
    s = rc.snapshots[sid]
    d = rc.snapshot_dir(sid)
    B = "%s,%s,%s,%s" % s["bbox"]
    for name, q in layer_queries(B).items():
        dest = os.path.join(d, name + ".json")
        if os.path.exists(dest):
            print("cached", name); continue
        if dry:
            print("would fetch", sid, name); continue
        body = fetch(q, gap)
        _atomic(dest, body)
        print("ok", name, len(json.loads(body)["elements"]), "elements", flush=True)


def fetch_tile(rc, t, gap, dry):
    """-> 'cached' | 'base' | 'fetched' | 'dry'."""
    sid = rc.base_snapshot(t)
    if sid:
        print("tile", rc.tkey(t), "in", sid, "- not refetched"); return "base"
    dest = rc.tile_file(t)
    if os.path.exists(dest):
        print("tile", rc.tkey(t), "cached"); return "cached"
    bb = rc.tile_bbox(t)
    if dry:
        print("would fetch tile", rc.tkey(t), "bbox S,W,N,E = %s,%s,%s,%s" % bb); return "dry"
    B = "%s,%s,%s,%s" % bb
    layers, base_ts = {}, None
    for name, q in layer_queries(B).items():
        j = json.loads(fetch(q, gap))
        layers[name] = j
        base_ts = base_ts or j.get("osm3s", {}).get("timestamp_osm_base")
        print("  %-10s %d elements" % (name, len(j["elements"])), flush=True)
    doc = {"version": 1, "region": rc.id, "tile": list(t), "fetched": datetime.date.today().isoformat(), "osmBase": base_ts,
           "bbox": list(bb), "margin": rc.margin, "layers": layers}
    data = _gz(doc)
    _atomic(dest, data)
    led = read_ledger(rc)
    led["tiles"][rc.tkey(t)] = {"snapshot": "tile", "file": "%s/%s.json.gz" % (rc.tiles_dir, rc.tkey(t)), "bytes": len(data),
                                "sha256": hashlib.sha256(data).hexdigest(), "fetched": doc["fetched"], "osmBase": base_ts,
                                "bbox": list(bb), "counts": {k: len(v["elements"]) for k, v in layers.items()}}
    sync_ledger(rc, led)
    print("ok tile", rc.tkey(t), len(data), "bytes", flush=True)
    return "fetched"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", default="ha-noi")
    ap.add_argument("--tiles", help="'missing' or comma list tx_tz,...")
    ap.add_argument("--base", action="store_true", help="fetch the base (whole-bbox) snapshot files that are missing")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ledger", action="store_true", help="only sync ledger.json (no network)")
    ap.add_argument("--sleep", type=float, default=3.0, help="min seconds between Overpass requests")
    a = ap.parse_args()
    rc = R.load(a.region)
    if a.ledger:
        sync_ledger(rc, read_ledger(rc)); print("ledger synced:", rc.ledger_path()); return
    if a.tiles:
        if a.tiles == "missing":
            todo = rc.missing_tiles()
        else:
            todo = [rc.parse_tkey(s.strip()) for s in a.tiles.split(",") if s.strip()]
        print("%d tile(s):" % len(todo), ",".join(rc.tkey(t) for t in todo) or "-")
        res = [fetch_tile(rc, t, a.sleep, a.dry_run) for t in todo]
        print("done:", {k: res.count(k) for k in set(res)})
    if a.base or not a.tiles:
        fetch_base(rc, a.sleep, a.dry_run)
    if not a.base and not a.tiles:      # restore mode (install.py --fetch runs us without arguments): ledger tiles whose file is gone
        for k, row in read_ledger(rc)["tiles"].items():
            t = rc.parse_tkey(k)
            if row.get("snapshot") == "tile" and not os.path.exists(rc.tile_file(t)):
                print("restore tile", k, "(fresh download: content may differ from ledger sha256)")
                fetch_tile(rc, t, a.sleep, a.dry_run)
    if not a.dry_run:
        sync_ledger(rc, read_ledger(rc))


if __name__ == "__main__":
    main()
