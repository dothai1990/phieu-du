#!/usr/bin/env python3
"""Local-only region API for the "Bạn muốn đến đâu?" start screen and the "Các vùng đã dựng" page (D29). Shared by setup/play.py
(in-process) and web/serve.mjs (one `python setup/regionapi.py api` call per request, envelope on stdin). Job state lives in files
under data/work/jobs/, so it survives a server restart and both servers see the same job.

Endpoints: GET /api/regions, POST /api/resolve {q}, POST /api/estimate {lat, lon, name, sizeKm}, POST /api/build {...} -> {jobId},
GET /api/build (current job + progress), POST /api/build/cancel, GET /api/manage (every region + stale parts + job),
POST /api/rebuild {id, confirmHome}, POST /api/delete {id, confirmHome}.
Body field `fake: true` (UI ?fakebuild=1) = canned data and a simulated job (`--fake-job`), so the UI can be tested without the
real CLI (python -m pipeline.makeregion). `fakeFail: true` makes the simulated job stop at the poi step like an Overpass outage.
A real job runs as `regionapi.py --run-job <job.json>` (detached, below-normal priority): it starts the CLI, waits and writes the
CLI exit code (0 ok, 1 error, 2 not found, 3 ambiguous, 4 cancelled, 5 needs --yes) to <job>.exit, which the job view maps.
Usage: python setup/regionapi.py api  < {"method","path","headers","body","port"}   ->  {"status", "body"}
"""
import json, math, os, re, subprocess, sys, time, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
ASSETS = os.path.join(WEB, "assets")
JOBS = os.path.join(ROOT, "data", "work", "jobs")
CURRENT = os.path.join(JOBS, "current.json")
START_LOCK = os.path.join(JOBS, ".start.lock")
CLI = [sys.executable, "-m", "pipeline.makeregion"]
SHORT_TIMEOUT = 150  # resolve/estimate may wait on rate-limited geocoders
MAX_BODY = 8192
SIZES = (0.2, 3.0)   # allowed --size-km range (0.2 km = one 200 m tile)
LOCK_WAIT_MIN = 720  # a job from the UI waits up to 12 h for the Blender lock ("Đang chờ máy rảnh")
THREAD_ENV = {k: "5" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}  # user rule: <= 5 threads
BELOW_NORMAL, DETACHED, NEW_GROUP, NO_WINDOW = 0x00004000, 0x00000008, 0x00000200, 0x08000000
RID_RE = r"[a-z0-9][a-z0-9-]{0,39}"

ERR_CONN = "Chưa kết nối được, thử lại sau."
EXIT_VI = {1: "Chưa dựng xong, bấm Thử lại để dựng tiếp.", 2: "Không tìm thấy nơi này, thử gõ tên khác.",
           3: "Có nhiều nơi trùng tên, chọn lại một nơi.", 5: "Chưa dựng được, bấm Thử lại."}
ERR_STOPPED = "Việc dựng bị dừng giữa chừng, bấm Thử lại để dựng tiếp."


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


# ---------- small utils ----------
def _write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _clean_text(v, n):
    if not isinstance(v, str):
        return ""
    v = re.sub(r"[\x00-\x1f\x7f]", " ", v).strip()
    return v[:n]


def _num(v, lo, hi):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and lo <= x <= hi else None


def _rid(v):
    return v if isinstance(v, str) and re.fullmatch(RID_RE, v) else None


def pid_alive(pid):
    if not pid:
        return False
    if os.name == "nt":  # os.kill(pid, 0) would TerminateProcess on Windows
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def _env():
    return dict(os.environ, PYTHONIOENCODING="utf-8", **THREAD_ENV)


def _spawn_detached(args, log_path):
    """Long job: below-normal priority, no shell, survives the short-lived parent (serve.mjs spawns one helper per request)."""
    log = open(log_path, "ab")
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=_env(), close_fds=True)
    if os.name == "nt":
        kw["creationflags"] = BELOW_NORMAL | DETACHED | NEW_GROUP
    else:
        kw["start_new_session"] = True
        kw["preexec_fn"] = lambda: os.nice(10)
    try:
        return subprocess.Popen(args, **kw).pid
    finally:
        log.close()


def _run_cli(args, timeout=SHORT_TIMEOUT):
    """-> (exit code, parsed JSON or None)."""
    kw = {"creationflags": BELOW_NORMAL | NO_WINDOW} if os.name == "nt" else {}
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=timeout, env=_env(), stdin=subprocess.DEVNULL, **kw)
    except (OSError, subprocess.TimeoutExpired):
        raise ApiError(502, ERR_CONN)
    out = p.stdout.decode("utf-8", "replace").strip()
    try:  # tolerate log lines before the JSON block
        return p.returncode, (json.loads(out[out.index("{"):]) if "{" in out else None)
    except ValueError:
        sys.stderr.write(p.stderr.decode("utf-8", "replace")[-2000:])
        return p.returncode, None


def _run_json(args):
    code, res = _run_cli(args)
    if not isinstance(res, dict):
        raise ApiError(502, ERR_CONN)
    return res


def _tail_lines(path, n=15):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 6000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    return [ln[:200] for ln in lines if ln.strip()][-n:]


# ---------- regions ----------
def list_regions():
    man = _read_json(os.path.join(ASSETS, "manifest.json")) or {}
    out = []
    for r in man.get("regions") or []:
        rid = r.get("id")
        if not isinstance(rid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", rid):
            continue
        thumb = r.get("thumb") or (f"regions/{rid}/thumb.jpg" if os.path.isfile(os.path.join(ASSETS, "regions", rid, "thumb.jpg")) else None)
        reg = _read_json(os.path.join(ASSETS, r.get("file") or f"regions/{rid}/region.json")) or {}
        org = reg.get("origin") or {}
        # same origin = same coordinate frame (regions of one city: the UI groups them, later the player flies between them)
        frame = f"{org.get('lat')},{org.get('lon')}" if org.get("lat") is not None else None
        out.append({"id": rid, "name": r.get("name") or rid, "tiles": r.get("tiles"), "bytes": r.get("regionBytes"), "thumb": thumb,
                    "city": r.get("city") or reg.get("city"), "frame": r.get("frame") or reg.get("frame") or frame})
    return {"regions": out, "defaultRegion": man.get("defaultRegion"), "canBuild": True}


def manage_view():
    code, res = _run_cli(CLI + ["--regions-json"], timeout=120)
    if not isinstance(res, dict):
        raise ApiError(502, ERR_CONN)
    playable = {r["id"] for r in list_regions()["regions"]}
    rows = []
    for r in res.get("regions") or []:
        if r.get("broken"):
            continue
        r["playable"] = r["id"] in playable
        r.pop("error", None)
        rows.append(r)
    return {"regions": rows, **_job_view(_read_json(CURRENT))}


# ---------- fake data (UI ?fakebuild=1) ----------
def _fake_resolve(q):
    key = re.sub(r"\s+", " ", q.lower())
    if any(w in key for w in ("guom", "gươm", "hoan kiem", "hoàn kiếm")):
        return {"query": q, "ambiguous": False, "candidates": [
            {"label": "Hồ Gươm, Hà Nội", "lat": 21.0288, "lon": 105.8525, "country_code": "vn", "confidence": 0.95, "existing_region_id": "ha-noi"}]}
    if "khong" in key or "zzz" in key:
        return {"query": q, "ambiguous": False, "candidates": []}
    return {"query": q, "ambiguous": True, "candidates": [
        {"label": "Hồ Xuân Hương, Đà Lạt", "lat": 11.9404, "lon": 108.4419, "country_code": "vn", "confidence": 0.61, "existing_region_id": None},
        {"label": "Chợ Đà Lạt, Lâm Đồng", "lat": 11.9431, "lon": 108.4370, "country_code": "vn", "confidence": 0.58, "existing_region_id": None},
        {"label": "Quảng trường Lâm Viên, Đà Lạt", "lat": 11.9367, "lon": 108.4453, "country_code": "vn", "confidence": 0.40, "existing_region_id": None}]}


def _fake_estimate(size):
    n = max(1, round(size / 0.2))
    tiles = n * n
    return {"regionId": "da-lat", "exists": False, "joinsRegion": None, "sharedTiles": 0, "tiles": tiles, "tilesToBuild": tiles,
            "estMinutes": round(tiles * 2.6, 1), "estMB": round(tiles * 0.85, 1), "downloadMB": 2 * tiles,
            "sources": {"osm": "yes", "google_heights": "yes", "gba": "yes", "overture": "no"}}


FAKE_STEPS = [("resolve", "Tìm vị trí"), ("config", "Lập vùng"), ("coverage", "Xem nguồn dữ liệu"), ("osm", "Tải bản đồ"),
              ("heights", "Lấy chiều cao nhà"), ("poi", "Lấy cửa hàng"), ("build", "Dựng ô"), ("checks", "Kiểm tra"),
              ("publish", "Đưa vào game"), ("manifest", "Cập nhật danh sách vùng"), ("summary", "Xong")]


def fake_job(progress_path, fail=False):
    """Same JSON as the real CLI: steps, per-tile map, a short wait for the machine, summary at the end."""
    step_s = float(os.environ.get("FAKE_STEP_S", "4"))
    t0 = time.time()
    steps = [{"id": i, "title_vi": t, "state": "pending", "sec": None} for i, t in FAKE_STEPS]
    keys = ["%d_%d" % (x, y) for y in range(-2, 2) for x in range(-2, 2)]
    tiles = {k: ("shared" if k in ("-2_-2", "-1_-2") else "wait") for k in keys}
    own = [k for k in keys if tiles[k] != "shared"]
    total = step_s * (len(steps) + len(own) / 2)
    tail = []

    def put(state, k, frac, msg, waiting=False, **extra):
        el = time.time() - t0
        pct = 100 if state == "done" else min(99, int(100 * (k + frac) / len(steps)))
        doc = {"state": state, "step": steps[k]["id"], "stepIndex": k, "steps": steps, "pct": pct, "msg_vi": msg,
               "etaS": max(0, round(total - el)), "startedAt": t0, "regionId": None, "error_vi": None, "logTail": tail[-5:],
               "waiting": waiting, "tiles": [{"k": a, "s": b} for a, b in tiles.items()], "summary": None}
        doc.update(extra)
        _write_json(progress_path, doc)

    def cancelled(k):
        if os.path.exists(progress_path + ".cancel"):
            steps[k]["state"] = "pending"
            put("cancelled", k, 0, "Đã dừng, chạy lại sẽ làm tiếp")
            os.remove(progress_path + ".cancel")
            return True
        return False

    for k, s in enumerate(steps):
        s["state"] = "running"
        tail.append("run  %s" % s["id"])
        ts = time.time()
        if s["id"] == "poi" and fail:
            time.sleep(step_s)
            s["state"] = "error"
            tail.append("overpass fail https://overpass-api.de/api/interpreter HTTP Error 502: Bad Gateway")
            put("error", k, 0, "Có lỗi", error_vi="Máy chủ bản đồ đang bận, chờ vài phút rồi bấm Thử lại.")
            return
        if s["id"] == "osm":
            for t in own:
                tiles[t] = "download"
        if s["id"] == "build":
            ws = time.time()
            while time.time() - ws < step_s:  # another run holds the Blender lock
                if cancelled(k):
                    return
                put("running", k, 0, "Đang chờ máy rảnh", waiting=True)
                time.sleep(0.5)
            for i, t in enumerate(own):
                tiles[t] = "build"
                te = time.time()
                while time.time() - te < step_s / 2:
                    if cancelled(k):
                        return
                    put("running", k, i / len(own), "Dựng ô %d/%d" % (i + 1, len(own)))
                    time.sleep(0.5)
                tiles[t] = "done"
                tail.append("tile %s DONE in %ds" % (t, step_s / 2))
        else:
            while time.time() - ts < step_s:
                if cancelled(k):
                    return
                if s["id"] == "checks":
                    for t in own:
                        tiles[t] = "check"
                put("running", k, (time.time() - ts) / step_s, s["title_vi"])
                time.sleep(0.5)
        if s["id"] == "osm":
            for t in own:
                tiles[t] = "wait"
        if s["id"] == "checks":
            for t in own:
                tiles[t] = "done"
        s["state"], s["sec"] = "done", round(time.time() - ts, 1)
    put("done", len(steps) - 1, 1, "Xong", regionId="ha-noi", etaS=0,
        summary={"sec": round(time.time() - t0), "mb": 11.6, "tiles": len(own), "shared": 2,
                 "credits": ["© OpenStreetMap contributors (ODbL)", "Google Open Buildings 2.5D (CC BY 4.0)"],
                 "missing_vi": ["Công trình nổi bật", "Mặt nước"]})


# ---------- job ----------
def run_job(job_path):
    """Detached runner: start the CLI, wait, record its exit code next to the progress file."""
    job = _read_json(job_path) or {}
    kw = {"creationflags": BELOW_NORMAL | NO_WINDOW} if os.name == "nt" else {}
    try:
        code = subprocess.call(job["args"], cwd=ROOT, stdin=subprocess.DEVNULL, env=_env(), **kw)
    except OSError:
        code = 1
    with open(job["progress"] + ".exit", "w", encoding="utf-8") as f:
        f.write(str(code))


def _exit_code(cur):
    try:
        with open(cur["progress"] + ".exit", encoding="utf-8") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _job_view(cur):
    if not cur:
        return {"job": None}
    prog = _read_json(cur["progress"]) or {"steps": [], "pct": 0, "msg_vi": "Đang bắt đầu"}
    state = prog.get("state") or "running"
    if state == "running" and not pid_alive(cur.get("pid")):  # finished without a final write, crashed, or the machine went off
        code = _exit_code(cur)
        if code == 0:
            state = "done"
        elif code == 4 or os.path.exists(cur["progress"] + ".cancel"):
            state = "cancelled"
        else:
            state, prog["error_vi"] = "error", prog.get("error_vi") or EXIT_VI.get(code, ERR_STOPPED)
    if state == "error" and not prog.get("error_vi"):
        prog["error_vi"] = EXIT_VI[1]
    prog["state"] = state
    prog["logLines"] = _tail_lines(cur["log"])
    return {"job": {"jobId": cur["jobId"], "name": cur.get("name"), "request": cur.get("request"), "fake": cur.get("fake", False),
                    "startedAt": cur.get("startedAt"), "running": state == "running", "progress": prog}}


def _start_job(args_fn, name, req, fake):
    os.makedirs(JOBS, exist_ok=True)
    try:
        os.mkdir(START_LOCK)  # two clicks at once must not start two jobs
    except FileExistsError:
        if time.time() - os.path.getmtime(START_LOCK) < 30:
            raise ApiError(409, "Đang dựng một vùng khác, đợi xong rồi thử lại.")
    try:
        view = _job_view(_read_json(CURRENT))
        if view["job"] and view["job"]["running"]:
            raise ApiError(409, "Đang dựng một vùng khác, đợi xong rồi thử lại.")
        job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        prog = os.path.join(JOBS, job_id + ".json")
        log = os.path.join(JOBS, job_id + ".log")
        if fake:
            runner = [sys.executable, os.path.abspath(__file__), "--fake-job", prog] + (["fail"] if req.get("fakeFail") else [])
        else:
            job_file = os.path.join(JOBS, job_id + ".job.json")
            _write_json(job_file, {"args": args_fn(prog), "progress": prog})
            runner = [sys.executable, os.path.abspath(__file__), "--run-job", job_file]
        pid = _spawn_detached(runner, log)
        _write_json(CURRENT, {"jobId": job_id, "pid": pid, "progress": prog, "log": log, "name": name, "request": req,
                              "fake": fake, "startedAt": time.time()})
        return {"jobId": job_id}
    finally:
        try:
            os.rmdir(START_LOCK)
        except OSError:
            pass


def start_build(body):
    lat, lon = _num(body.get("lat"), -85, 85), _num(body.get("lon"), -180, 180)
    name = _clean_text(body.get("name"), 80)
    if lat is None or lon is None or not name:
        raise ApiError(400, "Chọn lại nơi muốn dựng.")
    size = body.get("sizeKm")
    size = None if size in (None, "") else _num(size, *SIZES)
    rid = _rid(body.get("id"))
    home = bool(body.get("confirmHome"))
    fake = bool(body.get("fake"))

    def args(prog):  # "=" form: a value starting with "-" stays a value
        a = CLI + ["--yes", f"--pick-lat={lat!r}", f"--pick-lon={lon!r}", "--name=" + name, "--progress-json=" + prog,
                   f"--lock-wait={LOCK_WAIT_MIN}"]
        if rid:
            a += ["--id=" + rid]
        if size:
            a += [f"--size-km={size!r}"]
        if home:
            a += ["--publish-protected"]
        return a
    req = {"lat": lat, "lon": lon, "name": name, "sizeKm": size, "id": rid, "fake": fake, "confirmHome": home,
           "fakeFail": bool(body.get("fakeFail"))}
    return _start_job(args, name, req, fake)


def rebuild(body):
    rid = _rid(body.get("id"))
    row = next((r for r in manage_view()["regions"] if r["id"] == rid), None) if rid else None
    if not row:
        raise ApiError(404, "Không thấy vùng này, tải lại trang.")
    if row["home"] and not body.get("confirmHome"):
        raise ApiError(400, "Cần xác nhận thêm một lần để dựng lại vùng này.")
    return start_build({"lat": row["lat"], "lon": row["lon"], "name": row["name"], "id": rid, "confirmHome": row["home"],
                        "fake": body.get("fake")})


def delete_region(body):
    rid = _rid(body.get("id"))
    if not rid:
        raise ApiError(400, "Chọn lại vùng muốn xóa.")
    view = _job_view(_read_json(CURRENT))
    if view["job"] and view["job"]["running"]:
        raise ApiError(409, "Đang dựng, đợi xong rồi xóa.")
    if body.get("fake"):
        return {"ok": True}
    args = CLI + ["--delete-region=" + rid] + (["--confirm-home"] if body.get("confirmHome") else [])
    code, res = _run_cli(args, timeout=300)
    if code != 0:
        raise ApiError(400, (res or {}).get("error_vi") or "Chưa xóa được, thử lại.")
    return {"ok": True}


def cancel_build():
    cur = _read_json(CURRENT)
    if not cur:
        return {"ok": True}
    with open(cur["progress"] + ".cancel", "w", encoding="utf-8") as f:
        f.write("cancel\n")
    return {"ok": True}


# ---------- request handling ----------
def _local(headers, port):
    ok_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if (headers.get("host") or "").lower() not in ok_hosts:
        return False
    origin = (headers.get("origin") or "").lower()
    return not origin or origin in {"http://" + h for h in ok_hosts}


def _resolve(data):
    q = _clean_text(data.get("q"), 120)
    if not q:
        raise ApiError(400, "Gõ tên nơi muốn đến.")
    res = _fake_resolve(q) if data.get("fake") else _run_json(CLI + ["--resolve-json=" + q])
    have = {r["id"] for r in list_regions()["regions"]}
    for c in res.get("candidates") or []:  # a config the manifest does not list yet = a build that stopped half way
        rid = c.get("existing_region_id")
        if rid and rid not in have:
            c["existing_region_id"], c["resume_region_id"] = None, rid
    return res


def _estimate(data):
    lat, lon = _num(data.get("lat"), -85, 85), _num(data.get("lon"), -180, 180)
    name = _clean_text(data.get("name"), 80)
    size = data.get("sizeKm")
    size = None if size in (None, "") else _num(size, *SIZES)
    if lat is None or lon is None or not name:
        raise ApiError(400, "Chọn lại nơi muốn dựng.")
    if data.get("fake"):
        return _fake_estimate(size or 0.4)
    args = CLI + ["--estimate-json", f"--pick-lat={lat!r}", f"--pick-lon={lon!r}", "--name=" + name]
    if size:
        args += [f"--size-km={size!r}"]
    return _run_json(args)


def handle(method, path, headers, body, port):
    """-> (status, dict). headers: lower-case keys. body: bytes."""
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    if not _local(headers, port):
        return 403, {"error_vi": "Chỉ dùng được trên máy này."}
    path = path.split("?", 1)[0].rstrip("/")
    data = {}
    if method == "POST":
        if "application/json" not in (headers.get("content-type") or ""):  # blocks cross-site simple form posts
            return 415, {"error_vi": ERR_CONN}
        if len(body or b"") > MAX_BODY:
            return 413, {"error_vi": ERR_CONN}
        try:
            data = json.loads((body or b"{}").decode("utf-8")) or {}
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            return 400, {"error_vi": ERR_CONN}
    routes = {("GET", "/api/regions"): lambda: list_regions(), ("POST", "/api/resolve"): lambda: _resolve(data),
              ("POST", "/api/estimate"): lambda: _estimate(data), ("GET", "/api/build"): lambda: _job_view(_read_json(CURRENT)),
              ("POST", "/api/build"): lambda: start_build(data), ("POST", "/api/build/cancel"): cancel_build,
              ("GET", "/api/manage"): manage_view, ("POST", "/api/rebuild"): lambda: rebuild(data),
              ("POST", "/api/delete"): lambda: delete_region(data)}
    fn = routes.get((method, path))
    if not fn:
        return 404, {"error_vi": ERR_CONN}
    try:
        return 200, fn()
    except ApiError as e:
        return e.status, {"error_vi": e.msg}


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--fake-job":
        fake_job(sys.argv[2], fail=len(sys.argv) > 3 and sys.argv[3] == "fail")
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--run-job":
        run_job(sys.argv[2])
        return
    if len(sys.argv) >= 2 and sys.argv[1] == "api":
        env = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        status, obj = handle(env.get("method", "GET"), env.get("path", "/"), env.get("headers") or {},
                             (env.get("body") or "").encode("utf-8"), env.get("port"))
        sys.stdout.buffer.write(json.dumps({"status": status, "body": obj}, ensure_ascii=False).encode("utf-8"))
        return
    print(__doc__)


if __name__ == "__main__":
    main()
