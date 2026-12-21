#!/usr/bin/env python3
"""Hồ Gươm 3D installer. Stdlib only, Python 3.10+, resumable and idempotent.

  python setup/install.py [play|pipeline|data|all] [--check] [--fetch] [--tools-dir DIR]

play      git-lfs files are real, web/assets matches manifest.json
pipeline  Blender portable + BlenderGIS (pinned in setup/tools.lock.json), writes setup/local_paths.json
data      data/raw matches setup/data_manifest.json
--check   report only, change nothing
"""
import argparse, hashlib, json, os, shutil, ssl, subprocess, sys, zipfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP = os.path.join(ROOT, "setup")
LOCK = os.path.join(SETUP, "tools.lock.json")
DATA_MANIFEST = os.path.join(SETUP, "data_manifest.json")
LOCAL_PATHS = os.path.join(SETUP, "local_paths.json")
CHUNK = 32 * 1024 * 1024
LFS_MAGIC = b"version https://git-lfs.github.com/spec/v1"
CTX = ssl.create_default_context()  # Windows cert store; never disable TLS checks

problems = []  # collected by --check and normal runs


def log(msg):
    print(msg, flush=True)


def bad(msg):
    problems.append(msg)
    log("  PROBLEM: " + msg)


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, obj):
    # atomic: a power-off never leaves half a file
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def is_lfs_pointer(path):
    try:
        if os.path.getsize(path) > 1024:
            return False
        with open(path, "rb") as f:
            return f.read(len(LFS_MAGIC)) == LFS_MAGIC
    except OSError:
        return False


# ---------- chunked download (logic of pipeline/fetch_chunked.py) ----------

def _req(url, headers):
    r = urllib.request.Request(url, headers={"User-Agent": "hoguom-setup/1.0", **headers})
    return urllib.request.urlopen(r, context=CTX, timeout=120)


def fetch_chunked(url, dest, expect_size=None):
    """Download in HTTP Range chunks (proxy cuts transfers > ~50 MB). Resumes from dest.part."""
    if os.path.exists(dest + ".done") and os.path.exists(dest):
        log("  already downloaded: " + os.path.basename(dest))
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    total = int(_req(url, {"Range": "bytes=0-0"}).headers["Content-Range"].split("/")[1])
    if expect_size and total != expect_size:
        raise SystemExit(f"size from server {total} != locked {expect_size} for {url}")
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if have > total:  # stale part from another file
        os.remove(part)
        have = 0
    with open(part, "ab") as f:
        while have < total:
            end = min(have + CHUNK, total) - 1
            for attempt in range(5):
                try:
                    r = _req(url, {"Range": f"bytes={have}-{end}"})
                    cr = r.headers.get("Content-Range", "")
                    # a proxy may answer 200 + full body; appending it would corrupt the file
                    if r.status != 206 or not cr.startswith(f"bytes {have}-{end}/"):
                        raise IOError(f"bad range reply: {r.status} {cr!r}")
                    data = r.read()
                    if len(data) != end - have + 1:
                        raise IOError(f"short chunk: {len(data)} != {end - have + 1}")
                    break
                except Exception as e:
                    log(f"  retry {attempt}: {e}")
            else:
                raise SystemExit(f"download failed at byte {have}; run again to resume")
            f.write(data)
            f.flush()
            have += len(data)
            log(f"  {have / 1e6:.0f}/{total / 1e6:.0f} MB")
    if os.path.getsize(part) != total:
        raise SystemExit(f"size mismatch, delete {part} and rerun")
    os.replace(part, dest)
    open(dest + ".done", "w").close()


def fetch_small(url, dest):
    """Plain download for small files (codeload zips may ignore Range), atomic."""
    if os.path.exists(dest + ".done") and os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for attempt in range(5):
        try:
            data = _req(url, {}).read()
            break
        except Exception as e:
            log(f"  retry {attempt}: {e}")
    else:
        raise SystemExit("download failed: " + url)
    with open(dest + ".part", "wb") as f:
        f.write(data)
    os.replace(dest + ".part", dest)
    open(dest + ".done", "w").close()


# ---------- play ----------

def step_play(check):
    log("[play] git-lfs and assets")
    pointers = []
    for base in ("web/assets", "data/raw"):
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            for n in fs:
                p = os.path.join(dp, n)
                if is_lfs_pointer(p):
                    pointers.append(p)
    if pointers:
        log(f"  {len(pointers)} files are still LFS pointers (e.g. {os.path.relpath(pointers[0], ROOT)})")
        if check:
            bad("LFS pointer files present; run: git lfs pull")
        elif not os.path.isdir(os.path.join(ROOT, ".git")):
            bad("LFS pointers but this is not a git clone; clone the repo with git-lfs installed")
        else:
            r = subprocess.run(["git", "lfs", "pull"], cwd=ROOT)
            if r.returncode != 0:
                bad("git lfs pull failed (proxy? LFS quota?) see docs/INSTALL.md")
    else:
        log("  no LFS pointer files")
    man = load_json(os.path.join(ROOT, "web", "assets", "manifest.json"))
    if not man:
        bad("web/assets/manifest.json missing")
        return
    n = 0
    for key, ent in man.get("files", {}).items():
        if not ent:          # optional asset recorded as null (e.g. colliders)
            continue
        p = os.path.join(ROOT, "web", "assets", ent["file"])
        n += 1
        if not os.path.exists(p):
            bad(f"asset missing: {ent['file']}")
        elif os.path.getsize(p) != ent["bytes"]:
            bad(f"asset size differs: {ent['file']} {os.path.getsize(p)} != {ent['bytes']}")
    log(f"  checked {n} manifest files")
    # D18 (manifest v2): tile index of every region + shared materials: existence + bytes (sha256: python pipeline/check_tiles.py)
    nt = 0
    for r in man.get("regions", []):
        rp = os.path.join(ROOT, "web", "assets", r["file"])
        reg = load_json(rp)
        if not reg:
            bad(f"region file missing: {r['file']}")
            continue
        rd = os.path.dirname(rp)
        for ent in [f for t in reg["tiles"] for f in t["files"].values()] + list(reg.get("features", {}).values()):
            nt += 1
            p = os.path.join(rd, ent["file"])
            if not os.path.exists(p):
                bad(f"tile file missing: {r['id']}/{ent['file']}")
            elif os.path.getsize(p) != ent["bytes"]:
                bad(f"tile file size differs: {r['id']}/{ent['file']}")
    mt = (man.get("shared") or {}).get("materials")
    if mt and (not os.path.exists(os.path.join(ROOT, "web", "assets", mt["file"])) or os.path.getsize(os.path.join(ROOT, "web", "assets", mt["file"])) != mt["bytes"]):
        bad("shared materials.glb missing or size differs")
    if man.get("regions"):
        log(f"  checked {nt} region tile files")
    # D22: optional hi-res files for quality max (not in manifest.json); the game falls back to the normal files when absent
    hi = ["env/DaySkyHDRI063B_4K.exr"] + [f"ground_hi/{x}.jpg" for x in ("grass_a", "grass_b", "grass_dry", "dirt", "grass_a_nor")]
    miss = [h for h in hi if not os.path.exists(os.path.join(ROOT, "web", "assets", h))]
    if miss:
        log(f"  note: {len(miss)} optional hi-res files missing (quality max falls back); run: python pipeline/fetch_hires.py")
    else:
        log("  hi-res set for max quality present")
    if not problems:
        log("  OK. Play with: python setup/play.py")


# ---------- pipeline ----------

def tools_dir(args):
    d = args.tools_dir or os.environ.get("HOGUOM_TOOLS") or os.path.join(ROOT, "tools")
    return os.path.abspath(d)


def blender_exe(tdir, lock):
    return os.path.join(tdir, lock["blender"]["dir"], "blender.exe")


def run_blender_expr(exe, expr):
    r = subprocess.run([exe, "-b", "--python-expr", expr], capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


VERIFY_EXPR = (
    "import addon_utils, importlib\n"
    "addon_utils.enable('BlenderGIS', default_set=False, persistent=False)\n"
    "for m in ['BlenderGIS.core.proj.srs','BlenderGIS.core.basemaps','BlenderGIS.operators.io_import_osm','BlenderGIS.core.georaster']:\n"
    "    importlib.import_module(m)\n"
    "print('BGIS_OK')\n"
)

ENABLE_EXPR = (
    "import bpy, addon_utils\n"
    "addon_utils.enable('BlenderGIS', default_set=True, persistent=True)\n"
    "bpy.ops.wm.save_userpref()\n"
    "print('BGIS_ENABLED')\n"
)


def step_pipeline(args):
    log("[pipeline] Blender + BlenderGIS")
    if os.name != "nt":
        bad("Blender portable install is Windows only; install Blender 4.5 LTS yourself and put its path in setup/local_paths.json")
        return
    lock = load_json(LOCK)
    tdir = tools_dir(args)
    exe = blender_exe(tdir, lock)
    log("  tools dir: " + tdir)
    if os.path.exists(exe):
        log("  Blender already installed")
    elif args.check:
        bad("Blender not installed at " + exe)
        return
    else:
        install_blender(tdir, lock)
    bdir = os.path.dirname(exe)
    addon = os.path.join(bdir, "portable", "scripts", "addons", "BlenderGIS")
    if os.path.exists(os.path.join(addon, "__init__.py")):
        log("  BlenderGIS already installed")
        fresh = False
    elif args.check:
        bad("BlenderGIS not installed at " + addon)
        return
    else:
        install_bgis(tdir, lock, bdir, addon)
        fresh = True
    if fresh:
        log("  enabling BlenderGIS")
        code, out = run_blender_expr(exe, ENABLE_EXPR)
        if "BGIS_ENABLED" not in out:
            bad("could not enable BlenderGIS:\n" + out[-800:])
    code, out = run_blender_expr(exe, VERIFY_EXPR)
    if "BGIS_OK" in out:
        log("  BlenderGIS modules import OK")
    else:
        bad("BlenderGIS import check failed:\n" + out[-800:])
        return
    if not args.check:
        save_json(LOCAL_PATHS, {"blender": exe.replace("\\", "/"), "tools_dir": tdir.replace("\\", "/")})
        log("  wrote setup/local_paths.json")


def install_blender(tdir, lock):
    b = lock["blender"]
    dl = os.path.join(tdir, "_download")
    zpath = os.path.join(dl, os.path.basename(b["url"]))
    log("  downloading Blender (about 400 MB, resumable)")
    fetch_chunked(b["url"], zpath, b.get("size"))
    size = os.path.getsize(zpath)
    digest = sha256_file(zpath)
    if b.get("sha256") and b["sha256"] != digest:
        raise SystemExit(f"Blender zip sha256 mismatch ({digest}); delete {zpath}(.done) and rerun")
    if not b.get("sha256") or not b.get("size"):
        b["sha256"], b["size"] = digest, size
        save_json(LOCK, lock)
        log("  recorded sha256 in tools.lock.json")
    stage = os.path.join(tdir, "_extract_blender")
    shutil.rmtree(stage, ignore_errors=True)
    log("  unzipping Blender")
    with zipfile.ZipFile(zpath) as z:
        z.extractall(stage)
    inner = os.path.join(stage, b["dir"])
    if not os.path.isdir(inner):
        raise SystemExit("zip layout unexpected: no " + b["dir"])
    final = os.path.join(tdir, b["dir"])
    shutil.rmtree(final, ignore_errors=True)  # only a half-installed copy can be here
    os.replace(inner, final)
    shutil.rmtree(stage, ignore_errors=True)
    os.remove(zpath)  # keep disk small; the .done marker is removed with it
    if os.path.exists(zpath + ".done"):
        os.remove(zpath + ".done")


def install_bgis(tdir, lock, bdir, addon):
    g = lock["blendergis"]
    zpath = os.path.join(tdir, "_download", f"BlenderGIS-{g['commit'][:10]}.zip")
    log("  downloading BlenderGIS " + g["commit"][:10])
    fetch_small(g["url"].format(commit=g["commit"]), zpath)
    digest = sha256_file(zpath)
    if g.get("sha256") and g["sha256"] != digest:
        raise SystemExit(f"BlenderGIS zip sha256 mismatch ({digest}); delete {zpath}(.done)")
    if not g.get("sha256"):
        g["sha256"] = digest
        save_json(LOCK, lock)
    stage = os.path.join(tdir, "_extract_bgis")
    shutil.rmtree(stage, ignore_errors=True)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(stage)
    inner = [d for d in os.listdir(stage) if os.path.isdir(os.path.join(stage, d))]
    if len(inner) != 1:
        raise SystemExit("BlenderGIS zip layout unexpected")
    os.makedirs(os.path.dirname(addon), exist_ok=True)  # 'portable' folder makes Blender keep config here
    shutil.rmtree(addon, ignore_errors=True)
    os.replace(os.path.join(stage, inner[0]), addon)
    shutil.rmtree(stage, ignore_errors=True)
    with open(os.path.join(addon, ".commit"), "w") as f:
        f.write(g["commit"])
    os.remove(zpath)
    if os.path.exists(zpath + ".done"):
        os.remove(zpath + ".done")


# ---------- data ----------

FETCHERS = [  # (path prefix under data/raw, script, note)
    ("textures/landmarks/tinted/", None, "made by pipeline/landmarks/build_landmarks.py"),
    ("textures/landmarks/", "pipeline/landmarks/fetch_textures.py", ""),
    ("hires/", "pipeline/fetch_hires.py", "optional: only for quality Tối đa"),
    ("textures/", "pipeline/fetch_textures.py", ""),
    ("osm/", "pipeline/fetch_osm.py", ""),
    ("landmarks/", "pipeline/landmarks/fetch_osm.py", ""),
    ("pigeon/", None, "made by pipeline/pigeon/build_pigeon.py"),
]


def fetcher_for(rel):
    for pre, script, note in FETCHERS:
        if rel.startswith(pre):
            return script, note
    return None, "unknown source"


def step_data(args):
    log("[data] data/raw vs setup/data_manifest.json")
    man = load_json(DATA_MANIFEST)
    if not man:
        bad("setup/data_manifest.json missing (run setup/make_data_manifest.py)")
        return
    missing, wrong = [], []
    for rel, ent in man["files"].items():
        p = os.path.join(ROOT, "data", "raw", rel)
        if not os.path.exists(p):
            missing.append(rel)
        elif os.path.getsize(p) != ent["size"] or sha256_file(p) != ent["sha256"]:
            wrong.append(rel)
    log(f"  {len(man['files'])} files in manifest, {len(missing)} missing, {len(wrong)} changed")
    for rel in wrong:
        bad("changed vs manifest (re-run make_data_manifest.py if on purpose): data/raw/" + rel)
    scripts = {}
    for rel in missing:
        s, note = fetcher_for(rel)
        scripts.setdefault((s, note), []).append(rel)
    for (s, note), rels in scripts.items():
        how = s or note
        bad(f"{len(rels)} missing (e.g. {rels[0]}) -> " + (f"python {s}" if s else how))
    if args.fetch and not args.check:
        for (s, note) in scripts:
            if not s:
                continue
            log("  running " + s)
            env = dict(os.environ, PYTHONUTF8="1")
            subprocess.run([sys.executable, os.path.join(ROOT, s)], cwd=ROOT, env=env)
        log("  re-run `install.py data` to verify")
    elif scripts and not args.check:
        log("  add --fetch to run the fetch scripts")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", nargs="?", default="play", choices=["play", "pipeline", "data", "all"])
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    ap.add_argument("--fetch", action="store_true", help="data: run fetch scripts for missing files")
    ap.add_argument("--tools-dir", help="where Blender goes (default <repo>/tools, or env HOGUOM_TOOLS)")
    args = ap.parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or newer is needed")
    if args.step in ("play", "all"):
        step_play(args.check)
    if args.step in ("pipeline", "all"):
        step_pipeline(args)
    if args.step in ("data", "all"):
        step_data(args)
    log("")
    log(f"{len(problems)} problem(s)" if problems else "All good.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
