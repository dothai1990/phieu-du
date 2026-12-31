"""D18 P4 (minimal, D29): publish a checked staging region into web/assets/regions/<id>/ by copy + verify + directory swap.

publish(rid, stage_root, checked_fp) copies region.json, every tiles/<t>/tile.json and every file region.json lists into
data/work/<id>/publish/new/, re-verifies bytes + sha256 there, then swaps: live -> data/work/<id>/publish/prev, new -> live.
If the second rename fails the old live dir is put back. The live dir is never deleted before the new one is in place;
one previous version stays in publish/prev (rollback: rename it back). checked_fp must equal the sha16 of the staged
region.json that the checks step passed on, so an unchecked stage can never go live.
"""
import glob, json, os, shutil, time

from .core import LIVE, WORK, StepError, fp_bytes, sha256_file

PROTECTED = {"ha-noi"}       # hand-built live region: needs --publish-protected


def file_list(reg, rdir):
    rel = ["region.json"]
    for row in reg.get("tiles", []):
        tk = "%d_%d" % tuple(row["t"])
        rel.append("tiles/%s/tile.json" % tk)
        rel += [f["file"] for f in row["files"].values()]
    rel += [f["file"] for f in (reg.get("features") or {}).values()]
    for extra in ("thumb.jpg",):
        if os.path.exists(os.path.join(rdir, extra)):
            rel.append(extra)
    return sorted(set(rel))


def _rows(reg):
    for row in list(reg.get("tiles", [])) + [{"files": reg.get("features") or {}}]:
        for f in row["files"].values():
            yield f


def verify(reg, rdir):
    bad = []
    for f in _rows(reg):
        p = os.path.join(rdir, f["file"])
        if not os.path.isfile(p):
            bad.append("missing " + f["file"])
        elif f.get("bytes") is not None and os.path.getsize(p) != f["bytes"]:
            bad.append("bytes " + f["file"])
        elif f.get("sha256") and sha256_file(p) != f["sha256"]:
            bad.append("sha256 " + f["file"])
    return bad


def _rename(a, b, tries=5):
    for i in range(tries):
        try:
            os.replace(a, b)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(1.0 + i)


def publish(rid, stage_root, checked_fp, allow_protected=False, log=print):
    src = os.path.join(stage_root, "regions", rid)
    rj = os.path.join(src, "region.json")
    if rid in PROTECTED and not allow_protected:
        raise StepError("%s is protected (hand-built live region); pass --publish-protected" % rid,
                        "Vùng này đang chạy trong game, không đưa đè tự động.")
    if not os.path.isfile(rj):
        raise StepError("no staged region.json: %s" % rj, "Chưa dựng xong vùng, chạy lại để dựng tiếp.")
    if fp_bytes(rj) != checked_fp:
        raise StepError("staged region.json changed since the checks passed", "Dữ liệu vừa đổi, chạy lại để kiểm tra trước khi đưa vào game.")
    reg = json.load(open(rj, encoding="utf-8"))
    if not reg.get("tiles"):
        raise StepError("staged region has no tiles", "Vùng chưa có ô nào, chạy lại để dựng.")
    import roofobs as RO                                 # licence guard: local-only observed roofs never go live
    why = RO.blocked(rid, os.path.join(LIVE, rid), *glob.glob(os.path.join(glob.escape(src), "tiles", "*")))
    if why:
        raise StepError(why, "Vùng này dùng màu mái từ ảnh chỉ được xem trên máy, không đưa vào game.")
    bad = verify(reg, src)
    if bad:
        raise StepError("stage verify failed: %s" % bad[:5], "Dữ liệu dựng bị thiếu, chạy lại để dựng lại.")
    pub = os.path.join(WORK, rid, "publish")
    new, prev, live = os.path.join(pub, "new"), os.path.join(pub, "prev"), os.path.join(LIVE, rid)
    if os.path.splitdrive(os.path.abspath(pub))[0].lower() != os.path.splitdrive(os.path.abspath(LIVE))[0].lower():
        raise StepError("data/work and web/assets are on different drives: swap would not be atomic")
    if os.path.exists(new):
        shutil.rmtree(new)
    rels = file_list(reg, src)
    nbytes = 0
    for r in rels:
        s, d = os.path.join(src, r), os.path.join(new, r)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
        nbytes += os.path.getsize(d)
    bad = verify(reg, new)
    if bad or fp_bytes(os.path.join(new, "region.json")) != checked_fp:
        shutil.rmtree(new, ignore_errors=True)
        raise StepError("copy verify failed: %s" % bad[:5], "Chép dữ liệu bị lỗi, chạy lại.")
    os.makedirs(LIVE, exist_ok=True)
    if os.path.exists(live):
        if os.path.exists(prev):
            shutil.rmtree(prev)
        _rename(live, prev)
        try:
            _rename(new, live)
        except OSError:
            _rename(prev, live)          # put the old region back
            raise StepError("swap failed; old region restored", "Không thay được vùng cũ, đóng game rồi chạy lại.")
    else:
        _rename(new, live)
    log("published %s: %d files, %.1f MB -> %s%s" % (rid, len(rels), nbytes / 1e6, live, " (previous kept in %s)" % prev if os.path.exists(prev) else ""))
    return {"files": len(rels), "bytes": nbytes, "live": live}


def is_published(rid, stage_root):
    a = os.path.join(stage_root, "regions", rid, "region.json")
    b = os.path.join(LIVE, rid, "region.json")
    return os.path.isfile(a) and os.path.isfile(b) and fp_bytes(a) == fp_bytes(b)
