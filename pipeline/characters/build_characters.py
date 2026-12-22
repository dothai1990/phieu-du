"""Build web/assets/characters/<id>.glb for D19: chimlac (Chim Lac, default), hac (red-crowned crane), co (egret).
(bocau = the existing web/assets/pigeon.glb from pipeline/pigeon/, not rebuilt here.)

Run: sh pipeline/characters/build.sh [--force] [chimlac hac co]      (Blender -t 2, BELOW_NORMAL; skips ids whose glb exists unless --force)
Each glb: one skinned mesh, 21 bones, actions Idle Walk Flap Glide Land (24 fps), feet at z=0, bird faces +Y (-> glTF -Z), metres.
Same rig/pose conventions as pipeline/pigeon/build_pigeon.py (read its docstring): body/neck/leg bones keep local X = world X, wing bones along +-X.
"""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "landmarks"))
sys.path.insert(0, HERE)
import bl_common as C
from species import SPECS

OUTDIR = os.path.join(C.ROOT, "web", "assets", "characters")
RAW = os.path.join(C.ROOT, "data", "raw", "characters")

BONES = ["Root", "Body", "Spine", "Neck1", "Neck2", "Neck3", "Head", "Tail", "Tail2",
         "Wing1.L", "Wing2.L", "Wing3.L", "Wing1.R", "Wing2.R", "Wing3.R",
         "Leg1.L", "Leg2.L", "Foot.L", "Leg1.R", "Leg2.R", "Foot.R"]
GI = {n: i for i, n in enumerate(BONES)}
MATS = ["Plumage", "PlumageDS", "Bill", "BillTip", "Cere", "Eye", "Pupil", "Leg", "Toe", "Claw"]
SP = None          # current species spec (set in build())
TILE = {"body": (0.0, 0.0), "neck": (0.5, 0.0), "wing": (0.0, 0.5), "tail": (0.5, 0.5)}


def tuv(tile, u, v):
    ox, oy = TILE[tile]
    return (ox + min(max(u, 0.004), 0.996) * 0.5, oy + min(max(v, 0.004), 0.996) * 0.5)


def chain_w(names, cs, x):
    if x <= cs[0]:
        return {names[0]: 1.0}
    if x >= cs[-1]:
        return {names[-1]: 1.0}
    for i in range(len(cs) - 1):
        if cs[i] <= x <= cs[i + 1]:
            t = (x - cs[i]) / (cs[i + 1] - cs[i])
            return {names[i]: 1 - t, names[i + 1]: t}


# ---------------------------------------------------------------- geometry derived from the spec
def neck_curve(sp, n):
    """Catmull-Rom through the neck control points (offsets from N0) -> n points (y, z), plus N0."""
    N0 = (sp["bl"] * 0.72, sp["hz"] + sp["bh"] * 0.35)
    pts = [(sp["bl"] * 0.40, sp["hz"] + sp["bh"] * 0.05)] + [(N0[0] + dy, N0[1] + dz) for dy, dz in sp["neck"]]   # first point sits inside the torso
    ext = [(2 * pts[0][0] - pts[1][0], 2 * pts[0][1] - pts[1][1])] + pts + [(2 * pts[-1][0] - pts[-2][0], 2 * pts[-1][1] - pts[-2][1])]
    out = []
    for k in range(n):
        f = k / (n - 1) * (len(pts) - 1)
        i = min(int(f), len(pts) - 2)
        t = f - i
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    return out


def geom(sp):
    g = {}
    g["neckpts"] = neck_curve(sp, 13)
    g["N0"] = g["neckpts"][0]
    g["E"] = g["neckpts"][-1]
    hr = sp["head"]["r"]
    g["headc"] = (g["E"][0] + sp["head"]["fwd"], g["E"][1] + sp["head"]["up"])
    g["WZ"] = sp["hz"] + sp["bh"] * 0.85
    return g


def bone_defs(sp, g):
    hz, bl, bh, bw = sp["hz"], sp["bl"], sp["bh"], sp["bw"]
    npts = g["neckpts"]
    J = [npts[0], npts[4], npts[8], npts[12]]
    bd = {
        "Root": ((0, 0, 0), (0, 0.05, 0), None),
        "Body": ((0, -0.35 * bl, hz), (0, 0.15 * bl, hz), "Root"),
        "Spine": ((0, 0.15 * bl, hz), (0, J[0][0], J[0][1]), "Body"),
        "Neck1": ((0, J[0][0], J[0][1]), (0, J[1][0], J[1][1]), "Spine"),
        "Neck2": ((0, J[1][0], J[1][1]), (0, J[2][0], J[2][1]), "Neck1"),
        "Neck3": ((0, J[2][0], J[2][1]), (0, J[3][0], J[3][1]), "Neck2"),
        "Head": ((0, J[3][0], J[3][1]), (0, g["headc"][0] + sp["head"]["r"][1], g["headc"][1] - 0.2 * sp["head"]["r"][2]), "Neck3"),
    }
    t = sp["tail"]
    bz = hz + 0.15 * bh
    bd["Tail"] = ((0, -0.78 * bl, bz), (0, -0.78 * bl - t["L"] * 0.5, bz - 0.02 * t["L"]), "Body")
    bd["Tail2"] = (bd["Tail"][1], (0, -0.78 * bl - t["L"], bz - 0.05 * t["L"]), "Tail")
    S, WZ, by = sp["S"], g["WZ"], bl * 0.1
    HS = sp["HS"]
    x1, x2 = 0.32 * HS, 0.56 * HS
    lx, zk = sp["leg"]["lx"], sp["leg"]["zk"]
    for m, sx in (("L", -1), ("R", 1)):
        bd["Wing1." + m] = ((sx * S, by, WZ), (sx * x1, by, WZ), "Spine")
        bd["Wing2." + m] = ((sx * x1, by, WZ), (sx * x2, by, WZ), "Wing1." + m)
        bd["Wing3." + m] = ((sx * x2, by, WZ), (sx * HS, by, WZ), "Wing2." + m)
        bd["Leg1." + m] = ((sx * lx, 0.0, hz * 0.95), (sx * lx, 0.02 * hz, zk), "Body")
        bd["Leg2." + m] = ((sx * lx, 0.02 * hz, zk), (sx * lx, 0.0, 0.045), "Leg1." + m)
        bd["Foot." + m] = ((sx * lx, 0.0, 0.045), (sx * lx, 0.0, 0.004), "Leg2." + m)
    return bd


# ---------------------------------------------------------------- texture atlas (4 tiles of N px: body, neck, wing, tail)
def make_atlas(sp, path):
    if os.path.exists(path + ".done"):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    N = 384
    u, v = np.meshgrid(np.linspace(0, 1, N), np.linspace(0, 1, N))
    rng = np.random.default_rng(sp["seed"])
    tiles = sp["paint"](u, v, rng, N)
    img = np.zeros((2 * N, 2 * N, 3), np.float32)
    img[0:N, 0:N], img[0:N, N:], img[N:, 0:N], img[N:, N:] = tiles["body"], tiles["neck"], tiles["wing"], tiles["tail"]
    rgba = np.ones((2 * N, 2 * N, 4), np.float32)
    rgba[..., :3] = np.clip(img, 0, 1)
    im = bpy.data.images.new("Atlas", 2 * N, 2 * N)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    open(path + ".done", "w").close()


def flat(name, col, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def plumage(name, atlas, double_sided, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = not double_sided
    nt = m.node_tree
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(atlas)
    nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def make_materials(sp, atlas):
    c = sp["col"]
    return {
        "Plumage": plumage("M_Plumage", atlas, False), "PlumageDS": plumage("M_PlumageDS", atlas, True),
        "Bill": flat("M_Bill", c["bill"], 0.45), "BillTip": flat("M_BillTip", c["billtip"], 0.45),
        "Cere": flat("M_Cere", c["cere"], 0.55), "Eye": flat("M_Eye", c["eye"], 0.25), "Pupil": flat("M_Pupil", (0.01, 0.01, 0.01), 0.2),
        "Leg": flat("M_Leg", c["leg"], 0.6), "Toe": flat("M_Toe", c["toe"], 0.6), "Claw": flat("M_Claw", c["claw"], 0.6),
    }


# ---------------------------------------------------------------- mesh kit
class Kit:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.dl = self.bm.verts.layers.deform.new()
        self.closed = []

    def v(self, co, w):
        x = self.bm.verts.new(co)
        for k, val in w.items():
            x[self.dl][GI[k]] = val
        return x

    def f(self, vs, uvs, mat, smooth=False):
        try:
            fc = self.bm.faces.new(vs)
        except ValueError:
            return None
        fc.material_index = MATS.index(mat)
        fc.smooth = smooth
        for lp, uv in zip(fc.loops, uvs):
            lp[self.uv].uv = uv
        return fc

    def loft(self, rings, mat, smooth=True, close_start=True, close_end=True):
        faces = []
        vr = [[self.v(co, w) for co, uv, w in r] for r in rings]
        n = len(rings[0])
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                wrap = lambda uv: (uv[0] + 0.5, uv[1]) if j == 0 else uv
                faces.append(self.f([vr[k][i], vr[k][j], vr[k + 1][j], vr[k + 1][i]],
                                    [rings[k][i][1], wrap(rings[k][j][1]), wrap(rings[k + 1][j][1]), rings[k + 1][i][1]], mat, smooth))
        for ring, vs, on, rev in ((rings[0], vr[0], close_start, True), (rings[-1], vr[-1], close_end, False)):
            if on:
                c = sum((co for co, _, _ in ring), Vector()) / n
                cv = self.v(c, ring[0][2])
                for i in range(n):
                    j = (i + 1) % n
                    tri = [vs[j], vs[i], cv] if rev else [vs[i], vs[j], cv]
                    faces.append(self.f(tri, [ring[i][1], ring[j][1], ring[i][1]], mat, smooth))
        self.closed += [f for f in faces if f]

    def ellipsoid(self, c, r, mat, w, tile="body", seg=10, rings=6, uvr=(0.3, 0.7, 0.3, 0.7)):
        faces, grid = [], []
        for k in range(rings + 1):
            ph = math.pi * k / rings
            row = []
            for i in range(seg):
                th = 2 * math.pi * i / seg
                row.append(self.v(Vector((c[0] + r[0] * math.sin(ph) * math.cos(th), c[1] + r[1] * math.sin(ph) * math.sin(th), c[2] + r[2] * math.cos(ph))), w))
            grid.append(row)
        u0, u1, v0, v1 = uvr
        uvf = lambda i, k: tuv(tile, u0 + (u1 - u0) * i / seg, v0 + (v1 - v0) * k / rings)
        for k in range(rings):
            for i in range(seg):
                j = (i + 1) % seg
                if k == 0:
                    fc = self.f([grid[0][i], grid[1][i], grid[1][j]], [uvf(i, 0), uvf(i, 1), uvf(j, 1)], mat, True)
                elif k == rings - 1:
                    fc = self.f([grid[k][i], grid[k + 1][i], grid[k][j]], [uvf(i, k), uvf(i, k + 1), uvf(j, k)], mat, True)
                else:
                    fc = self.f([grid[k][i], grid[k + 1][i], grid[k + 1][j], grid[k][j]], [uvf(i, k), uvf(i, k + 1), uvf(j, k + 1), uvf(j, k)], mat, True)
                faces.append(fc)
        self.closed += [f for f in faces if f]

    def tube(self, a, b, ra, rb, mat, w, seg=6, cap=True):
        d = Vector(b) - Vector(a)
        q = d.to_track_quat("Z", "Y")
        rings = []
        for p, r in ((a, ra), (b, rb)):
            rings.append([(Vector(p) + q @ Vector((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), 0)), (0.5, 0.5), w) for i in range(seg)])
        self.loft(rings, mat, smooth=True, close_start=cap, close_end=cap)

    def finish(self, mats, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.closed)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in MATS:
            me.materials.append(mats[m])
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        for n in BONES:
            ob.vertex_groups.new(name=n)
        return ob


def ring_pts(c, tangent, rx, rz_, n, vt, tile, wts, flat_bottom=0.85):
    t = Vector(tangent).normalized()
    nrm = Vector((0, -t.z, t.y))
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        h = rz_ * (1 if math.cos(a) >= 0 else flat_bottom)
        out.append((Vector(c) + Vector((rx * math.sin(a), 0, 0)) + nrm * (h * math.cos(a)), tuv(tile, i / n, vt), wts))
    return out


# ---------------------------------------------------------------- body parts
def blade(K, base, d, L, w, segs, tile, tu, tv, wts, side=(1, 0, 0), droop=0.0, lift=0.0, mat="PlumageDS"):
    """Thin feather strip from `base` along direction d (unit-ish), tapering to a point; optional droop/lift curve (z, quadratic)."""
    base, d, side = Vector(base), Vector(d).normalized(), Vector(side)
    rows = []
    for k in range(segs + 1):
        t = k / segs
        c = base + d * (L * t) + Vector((0, 0, -droop * t * t + lift * t))
        hw = w * 0.5 * (1 - t ** 2.2) + 0.0006
        rows.append((K.v(c - side * hw, wts(t) if callable(wts) else wts), K.v(c + side * hw, wts(t) if callable(wts) else wts), t))
    for k in range(segs):
        (a0, b0, t0), (a1, b1, t1) = rows[k], rows[k + 1]
        K.f([a0, a1, b1, b0], [tuv(tile, tu + 0.0 * t0, tv), tuv(tile, tu + 0.0, tv), tuv(tile, tu, tv), tuv(tile, tu, tv)], mat, False)


def build_body(K, sp, g):
    hz, bl, bw, bh = sp["hz"], sp["bl"], sp["bw"], sp["bh"]
    n = 14
    # torso: rump -> chest, super-ellipse profile
    ts = [-1.0, -0.82, -0.55, -0.25, 0.05, 0.35, 0.62, 0.84, 1.0]
    rings = []
    for k, t in enumerate(ts):
        pw = (1 - abs(t) ** 2.4) ** 0.5
        pw = max(pw, 0.12)
        y = bl * t
        zc = hz + sp["tilt"] * (-t) * bh                    # rump up (+tilt) or down
        wb = {"Body": 1.0} if t < 0.05 else ({"Body": 0.6, "Spine": 0.4} if t < 0.4 else {"Body": 0.15, "Spine": 0.85})
        rings.append(ring_pts((0, y, zc), (0, 1, 0), bw * pw, bh * pw, n, 0.05 + 0.9 * k / (len(ts) - 1), "body", wb))
    K.loft(rings, "Plumage", smooth=True)
    # neck
    npts = g["neckpts"]
    rn0, rn1 = sp["rn"]
    nr = []
    for i, (y, z) in enumerate(npts):
        u = i / (len(npts) - 1)
        a = npts[max(i - 1, 0)]
        b = npts[min(i + 1, len(npts) - 1)]
        tan = (0, b[0] - a[0], b[1] - a[1])
        r = rn0 + (rn1 - rn0) * min(1.0, u * 1.4) ** 0.8
        w = chain_w(["Spine", "Neck1", "Neck2", "Neck3", "Head"], [-0.2, 0.17, 0.5, 0.83, 1.15], u)
        nr.append(ring_pts((0, y, z), tan, r, r, 10, 0.02 + 0.86 * u, "neck", w, 1.0))
    K.loft(nr, "Plumage", smooth=True, close_start=False, close_end=False)
    # head
    hc = (0, g["headc"][0], g["headc"][1])
    hr = sp["head"]["r"]
    K.ellipsoid(hc, hr, "Plumage", {"Head": 1}, "neck", 10, 6, (0.3, 0.7, 0.94, 0.985))
    # bill: base segment (Bill) + tip segment (BillTip), flattened laterally or vertically per spec
    b = sp["bill"]
    pitch = math.radians(b["pitch"])
    d = Vector((0, math.cos(pitch), math.sin(pitch)))
    p0 = Vector(hc) + Vector((0, hr[1] * 0.7, -hr[2] * 0.1))
    segs = 5
    for kk in range(segs):
        t0, t1 = kk / segs, (kk + 1) / segs
        lerp = lambda a_, b_, t: a_ + (b_ - a_) * t
    rings = []
    for kk in range(segs + 1):
        t = kk / segs
        c = p0 + d * (b["L"] * t) + Vector((0, 0, -b.get("curve", 0.0) * t * t))
        rx, rz_ = b["w0"] + (b["w1"] - b["w0"]) * t ** 0.8, b["h0"] + (b["h1"] - b["h0"]) * t ** 0.8
        rings.append(ring_pts(c, d, rx, rz_, 6, 0.5, "body", {"Head": 1}, 1.0))
    cut = max(1, min(segs - 1, int(round(segs * (1 - b["tipfrac"])))))
    K.loft(rings[:cut + 1], "Bill", smooth=True, close_start=True, close_end=False)
    K.loft(rings[cut:], "BillTip", smooth=True, close_start=False, close_end=True)
    # crown / lores patch
    if sp.get("crown"):
        cw = sp["crown"]
        K.ellipsoid((0, hc[1] + hr[1] * cw["y"], hc[2] + hr[2] * cw["z"]), (hr[0] * cw["rx"], hr[1] * cw["ry"], hr[2] * cw["rz"]), "Cere", {"Head": 1}, "body", 8, 5)
    # eyes
    ex = hr[0] * 0.86
    for sx in (-1, 1):
        K.ellipsoid((sx * ex, hc[1] + hr[1] * 0.25, hc[2] + hr[2] * 0.22), (sp["eye"],) * 3, "Eye", {"Head": 1}, "body", 6, 4)
        K.ellipsoid((sx * (ex + sp["eye"] * 0.7), hc[1] + hr[1] * 0.27, hc[2] + hr[2] * 0.22), (sp["eye"] * 0.5,) * 3, "Pupil", {"Head": 1}, "body", 5, 3)
    # crest / head plumes: (dx, dy, dz, length, width, droop, lateral)
    for cr in sp.get("crest", []):
        base = Vector((cr["x"], hc[1] + cr["y"], hc[2] + hr[2] * 0.7))
        blade(K, base, Vector(cr["d"]), cr["L"], cr["w"], 5, "tail", 0.5, 0.5, {"Head": 1}, droop=cr["droop"], lift=cr.get("lift", 0.0))
    # back plumes (aigrettes), weights Body
    for pl in sp.get("plumes", []):
        base = Vector((pl["x"], pl["y"], hz + bh * 0.82))
        blade(K, base, Vector(pl["d"]), pl["L"], pl["w"], 6, "tail", 0.5, 0.5, {"Body": 1}, droop=pl["droop"], lift=pl.get("lift", 0.0))


def interp(p, xx):
    for (x0, y0), (x1, y1) in zip(p[:-1], p[1:]):
        if x0 <= xx <= x1:
            return y0 + (y1 - y0) * (xx - x0) / (x1 - x0)
    return p[-1][1]


def wing_weights(xf, m):
    side = "L" if m < 0 else "R"
    a, b, c = ("Wing%d.%s" % (i, side) for i in (1, 2, 3))
    return chain_w([a, b, c, c], [0.0, 0.32, 0.56, 0.56001], 0.0) if False else (
        {a: 1.0} if xf < 0.278 else {a: 1 - (xf - 0.278) / 0.083, b: (xf - 0.278) / 0.083} if xf < 0.361 else {b: 1.0} if xf < 0.514
        else {b: 1 - (xf - 0.514) / 0.083, c: (xf - 0.514) / 0.083} if xf < 0.597 else {c: 1.0})


# Wing (rest pose: spread along +-X, chord along Y, leading edge on the bone axis). Units of the tables: HS (half span) / HS*chord.
DLE = [(0.0, 0.0), (0.5, 0.0), (0.6, 0.004), (0.75, -0.02), (0.9, -0.05), (1.0, -0.075)]    # leading-edge sweep: forward bulge at the wrist, back at the tip
CB = [(0.0, 0.055), (0.08, 0.095), (0.18, 0.135), (0.3, 0.140), (0.56, 0.11), (0.75, 0.08), (0.9, 0.05), (1.0, 0.02)]      # chord of the cambered "arm" airfoil (coverts)
ARM_V = 0.40                                                                                  # wing-tile v: 0..ARM_V = arm airfoil, ARM_V..1 = flight feathers
RING_S = [0.0, 0.08, 0.30, 0.65, 1.0, 0.65, 0.30, 0.08]                                       # airfoil ring: LE, upper x3, TE, lower x3 (chord fraction)
N_SEC, N_PRIM = 10, 8


def smoothstep(x, a, b):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def oriented(K, vs, uvs, ref, mat="PlumageDS", smooth=False):
    """Add a face whose normal points along `ref` (outward / up); vs are bmesh verts."""
    p = [v.co for v in vs]
    n = (p[2] - p[0]).cross(p[3] - p[1]) if len(vs) == 4 else (p[1] - p[0]).cross(p[2] - p[0])
    if n.dot(ref) < 0:
        vs, uvs = vs[::-1], uvs[::-1]
    return K.f(list(vs), list(uvs), mat, smooth)


def build_wing(K, sp, g, m):
    """Cambered airfoil 'arm' (rounded leading edge, thins to the trailing edge, coverts texture) + separate secondary blades (scalloped
    trailing edge) + fanned primary 'fingers' that continue the hand outward/back. Bones Wing1-3 along X; m = -1 left, +1 right."""
    HS, WZ = sp["HS"], g["WZ"]
    xs0 = sp["bw"] * 0.6
    k_ = sp["chord"]
    by = sp["bl"] * 0.1
    span = HS - xs0
    uu = lambda x: (abs(x) - xs0) / span
    le = lambda f: by + HS * interp(DLE, f)
    cb = lambda f: HS * k_ * interp(CB, f)
    zc = lambda s: math.sin(math.pi * s ** 0.75)                                  # mean camber line, 0 at LE and TE
    cam = lambda f: 0.09 * cb(f)                                                  # camber height
    W = lambda f: wing_weights(f, m)
    up = Vector((0, 0, 1))

    # ---- arm airfoil: stations along the span, closed ring per station
    NS = 14
    rings = []
    for i in range(NS):
        t = i / (NS - 1)
        x = xs0 + (0.985 * HS - xs0) * t
        f = x / HS
        c, T = cb(f), 0.18 - 0.07 * t                                             # thickness ratio 18% at the root -> 11% at the tip
        ring = []
        for j, s in enumerate(RING_S):
            half = 5 * T * (0.2969 * math.sqrt(s) - 0.126 * s - 0.3516 * s * s + 0.2843 * s ** 3 - 0.1015 * s ** 4)
            sgn = 1 if j <= 4 else -1
            y = le(f) - s * c
            z = WZ + cam(f) * zc(s) + sgn * half * c
            ring.append((K.v((m * x, y, z), W(f)), (uu(x), ARM_V * s)))
        rings.append(ring)
    n = len(RING_S)
    for i in range(NS - 1):
        for j in range(n):
            a, b = rings[i][j], rings[i][(j + 1) % n]
            c_, d = rings[i + 1][(j + 1) % n], rings[i + 1][j]
            cen = (a[0].co + c_[0].co) * 0.5
            mid = sum((r[0].co for r in rings[i]), Vector()) / n
            oriented(K, [a[0], b[0], c_[0], d[0]], [tuv("wing", *r[1]) for r in (a, b, c_, d)], cen - mid, smooth=True)
    last = rings[-1]
    cv = K.v(sum((r[0].co for r in last), Vector()) / n + Vector((m * 0.004, 0, 0)), W(0.985))
    for j in range(n):
        a, b = last[j], last[(j + 1) % n]
        oriented(K, [a[0], b[0], cv], [tuv("wing", *a[1]), tuv("wing", *b[1]), tuv("wing", uu(0.99 * HS), 0.2)], Vector((m, 0, 0)), smooth=True)

    # ---- feather blade: root -> tip, rounded tapering tip, drooping/curling z curve, slight crown + bank so neighbours shingle
    TS = [0.0, 0.3, 0.6, 0.8, 0.9, 0.96, 1.0]
    WS = [1.0, 1.0, 0.96, 0.86, 0.68, 0.42, 0.0]

    def feather(root, tip, w0, wts, curve, zoff, bank=0.18, crown=0.12):
        root, tip = Vector(root), Vector(tip)
        dv = tip - root
        dh = Vector((dv.x, dv.y, 0)).normalized()
        side = Vector((-dh.y, dh.x, 0))
        rootx = abs(root.x)
        rows = []
        for t, wf in zip(TS, WS):
            c = root + dv * t + Vector((0, 0, curve * t ** 1.7 + zoff))
            hw = 0.5 * w0 * wf
            vt = 0.34 + 0.66 * t
            if wf == 0.0:
                rows.append([(K.v(c, wts), (uu(rootx), vt))] * 3)
                continue
            row = []
            for q in (-1, 0, 1):
                off = side * (q * hw)
                z = hw * (-crown * abs(q) + bank * q)
                row.append((K.v(c + off + Vector((0, 0, z)), wts), (uu(rootx + m * off.x), vt)))
            rows.append(row)
        for r in range(len(rows) - 1):
            for q in range(2):
                vs = [rows[r][q], rows[r][q + 1], rows[r + 1][q + 1], rows[r + 1][q]]
                seen, vv, uv = [], [], []
                for (v_, u_) in vs:                                               # collapse the tip point (repeated vertex)
                    if v_ not in seen:
                        seen.append(v_); vv.append(v_); uv.append(tuv("wing", *u_))
                if len(vv) >= 3:
                    oriented(K, vv, uv, up)

    # ---- secondaries: along the arm trailing edge, pointing back, fanning slightly outward
    f0, f1 = 0.11, 0.575
    sec_len = 0.17 * HS * k_
    w_sec = 1.16 * HS * (f1 - f0) / (N_SEC - 1)
    for k in range(N_SEC):
        kk = k / (N_SEC - 1)
        f = f0 + (f1 - f0) * kk
        L = sec_len * (0.72 + 0.28 * smoothstep(kk, 0.0, 0.35)) * (1 - 0.12 * kk * kk)
        s0 = 0.82
        x = f * HS
        root = (m * x, le(f) - s0 * cb(f), WZ + cam(f) * zc(s0) + 0.0015)
        tip = (m * (x + L * (0.22 + 0.30 * kk)), root[1] - L, root[2])   # lean outward: tucks backwards along the flank when folded
        feather(root, tip, w_sec, W(f), -0.22 * L, 0.0015 * k)

    # ---- primaries: fanned fingers continuing the hand, outer ones nearly spanwise, inner ones pointing back; tips curl up
    w_prim = 0.045 * HS
    c3 = {"Wing3." + ("L" if m < 0 else "R"): 1.0}
    for i in range(N_PRIM):
        f = 0.74 - 0.026 * i
        x = f * HS
        s0 = 0.7
        root = (m * x, le(f) - s0 * cb(f), WZ + cam(f) * zc(s0) + 0.0015)
        dx, dy = HS * (0.25 - 0.035 * i), -HS * (0.04 + 0.029 * i)
        tip = (m * (x + dx), root[1] + dy, root[2])
        L = math.hypot(dx, dy)
        feather(root, tip, w_prim, c3, L * (0.07 - 0.04 * i / (N_PRIM - 1)), 0.0015 * (i + 1), bank=0.15)


def build_tail(K, sp, g):
    t = sp["tail"]
    hz, bl, bh = sp["hz"], sp["bl"], sp["bh"]
    base = Vector((0, -0.78 * bl, hz + 0.15 * bh))
    n = t["n"]
    for i in range(n):
        f = (i / (n - 1) * 2 - 1) if n > 1 else 0.0
        a = math.radians(t["spread"] * f)
        L = t["L"] * (1 - t["taper"] * abs(f))
        d = Vector((math.sin(a), -math.cos(a), -t["slope"])).normalized()
        side = Vector((math.cos(a), math.sin(a), 0))
        segs = 6
        rows = []
        for k in range(segs + 1):
            tt = k / segs
            c = base + d * (L * tt) + Vector((0, 0, 0.0012 * (i % 2) - t["droop"] * tt * tt))
            w = (t["w0"] + (t["w1"] - t["w0"]) * math.sin(math.pi * 0.5 * min(1, tt * 1.15)) ** 1.0) / 2 * (1 - 0.85 * max(0.0, tt - 0.85) / 0.15)
            wt = {"Tail": 1.0} if tt < 0.35 else ({"Tail": 1 - (tt - 0.35) / 0.3, "Tail2": (tt - 0.35) / 0.3} if tt < 0.65 else {"Tail2": 1.0})
            rows.append((K.v(c - side * w, wt), K.v(c + side * w, wt), tt))
        for k in range(segs):
            (a0, b0, t0), (a1, b1, t1) = rows[k], rows[k + 1]
            K.f([a0, a1, b1, b0], [tuv("tail", t0, 0.1 + 0.8 * (i / max(n - 1, 1))), tuv("tail", t1, 0.1 + 0.8 * (i / max(n - 1, 1))),
                                   tuv("tail", t1, 0.12 + 0.8 * (i / max(n - 1, 1))), tuv("tail", t0, 0.12 + 0.8 * (i / max(n - 1, 1)))], "PlumageDS", False)


def build_legs(K, sp):
    hz, lx, zk = sp["hz"], sp["leg"]["lx"], sp["leg"]["zk"]
    r = sp["leg"]["r"]
    for m, sx in (("L", -1), ("R", 1)):
        L1, L2, F = "Leg1." + m, "Leg2." + m, "Foot." + m
        x = sx * lx
        K.ellipsoid((x * 1.08, 0.0, hz * 0.88), (sp["leg"]["thigh"], sp["leg"]["thigh"] * 1.5, hz * 0.2), "Plumage", {L1: 1}, "body", 8, 5, (0.2, 0.5, 0.2, 0.5))
        K.tube((x, 0.0, hz * 0.8), (x, 0.02 * hz, zk), r * 1.35, r * 1.1, "Leg", {L1: 1}, 6)
        K.tube((x, 0.02 * hz, zk), (x, 0.0, 0.05), r * 1.1, r * 0.85, "Leg", {L2: 1}, 6)
        K.tube((x, 0.0, 0.05), (x, 0.0, 0.01), r * 0.9, r * 0.8, "Leg", {F: 1}, 6)
        base = Vector((x, 0.0, 0.008))
        tl = sp["leg"]["toe"]
        for ang, ln in ((-32, tl * 0.9), (0, tl), (32, tl * 0.9), (180, tl * 0.55)):
            a = math.radians(ang)
            tip = base + Vector((math.sin(a) * ln, math.cos(a) * ln, -0.004))
            K.tube(base, tip, r * 0.7, r * 0.45, "Toe", {F: 1}, 5)
            K.tube(tip, tip + Vector((math.sin(a) * 0.01, math.cos(a) * 0.01, -0.003)), r * 0.45, r * 0.12, "Claw", {F: 1}, 4, cap=False)


# ---------------------------------------------------------------- armature + animation
def build_armature(sp, bd):
    arm = bpy.data.armatures.new("CharArmature")
    ob = bpy.data.objects.new("CharArmature", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n in BONES:
        h, t, p = bd[n]
        b = arm.edit_bones.new(n)
        b.head, b.tail = h, t
        b.roll = 0.0
    for n in BONES:
        p = bd[n][2]
        if p:
            arm.edit_bones[n].parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


rad = math.radians


class Pose:
    def __init__(self, arm):
        self.arm = arm
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def reset(self):
        for pb in self.arm.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)

    def r(self, name, x=0, y=0, z=0):
        self.arm.pose.bones[name].rotation_quaternion = Matrix(
            Matrix.Rotation(rad(z), 3, "Z") @ Matrix.Rotation(rad(y), 3, "Y") @ Matrix.Rotation(rad(x), 3, "X")).to_quaternion()

    def loc(self, name, x=0, y=0, z=0):
        self.arm.pose.bones[name].location = (x, y, z)

    def wing(self, side, segs, d=0.0):
        m = 1 if side == "R" else -1
        T = 0.0
        for i, (lf, sw, tw) in enumerate(segs):
            E = Matrix.Rotation(rad(-m * sw), 3, "Z") @ Matrix.Rotation(rad(m * tw), 3, "Y") @ Matrix.Rotation(rad(lf), 3, "X")
            R = Matrix.Rotation(-T, 3, "Y") @ E @ Matrix.Rotation(T, 3, "Y")
            self.arm.pose.bones["Wing%d.%s" % (i + 1, side)].rotation_quaternion = R.to_quaternion()
            T += rad(m * tw)
        self.loc("Wing1." + side, 0, d, 0)

    def key(self, frame):
        for pb in self.arm.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)


def make_actions(arm, sp):
    P = Pose(arm)
    an = sp["anim"]
    act = {}
    bw = sp["bw"]
    dfold = -0.1 * bw                                   # folded wing hugs the flank

    def fold(a=1.0):
        for side in ("L", "R"):
            P.wing(side, ((-4 * a, 98 * a, 80 * a), (2 * a, -176 * a, 0), (4 * a, 176 * a, -8 * a)), d=dfold * a)

    def action(name, frames, fn):
        a = bpy.data.actions.new(name)
        a.use_fake_user = True
        arm.animation_data_create()
        arm.animation_data.action = a
        for f in frames:
            P.reset()
            fn(f)
            P.key(f)
        act[name] = a

    def legs_walk(ph):
        for side, off in (("L", 0.0), ("R", 0.5)):
            p = (ph + off) % 1.0
            sw = math.sin(2 * math.pi * p)
            lift = max(0.0, math.cos(2 * math.pi * p))
            a1 = an["swing"] * sw
            a2 = -an["lift"] * lift - 4
            P.r("Leg1." + side, a1)
            P.r("Leg2." + side, a2)
            P.r("Foot." + side, -(a1 + a2) * 0.85 + 6)

    def idle(f):
        t = f / 48.0
        fold()
        br = math.sin(2 * math.pi * t * 2)
        P.r("Spine", 1.0 * br)
        P.r("Neck1", an["idle_neck"] * math.sin(2 * math.pi * t))
        P.r("Neck3", 0, 0, 12 * math.sin(2 * math.pi * t))
        P.r("Head", 2 * math.sin(2 * math.pi * t), 0, 14 * math.sin(2 * math.pi * t))
        P.r("Tail", 1.0 * math.sin(2 * math.pi * t * 2))
        P.loc("Root", 0, 0, 0.0008 * br)
    action("Idle", list(range(0, 49, 6)), idle)

    nw = int(round(an["walk_T"] * 24))

    def walk(f):
        ph = f / nw
        fold()
        legs_walk(ph)
        k = -math.cos(2 * math.pi * ph)
        P.r("Neck1", -an["bob"] * k)
        P.r("Neck2", an["bob"] * 1.5 * k)
        P.r("Head", -an["bob"] * 0.6 * k)
        P.r("Spine", 2 * math.sin(2 * math.pi * ph * 2))
        P.loc("Root", 0, 0, an["rootbob"] * abs(math.sin(2 * math.pi * ph)))
        P.r("Body", 0, 0, 3 * math.sin(2 * math.pi * ph))
    action("Walk", list(range(0, nw + 1)), walk)

    nf = int(round(an["flap_T"] * 24))
    A = an["amp"]

    def flight_body(tight=1.0):
        for side in ("L", "R"):
            P.r("Leg1." + side, an["leg_fly"][0])
            P.r("Leg2." + side, an["leg_fly"][1])
            P.r("Foot." + side, an["leg_fly"][2])
        P.r("Neck1", an["neck_fly"][0] * tight)
        P.r("Neck2", an["neck_fly"][1] * tight)
        P.r("Neck3", an["neck_fly"][2] * tight)
        P.r("Head", an["neck_fly"][3] * tight)

    def flap(f):
        ph = f / nf
        c = math.cos(2 * math.pi * ph)
        sn = math.sin(2 * math.pi * ph)
        up = max(0.0, c)
        for side in ("L", "R"):
            P.wing(side, ((A * 30 * c + 6, 6 + 10 * up, -6 * sn), (A * 16 * math.cos(2 * math.pi * ph - 0.7) + 2, 10 * up, 0),
                          (A * 12 * math.cos(2 * math.pi * ph - 1.4) + 2, 6 + 20 * up, 12 * sn)))
        flight_body()
        P.r("Tail", -8 + 6 * c)
        P.r("Spine", 4 + 3 * c)
        P.loc("Root", 0, 0, an["rootbob"] * 1.6 * -c)
    action("Flap", list(range(0, nf + 1)), flap)

    def glide(f):
        t = f / 48.0
        w = math.sin(2 * math.pi * t)
        for side in ("L", "R"):
            P.wing(side, ((10 + 2 * w, 5, 0), (6 + 3 * w, 5, 0), (3 + 5 * w, 12, -4)))
        flight_body(1.0)
        P.r("Tail", -4 + 2 * w)
        P.r("Spine", 3)
        P.r("Body", 0, 0, 1.5 * w)
    action("Glide", list(range(0, 49, 8)), glide)

    def land(f):
        t = f / 18.0
        flare = math.sin(math.pi * min(t / 0.6, 1.0)) if t < 0.6 else 0.0
        beat = 0.5 + 0.5 * math.cos(2 * math.pi * t * 1.5) if t < 0.55 else 0.0
        fa = min(max((t - 0.5) / 0.5, 0.0), 1.0)
        sp_ = 1 - fa
        for side in ("L", "R"):
            P.wing(side, (((A * 50 * flare + 10 + 20 * A * beat) * sp_ - 4 * fa, -10 * sp_ + 98 * fa, 80 * fa),
                          ((A * 30 * flare + 10 * beat) * sp_ + 2 * fa, -10 * sp_ - 176 * fa, 0),
                          ((A * 22 * flare) * sp_ + 4 * fa, -6 * sp_ + 176 * fa, -8 * fa)), d=dfold * fa)
            P.r("Leg1." + side, 38 * flare * sp_ + an["leg_fly"][0] * (1 - flare) * sp_)
            P.r("Leg2." + side, -20 * flare * sp_)
            P.r("Foot." + side, 15 * flare)
        P.r("Spine", 30 * flare * sp_)
        P.r("Tail", 25 * flare * sp_)
        P.r("Neck1", (an["neck_fly"][0] * (1 - flare) - 10 * flare) * sp_)
        P.r("Neck2", an["neck_fly"][1] * (1 - flare) * sp_)
        P.r("Neck3", an["neck_fly"][2] * (1 - flare) * sp_)
        P.loc("Root", 0, 0, an["rootbob"] * 3 * flare * sp_)
    action("Land", [0, 3, 6, 9, 12, 15, 18], land)
    return act


def to_nla(arm, acts):
    ad = arm.animation_data
    ad.action = None
    for name, a in acts.items():
        tr = ad.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, int(a.frame_range[0]), a).name = name


def build(cid, force):
    global SP
    sp = SPECS[cid]
    SP = sp
    out = os.path.join(OUTDIR, cid + ".glb")
    if os.path.exists(out) and not force:
        print("SKIP (exists)", out)
        return
    C.reset_scene()
    sc = bpy.context.scene
    sc.render.fps = 24
    os.makedirs(OUTDIR, exist_ok=True)
    atlas = os.path.join(RAW, cid, "atlas.png")
    make_atlas(sp, atlas)
    mats = make_materials(sp, atlas)
    g = geom(sp)
    bd = bone_defs(sp, g)
    K = Kit()
    build_body(K, sp, g)
    build_wing(K, sp, g, -1)
    build_wing(K, sp, g, 1)
    build_tail(K, sp, g)
    build_legs(K, sp)
    mesh = K.finish(mats, sp["mesh"])
    arm = build_armature(sp, bd)
    mesh.parent = arm
    mod = mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    bpy.context.view_layer.update()
    acts = make_actions(arm, sp)
    sc.frame_start, sc.frame_end = 0, 48
    to_nla(arm, acts)
    tris = sum(len(p.vertices) - 2 for p in mesh.data.polygons)
    print("CHAR", cid, "tris", tris, "dims", tuple(round(x, 3) for x in mesh.dimensions))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RAW, cid, cid + ".blend"))
    tmp = out[:-4] + ".tmp.glb"
    bpy.ops.export_scene.gltf(filepath=tmp, export_format="GLB", export_yup=True, export_apply=False, export_cameras=False, export_lights=False,
                              export_materials="EXPORT", export_animations=True, export_skins=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_optimize_animation_size=True, export_image_format="JPEG", export_image_quality=85)
    os.replace(tmp, out)
    print("WROTE", out, os.path.getsize(out), "tris", tris)


def main():
    C.lower_priority()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    force = "--force" in argv
    ids = [a for a in argv if a in SPECS] or list(SPECS)
    for cid in ids:
        build(cid, force)


main()
