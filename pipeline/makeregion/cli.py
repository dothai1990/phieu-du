"""D29: one command from a place name to a playable region (resumable).

  python -m pipeline.makeregion "Hồ Gươm" --dry-run              resolve -> existing ha-noi -> plan of stale steps, no writes
  python -m pipeline.makeregion "van mieu" --size-km 0.4 --yes   new region, 2x2 tiles, end to end
  python -m pipeline.makeregion --resolve-json "<tên>"           start screen: candidates JSON, no writes
  python -m pipeline.makeregion --estimate-json --pick-lat LAT --pick-lon LON --name "<label>" [--size-km X]
  python -m pipeline.makeregion --yes --pick-lat LAT --pick-lon LON --name "<label>" [--id slug] [--size-km X] --progress-json P
Options: --pick N (ambiguous name) --id slug --size-km X --new (never reuse an existing region) --steps a,b --force a,b
  --no-publish --publish-protected (allow ha-noi) --offline (geocode cache only) --lock-wait MIN --threads N
  python -m pipeline.makeregion --regions-json                   management page: every region, live?, size, stale steps
  python -m pipeline.makeregion --delete-region ID [--confirm-home]  move a region to data/work/_trash + rewrite the manifest
Exit: 0 ok, 1 error, 2 nothing found, 3 ambiguous (pass --pick), 4 cancelled, 5 needs --yes.
"""
import argparse, json, os, sys, traceback

from ..regionsetup import net
from ..regionsetup.geocode import resolve
from . import regioncfg as RC
from .core import ROOT, Cancelled, Progress, StepError, state_dir, write_json_atomic

PICKS = os.path.join(ROOT, "data", "raw", "geocode_cache", "makeregion_picks.json")


def _args(argv):
    ap = argparse.ArgumentParser(prog="python -m pipeline.makeregion", description=__doc__.splitlines()[0])
    ap.add_argument("name", nargs="?", help="place name (typos / no diacritics are fine)")
    ap.add_argument("--resolve-json", metavar="NAME")
    ap.add_argument("--estimate-json", action="store_true")
    ap.add_argument("--regions-json", action="store_true")
    ap.add_argument("--delete-region", metavar="ID")
    ap.add_argument("--confirm-home", action="store_true", help="with --delete-region: allow the home region (ha-noi)")
    ap.add_argument("--pick", type=int)
    ap.add_argument("--pick-lat", type=float)
    ap.add_argument("--pick-lon", type=float)
    ap.add_argument("--name", dest="label", help="label of the picked candidate (with --pick-lat/--pick-lon)")
    ap.add_argument("--id")
    ap.add_argument("--size-km", type=float)
    ap.add_argument("--new", action="store_true")
    ap.add_argument("--own-frame", action="store_true", help="own origin even near another region (default: join its frame within 30 km)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only-stale", action="store_true", help="default behaviour (kept for clarity)")
    ap.add_argument("--steps")
    ap.add_argument("--force", default="")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--publish-protected", action="store_true")
    ap.add_argument("--progress-json")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--country")
    ap.add_argument("--lock-wait", type=float, default=180)
    ap.add_argument("--threads", type=int, default=3)
    a = ap.parse_args(argv)
    a.name = a.name or a.label
    return a


def _load_picks():
    try:
        return json.load(open(PICKS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _remember(cands):
    d = _load_picks()
    for c in cands:
        d["%.6f,%.6f" % (c["lat"], c["lon"])] = c
    write_json_atomic(PICKS, d)


def resolve_json(name, country=None):
    r = resolve(name, country=country)
    regs = RC.existing_regions()
    out = []
    for c in r["candidates"]:
        m = RC.match_existing(c["lat"], c["lon"], regions=regs)
        fr = None if m else RC.nearest_frame(c["lat"], c["lon"], regions=regs)
        out.append({"label": c["label"], "lat": c["lat"], "lon": c["lon"], "country_code": c.get("country_code"),
                    "confidence": round(c["score"], 3), "existing_region_id": m[0].id if m else None,
                    "joins_region_id": fr[1].id if fr else None})
    if r["candidates"]:
        _remember(r["candidates"])
    return {"query": name, "candidates": out, "ambiguous": bool(r["ambiguous"]), "confidence": r["confidence"]}


def _candidate(a, P):
    """-> (candidate, query) or exits."""
    if a.pick_lat is not None and a.pick_lon is not None:
        c = _load_picks().get("%.6f,%.6f" % (a.pick_lat, a.pick_lon))
        import region as R
        if not c and a.id and os.path.exists(os.path.join(R.REGIONS_DIR, RC.slug(a.id) + ".json")):
            c = RC.synthetic_candidate(a.pick_lat, a.pick_lon, a.name)   # rebuild of a known region: no geocoding
        if not c and a.name:
            c = RC.candidate_near(resolve(a.name, country=a.country)["candidates"], a.pick_lat, a.pick_lon)
        c = c or RC.synthetic_candidate(a.pick_lat, a.pick_lon, a.name)
        P.log("pick %.5f,%.5f -> %s" % (a.pick_lat, a.pick_lon, c["label"]))
        return c, a.name or c["label"]
    if not a.name:
        raise SystemExit("give a place name or --pick-lat/--pick-lon")
    r = resolve(a.name, country=a.country)
    cands = r["candidates"]
    if not cands:
        P.log("no place found for %r" % a.name)
        raise SystemExit(2)
    regs = RC.existing_regions()
    P.log("query %r  confidence %.2f%s" % (a.name, r["confidence"], "  AMBIGUOUS" if r["ambiguous"] else ""))
    for k, c in enumerate(cands, 1):
        m = RC.match_existing(c["lat"], c["lon"], regions=regs)
        P.log("  %d. %s  %.5f,%.5f  score %.2f%s" % (k, c["label"], c["lat"], c["lon"], c["score"], "  [region %s]" % m[0].id if m else ""))
    i = a.pick
    if i is None and r["ambiguous"]:
        if sys.stdin.isatty() and not a.yes and not a.dry_run:
            i = int(input("pick 1-%d: " % len(cands)) or 1)
        else:
            P.log("ambiguous name: pass --pick N")
            raise SystemExit(3)
    i = (i or 1) - 1
    if not 0 <= i < len(cands):
        raise SystemExit("--pick must be 1..%d" % len(cands))
    return cands[i], a.name


def build_ctx(a, P):
    from . import steps as S
    import region as R
    cand, query = _candidate(a, P)
    m = None if a.new else RC.match_existing(cand["lat"], cand["lon"])
    if a.id and os.path.exists(os.path.join(R.REGIONS_DIR, RC.slug(a.id) + ".json")):
        rc = R.load(RC.slug(a.id))
        P.log("region %s exists (--id): reused" % rc.id)
        return S.Ctx(rc, P, True, cand=cand, query=query, opts=_opts(a))
    if m:
        rc, d, why = m
        P.log("đã có: region %s (%s), %s -> reuse its config" % (rc.id, rc.name, why))
        return S.Ctx(rc, P, True, cand=cand, query=query, opts=_opts(a))
    cfg, prop, notes = RC.make_config(cand, query=query, size_km=a.size_km, rid=a.id, with_coverage=not a.offline, own_frame=a.own_frame)
    if not cfg["areas"]:
        rc = R.load(sorted(cfg["sharedTiles"])[0])
        P.log("đã có: every tile is in region %s -> reuse it" % rc.id)
        return S.Ctx(rc, P, True, cand=cand, query=query, opts=_opts(a))
    if os.path.exists(os.path.join(R.REGIONS_DIR, cfg["id"] + ".json")):
        rc = R.load(cfg["id"])
        P.log("region id %s exists: reused" % rc.id)
        return S.Ctx(rc, P, True, cand=cand, query=query, opts=_opts(a))
    rc = R.RegionConfig(cfg, "<new %s>" % cfg["id"])
    P.log("new region %s (%s) origin %s,%s style %s tiles %d" % (rc.id, rc.name, rc.geo.lat0, rc.geo.lon0, rc.style, len(rc.area_tiles())))
    j = RC.joins(cfg)
    if j:
        P.log("nối liền với %s (frame %s, tiles %s..)" % (j.name, cfg["frame"], [rc.tkey(t) for t in rc.area_tiles()][:4]))
    for n in notes:
        P.log("  !", n)
    return S.Ctx(rc, P, False, cfg=cfg, cand=cand, query=query, proposal=prop, notes=notes, opts=_opts(a))


def _opts(a):
    return {"dry": a.dry_run, "no_publish": a.no_publish, "publish_protected": a.publish_protected, "lock_wait": a.lock_wait,
            "threads": a.threads}


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = _args(argv)
    if a.offline:
        net.set_offline(True)
    if a.resolve_json:
        print(json.dumps(resolve_json(a.resolve_json, a.country), ensure_ascii=False, indent=1))
        return 0
    if a.regions_json or a.delete_region:
        from . import manage as M
        if a.regions_json:
            print(json.dumps(M.regions_json(), ensure_ascii=False, indent=1))
            return 0
        code, res = M.delete_region(a.delete_region, a.confirm_home)
        print(json.dumps(res, ensure_ascii=False))
        return code
    from . import steps as S
    quiet = a.estimate_json
    P = Progress(S.STEPS, path=None if (a.dry_run or a.estimate_json) else a.progress_json, quiet=quiet)
    try:
        P.set(step="resolve", state="running", msg_vi="Tìm vị trí")
        ctx = build_ctx(a, P)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        if not isinstance(e.code, int) and e.code:
            print(e.code, file=sys.stderr)
        P.finish("error", error_vi="Không tìm thấy nơi này, thử gõ tên khác." if code == 2 else
                 "Có nhiều nơi trùng tên, chọn một nơi trong danh sách." if code == 3 else "Không tìm được vị trí, thử lại.")
        return code
    P.rid = ctx.rid
    force = {s for s in a.force.split(",") if s}
    pl = S.plan(ctx, force)
    if a.estimate_json:
        print(json.dumps(S.estimate(ctx, pl), ensure_ascii=False, indent=1))
        return 0
    P.log("plan for %s:" % ctx.rid)
    for p in pl:
        P.log("  %-9s %-6s %s" % (p["id"], p["status"], p["why"]))
    if a.dry_run:
        e = S.estimate(ctx, pl)
        P.log("estimate: %d tiles (%d to build), ~%.0f min, ~%.0f MB game data, ~%.0f MB download" % (
            e["tiles"], e["tilesToBuild"], e["estMinutes"], e["estMB"], e["downloadMB"]))
        P.log("dry run: nothing written")
        return 0
    if not ctx.exists and not a.yes:
        if sys.stdin.isatty():
            if input("build new region %s? [y/N] " % ctx.rid).strip().lower() not in ("y", "yes", "c", "co"):
                return 5
        else:
            P.log("new region: pass --yes to build"); return 5
    P.log_file = os.path.join(state_dir(ctx.rid), "run.log")
    P.set(step="resolve", state="done", sec=0)
    only = {s for s in a.steps.split(",") if s} if a.steps else None
    try:
        S.execute(ctx, pl, only)
    except Cancelled as e:
        P.log("cancelled:", e)
        P.finish("cancelled", msg_vi="Đã dừng, chạy lại sẽ làm tiếp")
        try:
            os.remove(P.cancel_path)
        except OSError:
            pass
        return 4
    except StepError as e:
        P.log("ERROR:", e)
        P.set(state="error")
        P.finish("error", msg_vi="Có lỗi", error_vi=e.vi or "Có lỗi khi dựng vùng, chạy lại để làm tiếp.")
        return 1
    except Exception as e:
        P.log("ERROR:", repr(e))
        P.log(traceback.format_exc())
        P.set(state="error")
        P.finish("error", msg_vi="Có lỗi", error_vi="Có lỗi khi dựng vùng, chạy lại để làm tiếp.")
        return 1
    P.finish("done", msg_vi="Xong")
    return 0
