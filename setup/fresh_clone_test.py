#!/usr/bin/env python3
"""Fresh-clone test: clone this repo (committed state only) into an empty folder with LFS,
then check that a new machine could play it: LFS files real, install.py play check passes,
play.py serves the game and its assets. Optional --selftest runs the in-game selftest (needs Node + Chrome/Edge).

Usage: python setup/fresh_clone_test.py [--dest DIR] [--selftest] [--keep]
"""
import argparse, os, shutil, socket, subprocess, sys, tempfile, time, urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, cwd, **kw):
    print("$", " ".join(cmd), flush=True)
    # utf-8: tool output contains Vietnamese (page title); the Windows default codepage can't decode it
    r = subprocess.run(cmd, cwd=cwd, text=True, encoding="utf-8", errors="replace", capture_output=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(f"FAIL: {' '.join(cmd)} (exit {r.returncode})")
    return r.stdout


def free_port(start=8840):
    for p in range(start, start + 50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    sys.exit("no free port")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    dirty = run(["git", "status", "--porcelain"], REPO)
    if dirty.strip():
        print("note: working tree has uncommitted changes; the test uses the last commit only")
    dest = a.dest or tempfile.mkdtemp(prefix="phieudu-clone-")
    if os.path.exists(os.path.join(dest, ".git")):
        sys.exit(f"dest not empty: {dest}")
    clone = os.path.join(dest, "phieu-du")
    # git 2.45.1 wrongly blocks the git-lfs post-checkout hook during clone (fixed in 2.45.2)
    env = dict(os.environ, GIT_CLONE_PROTECTION_ACTIVE="false")
    run(["git", "clone", "--no-local", REPO, clone], dest, env=env)
    run(["git", "lfs", "pull"], clone)

    # a file snapshotted while another process was writing it can carry NUL bytes: block those
    for sub in ("web", "pipeline", "setup"):
        for root, _, files in os.walk(os.path.join(clone, sub)):
            for fn in files:
                if fn.endswith((".js", ".mjs", ".html", ".json", ".css", ".py", ".sh")):
                    p = os.path.join(root, fn)
                    with open(p, "rb") as f:
                        if b"\x00" in f.read():
                            sys.exit(f"FAIL: NUL bytes in {os.path.relpath(p, clone)} (file was committed mid-write)")
    node = os.environ.get("NODE") or shutil.which("node")
    if node:
        tmpd = tempfile.mkdtemp(prefix="phieudu-jscheck-")
        for fn in sorted(os.listdir(os.path.join(clone, "web", "src"))):
            if fn.endswith(".js"):
                # copy as .mjs: older Node versions treat .js without package.json "type" as CommonJS
                m = os.path.join(tmpd, fn[:-3] + ".mjs")
                shutil.copyfile(os.path.join(clone, "web", "src", fn), m)
                r = subprocess.run([node, "--check", m], capture_output=True, text=True)
                if r.returncode != 0:
                    sys.exit(f"FAIL: syntax error in web/src/{fn}: {r.stderr.strip()[:300]}")
        shutil.rmtree(tmpd, ignore_errors=True)
    else:
        print("JS syntax check skipped: no node (set NODE)")

    # play check (no tools dir needed to play)
    out = run([sys.executable, "-I", "setup/install.py", "play", "--check"], clone)
    print(out.strip().splitlines()[-1] if out.strip() else "")

    port = free_port()
    srv = subprocess.Popen([sys.executable, "-I", "setup/play.py", "--port", str(port), "--no-open"],
                           cwd=clone, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        base = f"http://127.0.0.1:{port}/"
        for _ in range(50):
            try:
                urllib.request.urlopen(base, timeout=2); break
            except Exception:
                time.sleep(0.2)
        import json
        man = json.load(urllib.request.urlopen(base + "assets/manifest.json", timeout=10))
        files = man.get("files", {})
        names = [v["file"] if isinstance(v, dict) else v for v in files.values() if v]
        for n in names:
            r = urllib.request.urlopen(base + "assets/" + n, timeout=30)
            body = r.read(200)
            if body.startswith(b"version https://git-lfs"):
                sys.exit(f"FAIL: {n} is an LFS pointer, not the real file")
            print(f"ok  {n}  {r.headers.get('Content-Length')} bytes")
        if a.selftest:
            node = os.environ.get("NODE") or shutil.which("node") or "node"  # set NODE if node is not on PATH
            out = run([node, "web/tools/shot.mjs", base + "?autostart=1&selftest=1",
                       os.path.join(dest, "selftest.png"), "--selftest"], clone, timeout=600)
            if "selftest:PASS" not in out:
                print(out[-2000:]); sys.exit("FAIL: selftest")
            print("selftest PASS")
    finally:
        srv.terminate()
    print(f"FRESH CLONE OK: {clone}")
    if not a.keep:
        shutil.rmtree(dest, ignore_errors=True)


if __name__ == "__main__":
    main()
