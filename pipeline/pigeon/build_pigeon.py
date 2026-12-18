"""Build web/assets/pigeon.glb: rock dove, ~0.33 m, skinned, actions Idle/Walk/Flap/Glide/Land.

Run: blender -b -t 5 --python pipeline/pigeon/build_pigeon.py
Blender frame: feet at z=0, bird faces +Y (-> glTF -Z), +X = bird's right. Units: metres.
Bone local axes (roll 0): all body/leg/neck/tail bones keep local X = world X (pitch = rotate X);
wing bones lie along +-X: local Y = bone, local Z = world up, rx lifts the tip, rz sweeps (right: -back), ry twists (right +).
"""
import math, os, random, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "landmarks"))
import bl_common as C

OUT = os.path.join(C.ROOT, "web", "assets", "pigeon.glb")
ATLAS = os.path.join(C.ROOT, "data", "raw", "pigeon", "atlas.png")

BONES = ["Root", "Body", "Spine", "Neck1", "Neck2", "Head", "Tail",
         "Wing1.L", "Wing2.L", "Wing3.L", "Wing1.R", "Wing2.R", "Wing3.R",
         "Leg1.L", "Leg2.L", "Foot.L", "Leg1.R", "Leg2.R", "Foot.R"]
GI = {n: i for i, n in enumerate(BONES)}
S = 0.07   # wing shoulder x (bone head)
WZ = 0.186  # wing height (top of the body)
BONE_DEF = {   # name: (head, tail, parent)
    "Root": ((0, 0, 0.0), (0, 0.04, 0.0), None),
    "Body": ((0, -0.03, 0.125), (0, 0.03, 0.13), "Root"),
    "Spine": ((0, 0.03, 0.13), (0, 0.075, 0.145), "Body"),
    "Neck1": ((0, 0.075, 0.145), (0, 0.098, 0.185), "Spine"),
    "Neck2": ((0, 0.098, 0.185), (0, 0.108, 0.212), "Neck1"),
    "Head": ((0, 0.108, 0.212), (0, 0.14, 0.222), "Neck2"),
    "Tail": ((0, -0.085, 0.14), (0, -0.185, 0.126), "Body"),
}
for m, sx in (("L", -1), ("R", 1)):
    BONE_DEF["Wing1." + m] = ((sx * S, 0.03, WZ), (sx * 0.115, 0.03, WZ), "Spine")
    BONE_DEF["Wing2." + m] = ((sx * 0.115, 0.03, WZ), (sx * 0.20, 0.03, WZ), "Wing1." + m)
    BONE_DEF["Wing3." + m] = ((sx * 0.20, 0.03, WZ), (sx * 0.36, 0.03, WZ), "Wing2." + m)
    BONE_DEF["Leg1." + m] = ((sx * 0.034, 0.0, 0.100), (sx * 0.037, 0.025, 0.074), "Body")
    BONE_DEF["Leg2." + m] = ((sx * 0.037, 0.025, 0.074), (sx * 0.037, 0.0, 0.042), "Leg1." + m)
    BONE_DEF["Foot." + m] = ((sx * 0.037, 0.0, 0.042), (sx * 0.037, 0.0, 0.004), "Leg2." + m)


# ---------------------------------------------------------------- texture atlas
def make_atlas():
    """512x512 plumage atlas: T0 body (bottom-left), T1 neck sheen (bottom-right), T2 wing (top-left), T3 tail (top-right)."""
    os.makedirs(os.path.dirname(ATLAS), exist_ok=True)
    if os.path.exists(ATLAS + ".done"):
        return
    rng = np.random.default_rng(7)
    N = 256
    u, v = np.meshgrid(np.linspace(0, 1, N), np.linspace(0, 1, N))     # v=0 bottom row of the tile
    noise = lambda k: rng.normal(0, k, (N, N, 1))
    def lerp(a, b, t):
        return np.array(a) * (1 - t[..., None]) + np.array(b) * t[..., None]
    # T0 body: blue-grey, darker back (u near 0/1), lighter belly (u = 0.5); fine speckle
    t = np.sin(np.pi * u)
    body = lerp((0.40, 0.44, 0.52), (0.62, 0.66, 0.72), t) + noise(0.025)
    # T1 neck: v=0 purple/magenta -> mid green -> top teal-green, horizontal sheen waves
    w = 0.5 + 0.5 * np.sin(u * 40 + v * 6)
    low = lerp((0.36, 0.14, 0.42), (0.10, 0.50, 0.30), np.clip(v * 1.6, 0, 1))
    neck = lerp(low.reshape(-1, 3), (0.08, 0.38, 0.30), np.clip((v - 0.6) * 2.5, 0, 1).reshape(-1)).reshape(N, N, 3) if False else low
    neck = neck * (0.85 + 0.15 * w[..., None]) + noise(0.02)
    # T2 wing: u = span fraction (0 shoulder..1 tip), v = chord fraction (0 leading..1 trailing)
    wing = np.zeros((N, N, 3)) + np.array((0.56, 0.60, 0.68))
    wing += noise(0.03)
    for c, wd in ((0.50, 0.035), (0.70, 0.045)):                          # two dark wing bars
        m = np.exp(-((v - c) / wd) ** 2)
        wing = wing * (1 - m[..., None]) + np.array((0.10, 0.10, 0.12)) * m[..., None]
    prim = np.clip((u - 0.58) * 6, 0, 1)                                   # darker primaries
    wing = wing * (1 - 0.55 * prim[..., None]) + np.array((0.12, 0.12, 0.14)) * 0.55 * prim[..., None]
    edge = np.clip((v - 0.9) * 10, 0, 1)
    wing = wing * (1 - 0.4 * edge[..., None]) + np.array((0.2, 0.2, 0.22)) * 0.4 * edge[..., None]
    # T3 tail: u = 0 base .. 1 tip; dark terminal band
    tail = np.zeros((N, N, 3)) + np.array((0.45, 0.49, 0.57)) + noise(0.02)
    band = np.exp(-(((u - 0.82) / 0.13) ** 6))
    tail = tail * (1 - band[..., None]) + np.array((0.08, 0.08, 0.10)) * band[..., None]
    tail[u > 0.97] = np.array((0.30, 0.31, 0.34))
    img = np.zeros((512, 512, 3), np.float32)
    img[0:N, 0:N] = body
    img[0:N, N:] = neck
    img[N:, 0:N] = wing
    img[N:, N:] = tail
    img = np.clip(img, 0, 1)
    rgba = np.ones((512, 512, 4), np.float32)
    rgba[..., :3] = img
    im = bpy.data.images.new("PigeonAtlas", 512, 512)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = ATLAS
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    open(ATLAS + ".done", "w").close()


TILE = {"body": (0.0, 0.0), "neck": (0.5, 0.0), "wing": (0.0, 0.5), "tail": (0.5, 0.5)}


def tuv(tile, u, v):
    ox, oy = TILE[tile]
    return (ox + min(max(u, 0.004), 0.996) * 0.5, oy + min(max(v, 0.004), 0.996) * 0.5)


# ---------------------------------------------------------------- materials
def flat(name, col, rough=0.6, metal=0.0, em=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def plumage(name, double_sided, rough=0.75):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = not double_sided
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(ATLAS)
    t.interpolation = "Linear"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    return m


MATS = ["Plumage", "PlumageDS", "Bill", "Cere", "Eye", "Pupil", "Leg", "Claw"]


def make_materials():
    d = {
        "Plumage": plumage("M_Plumage", False),
        "PlumageDS": plumage("M_PlumageDS", True),
        "Bill": flat("M_Bill", (0.07, 0.065, 0.065), 0.5),
        "Cere": flat("M_Cere", (0.80, 0.78, 0.74), 0.6),
        "Eye": flat("M_Eye", (0.85, 0.30, 0.03), 0.25),
        "Pupil": flat("M_Pupil", (0.01, 0.01, 0.01), 0.2),
        "Leg": flat("M_Leg", (0.62, 0.10, 0.13), 0.65),
        "Claw": flat("M_Claw", (0.10, 0.09, 0.09), 0.6),
    }
    return d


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
        """rings: list of [(co, uv, weights)] with equal counts (closed rings)."""
        faces = []
        vr = [[self.v(co, w) for co, uv, w in r] for r in rings]
        n = len(rings[0])
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                wrap = lambda uv: (uv[0] + 0.5, uv[1]) if j == 0 else uv   # seam: u runs to the end of the tile
                fc = self.f([vr[k][i], vr[k][j], vr[k + 1][j], vr[k + 1][i]],
                            [rings[k][i][1], wrap(rings[k][j][1]), wrap(rings[k + 1][j][1]), rings[k + 1][i][1]], mat, smooth)
                faces.append(fc)
        for ring, vs, on, rev in ((rings[0], vr[0], close_start, True), (rings[-1], vr[-1], close_end, False)):
            if on:
                c = sum((co for co, _, _ in ring), Vector()) / n
                cv = self.v(c, ring[0][2])
                for i in range(n):
                    j = (i + 1) % n
                    tri = [vs[j], vs[i], cv] if rev else [vs[i], vs[j], cv]
                    faces.append(self.f(tri, [ring[i][1], ring[j][1], ring[i][1]], mat, smooth))
        self.closed += [f for f in faces if f]

    def ellipsoid(self, c, r, mat, w, tile="body", seg=10, rings=6, uvr=(0.3, 0.7)):
        faces, grid = [], []
        for k in range(rings + 1):
            ph = math.pi * k / rings
            row = []
            for i in range(seg):
                th = 2 * math.pi * i / seg
                co = Vector((c[0] + r[0] * math.sin(ph) * math.cos(th), c[1] + r[1] * math.sin(ph) * math.sin(th), c[2] + r[2] * math.cos(ph)))
                row.append(self.v(co, w))
            grid.append(row)
        uvf = lambda i, k: tuv(tile, uvr[0] + (uvr[1] - uvr[0]) * i / seg, uvr[0] + (uvr[1] - uvr[0]) * k / rings)
        for k in range(rings):
            for i in range(seg):
                j = (i + 1) % seg
                tri = k in (0, rings - 1)
                if k == 0:
                    fc = self.f([grid[0][i], grid[1][i], grid[1][j]], [uvf(i, 0), uvf(i, 1), uvf(j, 1)], mat, True)
                elif k == rings - 1:
                    fc = self.f([grid[k][i], grid[k + 1][i], grid[k][j]], [uvf(i, k), uvf(i, k + 1), uvf(j, k)], mat, True)
                else:
                    fc = self.f([grid[k][i], grid[k + 1][i], grid[k + 1][j], grid[k][j]], [uvf(i, k), uvf(i, k + 1), uvf(j, k + 1), uvf(j, k)], mat, True)
                faces.append(fc)
        self.closed += [f for f in faces if f]

    def tube(self, a, b, ra, rb, mat, w, seg=6, cap=True, tile="body"):
        """Tapered cylinder from a to b (flat colour materials)."""
        d = (Vector(b) - Vector(a))
        L = d.length
        q = d.to_track_quat("Z", "Y")
        rings = []
        for p, r in ((a, ra), (b, rb)):
            ring = []
            for i in range(seg):
                th = 2 * math.pi * i / seg
                ring.append((Vector(p) + q @ Vector((r * math.cos(th), r * math.sin(th), 0)), (0.5, 0.5), w))
            rings.append(ring)
        self.loft(rings, mat, smooth=True, close_start=cap, close_end=cap)

    def finish(self, mats):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.closed)
        me = bpy.data.meshes.new("PigeonMesh")
        self.bm.to_mesh(me)
        self.bm.free()
        for m in MATS:
            me.materials.append(mats[m])
        ob = bpy.data.objects.new("PigeonMesh", me)
        bpy.context.scene.collection.objects.link(ob)
        for n in BONES:
            ob.vertex_groups.new(name=n)
        return ob


def blend(a, b, t, ka, kb):
    return {ka: 1 - t, kb: t} if 0 < t < 1 else ({ka: 1.0} if t <= 0 else {kb: 1.0})


# ---------------------------------------------------------------- body parts
def ring_pts(c, tangent, rx, rz_, n, vt, tile, wts, flat_bottom=0.85):
    """Ring around centre c, perpendicular to tangent (YZ plane). rx = half width, rz_ = half height."""
    t = Vector(tangent).normalized()
    nrm = Vector((0, -t.z, t.y))
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        h = rz_ * (1 if math.cos(a) >= 0 else flat_bottom)
        co = Vector(c) + Vector((rx * math.sin(a), 0, 0)) + nrm * (h * math.cos(a))
        out.append((co, tuv(tile, i / n, vt), wts))
    return out


def build_body(K):
    n = 14
    # (y, half-width, z-centre, half-height, weights, v, tile)
    st = [
        (-0.108, 0.014, 0.134, 0.016, {"Body": 1}, 0.0, "body"),
        (-0.080, 0.040, 0.134, 0.044, {"Body": 1}, 0.15, "body"),
        (-0.040, 0.062, 0.130, 0.066, {"Body": 1}, 0.35, "body"),
        (0.000, 0.071, 0.131, 0.073, {"Body": 0.7, "Spine": 0.3}, 0.5, "body"),
        (0.040, 0.070, 0.136, 0.072, {"Body": 0.2, "Spine": 0.8}, 0.65, "body"),
        (0.072, 0.062, 0.147, 0.068, {"Spine": 0.8, "Neck1": 0.2}, 0.12, "neck"),
        (0.094, 0.050, 0.156, 0.056, {"Spine": 0.5, "Neck1": 0.5}, 0.2, "neck"),
        (0.108, 0.034, 0.166, 0.040, {"Spine": 0.2, "Neck1": 0.8}, 0.32, "neck"),
    ]
    rings = []
    for (y, hw, zc, hh, w, v, tile) in st:
        rings.append(ring_pts((0, y, zc), (0, 1, 0), hw, hh, n, v, tile, w))
    K.loft(rings, "Plumage", smooth=True)
    # neck (slim) with iridescent gradient: from chest to head
    pts = [((0, 0.088, 0.160), (0, 0.4, 0.5), 0.034, 0.034, {"Neck1": 0.6, "Spine": 0.4}, 0.30),
           ((0, 0.097, 0.176), (0, 0.3, 0.8), 0.029, 0.029, {"Neck1": 1}, 0.50),
           ((0, 0.103, 0.194), (0, 0.15, 1), 0.025, 0.025, {"Neck1": 0.4, "Neck2": 0.6}, 0.72),
           ((0, 0.110, 0.211), (0, 0.2, 1), 0.023, 0.023, {"Neck2": 0.6, "Head": 0.4}, 0.9),
           ((0, 0.116, 0.220), (0, 0.4, 0.6), 0.024, 0.024, {"Head": 1}, 1.0)]
    nr = [ring_pts(c, t, rx, rz_, 10, v, "neck", w, 1.0) for c, t, rx, rz_, w, v in pts]
    K.loft(nr, "Plumage", smooth=True, close_start=False, close_end=False)
    # head
    K.ellipsoid((0, 0.121, 0.222), (0.0215, 0.030, 0.0225), "Plumage", {"Head": 1}, "body", 10, 6, (0.4, 0.6))
    # bill + cere + eyes
    for z in (1,):
        K.tube((0, 0.145, 0.221), (0, 0.170, 0.2175), 0.0052, 0.0016, "Bill", {"Head": 1}, 5)
    K.ellipsoid((0, 0.1485, 0.2245), (0.0062, 0.0075, 0.0042), "Cere", {"Head": 1}, "body", 6, 4)
    for sx in (-1, 1):
        K.ellipsoid((sx * 0.0185, 0.127, 0.2275), (0.0058, 0.0058, 0.0058), "Eye", {"Head": 1}, "body", 6, 4)
        K.ellipsoid((sx * 0.0228, 0.1275, 0.2275), (0.0028, 0.0030, 0.0030), "Pupil", {"Head": 1}, "body", 5, 3)


def wing_edges(x):
    """Planform in the T-pose (x = distance from body centre): (leading y, trailing y)."""
    pts_le = [(0.045, 0.035), (0.115, 0.038), (0.20, 0.034), (0.28, 0.022), (0.335, 0.0), (0.36, -0.02)]
    pts_te = [(0.045, -0.055), (0.115, -0.066), (0.18, -0.078), (0.235, -0.074), (0.29, -0.052), (0.335, -0.03), (0.36, -0.026)]
    def interp(p, xx):
        for (x0, y0), (x1, y1) in zip(p[:-1], p[1:]):
            if x0 <= xx <= x1:
                return y0 + (y1 - y0) * (xx - x0) / (x1 - x0)
        return p[-1][1]
    return interp(pts_le, x), interp(pts_te, x)


def wing_weights(x, m):
    side = "L" if m < 0 else "R"
    a, b, c = ("Wing%d.%s" % (i, side) for i in (1, 2, 3))
    if x < 0.10:
        return {a: 1.0}
    if x < 0.13:
        return {a: 1 - (x - 0.10) / 0.03, b: (x - 0.10) / 0.03}
    if x < 0.185:
        return {b: 1.0}
    if x < 0.215:
        return {b: 1 - (x - 0.185) / 0.03, c: (x - 0.185) / 0.03}
    return {c: 1.0}


def build_wing(K, m):
    """One wing plate (m = -1 left, +1 right): scalloped trailing edge, slight camber; faces up in T-pose."""
    NX, NC = 36, 6
    xs = [0.045 + (0.36 - 0.045) * i / (NX - 1) for i in range(NX)]
    grid = []
    for i, x in enumerate(xs):
        le, te = wing_edges(x)
        tooth = 0.0
        if x > 0.085:
            tooth = 0.010 * (1 if i % 2 == 0 else 0)       # feather scallops on the trailing edge
        row = []
        for c in range(NC):
            tt = c / (NC - 1)
            y = le + (te - le) * tt - (tooth if c == NC - 1 else 0.0)
            cam = 0.006 * (1 - tt) - 0.010 * tt * tt * 1.2
            z = WZ + cam + (0.0012 if i % 2 else 0.0)
            vv = K.v((m * x, y, z), wing_weights(x, m))
            row.append((vv, (min((x - 0.045) / 0.315, 1.0), tt)))
        grid.append(row)
    faces = []
    for i in range(NX - 1):
        for c in range(NC - 1):
            a, b, cc, d = grid[i][c], grid[i + 1][c], grid[i + 1][c + 1], grid[i][c + 1]
            vs = [a[0], b[0], cc[0], d[0]]
            uvs = [tuv("wing", *a[1]), tuv("wing", *b[1]), tuv("wing", *cc[1]), tuv("wing", *d[1])]
            if m > 0:      # right wing winds the other way; keep normals up
                vs.reverse(); uvs.reverse()
            fc = K.f(vs, uvs, "PlumageDS", False)
            faces.append(fc)
    # normal up in T-pose (right wing: x increasing, y decreasing with c -> (+x) x (-y) = -z, so flip)
    for fc in faces:
        if fc and fc.normal.z < 0:
            pass
    return faces


def build_tail(K):
    n = 11
    for i in range(n):
        a = math.radians(-24 + 48 * i / (n - 1))
        L, w0, w1 = 0.100, 0.012, 0.0185
        base = Vector((0, -0.085, 0.140))
        d = Vector((math.sin(a), -math.cos(a), -0.12)).normalized()
        side = Vector((math.cos(a), math.sin(a), 0))
        lift = 0.0012 * (i % 2)
        segs = 5
        rows = []
        for k in range(segs + 1):
            t = k / segs
            c = base + d * (L * t) + Vector((0, 0, lift - 0.004 * t))
            w = (w0 + (w1 - w0) * t) / 2
            rows.append((K.v(c - side * w, {"Tail": 1}), K.v(c + side * w, {"Tail": 1}), t))
        for k in range(segs):
            (a0, b0, t0), (a1, b1, t1) = rows[k], rows[k + 1]
            K.f([a0, a1, b1, b0], [tuv("tail", t0, 0.1), tuv("tail", t1, 0.1), tuv("tail", t1, 0.9), tuv("tail", t0, 0.9)], "PlumageDS", False)


def build_legs(K):
    for m, sx in (("L", -1), ("R", 1)):
        L1, L2, F = "Leg1." + m, "Leg2." + m, "Foot." + m
        K.ellipsoid((sx * 0.042, 0.012, 0.095), (0.019, 0.030, 0.030), "Plumage", {L1: 1}, "body", 8, 5, (0.2, 0.5))   # feathered thigh
        K.ellipsoid((sx * 0.039, 0.016, 0.062), (0.0115, 0.0145, 0.026), "Plumage", {L1: 0.3, L2: 0.7}, "body", 7, 4, (0.2, 0.5))
        K.tube((sx * 0.037, 0.004, 0.056), (sx * 0.037, 0.0, 0.008), 0.0042, 0.0034, "Leg", {F: 1}, 6)
        base = Vector((sx * 0.037, 0.0, 0.007))
        for ang, ln in ((-30, 0.028), (0, 0.032), (30, 0.028), (180, 0.019)):
            a = math.radians(ang)
            tip = base + Vector((math.sin(a) * ln, math.cos(a) * ln, -0.0045))
            K.tube(base, tip, 0.0032, 0.0022, "Leg", {F: 1}, 5)
            K.tube(tip, tip + Vector((math.sin(a) * 0.004, math.cos(a) * 0.004, -0.0015)), 0.0022, 0.0006, "Claw", {F: 1}, 4, cap=False)


# ---------------------------------------------------------------- armature + animation
def build_armature():
    arm = bpy.data.armatures.new("PigeonArmature")
    ob = bpy.data.objects.new("PigeonArmature", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n in BONES:
        h, t, p = BONE_DEF[n]
        b = arm.edit_bones.new(n)
        b.head, b.tail = h, t
        b.roll = 0.0
    for n in BONES:
        p = BONE_DEF[n][2]
        if p:
            arm.edit_bones[n].parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def rad(d):
    return math.radians(d)


class Pose:
    """Sets bone rotations (quaternions) + locations, then keys every bone for the frame."""
    def __init__(self, arm):
        self.arm = arm
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def reset(self):
        for pb in self.arm.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)

    def r(self, name, x=0, y=0, z=0):
        """Euler degrees in the bone's rest frame (X, Y, Z applied in that order)."""
        self.arm.pose.bones[name].rotation_quaternion = Matrix(
            Matrix.Rotation(rad(z), 3, "Z") @ Matrix.Rotation(rad(y), 3, "Y") @ Matrix.Rotation(rad(x), 3, "X")).to_quaternion()

    def loc(self, name, x=0, y=0, z=0):
        self.arm.pose.bones[name].location = (x, y, z)

    def wing(self, side, segs, d=0.0):
        """segs = 3 x (lift, sweep, twist) degrees: lift = tip up, sweep = tip back, twist about the bone (plate hangs down for +).
        Each segment's rotation is expressed in the untwisted wing frame (conjugated by the parents' twist), so a
        folded wing with vertical plates still folds in the horizontal plane. d = outward shift of the shoulder."""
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


def fold(P, a=1.0):
    """Folded wings lying on the body side (Z-fold), a = 1 folded .. 0 spread (blend by hand-tuned numbers)."""
    for side in ("L", "R"):
        P.wing(side, ((-4 * a, 98 * a, 80 * a), (2 * a, -176 * a, 0), (4 * a, 176 * a, -8 * a)), d=0.012 * a)


def make_actions(arm):
    P = Pose(arm)
    act = {}

    def action(name, fps_frames, fn, loop=True):
        a = bpy.data.actions.new(name)
        a.use_fake_user = True
        arm.animation_data_create()
        arm.animation_data.action = a
        P.reset()
        for f in fps_frames:
            P.reset()
            fn(f)
            P.key(f)
        act[name] = a
        return a

    # Idle: 2 s, folded wings, breathing + slow head glance
    def idle(f):
        t = f / 48.0
        fold(P)
        br = math.sin(2 * math.pi * t * 2)
        P.r("Spine", 1.2 * br)
        P.r("Neck1", -2 + 2 * math.sin(2 * math.pi * t))
        P.r("Head", 3 * math.sin(2 * math.pi * t))
        P.r("Neck2", 0, 0, 14 * math.sin(2 * math.pi * t * 1.0))
        P.r("Head", 3 * math.sin(2 * math.pi * t), 0, 18 * math.sin(2 * math.pi * t))
        P.r("Tail", 1.0 * math.sin(2 * math.pi * t * 2))
        P.loc("Root", 0, 0, 0.0006 * br)
    action("Idle", list(range(0, 49, 6)), idle)

    # Walk: 0.5 s per cycle (12 frames), alternating legs, head bob sawtooth
    def walk(f):
        ph = f / 12.0
        fold(P)
        for side, off in (("L", 0.0), ("R", 0.5)):
            p = (ph + off) % 1.0
            sw = math.sin(2 * math.pi * p)
            lift = max(0.0, math.cos(2 * math.pi * p))
            P.r("Leg1." + side, 22 * sw)
            P.r("Leg2." + side, -10 * lift + -5)
            P.r("Foot." + side, -12 * sw - 12 * lift + 10)
        s = (ph % 1.0)
        bob = (1 - 2 * s) if s < 0.5 else (1 - 2 * (1 - s)) * -1.0   # saw: head thrust forward then hold
        saw = 2 * s - 1 if s < 0.5 else 1 - 2 * (s - 0.5) * 1.0
        k = -(math.cos(2 * math.pi * ph))
        P.r("Neck1", -9 * k)
        P.r("Neck2", 14 * k)
        P.r("Head", -6 * k)
        P.r("Spine", 2 * math.sin(2 * math.pi * ph * 2))
        P.loc("Root", 0, 0, 0.0012 * abs(math.sin(2 * math.pi * ph)))
        P.r("Body", 0, 0, 3 * math.sin(2 * math.pi * ph))
    action("Walk", list(range(0, 13, 2)), walk)

    # Flap: 0.25 s (6 frames @ 24 fps): downstroke = extended wings, upstroke = flexed
    def flap(f):
        ph = f / 6.0
        c = math.cos(2 * math.pi * ph)           # +1 top of upstroke
        sn = math.sin(2 * math.pi * ph)
        up = max(0.0, c)
        for side in ("L", "R"):
            P.wing(side, ((48 * c, 8 + 10 * up, -6 * sn), (34 * math.cos(2 * math.pi * ph - 0.5), 12 * up, 0), (26 * math.cos(2 * math.pi * ph - 1.0), 6 + 26 * up, 14 * sn)))
        for side in ("L", "R"):
            P.r("Leg1." + side, -50)
            P.r("Leg2." + side, 55)
            P.r("Foot." + side, 25)
        P.r("Tail", -10 + 6 * c)
        P.r("Spine", 10 + 4 * c)
        P.r("Neck1", -12)
        P.r("Neck2", 8)
        P.loc("Root", 0, 0, 0.012 * -c)
    action("Flap", list(range(0, 7)), flap)

    # Glide: 2 s, wings out with slight dihedral, tail fanned, legs tucked
    def glide(f):
        t = f / 48.0
        w = math.sin(2 * math.pi * t)
        for side in ("L", "R"):
            P.wing(side, ((12 + 2 * w, 6, 0), (8 + 3 * w, 6, 0), (5 + 5 * w, 14, -4)))
            P.r("Leg1." + side, -60)
            P.r("Leg2." + side, 60)
            P.r("Foot." + side, 30)
        P.r("Tail", -4 + 2 * w)
        P.r("Spine", 4)
        P.r("Neck1", -10)
        P.r("Neck2", 6)
        P.r("Body", 0, 0, 1.5 * w)
    action("Glide", list(range(0, 49, 8)), glide)

    # Land: 0.625 s one-shot: flare (wings up and forward, body pitched up, legs forward) -> touchdown -> fold to Idle pose
    def land(f):
        t = f / 15.0
        flare = math.sin(math.pi * min(t / 0.6, 1.0)) if t < 0.6 else 0.0
        beat = 0.5 + 0.5 * math.cos(2 * math.pi * t * 2.0) if t < 0.55 else 0.0
        fold_amt = min(max((t - 0.5) / 0.5, 0.0), 1.0)
        for side in ("L", "R"):
            spread = 1 - fold_amt
            P.wing(side, (((58 * flare + 10 + 20 * beat) * spread - 4 * fold_amt, -10 * spread + 98 * fold_amt, 80 * fold_amt),
                          ((30 * flare + 10 * beat) * spread + 2 * fold_amt, -10 * spread - 176 * fold_amt, 0),
                          ((22 * flare) * spread + 4 * fold_amt, -6 * spread + 176 * fold_amt, -8 * fold_amt)), d=0.012 * fold_amt)
            P.r("Leg1." + side, 40 * (1 - fold_amt) * flare + 0 * fold_amt - 40 * (1 - flare) * (1 - fold_amt))
            P.r("Leg2." + side, -35 * flare * (1 - fold_amt))
            P.r("Foot." + side, 15 * flare)
        P.r("Spine", 38 * flare * (1 - fold_amt))
        P.r("Tail", 25 * flare * (1 - fold_amt))
        P.r("Neck1", -22 * flare)
        P.r("Neck2", 10 * flare)
        P.loc("Root", 0, 0, 0.05 * flare * (1 - fold_amt))
    action("Land", [0, 3, 6, 9, 12, 15], land)
    return act


def to_nla(arm, acts):
    """One NLA track per action so the glTF exporter writes them as separate named animations."""
    ad = arm.animation_data
    ad.action = None
    for name, a in acts.items():
        tr = ad.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, int(a.frame_range[0]), a)
        st.name = name


def main():
    C.lower_priority()
    C.reset_scene()
    sc = bpy.context.scene
    sc.render.fps = 24
    make_atlas()
    mats = make_materials()
    K = Kit()
    build_body(K)
    build_wing(K, -1)
    build_wing(K, 1)
    build_tail(K)
    build_legs(K)
    mesh = K.finish(mats)
    arm = build_armature()
    mesh.parent = arm
    mod = mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    bpy.context.view_layer.update()
    acts = make_actions(arm)
    sc.frame_start, sc.frame_end = 0, 48
    to_nla(arm, acts)
    tris = sum(len(p.vertices) - 2 for p in mesh.data.polygons)
    dims = mesh.dimensions
    print("PIGEON tris", tris, "dims", tuple(round(x, 3) for x in dims))
    # save a blend for pose previews / debugging
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.ROOT, "data", "raw", "pigeon", "pigeon.blend"))
    kw = dict(filepath=OUT[:-4] + ".tmp.glb", export_format="GLB", export_yup=True, export_apply=False, export_cameras=False, export_lights=False,
              export_materials="EXPORT", export_animations=True, export_skins=True, export_animation_mode="NLA_TRACKS",
              export_force_sampling=True, export_optimize_animation_size=True, export_image_format="AUTO")
    bpy.ops.export_scene.gltf(**kw)
    os.replace(OUT[:-4] + ".tmp.glb", OUT)
    print("WROTE", OUT, os.path.getsize(OUT))
    sys.path.insert(0, os.path.join(HERE, ".."))
    import write_manifest   # keep manifest byte sizes equal to the files on disk
    write_manifest.main()


main()
