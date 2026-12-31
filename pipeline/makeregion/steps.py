"""D29 makeregion steps: status (done / stale / skip, cheap and offline) + run, in a fixed order.

Order: resolve, config, coverage, osm, heights, poi, build, checks, publish, manifest, summary. 'resolve', 'coverage', 'summary'
always run (cheap, cached). A work step is done when its marker fp matches or its outputs are newer than its inputs; once a
work step is stale every later work step is stale too ("after <step>").
"""
import ast, glob, json, math, os, re, sys, time

from . import hooks as H
from . import publish as PUB
from .core import (LIVE, PIPE, ROOT, BlenderLock, Cancelled, StepError, find_blender, fp_bytes, fp_files, marker_ok,
                   newest, read_marker, run_cmd, stage_dir, state_dir, write_json_atomic, write_marker)

import region as R  # noqa: E402  (core/hooks put pipeline/ on sys.path)
import roofobs as RO  # noqa: E402
import tiles as TL  # noqa: E402

PY = sys.executable
STEPS = [("resolve", "Tìm vị trí"), ("config", "Lập vùng"), ("coverage", "Xem nguồn dữ liệu"), ("osm", "Tải bản đồ"),
         ("heights", "Lấy chiều cao nhà"), ("poi", "Lấy cửa hàng"), ("build", "Dựng ô"), ("checks", "Kiểm tra"),
         ("publish", "Đưa vào game"), ("manifest", "Cập nhật danh sách vùng"), ("summary", "Xong")]
ALWAYS = {"resolve", "coverage", "summary"}
SEC_PER_TILE = 150.0          # Blender -b -t 3, one 200 m tile (prep..export); replaced by measured times when markers exist


class Ctx:
    def __init__(self, rc, prog, exists, cfg=None, cand=None, query=None, proposal=None, notes=(), opts=None):
        self.rc, self.rid, self.prog, self.exists = rc, rc.id, prog, exists
        self.cfg, self.cand, self.query, self.proposal = cfg, cand, query, proposal
        self.notes = list(notes)
        self.opts = opts or {}
        self.stage = stage_dir(rc.id)
        self.times = {}
        self.info = {}


# ---------------------------------------------------------------- inputs
def osm_files(rc):
    fs = []
    if rc.snapshots:
        d = rc.base_osm_dir() if rc.id == H.HOME else rc.snapshot_dir(next(iter(rc.snapshots)))
        fs += [os.path.join(d, n + ".json") for n in R.LAYERS]
    fs += [rc.tile_file(t) for t in rc.area_tiles() if not rc.base_snapshot(t)]
    return fs


def gen_files():
    src = open(os.path.join(PIPE, "build_city.py"), encoding="utf-8").read()
    m = re.search(r"GEN_FILES\s*=\s*(\([^)]*\))", src, re.S)
    return [os.path.join(PIPE, f) for f in ast.literal_eval(m.group(1))] if m else []


def heights_path(rc):
    rel = rc.raw.get("heightsSidecar")
    return os.path.join(ROOT, rel) if rel else None


def poi_path(rc):
    return os.path.join(ROOT, "data", "raw", "poi", rc.id + ".json")


def config_path(rc):
    return os.path.join(R.REGIONS_DIR, rc.id + ".json")


def build_inputs(rc):
    # 2026-12-29: also the landmark inventory (zone.py drops its buildings) and the facade data (facadestyle): a change there alone
    # left every tile 'built' (Metropole hotel boxes stayed, features/landmarks.glb was not re-copied).
    lm = (getattr(rc, "landmarks", None) or {}).get("inventory")
    data = [os.path.join(ROOT, lm) if lm else "", os.path.join(ROOT, "data", "raw", "facades", "%s.json" % rc.id)]
    return gen_files() + [config_path(rc), heights_path(rc) or "", poi_path(rc)] + osm_files(rc) + [p for p in data if p and os.path.isfile(p)]


def tile_state(rc):
    """-> (fresh, old, missing) tile lists: tile.done newer than every input and built with the active observed roofs
    (ROOFCOL, roofobs.py) / older or other roofs / absent."""
    t_in = newest([p for p in build_inputs(rc) if p])
    fresh, old, miss = [], [], []
    for t in rc.area_tiles():
        d = os.path.join(TL.work_dir(t, rc.id), "tile.done")
        if not os.path.exists(d):
            miss.append(t)
        elif os.path.getmtime(d) < t_in or RO.stale(rc.id, TL.work_dir(t, rc.id)):
            old.append(t)
        else:
            fresh.append(t)
    return fresh, old, miss


def shared_keys(rc):
    out = []
    for ks in (rc.raw.get("sharedTiles") or {}).values():
        out += [k if isinstance(k, str) else "%d_%d" % tuple(k) for k in ks]
    return out


def init_tiles(ctx):
    """Tile map for the UI: built + fresh = done, to build = wait, owned by another region of the frame = shared."""
    rc, P = ctx.rc, ctx.prog
    fresh, old, miss = tile_state(rc)
    P.set_tiles(shared_keys(rc), "shared", write=False)
    P.set_tiles([rc.tkey(t) for t in fresh], "done", write=False)
    P.set_tiles([rc.tkey(t) for t in old + miss], "wait")


def stage_rj(ctx):
    return os.path.join(ctx.stage, "regions", ctx.rid, "region.json")


# ---------------------------------------------------------------- status
def status(ctx, step):
    rc = ctx.rc
    if step in ALWAYS:
        return "always", ""
    if step == "config":
        return ("done", "pipeline/regions/%s.json exists" % rc.id) if os.path.exists(config_path(rc)) else ("stale", "new region")
    if step == "osm":
        miss = rc.missing_tiles()
        lay = [f for f in osm_files(rc)[:len(R.LAYERS)] if not os.path.isfile(f)] if rc.snapshots else []
        if miss or lay:
            return "stale", "%d tile(s) + %d snapshot layer(s) to fetch" % (len(miss), len(lay))
        return "done", "all OSM data present"
    if step in ("heights", "poi"):
        out = heights_path(rc) if step == "heights" else poi_path(rc)
        if not out:
            return "skip", "no heightsSidecar in config"
        if not os.path.isfile(out):
            return "stale", "no %s" % os.path.relpath(out, ROOT).replace("\\", "/")
        if os.path.getmtime(out) < newest(osm_files(rc)):
            return "stale", "older than the OSM data"
        return "done", os.path.relpath(out, ROOT).replace("\\", "/")
    if step == "build":
        fresh, old, miss = tile_state(rc)
        if old or miss:
            return "stale", "%d/%d tiles to build (%d new, %d older than code/data)" % (len(old) + len(miss), len(rc.area_tiles()), len(miss), len(old))
        return "done", "%d tiles built" % len(fresh)
    if step == "checks":
        rj = stage_rj(ctx)
        if not os.path.isfile(rj):
            return "stale", "nothing staged yet"
        return ("done", "passed on this stage") if marker_ok(rc.id, "checks", fp_bytes(rj)) else ("stale", "stage not checked")
    if step == "publish":
        if ctx.opts.get("no_publish"):
            return "skip", "--no-publish"
        return ("done", "live = stage") if PUB.is_published(rc.id, ctx.stage) else ("stale", "live region differs from stage")
    if step == "manifest":
        mp = os.path.join(ROOT, "web", "assets", "manifest.json")
        lr = os.path.join(LIVE, rc.id, "region.json")
        if not os.path.isfile(lr):
            return "stale", "region not live yet"
        ok = os.path.isfile(mp) and os.path.getmtime(mp) >= os.path.getmtime(lr) and ("regions/%s/region.json" % rc.id) in open(mp, encoding="utf-8").read()
        return ("done", "manifest lists it") if ok else ("stale", "manifest older than the live region")
    return "stale", "?"


def plan(ctx, force=()):
    out, after = [], None
    for s, title in STEPS:
        st, why = status(ctx, s)
        if s in force and st in ("done", "stale"):
            st, why = "stale", "forced"
        if after and st == "done" and s not in ALWAYS:
            st, why = "stale", "after %s" % after
        if st == "stale" and not after and s not in ALWAYS:
            after = s
        out.append({"id": s, "title_vi": title, "status": st, "why": why})
    return out


# ---------------------------------------------------------------- estimate
def _avg_tile_mb():
    try:
        r = json.load(open(os.path.join(LIVE, H.HOME, "region.json"), encoding="utf-8"))
        return r["totalBytes"] / max(1, len(r["tiles"])) / 1e6
    except (OSError, ValueError, KeyError):
        return 1.0


def _sec_per_tile():
    secs = [m["info"].get("secPerTile") for m in (read_marker(os.path.basename(os.path.dirname(os.path.dirname(p))), "build")
                                                   for p in glob.glob(os.path.join(ROOT, "data", "work", "*", "makeregion", "build.json"))) if m and m.get("info")]
    secs = [s for s in secs if s]
    return sum(secs) / len(secs) if secs else SEC_PER_TILE


def google_cached(rc):
    """Heuristic: a region with a heights sidecar within 6 km (Google tiles are ~12.5 km) means the tile is on disk already."""
    from .regioncfg import existing_regions, haversine_m
    for o in existing_regions():
        if o.id != rc.id and o.raw.get("heightsSidecar") and os.path.isfile(os.path.join(ROOT, o.raw["heightsSidecar"])) \
                and haversine_m((rc.geo.lat0, rc.geo.lon0), (o.geo.lat0, o.geo.lon0)) < 6000:
            return True
    return bool(heights_path(rc) and os.path.isfile(heights_path(rc)))


def estimate(ctx, pl=None):
    from ..regionsetup import coverage as COV
    rc = ctx.rc
    pl = pl or plan(ctx)
    st = {p["id"]: p["status"] for p in pl}
    ntiles = len(rc.area_tiles())
    fresh, old, miss = tile_state(rc)
    todo = len(old) + len(miss) if st["build"] == "stale" else 0
    cc = (ctx.cand or {}).get("country_code") or (rc.raw.get("makeregion") or {}).get("country") or ""
    google = cc.lower() in COV.GOOGLE_25D
    gdl = google and st["heights"] == "stale" and not google_cached(rc)
    sec = {"resolve": 2, "config": 1, "coverage": 3, "osm": (6 * 8 + 30 * len(rc.missing_tiles())) if st["osm"] == "stale" else 0,
           "heights": (60 + (330 if gdl else 0)) if st["heights"] == "stale" else 0, "poi": 60 if st["poi"] == "stale" else 0,
           "build": todo * _sec_per_tile() + (40 if todo else 0), "checks": (20 + 5 * ntiles) if st["checks"] == "stale" else 0,
           "publish": 5 if st["publish"] == "stale" else 0, "manifest": 10 if st["manifest"] == "stale" else 0, "summary": 1}
    from .regioncfg import joins
    j = joins(rc.raw)
    shared = sum(len(v) for v in (rc.raw.get("sharedTiles") or {}).values())
    return {"regionId": rc.id, "exists": ctx.exists, "frame": rc.raw.get("frame") or rc.id,
            "joinsRegion": {"id": j.id, "name": j.name} if j else None, "sharedTiles": shared,
            "msg_vi": ("Nối liền với %s" % j.name) if j else None, "tiles": ntiles, "tilesToBuild": todo, "estMinutes": round(sum(sec.values()) / 60.0, 1),
            "estMB": round(ntiles * _avg_tile_mb(), 1), "downloadMB": round((1600 if gdl else 0) + 2 * len(rc.missing_tiles()), 0),
            "sources": {"osm": "yes", "google_heights": "yes" if google else "no", "gba": "yes",
                        "overture": "yes"}, "stepSec": sec}


# ---------------------------------------------------------------- run
def _log_path(ctx, name):
    return os.path.join(state_dir(ctx.rid), name + ".log")


def _tail(ctx, name, n=8):
    try:
        return "\n".join(open(_log_path(ctx, name), encoding="utf-8", errors="replace").read().splitlines()[-n:])
    except OSError:
        return ""


def _run(ctx, name, args, vi_err, on_line=None, env=None):
    rcode = run_cmd(args, _log_path(ctx, name), ctx.prog, on_line=on_line, env=env)
    if rcode != 0:
        raise StepError("%s failed (exit %d); log %s:\n%s" % (name, rcode, _log_path(ctx, name), _tail(ctx, name)), vi_err)


def run_config(ctx):
    from .regioncfg import write_config
    if os.path.exists(config_path(ctx.rc)):
        ctx.prog.log("config exists, kept:", config_path(ctx.rc)); return {}
    p = write_config(ctx.cfg)
    ctx.rc = R.load(ctx.rid)
    ctx.prog.log("wrote", os.path.relpath(p, ROOT))
    return {"path": os.path.relpath(p, ROOT).replace("\\", "/")}


def run_coverage(ctx):
    from ..regionsetup import coverage as COV
    if ctx.proposal:
        cov = ctx.proposal["coverage"]
    else:
        b = ctx.rc.areas[0].get("bbox")
        cc = (ctx.rc.raw.get("makeregion") or {}).get("country") or ("vn" if ctx.rc.style == "hanoi" else "")
        cov = COV.hints(b, cc) if b else {}
    ctx.info["coverage"] = cov
    if not ctx.opts.get("dry"):
        write_json_atomic(os.path.join(state_dir(ctx.rid), "coverage.json"), cov)
    o = cov.get("osm", {})
    ctx.prog.log("coverage: osm buildings %s, shops %s; heights %s" % (o.get("buildings"), o.get("shops"), " > ".join(cov.get("height_order", []))))
    for f in cov.get("flags", []):
        ctx.prog.log("  !", f)
    return {}


def run_osm(ctx):
    rc = ctx.rc
    miss = rc.missing_tiles()
    lay = [f for f in osm_files(rc)[:len(R.LAYERS)] if not os.path.isfile(f)] if rc.snapshots else []
    total = max(1, len(lay) + len(miss))
    n = [0]
    ctx.prog.set_tiles([rc.tkey(t) for t in (rc.area_tiles() if lay else miss)], "download")

    def on_line(s):
        if s.startswith("ok "):
            n[0] += 1
            ctx.prog.set(msg_vi="Tải bản đồ %d/%d" % (min(n[0], total), total), sub=n[0] / total)
    if lay:
        _run(ctx, "osm", [PY, "pipeline/fetch_osm.py", "--region", rc.id, "--base"], "Không tải được bản đồ, kiểm tra mạng rồi chạy lại.", on_line)
    if rc.missing_tiles():
        _run(ctx, "osm", [PY, "pipeline/fetch_osm.py", "--region", rc.id, "--tiles", "missing"], "Không tải được bản đồ, kiểm tra mạng rồi chạy lại.", on_line)
    if rc.missing_tiles():
        ctx.prog.set_tiles([rc.tkey(t) for t in rc.missing_tiles()], "fail")
        raise StepError("tiles still missing after fetch: %s" % rc.missing_tiles(), "Bản đồ tải chưa đủ, chạy lại.")
    init_tiles(ctx)
    return {"fetched": n[0]}


def run_heights(ctx):
    try:
        _run(ctx, "heights", [PY, "pipeline/heights_sidecar.py", ctx.rid], "Không lấy được chiều cao nhà, kiểm tra mạng rồi chạy lại.")
    except StepError:
        ctx.prog.log("heights failed; retry without the GBA fallback")
        _run(ctx, "heights", [PY, "pipeline/heights_sidecar.py", ctx.rid, "--no-gba"], "Không lấy được chiều cao nhà, kiểm tra mạng rồi chạy lại.")
        ctx.notes.append("heights: GBA fallback failed, Google 2.5D + guesses only")
    return {"bytes": os.path.getsize(heights_path(ctx.rc))}


def run_poi(ctx):
    for k in range(3):                  # Overpass mirrors are often all busy for a minute or two (502 / empty body)
        try:
            _run(ctx, "poi", [PY, "pipeline/poi_facade.py", "--region", ctx.rid, "--fetch"],
                 "Máy chủ bản đồ đang bận, chờ vài phút rồi bấm Thử lại.")
            break
        except StepError:
            if k == 2:
                raise
            ctx.prog.log("poi failed; retry in %d s" % (90 * (k + 1)))
            ctx.prog.set(msg_vi="Máy chủ bản đồ đang bận, đang thử lại")
            for _ in range(90 * (k + 1)):
                ctx.prog.check_cancel()
                time.sleep(1.0)
    return {"bytes": os.path.getsize(poi_path(ctx.rc))}


def run_build(ctx):
    rc = ctx.rc
    exe = find_blender()
    if not exe:
        raise StepError("Blender 4.5 not found (set BLENDER=<path to blender.exe>)", "Máy chưa có phần mềm dựng 3D, báo người cài đặt.")
    fresh, old, miss = tile_state(rc)
    for t in old:                       # older than code/data: drop its markers so `--tiles missing` rebuilds it from scratch
        wd = TL.work_dir(t, rc.id)
        for f in glob.glob(os.path.join(wd, "*.done")):
            os.remove(f)
    todo = old + miss
    total = len(todo)
    if not total:
        return {}
    if not H.has_lake(rc):
        ctx.notes.append("no lake in the OSM data: no water feature")
    done, t0, secs = [0], time.time(), []
    keys = [rc.tkey(t) for t in todo]
    left = list(keys)

    def on_line(s):
        m = re.search(r"tile (-?\d+_-?\d+) DONE in (\d+)s", s)
        if m:
            if m.group(1) in left:
                left.remove(m.group(1))
            ctx.prog.set_tiles([m.group(1)], "done", write=False)
            if left:
                ctx.prog.set_tiles(left[:1], "build", write=False)
            done[0] += 1
            secs.append(float(m.group(2)))
            avg = sum(secs) / len(secs)
            ctx.prog.set(msg_vi="Dựng ô %d/%d" % (min(done[0] + 1, total), total) if done[0] < total else "Dựng ô %d/%d" % (total, total),
                         sub=done[0] / total, eta=(total - done[0]) * avg + 60)
    args = [exe, "-b", "-t", str(ctx.opts.get("threads", 3)), "--python", "pipeline/build_city.py", "--",
            "--region", rc.id, "--tiles", "missing", "--stage", ctx.stage]
    ctx.prog.set(msg_vi="Dựng ô 1/%d" % total)
    with BlenderLock(ctx.prog, ctx.opts.get("lock_wait", 180)):
        ctx.prog.set_tiles(left[:1], "build", write=False)
        ctx.prog.set(msg_vi="Dựng ô 1/%d" % total)
        try:
            _run(ctx, "build", args, "Dựng vùng bị lỗi, chạy lại để dựng tiếp.", on_line, env={"PYTHONHASHSEED": "0"})
        except StepError:
            ctx.prog.set_tiles(left, "fail")
            raise
    fresh, old, miss = tile_state(rc)
    if old or miss:
        ctx.prog.set_tiles([rc.tkey(t) for t in old + miss], "fail")
        raise StepError("tiles not built: %s" % [rc.tkey(t) for t in old + miss], "Còn ô chưa dựng xong, chạy lại để dựng tiếp.")
    return {"tiles": total, "secPerTile": round(sum(secs) / len(secs), 1) if secs else round((time.time() - t0) / total, 1)}


def run_checks(ctx):
    rid, vi = ctx.rid, "Vùng dựng ra chưa đạt, xem nhật ký rồi chạy lại."
    rj = stage_rj(ctx)
    if not os.path.isfile(rj):
        raise StepError("nothing staged", "Chưa dựng xong vùng, chạy lại để dựng tiếp.")
    cmds = [("check_tiles", [PY, "pipeline/check_tiles.py", "--stage", ctx.stage, "--region", rid]),
            ("seam_check", [PY, "pipeline/seam_check.py", "--region", rid, "--tiles", "all-built"]),
            ("check_trees", [PY, "pipeline/check_trees.py", "--tiles", "all-built", "--region", rid]),
            ("region", [PY, "pipeline/check_region.py", "--region", rid] + ([] if rid == H.HOME else ["--stage", ctx.stage]))]
    own = [ctx.rc.tkey(t) for t in ctx.rc.area_tiles()]
    ctx.prog.set_tiles(own, "check", write=False)
    try:
        for i, (nm, a) in enumerate(cmds):
            ctx.prog.set(msg_vi="Kiểm tra %d/%d" % (i + 1, len(cmds)), sub=i / len(cmds))
            _run(ctx, "checks", a, vi)
            ctx.prog.log("check", nm, "PASS")
    finally:
        ctx.prog.set_tiles(own, "done")
    return {"fp": fp_bytes(rj)}


def run_publish(ctx):
    m = read_marker(ctx.rid, "checks")
    if not m:
        raise StepError("checks have not passed", "Vùng chưa kiểm tra xong, chạy lại.")
    return PUB.publish(ctx.rid, ctx.stage, m["fp"], allow_protected=ctx.opts.get("publish_protected"), log=ctx.prog.log)


def run_manifest(ctx):
    _run(ctx, "manifest", [PY, "pipeline/write_manifest.py"], "Không cập nhật được danh sách vùng, chạy lại.")
    return {}


def _dir_bytes(d):
    return sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) if os.path.isdir(d) else 0


def run_summary(ctx):
    rc, P = ctx.rc, ctx.prog
    P.log("== summary %s (%s)%s" % (rc.id, rc.name, " [existing region]" if ctx.exists else ""))
    for s, _ in STEPS:
        m = read_marker(rc.id, s)
        sec = ctx.times.get(s, m.get("sec") if m else None)
        if sec is not None:
            P.log("  %-9s %7.1f s%s" % (s, sec, "" if s in ctx.times else " (earlier run)"))
    live, st = os.path.join(LIVE, rc.id), ctx.stage
    P.log("  sizes: live %.1f MB, stage %.1f MB, tiles %d" % (_dir_bytes(live) / 1e6, _dir_bytes(os.path.join(st, "regions", rc.id)) / 1e6, len(rc.area_tiles())))
    hp = heights_path(rc)
    if hp and os.path.isfile(hp):
        try:
            hj = json.load(open(hp, encoding="utf-8"))
            src = {}
            for k, v in hj.items():
                if not k.startswith("_") and isinstance(v, dict):
                    src[v.get("src")] = src.get(v.get("src"), 0) + 1
            P.log("  heights sidecar: %d buildings by source %s" % (sum(src.values()), src))
        except (OSError, ValueError):
            pass
    P.log("  credits:", "; ".join(rc.attribution))
    missing = []
    if not (rc.landmarks or {}).get("nodes"):
        missing.append("landmarks (no hand-made landmarks.glb for this region)")
    if not H.has_lake(rc):
        missing.append("water feature (no lake relation in OSM)")
    if rc.style == "hanoi" and (rc.raw.get("makeregion") or {}).get("country") not in (None, "vn"):
        missing.append("own building style (uses hanoi)")
    missing.append("facade photos are Hanoi/Viet Nam photos") if rc.style == "hanoi" and rc.id != H.HOME else None
    for n in ctx.notes:
        P.log("  note:", n)
    P.log("  missing:", "; ".join(missing) or "-")
    P.summary = summary_doc(ctx, missing)
    return {"missing": missing}


MISSING_VI = (("landmarks", "Công trình nổi bật"), ("water", "Mặt nước"), ("own building style", "Kiểu nhà riêng của nơi này"),
              ("facade photos", "Ảnh mặt nhà của nơi này"))


def summary_doc(ctx, missing):
    """Short end-of-run facts for the UI (time incl. earlier runs, live size, credits, what is missing)."""
    rc, tot = ctx.rc, 0.0
    for s, _ in STEPS:
        m = read_marker(rc.id, s)
        tot += ctx.times.get(s, (m or {}).get("sec") or 0) or 0
    miss_vi = [vi for en, vi in MISSING_VI if any(m.startswith(en) for m in missing)]
    return {"sec": round(tot), "mb": round(_dir_bytes(os.path.join(LIVE, rc.id)) / 1e6, 1), "tiles": len(rc.area_tiles()),
            "shared": len(shared_keys(rc)), "credits": list(rc.attribution), "missing_vi": miss_vi}


RUN = {"config": run_config, "coverage": run_coverage, "osm": run_osm, "heights": run_heights, "poi": run_poi, "build": run_build,
       "checks": run_checks, "publish": run_publish, "manifest": run_manifest, "summary": run_summary}


def step_fp(ctx, s):
    if s == "checks":
        return fp_bytes(stage_rj(ctx))
    if s == "build":
        return fp_files([p for p in build_inputs(ctx.rc) if p])
    if s in ("heights", "poi"):
        return fp_files(osm_files(ctx.rc))
    if s == "osm":
        return fp_bytes(config_path(ctx.rc))
    return fp_files([config_path(ctx.rc)])


def execute(ctx, pl, only=None):
    """Run every stale / always step of the plan (filtered by --steps); markers after each success."""
    P = ctx.prog
    est = estimate(ctx, pl)["stepSec"]
    P.weights = {k: max(1.0, v) for k, v in est.items()}
    init_tiles(ctx)
    for p in pl:
        s = p["id"]
        if s == "resolve":
            continue
        P.check_cancel()
        if only and s not in only and s not in ALWAYS:
            P.set(step=s, state="skipped"); continue
        if p["status"] in ("done", "skip"):
            P.log("skip %-9s (%s)" % (s, p["why"]))
            P.set(step=s, state="skipped" if p["status"] == "skip" else "done"); continue
        P.log("run  %-9s (%s)" % (s, p["why"] or "always"))
        P.set(step=s, state="running", msg_vi=p["title_vi"] if s != "summary" else "Xong",
              eta=sum(est.get(q["id"], 0) for q in pl[pl.index(p):]))
        t0 = time.time()
        info = RUN[s](ctx) or {}
        sec = time.time() - t0
        ctx.times[s] = sec
        if s not in ALWAYS:
            write_marker(ctx.rid, s, info.get("fp") or step_fp(ctx, s), sec, info)
        P.set(step=s, state="done", sec=sec)
