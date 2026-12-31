"""Tiny GLB JSON-chunk patcher (Blender's exporter writes alphaMode BLEND for leaf cards; we want MASK + double sided)."""
import json, os, struct


def set_alpha_mask(path, mat_name, cutoff=0.5, double=True):
    data = open(path, "rb").read()
    magic, ver, total = struct.unpack("<4sII", data[:12])
    jl, jt = struct.unpack("<II", data[12:20])
    j = json.loads(data[20:20 + jl].decode("utf8"))
    for m in j.get("materials", []):
        if m.get("name") == mat_name:
            m["alphaMode"] = "MASK"; m["alphaCutoff"] = cutoff; m["doubleSided"] = double
    js = json.dumps(j, separators=(",", ":")).encode("utf8")
    js += b" " * (-len(js) % 4)
    rest = data[20 + jl:]
    out = struct.pack("<4sII", magic, ver, 12 + 8 + len(js) + len(rest)) + struct.pack("<II", len(js), jt) + js + rest
    tmp = path + ".tmp"
    open(tmp, "wb").write(out)
    os.replace(tmp, path)
