"""Thap Rua (Turtle Tower) + its islet, modelled from the Commons reference photos (docs/research/thaprua.md).
Called by build_landmarks.build_thap_rua(); local frame: +x east, +y north, z up, origin = centre of the OSM footprint.
Long faces (3 pointed arches) face E/W, short faces (2 arches) face N/S. Run inside Blender only."""
import math
from mathutils import Vector, Matrix, geometry
import bpy
import bl_common as C
import thaprua_tex as T

Rz = lambda a: Matrix.Rotation(a, 4, "Z")
Tr = lambda *v: Matrix.Translation(v)
PI = math.pi

# tier 1 and 2: wall footprint (E-W, N-S), wall height, panel (recess) top, interior wall thickness, arch sill + apex height
T1 = dict(SX=4.54, SY=6.28, H=2.05, zp=1.95, t=0.45, sill=0.0, apex=1.65,
          long=([(0.89, 1.79), (2.39, 3.89), (4.49, 5.39)], [(1.34, 0.65), (3.14, 1.15), (4.94, 0.65)]),
          short=([(0.75, 1.95), (2.59, 3.79)], [(1.35, 0.8), (3.19, 0.8)]))
T2 = dict(SX=4.1, SY=5.8, H=1.9, zp=1.8, t=0.4, sill=0.35, apex=1.5,
          long=([(0.6, 1.55), (2.15, 3.65), (4.25, 5.2)], [(1.075, 0.6), (2.9, 1.05), (4.725, 0.6)]),
          short=([(0.65, 1.75), (2.35, 3.45)], [(1.2, 0.7), (2.9, 0.7)]))
S3X, S3Y, H3 = 2.2, 3.3, 1.3          # tier 3 (solid)
S4X, S4Y, H4 = 1.7, 2.5, 0.7          # tier 4 lookout (solid)
FACE_POS = {   # side -> (placement matrix builder, uses long width?)
    "E": (lambda sx, sy: Tr(sx / 2, 0, 0) @ Rz(PI / 2), True),
    "W": (lambda sx, sy: Tr(-sx / 2, 0, 0) @ Rz(-PI / 2), True),
    "N": (lambda sx, sy: Tr(0, sy / 2, 0) @ Rz(PI), False),
    "S": (lambda sx, sy: Tr(0, -sy / 2, 0), False)}


# ---------------------------------------------------------------- low-level mesh helpers
def addp(B, m, pts, uvs, outward, M):
    """One polygon; winding fixed so the normal follows `outward` (local), then transformed by M. uvs=None -> box UV at finish."""
    P = [Vector(p) for p in pts]
    U = list(uvs) if uvs else None
    n = Vector((0, 0, 0))
    for i in range(len(P)):
        n += P[i].cross(P[(i + 1) % len(P)])
    if n.dot(Vector(outward)) < 0:
        P.reverse()
        U = U[::-1] if U else None
    b = B._bm(m)
    if U:
        B.raw_uv.add(m.name)
        uvl = b.loops.layers.uv.verify()
    try:
        f = b.faces.new([b.verts.new(M @ p) for p in P])
    except ValueError:
        return
    if U:
        for l, uv in zip(f.loops, U):
            l[uvl].uv = uv


def tess(loops):
    vec = [[Vector((x, 0, z)) for x, z in lp] for lp in loops]
    flat = [v for lp in vec for v in lp]
    return [[(flat[i].x, flat[i].z) for i in tr] for tr in geometry.tessellate_polygon(vec)]


def img_mat(name, path, rough=0.95):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = C._load(path)
    m.node_tree.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def tile_mat(name, path, tile):
    m = img_mat(name, path)
    C._TILE[name] = tile
    return m


def card_mat(name, path):
    """Alpha-cut card (glb alphaMode patched to MASK after export, see build_landmarks.main)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    m.blend_method = "CLIP"
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = C._load(path)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    C._TILE[name] = 1.0
    return m


# ---------------------------------------------------------------- walls with recessed arched bays
def arch_loop(aw, apex, sill, cx, hx):
    hr = max(0.02, apex - sill - 0.866 * aw)
    return C.pointed_arch(aw, hr, sill, 6, x=cx - hx), (cx, aw, sill, hr)


def wall(B, mf, mi, W, H, zp, t, panels, arches, sill, apex, M, d=0.07):
    """Wall W x H, front faces -Y. Flush piers + frieze, recessed bays (depth d) with through pointed arches (reveals to depth t),
    interior face in `mi`. Everything on the front/reveals/steps uses planar UVs into the face texture `mf`."""
    hx = W / 2
    U = lambda x, z: ((x + hx) / W, z / H)
    front, back = (0, -1, 0), (0, 1, 0)

    def poly(m, loops, y, outward, uv=True):
        for tr in tess(loops):
            P = [(x, y, z) for x, z in tr]
            addp(B, m, P, [U(x, z) for x, z in tr] if uv else None, outward, M)

    def quad(m, P, outward):
        addp(B, m, P, [U(p[0], p[2]) for p in P], outward, M)

    gate = sill <= 0
    paths, holes = [], []
    for (cx, aw) in arches:
        g, _ = arch_loop(aw, apex, sill, cx, hx)
        holes.append(g)
        paths.append([g[0]] + g[:0:-1])
    poly(mf, [[(-hx, zp), (hx, zp), (hx, H), (-hx, H)]], 0, front)                      # frieze
    prev = -hx
    for k, (x0, x1) in enumerate(panels):
        px0, px1 = x0 - hx, x1 - hx
        if px0 - prev > 1e-4:
            poly(mf, [[(prev, 0), (px0, 0), (px0, zp), (prev, zp)]], 0, front)           # pier
        prev = px1
        if gate:
            poly(mf, [[(px0, 0)] + paths[k] + [(px1, 0), (px1, zp), (px0, zp)]], d, front)
        else:
            poly(mf, [[(px0, 0), (px1, 0), (px1, zp), (px0, zp)], holes[k]], d, front)
        quad(mf, [(px0, 0, 0), (px0, d, 0), (px0, d, zp), (px0, 0, zp)], (1, 0, 0))       # bay sides + lip
        quad(mf, [(px1, 0, 0), (px1, d, 0), (px1, d, zp), (px1, 0, zp)], (-1, 0, 0))
        quad(mf, [(px0, 0, zp), (px1, 0, zp), (px1, d, zp), (px0, d, zp)], (0, 0, -1))
        lp = paths[k] if gate else holes[k]
        gc = (sum(p[0] for p in holes[k]) / len(holes[k]), sum(p[1] for p in holes[k]) / len(holes[k]))
        for i in range(len(lp) if not gate else len(lp) - 1):
            a, b = lp[i], lp[(i + 1) % len(lp)]
            mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            addp(B, mi, [(a[0], d, a[1]), (b[0], d, b[1]), (b[0], t, b[1]), (a[0], t, a[1])], None, (gc[0] - mx, 0, gc[1] - mz), M)   # box UV: no smear
    if hx - prev > 1e-4:
        poly(mf, [[(prev, 0), (hx, 0), (hx, zp), (prev, zp)]], 0, front)
    if gate:
        outer = [(-hx, 0)] + [p for pth in paths for p in pth] + [(hx, 0), (hx, H), (-hx, H)]
        poly(mi, [outer], t, back, uv=False)
    else:
        poly(mi, [[(-hx, 0), (hx, 0), (hx, H), (-hx, H)]] + holes, t, back, uv=False)


def solid_face(B, mf, W, H, M, hole=None, depth=0.3, dark=None):
    """Closed wall face (tiers 3-4), optional round window: reveal + dark disc behind."""
    hx = W / 2
    U = lambda x, z: ((x + hx) / W, z / H)
    loops = [[(-hx, 0), (hx, 0), (hx, H), (-hx, H)]] + ([hole] if hole else [])
    for tr in tess(loops):
        addp(B, mf, [(x, 0, z) for x, z in tr], [U(x, z) for x, z in tr], (0, -1, 0), M)
    if hole:
        gc = (sum(p[0] for p in hole) / len(hole), sum(p[1] for p in hole) / len(hole))
        for i in range(len(hole)):
            a, b = hole[i], hole[(i + 1) % len(hole)]
            addp(B, mf, [(a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], depth, b[1]), (a[0], depth, a[1])],
                 [U(a[0], a[1]), U(b[0], b[1]), U(b[0], b[1]), U(a[0], a[1])], (gc[0] - (a[0] + b[0]) / 2, 0, gc[1] - (a[1] + b[1]) / 2), M)
        for tr in tess([hole]):
            addp(B, dark, [(x, depth, z) for x, z in tr], None, (0, -1, 0), M)


# ---------------------------------------------------------------- roofs, rails, ornaments
def loft(B, m, outer, inner, z_out, z_in, curl, thick, n=10, ns=7, p=0.6, under=None):
    """Tiled roof skin between two centred rectangles (outer eave, inner top/ridge); concave profile, eave corners curl up."""
    def ring(sx, sy):
        c = [(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)]
        return [(c[k][0] + (c[(k + 1) % 4][0] - c[k][0]) * j / n, c[k][1] + (c[(k + 1) % 4][1] - c[k][1]) * j / n) for k in range(4) for j in range(n)]
    po, pi = ring(*outer), ring(*inner)
    N = len(po)

    def pt(s, i, dz=0.0):
        x = pi[i][0] + (po[i][0] - pi[i][0]) * s
        y = pi[i][1] + (po[i][1] - pi[i][1]) * s
        cw = (abs(po[i][0]) / (outer[0] / 2)) ** 6 * (abs(po[i][1]) / (outer[1] / 2)) ** 6
        return (x, y, z_in + (z_out - z_in) * s ** p + curl * s ** 3 * cw + dz)
    for k in range(ns):
        s0, s1 = k / ns, (k + 1) / ns
        for i in range(N):
            j = (i + 1) % N
            addp(B, m, [pt(s0, i), pt(s0, j), pt(s1, j), pt(s1, i)], None, (0, 0, 1), Matrix.Identity(4))
            addp(B, under or m, [pt(s0, i, -thick), pt(s0, j, -thick), pt(s1, j, -thick), pt(s1, i, -thick)], None, (0, 0, -1), Matrix.Identity(4))
    for i in range(N):
        j = (i + 1) % N
        a, b = pt(1, i), pt(1, j)
        addp(B, m, [a, b, pt(1, j, -thick), pt(1, i, -thick)], None, (a[0] + b[0], a[1] + b[1], 0), Matrix.Identity(4))
    addp(B, m, [pt(0, i) for i in range(N)], None, (0, 0, 1), Matrix.Identity(4))


def tube(B, m, pts, radii, seg=6):
    """Swept tube along a path in the x-z plane (dragon bodies)."""
    P0 = [Vector(p) for p in pts]
    R0 = list(radii)
    P, radii = [], []
    for i in range(len(P0) - 1):          # Catmull-Rom, 4 steps per span
        p0, p1, p2, p3 = P0[max(i - 1, 0)], P0[i], P0[i + 1], P0[min(i + 2, len(P0) - 1)]
        for k in range(4):
            t = k / 4
            P.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
            radii.append(R0[i] + (R0[i + 1] - R0[i]) * t)
    P.append(P0[-1])
    radii.append(R0[-1])
    rings = []
    for i, p in enumerate(P):
        tg = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        bn = Vector((1, 0, 0))     # paths lie in the y-z plane
        nn = tg.cross(bn)
        rings.append([p + radii[i] * (math.cos(2 * PI * k / seg) * nn + math.sin(2 * PI * k / seg) * bn) for k in range(seg)])
    I = Matrix.Identity(4)
    for i in range(len(P) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            q = [rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]]
            c = sum(q, Vector()) / 4
            addp(B, m, q, None, c - (P[i] + P[i + 1]) / 2, I)


def post(B, m, x, y, z, h, cap=True):
    B.box(m, (x, y, z + h / 2), (0.24, 0.24, h))
    if cap:
        B.box(m, (x, y, z + h + 0.035), (0.31, 0.31, 0.07))


def rail_rect(B, S, mp, red, z, hx, hy, kind):
    """Terrace parapet: kind 'panel' = low wall with brown-red infill panels; 'bal' = bottle balusters. Rectangle centreline (+-hx, +-hy)."""
    segs = [((-hx, -hy), (hx, -hy)), ((hx, -hy), (hx, hy)), ((hx, hy), (-hx, hy)), ((-hx, hy), (-hx, -hy))]
    ph = 0.55 if kind == "panel" else 0.62
    for (a, b) in segs:
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        nseg = max(2, int(round(ln / 1.6)))
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        for i in range(nseg):
            x, y = a[0] + ux * ln * i / nseg, a[1] + uy * ln * i / nseg
            post(B, mp, x, y, z, ph)
        sl = ln / nseg
        horiz = abs(uy) < 0.5
        for i in range(nseg):
            cx, cy = a[0] + ux * sl * (i + 0.5), a[1] + uy * sl * (i + 0.5)
            L = sl - 0.26
            sz = (L, 0.15, 0.4) if horiz else (0.15, L, 0.4)
            if kind == "panel":
                B.box(mp, (cx, cy, z + 0.2), sz)
                for sgn in (-1, 1):
                    B.box(red, (cx + (0 if horiz else sgn * 0.08), cy + (sgn * 0.08 if horiz else 0), z + 0.2),
                          (L - 0.12, 0.02, 0.2) if horiz else (0.02, L - 0.12, 0.2))
            else:
                B.box(mp, (cx, cy, z + 0.06), (L, 0.10, 0.08) if horiz else (0.10, L, 0.08))
                B.box(mp, (cx, cy, z + 0.5), (L, 0.09, 0.07) if horiz else (0.09, L, 0.07))
                nb = int(L / 0.115)
                for k in range(nb):
                    t = (k + 0.5) / nb * L - L / 2
                    B.cyl(mp, (cx + (t if horiz else 0), cy + (0 if horiz else t), z + 0.08), 0.032, 0.026, 0.42, seg=6)


# ---------------------------------------------------------------- islet
def inside(p, poly):
    c, (x, y) = False, p
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def islet_grass(B, S, outline, top, rng, mgrass, bottom=-1.5):
    """Flat grassy islet that slopes into the water (no rock above the waterline, as in the photos); rock skirt below."""
    pts = C.ccw(C.densify(outline, 1.6))
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    jit = [(rng.uniform(-0.25, 0.3), rng.uniform(-0.05, 0.05)) for _ in range(n)]
    rings = [(-0.5, top), (0.0, top - 0.06), (0.55, -0.4), (0.95, bottom)]
    R = []
    for k, (off, z) in enumerate(rings):
        base = C.offset_ring(pts, off) if abs(off) > 1e-6 else pts
        R.append([(p[0] + jit[i][0] * min(1, k) * (p[0] - cx) / max(1.0, math.hypot(p[0] - cx, p[1] - cy)),
                   p[1] + jit[i][0] * min(1, k) * (p[1] - cy) / max(1.0, math.hypot(p[0] - cx, p[1] - cy)),
                   z + (jit[i][1] if k == 2 else 0)) for i, p in enumerate(base)])
    B.prism(mgrass, [(p[0], p[1]) for p in R[0]], top, top, sides=False, bottom=False)
    for k in range(3):
        m = mgrass if k < 2 else S["rock"]
        for i in range(n):
            j = (i + 1) % n
            a, b, c, d = R[k][i], R[k][j], R[k + 1][j], R[k + 1][i]
            B.oriented(m, [a, b, c, d], ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 0.35))
    B.prism(S["rock"], [(p[0], p[1]) for p in R[3]], bottom, bottom, sides=False, top=False)
    return R


# ---------------------------------------------------------------- the tower
def build(B, S, outline, top, rng):
    mp = tile_mat("M_TRPlaster", T.plain_texture("plain", 11), 2.2)
    mi = tile_mat("M_TRInner", T.plain_texture("inner", 12, tint=0.7, streak=0.35), 2.0)
    tile = C.mat("M_TRTile", "RoofingTiles006", tint=(0.30, 0.46, 0.52), rough=0.85, tile=0.9)
    red = C.mat("M_TRRedPanel", color=(0.30, 0.18, 0.14), rough=0.9)
    ceramic = C.mat("M_TRDragon", color=(0.11, 0.14, 0.18), rough=0.9)
    gourd = C.mat("M_TRGourd", color=(0.11, 0.10, 0.09), rough=0.8)
    lamp = C.mat("M_TRLamp", color=(0.02, 0.02, 0.022), rough=0.5, metal=0.3)
    grass = C.mat("M_TRGrass", "Grass004", tint=(1.0, 0.98, 0.6), rough=1.0, tile=2.0, size=512, nsize=256)
    dark = S["dark"]

    def faces(tier, spec, damp):
        out = {}
        for side in "EWNS":
            is_long = FACE_POS[side][1]
            W = spec["SY"] if is_long else spec["SX"]
            pan, arc = spec["long" if is_long else "short"]
            ar = [(cx, aw, spec["sill"], max(0.02, spec["apex"] - spec["sill"] - 0.866 * aw)) for cx, aw in arc]
            tex = T.face_texture("face%d%s" % (tier, side), W, spec["H"], 100 * tier + ord(side), arches=ar,
                                 panels=[(x0, x1, spec["zp"]) for x0, x1 in pan], top_dirt=0.8, damp=damp)
            out[side] = img_mat("M_TRFace_%d%s" % (tier, side), tex)
        return out

    f1 = faces(1, T1, 0.7)
    f2 = faces(2, T2, 0.22)
    f3 = {}
    for side, (W, kw) in {"E": (S3Y, {}), "W": (S3Y, dict(windows=[(S3Y / 2, 0.4, 0.4, 0.62)])), "N": (S3X, dict(windows=[(S3X / 2, 0.4, 0.4, 0.62)])),
                          "S": (S3X, dict(windows=[(S3X / 2, 0.4, 0.4, 0.62)]))}.items():
        f3[side] = img_mat("M_TRFace_3%s" % side, T.face_texture("face3%s" % side, W, H3, 300 + ord(side), top_dirt=1.0, damp=0.1, bright=0.85, **kw))
    f4 = {}
    for side, (W, kw) in {"E": (S4Y, dict(plaque=(0.45, S4Y - 0.45, 0.14, 0.5))), "W": (S4Y, dict(plaque=(0.45, S4Y - 0.45, 0.14, 0.5))),
                          "N": (S4X, dict(medal=(S4X / 2, 0.33, 0.2))), "S": (S4X, dict(medal=(S4X / 2, 0.33, 0.2)))}.items():
        f4[side] = img_mat("M_TRFace_4%s" % side, T.face_texture("face4%s" % side, W, H4, 400 + ord(side), top_dirt=1.0, damp=0.05, bright=0.85, **kw))

    # ---- islet (flat grass, reeds along the edge)
    islet_grass(B, S, outline, top, rng, grass)
    zm = top
    SX, SY = T1["SX"], T1["SY"]
    # ---- plinth (2 steps) + east entrance steps
    B.box(mp, (0, 0, zm + 0.15), (SX + 0.7, SY + 0.7, 0.3))
    B.box(mp, (0, 0, zm + 0.45), (SX + 0.3, SY + 0.3, 0.3))
    B.box(mp, (SX / 2 + 0.35 + 0.28, 0, zm + 0.075), (0.56, 2.6, 0.15))
    z1 = zm + 0.6
    # ---- tier 1 walls
    def tier(spec, fm, zb):
        for side in "EWNS":
            place, is_long = FACE_POS[side]
            W = spec["SY"] if is_long else spec["SX"]
            pan, arc = spec["long" if is_long else "short"]
            wall(B, fm[side], mi, W, spec["H"], spec["zp"], spec["t"], pan, arc, spec["sill"], spec["apex"], place(spec["SX"], spec["SY"]) @ Tr(0, 0, zb))
    tier(T1, f1, z1)
    zc1 = z1 + T1["H"]
    # slab 1 (3 mouldings) = ceiling of tier 1, terrace floor
    for (e, h, dz) in ((0.12, 0.10, 0.05), (0.28, 0.08, 0.14), (0.40, 0.10, 0.23)):
        B.box(mp, (0, 0, zc1 + dz), (SX + e, SY + e, h))
    zs1 = zc1 + 0.28
    rail_rect(B, S, mp, red, zs1, (SX + 0.4) / 2 - 0.18, (SY + 0.4) / 2 - 0.18, "panel")
    # ---- tier 2
    S2X, S2Y = T2["SX"], T2["SY"]
    tier(T2, f2, zs1)
    zc2 = zs1 + T2["H"]
    for (e, h, dz) in ((0.12, 0.10, 0.05), (0.32, 0.10, 0.15)):
        B.box(mp, (0, 0, zc2 + dz), (S2X + e, S2Y + e, h))
    zs2 = zc2 + 0.2
    rail_rect(B, S, mp, red, zs2, (S2X + 0.32) / 2 - 0.12, (S2Y + 0.32) / 2 - 0.12, "bal")
    # ---- tier 3 (solid, round window on the east face)
    for side in "EWNS":
        place, is_long = FACE_POS[side]
        W = S3Y if is_long else S3X
        hole = [(x, z) for x, z in C.circle(0.34, (0, 0.75), 14)] if side == "E" else None
        solid_face(B, f3[side], W, H3, place(S3X, S3Y) @ Tr(0, 0, zs2), hole, 0.3, dark)
    zc3 = zs2 + H3
    B.box(mp, (0, 0, zc3 + 0.04), (S3X + 0.4, S3Y + 0.4, 0.1))
    loft(B, tile, (S3X + 0.55, S3Y + 0.55), (S4X + 0.06, S4Y + 0.06), zc3 + 0.1, zc3 + 0.45, 0.14, 0.1, p=0.8, under=mp)
    # ---- tier 4
    z4 = zc3 + 0.42
    for side in "EWNS":
        place, is_long = FACE_POS[side]
        W = S4Y if is_long else S4X
        solid_face(B, f4[side], W, H4, place(S4X, S4Y) @ Tr(0, 0, z4))
    zc4 = z4 + H4
    B.box(mp, (0, 0, zc4 + 0.04), (S4X + 0.45, S4Y + 0.45, 0.1))
    ridge_z = zc4 + 0.55
    loft(B, tile, (S4X + 0.5, S4Y + 0.5), (0.1, S4Y - 0.5), zc4 + 0.08, ridge_z, 0.22, 0.1, p=0.8, under=mp)
    B.box(tile, (0, 0, ridge_z + 0.06), (0.22, S4Y - 0.4, 0.12))
    # dragons along the ridge, pearl on a pedestal in the middle
    for sy in (-1, 1):
        path = [(0.0, sy * 0.25, 0.05), (0.0, sy * 0.48, 0.26), (0.0, sy * 0.72, 0.12), (0.0, sy * 0.95, 0.34), (0.0, sy * 1.15, 0.2),
                (0.0, sy * 1.32, 0.42), (0.0, sy * 1.44, 0.62)]
        P = [(x, y, ridge_z + 0.1 + z) for x, y, z in path]
        tube(B, ceramic, P, [0.17, 0.16, 0.145, 0.13, 0.11, 0.09, 0.06], seg=8)
        hp = P[-1]
        B.cyl(ceramic, (hp[0], hp[1], hp[2]), 0.13, 0.0, 0.3, seg=6)
        for a_ in (0.07, -0.07):      # mane / horns
            B.cyl(ceramic, (hp[0] + a_, hp[1], hp[2] + 0.08), 0.03, 0.0, 0.3, seg=4, M=Tr(0, sy * 0.12, 0) @ Rz(0))
        for k_ in range(3):           # back fins
            q = P[1 + 2 * k_ // 1] if 1 + 2 * k_ < len(P) else P[-2]
            B.cyl(ceramic, (q[0], q[1], q[2] + 0.06), 0.05, 0.0, 0.2, seg=4)
    B.box(mp, (0, 0, ridge_z + 0.17), (0.34, 0.34, 0.14))
    prof = [(0.11, 0.0), (0.16, 0.07), (0.12, 0.16), (0.08, 0.24), (0.05, 0.3), (0.0, 0.36)]
    for (r0, h0), (r1, h1) in zip(prof[:-1], prof[1:]):
        B.cyl(gourd, (0, 0, ridge_z + 0.24 + h0), r0, r1, h1 - h0, seg=9, cap_bot=False)
    # ---- plants growing on the terraces (saplings in the photos)
    lc = S["leafcard"]
    for (cx, cy, cz, sc) in ((SX / 2 - 0.35, 0.3, zs1 + 0.55, 1.0), (-S2X / 2 - 0.25, -S2Y / 2 + 0.5, zs2 + 0.1, 0.8), (S2X / 2 + 0.2, S2Y / 2 - 0.4, zs2 + 0.1, 0.6)):
        for _ in range(7):
            B.card(lc, (cx + rng.uniform(-0.2, 0.2), cy + rng.uniform(-0.2, 0.2), cz + rng.uniform(0.15, 0.7) * sc), 0.32 * sc, 0.3 * sc, rng.uniform(0, 3.14), rng.uniform(-0.6, 0.6))
    # ---- floodlights around the base (visible in the photos)
    for (lx, ly) in ((SX / 2 + 0.9, -2.2), (-SX / 2 - 0.9, 2.0), (1.4, -SY / 2 - 0.9), (-1.2, SY / 2 + 0.9)):
        B.box(lamp, (lx, ly, zm + 0.12), (0.24, 0.18, 0.24))
    # reeds / tufts: no cards here any more - web/src/grass.js grows real instanced blades on this islet's grass mesh
    return B
