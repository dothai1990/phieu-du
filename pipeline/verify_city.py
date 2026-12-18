"""Quick contract check of web/assets/city.glb via its JSON chunk (no Blender): node names, triangles, materials per mesh, size.
Usage: python pipeline/verify_city.py [path]"""
import json, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "web", "assets", "city.glb")
d = open(path, "rb").read()
jl = struct.unpack("<I", d[12:16])[0]
j = json.loads(d[20:20 + jl].decode("utf8"))
names = [n.get("name", "") for n in j["nodes"]]
pat = {"Bldg": r"Bldg_-?\d+_-?\d+", "Ground": r"Ground_(-?\d+_-?\d+|Base)", "Detail": r"Detail_-?\d+_-?\d+_NoCol"}
cnt = {k: sum(bool(re.fullmatch(p, n)) for n in names) for k, p in pat.items()}
other = sorted(n for n in names if not any(re.fullmatch(p, n) for p in pat.values()))
tris = 0; per = []
detail_tris = 0
for n in j["nodes"]:
    if "mesh" not in n:
        continue
    m = j["meshes"][n["mesh"]]
    t = sum(j["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"] if "indices" in p)
    tris += t
    if n["name"].startswith("Detail_"):
        detail_tris += t
    per.append((len(m["primitives"]), n["name"]))
mats = {m.get("name"): (m.get("alphaMode", "OPAQUE"), m.get("doubleSided", False)) for m in j["materials"]}
print("file %.1f MB, nodes %d, tris %d (Detail_*_NoCol %d)" % (len(d) / 1e6, len(names), tris, detail_tris))
print("counts", cnt, "other nodes", other)
print("materials", len(mats), {k: v for k, v in mats.items() if v[0] != "OPAQUE" or v[1]})
print("primitives per mesh: max %d, mean %.1f; worst %s" % (max(p for p, _ in per), sum(p for p, _ in per) / len(per), sorted(per)[-3:]))
print("images", len(j.get("images", [])), "ext", j.get("extensionsUsed"))
