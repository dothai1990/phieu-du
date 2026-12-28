"""bikes.glb WITHOUT Blender (pure Python): same nodes as build_bikes.py (Bike_<t>, BikeLod_<t>), no Draco, smooth normals below 40 deg.
Use when Blender is busy or for quick tests:  python pipeline/bikes_glb.py [out.glb]   (default data/work/bikes/bikes.glb)
glTF is y-up: Blender (x, y, z) -> (x, z, -y). Vertex colours are stored linear (uint16 normalized), as the Blender exporter does."""
import json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import citygen as C   # noqa: E402
import bikes as BK    # noqa: E402

COS_SMOOTH = math.cos(math.radians(40))
MAT = {"paint": {"name": "bike_paint", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.1, "roughnessFactor": 0.32}},
       "rest": {"name": "bike_rest", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.25, "roughnessFactor": 0.55}}}


def lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def prims(S, smooth=True):
    """Soup -> {matkey: (positions, normals, colours, indices)} (glTF axes, welded)."""
    by = {}
    for f in range(len(S.pos) // 3):
        mk = "paint" if C.MATS[S.mat[f]] == "paint" else "rest"
        by.setdefault(mk, []).append(f)
    out = {}
    for mk, faces in by.items():
        P = [[(S.pos[3 * f + k][0], S.pos[3 * f + k][2], -S.pos[3 * f + k][1]) for k in range(3)] for f in faces]
        N = []
        for a, b, c in P:
            u = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
            N.append((n[0] / l, n[1] / l, n[2] / l))
        key = lambda p: (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        share = {}
        for i, tri in enumerate(P):
            for p in tri:
                share.setdefault(key(p), []).append(i)
        vid, pos, nrm, col, idx = {}, [], [], [], []
        for i, (tri, f) in enumerate(zip(P, faces)):
            n0 = N[i]
            for k, p in enumerate(tri):
                if smooth:
                    s = [0.0, 0.0, 0.0]
                    for j in share[key(p)]:
                        nj = N[j]
                        if nj[0] * n0[0] + nj[1] * n0[1] + nj[2] * n0[2] >= COS_SMOOTH:
                            s[0] += nj[0]; s[1] += nj[1]; s[2] += nj[2]
                    l = math.sqrt(s[0] ** 2 + s[1] ** 2 + s[2] ** 2) or 1.0
                    n = (s[0] / l, s[1] / l, s[2] / l)
                else:
                    n = n0
                c = S.col[3 * f + k]
                kk = (key(p), (round(n[0], 3), round(n[1], 3), round(n[2], 3)), tuple(c[:3]))
                if kk not in vid:
                    vid[kk] = len(pos); pos.append(p); nrm.append(n); col.append(tuple(int(round(lin(float(x)) * 65535)) for x in c[:3]) + (65535,))
                idx.append(vid[kk])
        out[mk] = (pos, nrm, col, idx)
    return out


def write_glb(models, path):
    bin_, views, accs, meshes, nodes = bytearray(), [], [], [], []

    def view(data, target):
        while len(bin_) % 4:
            bin_.append(0)
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data), "target": target})
        bin_.extend(data)
        return len(views) - 1

    for name, S, smooth in models:
        pr = []
        for mk, (pos, nrm, col, idx) in sorted(prims(S, smooth).items()):
            n = len(pos)
            vp = view(b"".join(struct.pack("<3f", *p) for p in pos), 34962)
            accs.append({"bufferView": vp, "componentType": 5126, "count": n, "type": "VEC3",
                         "min": [min(p[i] for p in pos) for i in range(3)], "max": [max(p[i] for p in pos) for i in range(3)]})
            vn = view(b"".join(struct.pack("<3f", *q) for q in nrm), 34962)
            accs.append({"bufferView": vn, "componentType": 5126, "count": n, "type": "VEC3"})
            vc = view(b"".join(struct.pack("<4H", *c) for c in col), 34962)
            accs.append({"bufferView": vc, "componentType": 5123, "normalized": True, "count": n, "type": "VEC4"})
            fmt, ct = ("<%dH" % len(idx), 5123) if n < 65536 else ("<%dI" % len(idx), 5125)
            vi = view(struct.pack(fmt, *idx), 34963)
            accs.append({"bufferView": vi, "componentType": ct, "count": len(idx), "type": "SCALAR"})
            a = len(accs)
            pr.append({"attributes": {"POSITION": a - 4, "NORMAL": a - 3, "COLOR_0": a - 2}, "indices": a - 1, "material": 0 if mk == "paint" else 1})
        meshes.append({"name": name, "primitives": pr})
        nodes.append({"name": name, "mesh": len(meshes) - 1})
    while len(bin_) % 4:
        bin_.append(0)
    gj = {"asset": {"version": "2.0", "generator": "pipeline/bikes_glb.py"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
          "nodes": nodes, "meshes": meshes, "materials": [MAT["paint"], MAT["rest"]], "accessors": accs, "bufferViews": views,
          "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(gj, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    data = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(bin_), b"BIN\0") + bytes(bin_)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path + ".tmp", "wb").write(data)
    os.replace(path + ".tmp", path)
    return len(data)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "data", "work", "bikes", "bikes.glb")
    models = [("Bike_" + t, fn(), True) for t, fn in BK.LIB.items()] + [("BikeLod_" + t, fn(), False) for t, fn in BK.LIB_LO.items()]
    for n, S, _ in models:
        print(n, len(S.pos) // 3, "tris")
    print("bikes.glb", out, write_glb(models, out), "bytes")
