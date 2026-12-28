"""D29 makeregion core: paths, fingerprints, step markers, progress JSON, cancel, subprocess runner, Blender lock.

Markers: data/work/<id>/makeregion/<step>.json = {"step", "fp", "at", "sec", "info"} written atomically AFTER a step succeeds.
A step is done when its marker fp equals the current input fingerprint, or (no marker) when its outputs are present and newer
than its inputs (regions built by hand before this flow, e.g. ha-noi). Progress file contract: README "Hợp đồng tiến độ".
"""
import collections, datetime, glob, hashlib, json, os, subprocess, sys, threading, time

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
WORK = os.path.join(ROOT, "data", "work")
LIVE = os.path.join(ROOT, "web", "assets", "regions")
BLENDER_LOCK = os.path.join(WORK, ".blender.lock")
BELOW_NORMAL = 0x00004000          # Windows BELOW_NORMAL_PRIORITY_CLASS


class Cancelled(Exception):
    pass


class StepError(Exception):
    """A step failed; .vi is the one-sentence Vietnamese 'what to do' shown on the start screen."""
    def __init__(self, msg, vi=None):
        super().__init__(msg)
        self.vi = vi


def state_dir(rid):
    return os.path.join(WORK, rid, "makeregion")


def stage_dir(rid):
    return os.path.join(WORK, rid, "stage")


# ---------------------------------------------------------------- atomic io + fingerprints
def write_json_atomic(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")
    for i in range(5):                 # a reader (web server) may hold the file for a moment on Windows
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.2 * (i + 1))
    os.replace(tmp, path)


def sha256_file(p, n=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(n), b""):
            h.update(b)
    return h.hexdigest()


def fp_files(paths, extra=""):
    """Cheap fingerprint: relative path + size + mtime of each existing file (missing files count as 'missing')."""
    h = hashlib.sha256(extra.encode())
    for p in sorted(set(paths)):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if os.path.isfile(p):
            st = os.stat(p)
            h.update(("%s|%d|%d\n" % (rel, st.st_size, st.st_mtime_ns)).encode())
        else:
            h.update(("%s|missing\n" % rel).encode())
    return h.hexdigest()[:16]


def fp_bytes(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] if os.path.isfile(p) else "missing"


def newest(paths):
    ts = [os.path.getmtime(p) for p in paths if os.path.isfile(p)]
    return max(ts) if ts else 0.0


# ---------------------------------------------------------------- markers
def marker_path(rid, step):
    return os.path.join(state_dir(rid), step + ".json")


def read_marker(rid, step):
    p = marker_path(rid, step)
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_marker(rid, step, fp, sec, info=None):
    write_json_atomic(marker_path(rid, step), {"step": step, "fp": fp, "at": now_iso(), "sec": round(sec, 1), "info": info or {}})


def marker_ok(rid, step, fp):
    m = read_marker(rid, step)
    return bool(m) and m.get("fp") == fp


def now_iso():
    return datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- log + progress
class Progress:
    """Run log (English) + optional progress JSON for the start screen (rewritten atomically after every change and every 5 s)."""

    def __init__(self, steps, path=None, rid=None, log_file=None, quiet=False):
        self.path, self.rid, self.log_file, self.quiet = path, rid, log_file, quiet
        self.steps = [{"id": s, "title_vi": t, "state": "pending", "sec": None} for s, t in steps]
        self.weights = {}
        self.state, self.step, self.msg_vi, self.error_vi, self.eta = "running", None, "", None, None
        self.started, self.t0 = now_iso(), time.time()
        self.sub = 0.0                        # 0..1 inside the current step
        self.tail = collections.deque(maxlen=5)
        self.tiles = {}                       # tile key "x_y" -> wait|download|build|check|done|fail|shared (UI tile map)
        self.waiting = False                  # True while another run holds the Blender lock
        self.summary = None                   # set by the summary step: {sec, mb, tiles, credits, missing_vi}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._hb = None
        if path:
            self._hb = threading.Thread(target=self._beat, daemon=True)
            self._hb.start()

    @property
    def cancel_path(self):
        return (self.path + ".cancel") if self.path else (os.path.join(state_dir(self.rid), "cancel") if self.rid else None)

    def cancelled(self):
        p = self.cancel_path
        return bool(p) and os.path.exists(p)

    def check_cancel(self):
        if self.cancelled():
            raise Cancelled("cancel file found")

    def log(self, *a):
        line = " ".join(str(x) for x in a)
        with self._lock:
            self.tail.append(line)
        if not self.quiet:
            print(line, flush=True)
        if self.log_file:
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            with open(self.log_file, "a", encoding="utf-8", newline="\n") as f:
                f.write("%s %s\n" % (time.strftime("%H:%M:%S"), line))

    def sub_line(self, line):
        with self._lock:
            self.tail.append(line.rstrip()[:200])

    def set(self, step=None, state=None, msg_vi=None, sub=None, sec=None, eta=None):
        with self._lock:
            if step is not None and step != self.step:
                self.step, self.sub = step, 0.0
            if state is not None:
                for s in self.steps:
                    if s["id"] == (step or self.step):
                        s["state"] = state
                        if sec is not None:
                            s["sec"] = round(sec, 1)
            if msg_vi is not None:
                self.msg_vi = msg_vi
            if sub is not None:
                self.sub = max(0.0, min(1.0, sub))
            if eta is not None:
                self.eta = eta
        self.write()

    def set_tiles(self, keys, state, write=True):
        with self._lock:
            for k in keys:
                self.tiles[k] = state
        if write:
            self.write()

    def pct(self):
        tot = sum(self.weights.get(s["id"], 1) for s in self.steps) or 1
        done = sum(self.weights.get(s["id"], 1) for s in self.steps if s["state"] in ("done", "skipped"))
        cur = self.weights.get(self.step, 1) * self.sub if self.state == "running" else 0
        return 100 if self.state == "done" else int(min(99, 100.0 * (done + cur) / tot))

    def doc(self):
        idx = next((i for i, s in enumerate(self.steps) if s["id"] == self.step), 0)
        return {"state": self.state, "step": self.step, "stepIndex": idx, "steps": self.steps, "pct": self.pct(),
                "msg_vi": self.msg_vi, "etaS": None if self.eta is None else int(self.eta), "startedAt": self.started,
                "regionId": self.rid, "error_vi": self.error_vi, "logTail": list(self.tail),
                "waiting": self.waiting, "tiles": [{"k": k, "s": v} for k, v in self.tiles.items()], "summary": self.summary}

    def write(self):
        if not self.path:
            return
        with self._lock:
            d = self.doc()
        try:
            write_json_atomic(self.path, d)
        except OSError:
            pass

    def _beat(self):
        while not self._stop.wait(5.0):
            if self.eta is not None and self.state == "running":
                self.eta = max(0, self.eta - 5)
            self.write()

    def finish(self, state, msg_vi=None, error_vi=None):
        self.state, self.error_vi = state, error_vi
        if msg_vi is not None:
            self.msg_vi = msg_vi
        if state == "done":
            self.eta = 0
        self._stop.set()
        self.write()


# ---------------------------------------------------------------- subprocess runner
def run_cmd(args, log_path, prog, on_line=None, env=None, cancel_grace=0):
    """Run args (cwd = repo root) at below-normal priority, stdout+stderr appended to log_path; feed new log lines to on_line;
    terminate on cancel. Returns the exit code; raises Cancelled after killing the child."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    e = dict(os.environ, **(env or {}))
    e.setdefault("PYTHONIOENCODING", "utf-8")
    kw = {"creationflags": BELOW_NORMAL} if os.name == "nt" else {}
    with open(log_path, "ab") as out:
        out.write(("\n== %s %s\n" % (now_iso(), " ".join(args))).encode("utf-8"))
        out.flush()
        start = out.tell()
        p = subprocess.Popen(args, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, env=e, **kw)
    pos, buf = start, b""
    while True:
        rc = p.poll()
        try:
            with open(log_path, "rb") as f:
                f.seek(pos)
                chunk = f.read()
                pos += len(chunk)
        except OSError:
            chunk = b""
        buf += chunk
        *lines, buf = buf.split(b"\n")
        for ln in lines:
            s = ln.decode("utf-8", "replace").rstrip("\r")
            prog.sub_line(s)
            if on_line:
                on_line(s)
        if rc is not None:
            return rc
        if prog.cancelled():
            p.terminate()
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:
                p.kill()
            raise Cancelled("cancelled during %s" % os.path.basename(args[min(1, len(args) - 1)]))
        time.sleep(1.0)


# ---------------------------------------------------------------- Blender
def find_blender():
    b = os.environ.get("BLENDER")
    if b and os.path.exists(b):
        return b
    pats = [os.path.join(os.path.dirname(ROOT), "tools", "blender", "blender-4.5*", "blender.exe"),
            os.path.join(os.path.dirname(ROOT), "tools", "blender", "blender-4.5*", "blender")]
    hits = sorted(h for p in pats for h in glob.glob(p))
    return hits[-1] if hits else None


class BlenderLock:
    """mkdir-based machine lock shared with every agent (data/work/.blender.lock). Waits, checking once a minute."""

    def __init__(self, prog, wait_min=180):
        self.prog, self.wait_min, self.held = prog, wait_min, False

    def __enter__(self):
        t0 = time.time()
        first = True
        while True:
            try:
                os.mkdir(BLENDER_LOCK)
                with open(os.path.join(BLENDER_LOCK, "owner.txt"), "w", encoding="utf-8") as f:
                    f.write("makeregion pid %d %s\n" % (os.getpid(), now_iso()))
                self.held = True
                if not first:
                    self.prog.waiting = False
                    self.prog.set(msg_vi="")
                return self
            except FileExistsError:
                if first:
                    self.prog.log("blender lock busy (%s); waiting" % BLENDER_LOCK)
                    self.prog.waiting = True
                    self.prog.set(msg_vi="Đang chờ máy rảnh")
                    first = False
                if time.time() - t0 > self.wait_min * 60:
                    raise StepError("blender lock still busy after %d min" % self.wait_min,
                                    "Máy đang bận dựng vùng khác, thử lại sau.")
                for _ in range(60):
                    self.prog.check_cancel()
                    time.sleep(1.0)

    def __exit__(self, *exc):
        if self.held:
            try:
                os.remove(os.path.join(BLENDER_LOCK, "owner.txt"))
            except OSError:
                pass
            try:
                os.rmdir(BLENDER_LOCK)
            except OSError:
                pass
            self.held = False
        return False
