"""HTTP + on-disk cassette cache for the D29 resolver (stdlib only).

Every response is stored (trimmed) in data/raw/geocode_cache/<source>.json, keyed by a stable request key, so a
second run never hits the network and tests replay offline. Per-host minimum gaps keep us inside the Nominatim policy
(<= 1 req/s) and polite with Wikipedia / Overpass. TLS is always verified (ssl.create_default_context()).
Offline mode (env REGIONSETUP_OFFLINE=1 or set_offline(True)): a cache miss returns status "offline-miss", no request.
"""
import json, os, ssl, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE_DIR = os.path.join(ROOT, "data", "raw", "geocode_cache")
# No personal data in the UA (policy only asks for an identifying application name).
UA = "PhieuDu-regionsetup/0.1 (non-commercial hobby 3D game; on-demand place lookup, cached, <=1 req/s)"
GAPS = {"nominatim.openstreetmap.org": 1.1, "wikipedia.org": 0.5, "overpass": 3.0}

_offline = os.environ.get("REGIONSETUP_OFFLINE", "") not in ("", "0")
_stores = {}
_last = {}
stats = {"hit": 0, "miss": 0, "net": 0}


def set_offline(flag=True):
    global _offline
    _offline = bool(flag)


def is_offline():
    return _offline


def _path(source):
    return os.path.join(CACHE_DIR, source + ".json")


def _store(source):
    if source not in _stores:
        p = _path(source)
        _stores[source] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return _stores[source]


def _save(source):
    os.makedirs(CACHE_DIR, exist_ok=True)
    p = _path(source)
    tmp = p + ".part"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(_store(source), f, ensure_ascii=False, sort_keys=True, indent=0)
        f.write("\n")
    os.replace(tmp, p)  # atomic: a power cut never leaves a half-written cassette


def _wait(host):
    gap = next((g for k, g in GAPS.items() if k in host), 1.0)
    d = gap - (time.time() - _last.get(host, 0.0))
    if d > 0:
        time.sleep(d)
    _last[host] = time.time()


def _http(url, data=None, timeout=40, retries=3):
    ctx = ssl.create_default_context()
    host = urllib.request.urlparse(url).hostname or ""
    hostkey = "overpass" if "overpass" in url or "interpreter" in url else host
    last = None
    for i in range(retries):
        _wait(hostkey)
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                stats["net"] += 1
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 502, 503, 504):
                ra = e.headers.get("Retry-After") if e.headers else None
                time.sleep(float(ra) if ra and ra.isdigit() else 5 * (i + 1))
                continue
            return e.code, e.read()
        except Exception as e:  # network down, timeout
            last = e
            time.sleep(3 * (i + 1))
    return -1, str(last).encode()


def fetch_json(source, key, url, trim=None, data=None, timeout=40):
    """Cached GET/POST returning {"status": int|str, "body": <trimmed json or error text>}.

    `trim(body)` reduces the response before it is cached (keeps cassettes small). Errors (non-200) are NOT cached,
    so a later run retries them; neither is a 200 whose trim returns None; offline misses return {"status": "offline-miss"}.
    """
    st = _store(source)
    if key in st:
        stats["hit"] += 1
        return st[key]
    stats["miss"] += 1
    if _offline:
        return {"status": "offline-miss", "body": None}
    code, raw = _http(url, data=data, timeout=timeout)
    if code != 200:
        return {"status": code, "body": raw.decode("utf-8", "replace")[:200]}
    try:
        body = json.loads(raw.decode("utf-8"))
    except ValueError as e:
        return {"status": "bad-json", "body": str(e)}
    tb = trim(body) if trim else body
    if tb is None:                                   # trim rejected a 200 (e.g. Overpass timeout remark): not cached, caller tries the next mirror
        return {"status": "bad-body", "body": None}
    v = {"status": 200, "body": tb}
    st[key] = v
    _save(source)
    return v
