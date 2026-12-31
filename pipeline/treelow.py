"""Low foliage of the tree library (2026-12-29 street review item 3): reads web/assets/trees_models.glb (no Blender, pure numpy) and writes
pipeline/tree_lowfoliage.json = per species / variant the lowest leaf-card height per 0.5 m (x, z) cell (model space: +Y up, trunk at the
origin, lean along +X; web scale k = h / H); only cells whose lowest leaf is below LOW_Y model metres are kept. roadmask.crown_points() reads it so trees.py can keep the crown (not only the trunk) off the carriageway.
Run: python pipeline/treelow.py      (only needed again when treegen.py rebuilds trees_models.glb)
Out: pipeline/tree_lowfoliage.json  {"H": {sp: [H per variant]}, "pts": {sp: [[[x, z, min y], ...] per variant]}}
Also: python pipeline/treelow.py --table   prints crown base / reach below 4.5 m per variant."""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GLB = os.path.join(ROOT, "web", "assets", "trees_models.glb")
OUT = os.path.join(HERE, "tree_lowfoliage.json")
LOW_Y = 7.0          # model metres kept (4.5 m / smallest web scale k ~ 0.7 = 6.4 m, plus margin)
CELL = 0.5


def read_glb(path):
    b = open(path, "rb").read()
    jl, _ = struct.unpack_from("<II", b, 12)
    js = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl, _ = struct.unpack_from("<II", b, off)
    binb = b[off + 8: off + 8 + bl]
    return js, binb


def positions(js, binb, acc_i):
    a = js["accessors"][acc_i]
    bv = js["bufferViews"][a["bufferView"]]
    n = a["count"]
    stride = bv.get("byteStride") or 12
    base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    arr = np.frombuffer(binb, dtype=np.uint8, count=(n - 1) * stride + 12, offset=base)
    return np.lib.stride_tricks.as_strided(arr, shape=(n, 12), strides=(stride, 1)).copy().view("<f4").reshape(n, 3)


def build():
    js, binb = read_glb(GLB)
    mats = [m.get("name", "") for m in js["materials"]]
    out, H = {}, {}
    for nd in js["nodes"]:
        name = nd.get("name", "")
        if "_v" not in name or "mesh" not in nd:
            continue
        sp, v = name.rsplit("_v", 1)
        v = int(v)
        pts, top = [], 0.0
        for pr in js["meshes"][nd["mesh"]]["primitives"]:
            P = positions(js, binb, pr["attributes"]["POSITION"])
            top = max(top, float(P[:, 1].max()))
            if mats[pr["material"]] == "M_leaf":
                pts.append(P[P[:, 1] <= LOW_Y])
        P = np.concatenate(pts) if pts else np.zeros((0, 3), np.float32)
        cells = {}
        for x, y, z in P:
            k = (int(round(x / CELL)), int(round(z / CELL)))
            cells[k] = min(cells.get(k, 99.0), max(float(y), 0.0))
        out.setdefault(sp, {})[v] = [[round(i * CELL, 2), round(j * CELL, 2), round(y, 2)] for (i, j), y in sorted(cells.items())]
        H.setdefault(sp, {})[v] = round(top, 3)
    res = {"H": {sp: [H[sp][i] for i in sorted(H[sp])] for sp in H}, "pts": {sp: [out[sp][i] for i in sorted(out[sp])] for sp in out}}
    with open(OUT + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, separators=(",", ":"))
    os.replace(OUT + ".tmp", OUT)
    return res


if __name__ == "__main__":
    r = build()
    print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
    if "--table" in sys.argv:
        for sp, vs in r["pts"].items():
            for v, pts in enumerate(vs):
                a = np.array(pts) if pts else np.zeros((0, 3))
                lo = a[a[:, 2] <= 4.5] if len(a) else a
                print("%-9s v%d H %.1f  low cells %4d  crown base %.2f  reach<=4.5(k=1): %.2f" % (
                    sp, v, r["H"][sp][v], len(pts), a[:, 2].min() if len(a) else 99, np.hypot(lo[:, 0], lo[:, 1]).max() if len(lo) else 0))


# ---------------------------------------------------------------- runtime API (trees.py / checks): crown below `cap` m
_LIB = {}


def _lib():
    if not _LIB:
        with open(OUT, encoding="utf-8") as f:
            d = json.load(f)
        for sp, vs in d["pts"].items():
            _LIB[sp] = ([np.array(p, dtype=float).reshape(-1, 3) for p in vs], d["H"][sp])
    return _LIB


def crown_cells(sp, v, h, yaw, cap=4.5):
    """Foliage lower than `cap` m (world) of a tree of species sp, variant v, height h, yaw: ndarray (n, 2) of scene offsets (dx, dz) in metres from the trunk
    base, one point per 0.5 m (model) cell. Same frame as roadmask.lean_points: lean +X goes to (cos yaw, -sin yaw). Empty array when the species is unknown."""
    lib = _lib()
    if sp not in lib:
        return np.zeros((0, 2))
    pts, H = lib[sp]
    v = max(0, min(v, len(pts) - 1))
    k = h / H[v]
    a = pts[v]
    a = a[a[:, 2] * k < cap]
    c, s = np.cos(yaw), np.sin(yaw)
    return np.stack([(a[:, 0] * c + a[:, 1] * s) * k, (-a[:, 0] * s + a[:, 1] * c) * k], axis=1)
