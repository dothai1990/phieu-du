#!/usr/bin/env python3
"""Write setup/data_manifest.json (sha256 + size per file) from the current data/raw."""
import hashlib, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
SKIP_EXT = (".blend", ".blend1", ".part", ".log", ".done", ".tmp")  # local junk / markers


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


files = {}
for dp, _, fs in os.walk(RAW):
    for n in sorted(fs):
        if n.endswith(SKIP_EXT):
            continue
        p = os.path.join(dp, n)
        rel = os.path.relpath(p, RAW).replace("\\", "/")
        files[rel] = {"size": os.path.getsize(p), "sha256": sha256(p)}
out = {"version": 1, "files": dict(sorted(files.items()))}
dest = os.path.join(ROOT, "setup", "data_manifest.json")
with open(dest + ".tmp", "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1)
os.replace(dest + ".tmp", dest)
print(f"{len(files)} files, {sum(v['size'] for v in files.values()) / 1e6:.1f} MB -> setup/data_manifest.json")
