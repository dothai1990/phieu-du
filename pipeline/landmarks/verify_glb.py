"""Check an exported glb without Blender: node tree, animations, per-root bounds (scene coords), tri counts, size.
Usage: python verify_glb.py web/assets/landmarks.glb [more.glb]"""
import json, struct, sys, math


def load(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    return json.loads(b[20:20 + n]), len(b)


def mat(n):
    if "matrix" in n:
        m = n["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = n.get("translation", [0, 0, 0]); q = n.get("rotation", [0, 0, 0, 1]); s = n.get("scale", [1, 1, 1])
    x, y, z, w = q
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[R[r][c] * s[c] for c in range(3)] + [t[r]] for r in range(3)] + [[0, 0, 0, 1]]


def mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


for path in sys.argv[1:]:
    j, size = load(path)
    print("==", path, "%.2f MB" % (size / 1e6), "ext:", j.get("extensionsUsed"))
    nodes = j["nodes"]
    print("animations:", [a.get("name") for a in j.get("animations", [])])
    print("skins:", len(j.get("skins", [])), "materials:", len(j.get("materials", [])), "images:", len(j.get("images", [])))
    tris = 0
    for m in j.get("meshes", []):
        for p in m["primitives"]:
            tris += j["accessors"][p["indices"]]["count"] // 3 if "indices" in p else 0
    print("tris:", tris)
    parents = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    roots = [i for i in range(len(nodes)) if i not in parents]

    def walk(i, M, acc):
        n = nodes[i]
        M = mul(M, mat(n))
        if "mesh" in n:
            for p in j["meshes"][n["mesh"]]["primitives"]:
                a = j["accessors"][p["attributes"]["POSITION"]]
                lo, hi = a["min"], a["max"]
                for x in (lo[0], hi[0]):
                    for y in (lo[1], hi[1]):
                        for z in (lo[2], hi[2]):
                            v = [sum(M[r][k] * c for k, c in enumerate((x, y, z))) + M[r][3] for r in range(3)]
                            acc.append(v)
        for c in n.get("children", []):
            walk(c, M, acc)

    I = [[1 if r == c else 0 for c in range(4)] for r in range(4)]
    for r in roots:
        acc = []
        walk(r, I, acc)
        n = nodes[r]
        if acc:
            lo = [min(v[k] for v in acc) for k in range(3)]
            hi = [max(v[k] for v in acc) for k in range(3)]
            print("root %-18s t=%s bbox min=%s max=%s size=%s" % (n.get("name"), [round(x, 2) for x in n.get("translation", [0, 0, 0])],
                  [round(x, 3) for x in lo], [round(x, 3) for x in hi], [round(h - l, 3) for l, h in zip(lo, hi)]))
        else:
            print("root", n.get("name"), "(no mesh)", "children:", [nodes[c].get("name") for c in n.get("children", [])][:6])
