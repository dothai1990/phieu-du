"""Region list + delete for the "Các vùng đã dựng" page (no network, no Blender).

  python -m pipeline.makeregion --regions-json                     every pipeline/regions/<id>.json: live?, size, date, stale steps
  python -m pipeline.makeregion --delete-region ID [--confirm-home] move the region to data/work/_trash/<id>-<time>/ + rewrite manifest
"""
import datetime, json, os, re, shutil, subprocess, sys, time

from . import hooks as H
from .core import BELOW_NORMAL, LIVE, ROOT, Progress

TRASH = os.path.join(ROOT, "data", "work", "_trash")


def _iso(t):
    return datetime.datetime.fromtimestamp(t).astimezone().replace(microsecond=0).isoformat()


def _region_row(rid, S, R):
    rc = R.load(rid)
    ctx = S.Ctx(rc, Progress(S.STEPS, quiet=True), True, opts={})
    pl = S.plan(ctx)
    stale = [p["id"] for p in pl if p["status"] == "stale" and p["id"] not in S.ALWAYS]
    fresh, old, miss = S.tile_state(rc)
    lr = os.path.join(LIVE, rid, "region.json")
    pt = (rc.raw.get("makeregion") or {}).get("point") or {}    # picked place (geo origin is the shared frame's)
    live, size, built = os.path.isfile(lr), None, None
    if live:
        built = _iso(os.path.getmtime(lr))
        try:
            size = json.load(open(lr, encoding="utf-8")).get("totalBytes")
        except (OSError, ValueError):
            pass
    return {"id": rid, "name": rc.name, "home": rid == H.HOME, "live": live, "bytes": size, "builtAt": built,
            "tiles": len(rc.area_tiles()), "tilesToBuild": len(old) + len(miss), "shared": len(S.shared_keys(rc)),
            "stale": stale, "frame": rc.raw.get("frame") or rid, "lat": pt.get("lat", rc.geo.lat0), "lon": pt.get("lon", rc.geo.lon0)}


def regions_json():
    from . import steps as S
    import region as R
    out = []
    for p in sorted(os.listdir(R.REGIONS_DIR)):
        if not p.endswith(".json"):
            continue
        rid = p[:-5]
        try:
            out.append(_region_row(rid, S, R))
        except Exception as e:              # a broken config must not hide the others
            out.append({"id": rid, "name": rid, "broken": True, "error": repr(e)[:200]})
    return {"regions": out}


def _users_of(rid, R):
    """Other regions that reuse tiles of rid (sharedTiles): deleting rid would leave holes in them."""
    out = []
    for p in os.listdir(R.REGIONS_DIR):
        if p.endswith(".json") and p[:-5] != rid:
            try:
                raw = json.load(open(os.path.join(R.REGIONS_DIR, p), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if rid in (raw.get("sharedTiles") or {}):
                out.append(raw.get("name") or p[:-5])
    return out


def delete_region(rid, confirm_home=False):
    """-> (exit code, result dict). Nothing is erased: every part moves to data/work/_trash/<id>-<time>/ (rename, same drive)."""
    import region as R
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", rid or ""):
        return 1, {"ok": False, "error_vi": "Chọn lại vùng muốn xóa."}
    if rid == H.HOME and not confirm_home:
        return 1, {"ok": False, "error_vi": "Cần xác nhận thêm một lần để xóa vùng này."}
    users = _users_of(rid, R)
    if users:
        return 1, {"ok": False, "error_vi": "Vùng %s đang dùng chung ô với vùng này, xóa vùng đó trước." % ", ".join(users)}
    parts = {"live": os.path.join(LIVE, rid), "config.json": os.path.join(R.REGIONS_DIR, rid + ".json"),
             "config": os.path.join(R.REGIONS_DIR, rid), "work": os.path.join(ROOT, "data", "work", rid)}
    parts = {k: v for k, v in parts.items() if os.path.exists(v)}
    if not parts:
        return 1, {"ok": False, "error_vi": "Không thấy vùng này, tải lại trang."}
    dst = os.path.join(TRASH, "%s-%s" % (rid, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(dst, exist_ok=True)
    for k, v in parts.items():
        shutil.move(v, os.path.join(dst, k))
    kw = {"creationflags": BELOW_NORMAL} if os.name == "nt" else {}
    rc = subprocess.run([sys.executable, os.path.join("pipeline", "write_manifest.py")], cwd=ROOT, capture_output=True, **kw).returncode
    return (0 if rc == 0 else 1), {"ok": rc == 0, "trash": os.path.relpath(dst, ROOT).replace("\\", "/"),
                                   "error_vi": None if rc == 0 else "Đã xóa nhưng chưa cập nhật được danh sách vùng, chạy lại."}
