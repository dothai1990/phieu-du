"""Build web/assets/landmarks.glb: ThapRua, CauTheHuc, DenNgocSon, ThapBut (+ islets, trees) + the iconic buildings (iconic.py).

Run: blender -b -t 3 --python pipeline/landmarks/build_landmarks.py
Env: LANDMARKS_OUT=<path.glb> writes elsewhere (no manifest update); LANDMARKS_ICONIC=0 leaves out iconic.py buildings.
Positions come from data/raw/landmarks/osm.json (fetch_osm.py) through geo.py; sizes in docs/research/landmarks.md.
"""
import json, math, os, random, sys
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as C
from bl_common import Builder, geo

DEFAULT_OUT = os.path.join(C.ROOT, "web", "assets", "landmarks.glb")
OUT = os.path.abspath(os.environ.get("LANDMARKS_OUT", DEFAULT_OUT))
OSM = json.load(open(os.path.join(C.ROOT, "data", "raw", "landmarks", "osm.json"), encoding="utf-8"))
EL = {(e["type"], e["id"]): e for e in OSM["elements"]}
GROUND = 0.0
ISLET_TOP = 0.30     # islet surface; lake water is at geo.WATER_Y = -0.6
Rz = lambda a: Matrix.Rotation(a, 4, "Z")
Tr = lambda *v: Matrix.Translation(v)


def way_pts(i):
    """OSM way -> Blender world (x, y) list (closed ring without the repeated last point)."""
    g = [geo.to_blender(p["lat"], p["lon"])[:2] for p in EL[("way", i)]["geometry"]]
    return g[:-1] if g[0] == g[-1] else g


def centroid(pts):
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


# ---------------------------------------------------------------- shared pieces
def islet(B, S, outline, top, rng, bottom=-1.5, lip=0.55, rock_w=0.9, land=False):
    """Rock-rimmed islet/mound from an outline (local coords): grass top, lumpy rock skirt going below the water."""
    pts = ccw(C.densify(outline, 1.8))
    n = len(pts)
    cx, cy = centroid(pts)
    jit = [(rng.uniform(-0.25, 0.3), rng.uniform(-0.12, 0.12)) for _ in range(n)]
    rings = [  # (offset, z)
        (-lip, top), (0.0, top - 0.12), (rock_w * 0.5, top - 0.7 if not land else top - 0.6), (rock_w, bottom)]
    R = []
    for k, (off, z) in enumerate(rings):
        base = C.offset_ring(pts, off) if abs(off) > 1e-6 else pts
        R.append([(p[0] + (jit[i][0] * min(1, k) * (1 if k else 0)) * (p[0] - cx) / max(1.0, math.hypot(p[0] - cx, p[1] - cy)),
                   p[1] + (jit[i][0] * min(1, k)) * (p[1] - cy) / max(1.0, math.hypot(p[0] - cx, p[1] - cy)),
                   z + jit[i][1] * (1 if 0 < k < 3 else 0)) for i, p in enumerate(base)])
    B.prism(S["grass"], [(p[0], p[1]) for p in R[0]], top, top, sides=False, bottom=False)
    for k in range(3):
        m = S["grass"] if k == 0 else S["rock"]
        for i in range(n):
            j = (i + 1) % n
            a, b, c, d = R[k][i], R[k][j], R[k + 1][j], R[k + 1][i]
            mid = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 0.35)
            B.oriented(m, [a, b, c, d], mid)
    if not land:
        B.prism(S["rock"], [(p[0], p[1]) for p in R[3]], bottom, bottom, sides=False, top=False)
    return R


def ccw(p):
    return C.ccw(p)


def tree(B, S, pos, kind, rng, h=7.0, M=None):
    """Trunk + canopy of alpha leaf cards (same look as the city trees). kind: banyan | round | willow. pos = (x, y, ground z)."""
    x, y, z = pos
    M = M or Matrix.Identity(4)
    lc = S["leafcard"]

    def cards(n, cx, cy, cz, rad, rz, size, tilt=0.8):
        for _ in range(n):
            a, r = rng.uniform(0, 6.28), rad * math.sqrt(rng.random())
            dz = rng.uniform(-1, 1) * rz * math.sqrt(max(0.0, 1 - (r / rad) ** 2))
            s = size * rng.uniform(0.75, 1.2)
            B.card(lc, (cx + math.cos(a) * r, cy + math.sin(a) * r, cz + dz), s, s * 0.85, rng.uniform(0, 3.14), rng.uniform(-tilt, tilt), M)

    if kind == "banyan":
        B.cyl(S["bark"], (x, y, z - 0.2), 0.7, 0.45, 3.0, seg=9, M=M)
        for i in range(4):  # buttress roots
            a = rng.uniform(0, 6.28)
            B.cyl(S["bark"], (x + math.cos(a) * 0.8, y + math.sin(a) * 0.8, z - 0.2), 0.2, 0.07, 1.8, seg=5, M=M)
        cards(70, x, y, z + 5.4, 4.0, 2.4, 1.7)
        for i in range(7):  # aerial roots
            a = rng.uniform(0, 6.28)
            r = rng.uniform(1.5, 3.2)
            B.cyl(S["bark"], (x + math.cos(a) * r, y + math.sin(a) * r, z + 0.8), 0.02, 0.04, 2.6, seg=4, M=M, cap_top=False, cap_bot=False)
    elif kind == "willow":
        B.cyl(S["bark"], (x, y, z - 0.2), 0.3, 0.2, 3.4, seg=7, M=M)
        top = z + 3.2
        cards(18, x, y, top + 0.6, 1.5, 0.9, 1.0)
        for i in range(26):  # drooping strands = tall narrow cards
            a, r = rng.uniform(0, 6.28), rng.uniform(0.8, 2.2)
            ln = rng.uniform(1.4, 2.4)
            B.card(lc, (x + math.cos(a) * r, y + math.sin(a) * r, top + 0.3 - ln / 2), 0.35, ln / 2, rng.uniform(0, 3.14), rng.uniform(-0.15, 0.15), M)
    else:
        B.cyl(S["bark"], (x, y, z - 0.2), 0.25, 0.16, h * 0.55, seg=7, M=M)
        cards(34, x, y, z + h * 0.62, 1.9, h * 0.22, 1.25)


def horn(B, m, pos, direction, length, r0, M=None):
    """Upturned eave tip / ridge finial (cone pointing along `direction`)."""
    q = Vector(direction).to_track_quat("Z", "Y").to_matrix().to_4x4()
    T = Tr(*pos) @ q
    B.cyl(m, (0, 0, 0), r0, 0.0, length, seg=5, M=(M @ T if M else T), cap_bot=False)


def ridge_orn(B, S, M, ridge_len, z, width=0.4):
    """Ridge cap, end finials and a central sun-disc flanked by two dragons (stylised)."""
    B.box(S["roof"], (0, 0, z + 0.15), (ridge_len, width, 0.3), M)
    for s in (-1, 1):
        horn(B, S["roof"], (s * (ridge_len / 2), 0, z + 0.25), (s * 0.7, 0, 1.0), 1.1, 0.16, M)
        horn(B, S["roof"], (s * (ridge_len / 4), 0, z + 0.3), (s * 0.5, 0, 1.0), 0.6, 0.1, M)
    disc = Matrix.Rotation(math.pi / 2, 4, "X")
    B.cyl(S["gold"], (0, 0, 0), 0.42, 0.42, 0.06, seg=14, M=(M @ Tr(0, -0.03, z + 0.85) @ disc))


def railing(B, S, zf, M, hx, hy, post_h=0.6, step=0.5, m=None):
    """Roof-edge balustrade: posts every `step` + top rail, on a rectangle (±hx, ±hy) following roof height zf."""
    m = m or S["stone"]
    per = []
    n_x, n_y = max(2, int(2 * hx / step)), max(2, int(2 * hy / step))
    for i in range(n_x):
        t = -hx + 2 * hx * i / n_x
        per += [(t, -hy), (-t, hy)]
    for j in range(n_y):
        t = -hy + 2 * hy * j / n_y
        per += [(hx, t), (-hx, -t)]
    for (x, y) in per:
        z = zf(x, y)
        B.box(m, (x, y, z + post_h / 2), (0.07, 0.07, post_h), M)
    for sgn in (-1, 1):
        for (x0, y0, x1, y1) in ((-hx, sgn * hy, hx, sgn * hy), (sgn * hx, -hy, sgn * hx, hy)):
            k = 8
            for i in range(k):
                xa, ya = x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k
                xb, yb = x0 + (x1 - x0) * (i + 1) / k, y0 + (y1 - y0) * (i + 1) / k
                zm = zf((xa + xb) / 2, (ya + yb) / 2) + post_h
                B.box(m, ((xa + xb) / 2, (ya + yb) / 2, zm), (abs(xb - xa) + 0.08, abs(yb - ya) + 0.08, 0.06), M)


# ---------------------------------------------------------------- Tháp Rùa
def build_thap_rua(S):
    """Geometry/materials live in thaprua.py (modelled from the Commons photos, docs/research/thaprua.md)."""
    import thaprua
    ring = way_pts(9566428)
    tw = way_pts(178995269)
    ox, oy = centroid(tw)
    B = Builder("ThapRua", (ox, oy, 0))
    thaprua.build(B, S, [B.w2l(*p) for p in ring], ISLET_TOP, random.Random(1))
    return B


# ---------------------------------------------------------------- Cầu Thê Húc
def build_the_huc(S):
    g = way_pts(9566542)           # [shore end, islet end]
    (ax, ay), (bx, by) = g
    mx, my = (ax + bx) / 2, (ay + by) / 2
    yaw = math.atan2(by - ay, bx - ax)
    Lb = math.hypot(bx - ax, by - ay)
    B = Builder("CauTheHuc", (mx, my, 0), yaw)
    import thehuc
    thehuc.build_bridge(B, S, Lb)       # geometry modelled from photos: pipeline/landmarks/thehuc.py
    return B, yaw, (ax, ay), (bx, by)


# ---------------------------------------------------------------- Đền Ngọc Sơn
def temple_hall(B, S, c, yaw, D, Wd, floor_z, wall_h=3.4, roofH=2.0):
    """Hall facing +x (local): stone plinth, ochre walls, red doors + colonnade, curved terracotta hip roof with ridge ornaments."""
    M = Tr(c[0], c[1], 0) @ Rz(yaw)
    B.box(S["stone"], (0, 0, floor_z + 0.25), (D + 1.4, Wd + 1.4, 0.5), M)
    zp = floor_z + 0.5
    t = 0.3
    # back + side walls ochre, front: red door wall with 4 door openings
    B.wall(S["plaster_ochre"], Wd, wall_h, [], t, zp, M=M @ Tr(-D / 2, 0, 0) @ Rz(-math.pi / 2))
    B.wall(S["plaster_ochre"], D - 2 * t, wall_h, [], t, zp, M=M @ Tr(0, -Wd / 2, 0))
    B.wall(S["plaster_ochre"], D - 2 * t, wall_h, [], t, zp, M=M @ Tr(0, Wd / 2, 0) @ Rz(math.pi))
    nd = 4
    sp = (Wd - 1.0) / nd
    holes = [[(-Wd / 2 + 0.5 + sp * (i + 0.5) + dx, zp + z) for dx, z in ((-0.55, 0.1), (0.55, 0.1), (0.55, 2.5), (-0.55, 2.5))] for i in range(nd)]
    B.wall(S["red"], Wd, wall_h, holes, t, zp, M=M @ Tr(D / 2 - t, 0, 0) @ Rz(math.pi / 2))
    B.box(S["dark"], (0, 0, zp + wall_h / 2), (D - 0.8, Wd - 0.8, wall_h), M)
    for i in range(nd):                                    # door lattice: bars + rails inside each opening
        yc = -Wd / 2 + 0.5 + sp * (i + 0.5)
        for k in range(7):
            B.box(S["red"], (D / 2 - t + 0.12, yc - 0.5 + k / 6, zp + 1.35), (0.05, 0.05, 2.4), M)
        for zz in (0.5, 1.4, 2.35):
            B.box(S["red"], (D / 2 - t + 0.12, yc, zp + zz), (0.06, 1.1, 0.06), M)
    # colonnade on the front + sides (red), lintel beam
    nc = 5
    for i in range(nc):
        y = -Wd / 2 + 0.2 + (Wd - 0.4) * i / (nc - 1)
        B.cyl(S["red"], (D / 2 + 0.55, y, zp), 0.17, 0.15, wall_h, seg=8, M=M)
    for s in (-1, 1):
        for x in (D / 2 + 0.55, 0.0, -D / 2 + 0.3):
            B.cyl(S["red"], (x, s * (Wd / 2 + 0.55), zp), 0.17, 0.15, wall_h, seg=8, M=M)
    B.box(S["red"], (D / 2 + 0.55, 0, zp + wall_h - 0.1), (0.3, Wd + 1.1, 0.3), M)
    for s in (-1, 1):
        B.box(S["red"], (0.0, s * (Wd / 2 + 0.55), zp + wall_h - 0.1), (D + 1.4, 0.3, 0.3), M)
    zr = zp + wall_h
    over = 0.9
    MR = M @ Rz(math.pi / 2)
    B.roof(S["roof"], Wd + 1.4, D + 1.4, roofH, over=over, flare=0.65, curl=0.8, ridge=(Wd - D) / 2 + 0.6, thick=0.18, M=MR, z0=zr, under=S["red"])
    # ridge ornaments: ridge runs along local y here
    ridge_orn(B, S, M @ Rz(math.pi / 2), (Wd - D) + 1.2, zr + roofH - 0.12)
    return zr + roofH


def build_ngoc_son(S, br_yaw, br_b):
    ring = way_pts(39168425)
    tw = way_pts(178995262)
    ox, oy = centroid(tw)
    B = Builder("DenNgocSon", (ox, oy, 0))
    rng = random.Random(3)
    # temple roofs only: weathered grey-brown yin-yang tiles (gallery DenNgocSon/01). M_RoofTile stays for the French red roofs.
    S = dict(S, roof=C.mat("M_TempleRoof", "RoofingTiles006", tint=(0.40, 0.31, 0.26), rough=0.85, tile=1.6, mono=True))
    out = [B.w2l(*p) for p in ring]
    islet(B, S, out, ISLET_TOP, rng)
    zf0 = ISLET_TOP
    # courtyard paving (temple footprint from OSM)
    court = [B.w2l(*p) for p in tw]
    B.prism(S["paving"], ccw(court), zf0, zf0 + 0.06, bottom=False)
    zc = zf0 + 0.06
    ang = math.radians(6.0)
    # two joined halls: Bai duong (front, east) and Hau cung (rear, west)
    cA = B.w2l(*(ox + 5.5, oy - 0.5))
    cB = B.w2l(*(ox - 6.5, oy - 0.5))
    temple_hall(B, S, cA, ang, 6.4, 10.5, zc, 3.8, 2.4)
    temple_hall(B, S, cB, ang, 6.8, 9.0, zc, 3.6, 2.2)
    # incense burner
    p = B.w2l(ox + 12.0, oy - 0.5)
    B.cyl(S["stone_grey"], (p[0], p[1], zc), 0.45, 0.35, 0.9, seg=8)
    B.cyl(S["gold"], (p[0], p[1], zc + 0.9), 0.4, 0.0, 0.3, seg=8)
    # courtyard walls N/S with tiled cap
    for yy in (oy + 11.5, oy - 11.5):
        q = B.w2l(ox - 7.0, yy)
        B.box(S["plaster_ochre"], (q[0], q[1], zc + 0.8), (22.0, 0.35, 1.6))
        B.box(S["roof"], (q[0], q[1], zc + 1.7), (22.4, 0.6, 0.18))
    # Dac Nguyet Lau gate at the bridge landing (thehuc.py)
    import thehuc
    thehuc.dac_nguyet_lau(B, S, br_yaw, br_b, zc)
    # Tran Ba Dinh (OSM footprint centre)
    pc = B.w2l(*centroid(way_pts(178995271)))
    MP = Tr(pc[0], pc[1], 0) @ Rz(ang)
    B.box(S["stone"], (0, 0, zc + 0.3), (6.2, 6.2, 0.6), MP)
    zp = zc + 0.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.cyl(S["stone_grey"], (sx * 2.3, sy * 2.3, zp), 0.17, 0.15, 3.1, seg=8, M=MP)
            B.cyl(S["red"], (sx * 1.05, sy * 1.05, zp), 0.14, 0.12, 4.3, seg=8, M=MP)
    B.box(S["red"], (0, 0, zp + 3.0), (4.9, 4.9, 0.18), MP)
    B.roof(S["roof"], 5.0, 5.0, 0.8, over=1.4, flare=0.6, curl=0.9, ridge=0.1, thick=0.16, M=MP, z0=zp + 3.1, under=S["red"])
    B.box(S["plaster_ochre"], (0, 0, zp + 3.9 + 0.5), (2.3, 2.3, 1.0), MP)
    B.roof(S["roof"], 2.4, 2.4, 1.1, over=0.9, flare=0.5, curl=0.7, ridge=0.1, thick=0.14, M=MP, z0=zp + 4.9, under=S["red"])
    B.cyl(S["gold"], (0, 0, zp + 6.0), 0.1, 0.0, 0.6, seg=6, M=MP)
    # trees: banyan by the gate, willows over the water, a few more
    tree(B, S, B.w2l(ox + 8, oy + 14) + (zf0,), "banyan", rng, h=10)   # moved off the Dac Nguyet Lau gate (kept in view)
    for (dx, dy) in ((-17, 3), (-18, -11), (-14, 14), (-3, -23)):
        tree(B, S, B.w2l(ox + dx, oy + dy) + (zf0,), "willow", rng)
    for (dx, dy) in ((8, -9), (-9, 17), (12, -2), (-20, 11)):
        tree(B, S, B.w2l(ox + dx, oy + dy) + (zf0,), "round", rng, h=6)
    return B


# ---------------------------------------------------------------- Tháp Bút + Đài Nghiên
def build_thap_but(S, br_yaw, br_a):
    ring = way_pts(1580455261)
    ox, oy = centroid(ring)
    B = Builder("ThapBut", (ox, oy, 0))
    rng = random.Random(4)
    out = [B.w2l(*p) for p in ring]
    zm = 1.3
    islet(B, S, out, zm, rng, bottom=-0.3, lip=0.4, rock_w=1.0, land=True)
    st, stg = S["stone"], S["stone_grey"]
    B.box(st, (0, 0, zm + 0.25), (3.2, 3.2, 0.5))
    B.frustum(st, (0, 0, zm + 0.5), 2.4, 2.4, 2.0, 2.0, 1.4)
    z = zm + 1.9
    B.box(st, (0, 0, z + 0.1), (2.3, 2.3, 0.2))
    B.frustum(st, (0, 0, z + 0.2), 1.7, 1.7, 1.25, 1.25, 4.3)          # main shaft, tapering
    zs = z + 4.5
    # inscription: three carved characters stacked on the south face (-y), reads from the bridge
    B.box(S["dark"], (0, -0.74, z + 2.4), (0.6, 0.03, 2.0))
    for i in range(3):
        B.box(S["stone"], (0, -0.76, z + 3.15 - i * 0.65), (0.4, 0.03, 0.42))
    B.box(st, (0, 0, zs + 0.12), (1.5, 1.5, 0.24))
    B.frustum(st, (0, 0, zs + 0.24), 1.2, 1.2, 1.0, 1.0, 0.7)
    zb = zs + 0.94
    prof = [(0.62, 0.0), (0.72, 0.45), (0.6, 1.2), (0.38, 1.9), (0.16, 2.5), (0.0, 3.0)]   # inverted brush tip
    for (r0, h0), (r1, h1) in zip(prof[:-1], prof[1:]):
        B.cyl(st, (0, 0, zb + h0), r0, r1, h1 - h0, seg=10, cap_bot=False)
    tree(B, S, (-3.4, 4.2, zm - 0.2), "willow", rng)
    tree(B, S, (3.8, -4.0, zm - 0.3), "round", rng, h=7)
    # shore-end gate area (thehuc.py): gate, low walls, ticket hut, ink slab
    import thehuc
    thehuc.dai_nghien(B, S, br_yaw, br_a, rng)
    return B


# ---------------------------------------------------------------- main
BUDGET_HAND = {"Metropole": 48000, "NhaHatLon": 30000}   # hand models: 25k each unless listed (big multi-wing buildings)


def node_tris(root):
    return sum(len(p.vertices) - 2 for o in root.children if o.type == "MESH" for p in o.data.polygons)


def enforce_budget(root, limit):
    """Triangle budget per building: merge duplicate verts + dissolve coplanar faces (visually lossless); if still > 1.15x
    the budget, a collapse decimate on the biggest meshes. Returns (tris_before, tris_after)."""
    import bmesh
    before = node_tris(root)
    if before <= limit:
        return [before, before]
    for o in root.children:
        if o.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
        bm.to_mesh(o.data)
        bm.free()
    mid = node_tris(root)
    if mid > limit * 1.15:
        ratio = max(0.35, limit / mid)
        for o in root.children:
            if o.type == "MESH" and len(o.data.polygons) > 400:
                m = o.modifiers.new("dec", "DECIMATE")
                m.ratio = ratio
                bpy.context.view_layer.objects.active = o
                with bpy.context.temp_override(object=o, active_object=o):
                    bpy.ops.object.modifier_apply(modifier=m.name)
    return [before, node_tris(root)]


def _lod1_name(n):
    return n[:-6] + "_L1_NoCol" if n.endswith("_NoCol") else n + "_L1"


def _cull(c, card, rng, min_ext=0.35, keep_cards=0.4):
    """LOD1 mesh clean-up: cards -> keep a random share; solids -> weld, drop islands smaller than min_ext metres
    (invisible from LOD1 distance), merge coplanar faces."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(c.data)
    if card:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if rng.random() > keep_cards], context="FACES")
    else:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
        bm.verts.index_update()
        par = list(range(len(bm.verts)))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for f in bm.faces:
            vs = [v.index for v in f.verts]
            r0 = find(vs[0])
            for v in vs[1:]:
                r = find(v)
                if r != r0:
                    par[r] = r0
        box = {}
        for v in bm.verts:
            r = find(v.index)
            b = box.get(r)
            co = v.co
            if b is None:
                box[r] = [co.x, co.y, co.z, co.x, co.y, co.z]
            else:
                b[0], b[1], b[2] = min(b[0], co.x), min(b[1], co.y), min(b[2], co.z)
                b[3], b[4], b[5] = max(b[3], co.x), max(b[4], co.y), max(b[5], co.z)
        small = {r for r, b in box.items() if max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) < min_ext}
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if find(f.verts[0].index) in small], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(2.0), verts=bm.verts, edges=bm.edges)
    bm.to_mesh(c.data)
    bm.free()


def make_lod(root, ratio=0.25):
    """Split a node into <Node>_LOD0 (all its meshes) + <Node>_LOD1 (reduced copies, ~ratio of the triangles).
    Colliders and the grass ground stay direct children of the root (always drawn / collided).
    Web: main.js wraps each pair in a THREE.LOD; LOD1 meshes are render-only there. Returns [tris LOD0, tris LOD1]."""
    import random
    rng = random.Random(root.name)
    col = root.users_collection[0]
    lv = []
    for k in (0, 1):
        e = bpy.data.objects.new("%s_LOD%d" % (root.name, k), None)
        col.objects.link(e)
        e.parent = root
        lv.append(e)
    copies = []
    for o in [o for o in root.children if o.type == "MESH"]:
        names = [m.name for m in o.data.materials if m]
        if "collider" in o.name.lower() or "M_Grass" in names:
            continue
        o.parent = lv[0]
        c = o.copy()
        c.data = o.data.copy()
        c.name = _lod1_name(o.name)
        col.objects.link(c)
        c.parent = lv[1]
        _cull(c, any("Card" in n for n in names), rng)
        copies.append(c)
    t0, t1 = node_tris(lv[0]), node_tris(lv[1])
    target = ratio * t0
    if t1 > target * 1.1:
        r = max(0.12, target / t1)
        for c in copies:
            if len(c.data.polygons) > 40 and not any("Card" in m.name for m in c.data.materials if m):
                m = c.modifiers.new("dec", "DECIMATE")
                m.ratio = r
                bpy.context.view_layer.objects.active = c
                with bpy.context.temp_override(object=c, active_object=c):
                    bpy.ops.object.modifier_apply(modifier=m.name)
        t1 = node_tris(lv[1])
    return [t0, t1]


def tex_cap(name):
    """Max texture size in the glb (round 3, size target <= 10 MB). Alpha cards and text plaques (< 1024 px) untouched."""
    n = name.lower()
    if any(s in n for s in ("leaf", "card", "reed", "tuft")):
        return None
    if n.startswith("stucco_lm"):                      # t1230: ONE shared wall set (diff/nor 512, rough 256)
        return 256 if "rough" in n else 512
    if "_nor" in n:
        return 256
    if n.startswith(("face", "inner", "plain")):          # Tháp Rùa painted facades (thaprua_tex): seen up close
        return 768
    return 512


def main():
    C.lower_priority()
    C.reset_scene()
    S = C.std_mats()
    roots, report = [], {}
    bridge, byaw, ba, bb = build_the_huc(S)
    extra = []
    if os.environ.get("LANDMARKS_ICONIC", "1") != "0":
        import iconic                                   # Nhà Hát Lớn, Nhà thờ Lớn, Bưu điện ... (inventory priority 1)
        extra = iconic.build_all()
    if os.environ.get("LANDMARKS_PROC", "1") != "0":
        import procedural                               # automatic tier: inventory priority 2-3 (S3DB parts or facade kit)
        extra += procedural.build_all(os.environ.get("LANDMARKS_REGION", "ha-noi"), skip=set(iconic.NODES))
    hand = set(iconic.NODES) if os.environ.get("LANDMARKS_ICONIC", "1") != "0" else set()
    per = {}
    for B in (build_thap_rua(S), bridge, build_ngoc_son(S, byaw, bb), build_thap_but(S, byaw, ba), *extra):
        name = B.name
        root, stats = B.finish()
        roots.append(root)
        report[name] = stats
        if name in hand or name in [b.name for b in extra]:
            lim = BUDGET_HAND.get(name, 25000) if name in hand else 8000
            per[name] = enforce_budget(root, lim)
    bpy.context.view_layer.update()
    print("NODE_TRIS", json.dumps(per))
    wadd = C.weather(roots)                               # t1230: COLOR_0 mould / ledge grime / AO / pane tint (LM_TEX=0 = off)
    print("WEATHER_TRIS", sum(wadd.values()), json.dumps(wadd))
    lods = {}
    if os.environ.get("LANDMARKS_LOD", "1") != "0":         # <Node>_LOD0 / <Node>_LOD1 (web: THREE.LOD)
        ratio = float(os.environ.get("LANDMARKS_LOD_RATIO", "0.25"))
        for root in roots:
            lods[root.name] = make_lod(root, ratio)
        print("LOD_TRIS", json.dumps(lods))
    shrunk = C.shrink_images(os.path.join(C.ROOT, "data", "work", "landmarks", "tex_small"), tex_cap)
    print("SHRUNK", json.dumps(shrunk))
    with open(OUT[:-4] + "_stats.json", "w") as f:
        json.dump({"budget": per, "lod": lods, "shrunk": shrunk} if lods else per, f, indent=1)
    tris = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("TRIS", tris, report)
    C.export_glb(OUT, draco=True, vcol=C.LM_TEX)
    sys.path.insert(0, os.path.join(C.ROOT, "pipeline"))
    import glb_patch, write_manifest
    for nm in ("M_LeafCard", "M_ReedCard_NoCol", "M_TuftCard_NoCol"):
        glb_patch.set_alpha_mask(OUT, nm)            # exporter writes BLEND; cut-out cards need MASK + double sided
    glb_patch.set_alpha_mask(OUT, "M_LeafCardLit", double=False)   # custom normals: only the facing card copy may draw
    print("WROTE", OUT, os.path.getsize(OUT))
    open(OUT + ".done", "w").close()
    if OUT == os.path.abspath(DEFAULT_OUT):
        write_manifest.main()                          # keep manifest byte sizes equal to the files on disk


main()
