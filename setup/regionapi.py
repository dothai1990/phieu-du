#!/usr/bin/env python3
"""Local-only region API for the "Đi đâu?" start screen (D29). Shared by setup/play.py (in-process) and web/serve.mjs (one
`python setup/regionapi.py api` call per request, envelope on stdin). Job state lives in files under data/work/jobs/, so it
survives a server restart and both servers see the same job.

Endpoints: GET /api/regions, POST /api/resolve {q}, POST /api/estimate {lat, lon, name, sizeKm}, POST /api/build {...} -> {jobId},
GET /api/build (current job + progress), POST /api/build/cancel. Body field `fake: true` (UI ?fakebuild=1) = canned data and a
simulated job (`--fake-job`), so the UI can be tested without the real CLI (python -m pipeline.makeregion).
Usage: python setup/regionapi.py api  < {"method","path","headers","body","port"}   ->  {"status", "body"}
       python setup/regionapi.py --fake-job <progress.json>
"""
import json, math, os, re, subprocess, sys, time, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
ASSETS = os.path.join(WEB, "assets")
JOBS = os.path.join(ROOT, "data", "work", "jobs")
CURRENT = os.path.join(JOBS, "current.json")
CLI = [sys.executable, "-m", "pipeline.makeregion"]
SHORT_TIMEOUT = 150  # resolve/estimate may wait on rate-limited geocoders
MAX_BODY = 8192
SIZES = (0.5, 5.0)  # allowed --size-km range
THREAD_ENV = {k: "5" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}  # user rule: <= 5 threads

ERR_CONN = "Chưa dựng được lúc này. Bạn thử lại sau nhé."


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


def _spawn_detached(args, log_path):
    """Long job: below-normal priority, no shell, survives the short-lived parent (serve.mjs spawns one helper per request)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **THREAD_ENV)
    log = open(log_path, "ab")
    kw = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env, close_fds=True)
    if os.name == "nt":
        kw["creationflags"] = 0x00004000 | 0x00000008 | 0x00000200  # BELOW_NORMAL_PRIORITY_CLASS | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
        kw["preexec_fn"] = lambda: os.nice(10)
    try:
        return subprocess.Popen(args, **kw).pid
    finally:
        log.close()


def _run_json(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **THREAD_ENV)
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=SHORT_TIMEOUT, env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        raise ApiError(502, ERR_CONN)
    out = p.stdout.decode("utf-8", "replace").strip()
    try:  # the JSON is the last non-empty line block; tolerate log lines before it
        return json.loads(out[out.index("{"):]) if "{" in out else None
    except ValueError:
        sys.stderr.write(p.stderr.decode("utf-8", "replace")[-2000:])
        raise ApiError(502, ERR_CONN)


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
    tiles = int(round((size * 1000 / 200) ** 2))
    return {"tiles": tiles, "estMinutes": max(3, round(tiles * 0.35)), "estMB": round(tiles * 0.85),
            "sources": {"osm": True, "google_heights": True, "gba": True, "overture": False}}


FAKE_STEPS = [("fetch", "Lấy bản đồ"), ("heights", "Lấy chiều cao nhà"), ("buildings", "Dựng nhà"),
              ("trees", "Trồng cây"), ("tiles", "Cắt ô"), ("manifest", "Ghi danh sách")]


def fake_job(progress_path):
    step_s = float(os.environ.get("FAKE_STEP_S", "6"))
    t0 = time.time()
    steps = [{"id": i, "title_vi": t, "state": "pending", "sec": None} for i, t in FAKE_STEPS]
    total = step_s * len(steps)

    def put(state, k, frac, msg, **extra):
        el = time.time() - t0
        pct = min(100.0, round(100 * (k + frac) / len(steps), 1))
        _write_json(progress_path, dict({"state": state, "step": steps[min(k, len(steps) - 1)]["id"], "stepIndex": min(k, len(steps) - 1),
                                         "steps": steps, "pct": pct, "msg_vi": msg, "etaS": max(0, round(total - el)),
                                         "startedAt": t0, "regionId": None, "error_vi": None, "logTail": []}, **extra))

    for k, s in enumerate(steps):
        s["state"] = "running"
        ts = time.time()
        while time.time() - ts < step_s:
            if os.path.exists(progress_path + ".cancel"):
                s["state"] = "cancelled"
                put("cancelled", k, 0, "Đã hủy")
                return
            put("running", k, (time.time() - ts) / step_s, s["title_vi"] + "…")
            time.sleep(0.5)
        s["state"], s["sec"] = "done", round(time.time() - ts, 1)
    put("done", len(steps) - 1, 1, "Đã dựng xong", regionId="ha-noi", etaS=0)


# ---------- job ----------
def _job_view(cur):
    if not cur:
        return {"job": None}
    prog = _read_json(cur["progress"]) or {}
    state = prog.get("state") or "running"
    alive = pid_alive(cur.get("pid"))
    if state == "running" and not alive:  # killed, crashed or the machine went off mid-run
        if os.path.exists(cur["progress"] + ".cancel"):
            state, prog["msg_vi"] = "cancelled", "Đã hủy"
        else:
            state, prog["error_vi"] = "error", prog.get("error_vi") or "Việc dựng bị dừng giữa chừng. Bạn bấm Thử lại để dựng tiếp."
    prog["state"] = state
    if state == "error" and not prog.get("logTail"):
        try:
            with open(cur["log"], encoding="utf-8", errors="replace") as f:
                prog["logTail"] = f.read()[-3000:].splitlines()[-20:]
        except OSError:
            pass
    return {"job": {"jobId": cur["jobId"], "name": cur.get("name"), "request": cur.get("request"), "fake": cur.get("fake", False),
                    "startedAt": cur.get("startedAt"), "running": state == "running", "progress": prog}}


def start_build(body):
    lat, lon = _num(body.get("lat"), -85, 85), _num(body.get("lon"), -180, 180)
    name = _clean_text(body.get("name"), 80)
    if lat is None or lon is None or not name:
        raise ApiError(400, "Bạn chọn lại nơi muốn dựng nhé.")
    size = body.get("sizeKm")
    size = None if size in (None, "") else _num(size, *SIZES)
    rid = body.get("id")
    if rid is not None and not (isinstance(rid, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", rid)):
        rid = None
    fake = bool(body.get("fake"))
    os.makedirs(JOBS, exist_ok=True)
    view = _job_view(_read_json(CURRENT))
    if view["job"] and view["job"]["running"]:
        raise ApiError(409, "Đang dựng một nơi khác. Bạn đợi xong rồi thử lại nhé.")
    job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    prog = os.path.join(JOBS, job_id + ".json")
    log = os.path.join(JOBS, job_id + ".log")
    if fake:
        args = [sys.executable, os.path.abspath(__file__), "--fake-job", prog]
    else:
        if not os.path.isdir(os.path.join(ROOT, "pipeline", "makeregion")) and not os.path.isfile(os.path.join(ROOT, "pipeline", "makeregion.py")):
            raise ApiError(503, ERR_CONN)
        args = CLI + ["--yes", f"--pick-lat={lat!r}", f"--pick-lon={lon!r}", "--name=" + name, "--progress-json=" + prog]  # "=" form: a value starting with "-" stays a value
        if rid:
            args += ["--id=" + rid]
        if size:
            args += [f"--size-km={size!r}"]
    req = {"lat": lat, "lon": lon, "name": name, "sizeKm": size, "id": rid, "fake": fake}
    pid = _spawn_detached(args, log)
    _write_json(CURRENT, {"jobId": job_id, "pid": pid, "progress": prog, "log": log, "name": name, "request": req,
                          "fake": fake, "startedAt": time.time()})
    return {"jobId": job_id}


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
    try:
        if method == "GET" and path == "/api/regions":
            return 200, list_regions()
        if method == "POST" and path == "/api/resolve":
            q = _clean_text(data.get("q"), 120)
            if not q:
                return 400, {"error_vi": "Bạn gõ tên nơi muốn đến nhé."}
            res = _fake_resolve(q) if data.get("fake") else _run_json(CLI + ["--resolve-json=" + q])
            if not isinstance(res, dict):
                raise ApiError(502, ERR_CONN)
            have = {r["id"] for r in list_regions()["regions"]}
            for c in res.get("candidates") or []:  # an id the manifest does not list (yet) is not a built region
                if c.get("existing_region_id") not in have:
                    c["existing_region_id"] = None
            return 200, res
        if method == "POST" and path == "/api/estimate":
            lat, lon = _num(data.get("lat"), -85, 85), _num(data.get("lon"), -180, 180)
            name = _clean_text(data.get("name"), 80)
            size = data.get("sizeKm")
            size = None if size in (None, "") else _num(size, *SIZES)
            if lat is None or lon is None or not name:
                return 400, {"error_vi": "Bạn chọn lại nơi muốn dựng nhé."}
            if data.get("fake"):
                return 200, _fake_estimate(size or 2.0)
            args = CLI + ["--estimate-json", f"--pick-lat={lat!r}", f"--pick-lon={lon!r}", "--name=" + name]
            if size:
                args += [f"--size-km={size!r}"]
            res = _run_json(args)
            if not isinstance(res, dict):
                raise ApiError(502, ERR_CONN)
            return 200, res
        if path == "/api/build" and method == "GET":
            return 200, _job_view(_read_json(CURRENT))
        if path == "/api/build" and method == "POST":
            return 200, start_build(data)
        if path == "/api/build/cancel" and method == "POST":
            return 200, cancel_build()
    except ApiError as e:
        return e.status, {"error_vi": e.msg}
    return 404, {"error_vi": ERR_CONN}


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--fake-job":
        fake_job(sys.argv[2])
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
