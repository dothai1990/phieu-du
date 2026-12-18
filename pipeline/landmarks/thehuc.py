"""Cau The Huc, Dac Nguyet Lau gate and the shore-end gate area, modelled from Commons photos (docs/research/thehuc.md).
Called from build_landmarks.py: build_bridge (CauTheHuc root, local +x = shore -> island), dac_nguyet_lau (DenNgocSon root),
dai_nghien (ThapBut root). Run inside Blender; textures from thehuc_tex.py."""
import math, random
import bpy
from mathutils import Vector, Matrix

import bl_common as C
import thehuc_tex as T

Rz = lambda a: Matrix.Rotation(a, 4, "Z")
Tr = lambda *v: Matrix.Translation(v)
I4 = Matrix.Identity(4)

ZEND = 0.36            # deck height at both ends = island gate floor (ISLET_TOP 0.30 + 0.06 paving)
RISE = 1.45            # extra deck height at mid-span (photos: flat arch; verify)
HW = 1.6               # half width between the rails (4 people abreast ~3.2 m; verify)
NBENT = 16             # 16 pairs of posts (vi.wikipedia), 15 spans
SPLAY = math.radians(7)


# ---------------------------------------------------------------- materials
def img_mat(name, path, rough=0.9, tile=2.0):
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
    C._TILE[name] = tile
    return m


def mats(S):
    d = dict(S)
    d["hred"] = img_mat("M_HucRed", T.red_paint(), 0.5, 2.0)
    d["hdeck"] = img_mat("M_HucDeck", T.deck_planks(), 0.85)
    d["hfoot"] = img_mat("M_HucFoot", T.post_foot(), 0.92, 6.0)
    d["gstucco"] = img_mat("M_GateStucco", T.stucco(), 0.95, 2.5)
    d["gfloor"] = img_mat("M_GateFloor", T.tile_floor(), 0.9, 2.0)
    d["gupper"] = img_mat("M_GateUpper", T.phoenix_panel(), 0.7)
    d["grelA"] = img_mat("M_GateReliefA", T.relief_panel("relief_turtle", "turtle"), 0.7)
    d["grelB"] = img_mat("M_GateReliefB", T.relief_panel("relief_qilin", "qilin", seed=62), 0.7)
    d["gcoupL"] = img_mat("M_GateCoupletL", T.couplet("couplet_l", "塵境瀛洲有路通"), 0.8)       # read from the photos (docs/research/thehuc.md)
    d["gcoupR"] = img_mat("M_GateCoupletR", T.couplet("couplet_r", "靈湖弱水隨緣渡", seed=72), 0.8)
    d["gplaque"] = img_mat("M_GatePlaque", T.plaque("plaque_dnl", "樓月得", 1.0, 0.4), 0.6)      # 得月樓 as it reads right to left
    d["gpanel"] = img_mat("M_HucGoldPanel", T.plaque("plaque_rail", "橋旭棲", 3.0, 0.62, ppm=680, bg=(0.74, 0.11, 0.08), size=0.78, spread=0.78), 0.5)
    d["geave"] = C.mat("M_GateEave", "Planks012", tint=(0.95, 0.5, 0.38), rough=0.8, tile=1.5)
    d["groof"] = img_mat("M_GateRoof", T.roof_tile(), 0.8, 1.4)
    d["wboardL"] = img_mat("M_WingBoardL", T.plaque("board_l", "神龜洛書", 0.8, 0.24, bg=(0.90, 0.89, 0.86), fg=(0.07, 0.07, 0.07), size=0.7, ppm=720), 0.8)
    d["wboardR"] = img_mat("M_WingBoardR", T.plaque("board_r", "龍馬河圖", 0.8, 0.24, bg=(0.90, 0.89, 0.86), fg=(0.07, 0.07, 0.07), size=0.7, ppm=720, seed=82), 0.8)
    d["wplaque"] = img_mat("M_PlaqueWhite", T.plaque("plaque_white", "玉山祠", 1.3, 0.5, bg=(0.88, 0.87, 0.84), fg=(0.70, 0.10, 0.08), seed=91, size=0.7, spread=0.8), 0.8)
    return d


# ---------------------------------------------------------------- helpers
def quad(B, m, pts, uvs, outward, M=None):
    """One face with explicit UVs (material faces all carry their own UVs); winding fixed to face `outward`."""
    P = [Vector(p) for p in pts]
    n = (P[1] - P[0]).cross(P[2] - P[1])
    if n.dot(Vector(outward)) < 0:
        P, uvs = P[::-1], uvs[::-1]
    b = B._bm(m)
    B.raw_uv.add(m.name)
    uvl = b.loops.layers.uv.verify()
    try:
        f = b.faces.new([b.verts.new(M @ p if M else p) for p in P])
    except ValueError:
        return
    for l, uv in zip(f.loops, uvs):
        l[uvl].uv = uv


def beam(B, m, p0, p1, w, h, M=None):
    """Box from p0 to p1 (3D points; tilt in the xz plane), w across (y), h thick."""
    dx, dz = p1[0] - p0[0], p1[2] - p0[2]
    ln = math.hypot(dx, dz)
    a = math.atan2(dz, dx)
    mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2)
    B.box(m, (0, 0, 0), (ln, w, h), (M or I4) @ Tr(*mid) @ Matrix.Rotation(-a, 4, "Y"))


def lotus_cap(B, m, c, s=1.0, M=None):
    """Lantern-shaped newel cap / lotus bud: neck, swollen bulb, tapering top."""
    x, y, z = c
    for (r0, r1, h) in ((0.085, 0.085, 0.07), (0.12, 0.17, 0.07), (0.17, 0.165, 0.09), (0.165, 0.10, 0.06), (0.10, 0.10, 0.025)):
        B.cyl(m, (x, y, z), r0 * s, r1 * s, h * s, seg=10, M=M)
        z += h * s
    return z


def curl(B, m, base, d, size, M=None, n=6):
    """Grey scroll ornament (dao) rising from `base` and curling over: chain of tapering boxes. d = outward direction (+1/-1 along local x)."""
    x, z = 0.0, 0.0
    th = math.radians(15)
    for i in range(n):
        ln = size * (0.30 - 0.02 * i)
        t = size * (0.11 - 0.013 * i)
        x2, z2 = x + d * ln * math.sin(th), z + ln * math.cos(th)
        beam(B, m, (base[0] + x, base[1], base[2] + z), (base[0] + x2, base[1], base[2] + z2), size * 0.2, t, M)
        x, z = x2, z2
        th += math.radians(26)


def zd(x, Lb):
    return ZEND + RISE * (1 - (2 * x / Lb) ** 2)


# ---------------------------------------------------------------- bridge
def build_bridge(B, S, Lb):
    """Deck on 16 splayed post pairs, red girders, X-brace railing with lantern newels and gold-character panels. Local +x = shore -> island."""
    S = mats(S)
    red, foot, stone, dark, gold = S["hred"], S["hfoot"], S["stone"], S["dark"], S["gold"]
    wood = S["wood_dark"]
    z = lambda x: zd(x, Lb)
    xb = [-Lb / 2 + Lb * k / (NBENT - 1) for k in range(NBENT)]
    # --- deck surface: one lengthwise-plank strip (UV v = arc length / 4 m) + underside
    nseg = 46
    xs = [-Lb / 2 + Lb * i / nseg for i in range(nseg + 1)]
    arc = [0.0]
    for i in range(nseg):
        arc.append(arc[-1] + math.hypot(xs[i + 1] - xs[i], z(xs[i + 1]) - z(xs[i])))
    for i in range(nseg):
        a, b = xs[i], xs[i + 1]
        P = [(a, -HW, z(a)), (b, -HW, z(b)), (b, HW, z(b)), (a, HW, z(a))]
        quad(B, S["hdeck"], P, [(0, arc[i] / 4.0), (0, arc[i + 1] / 4.0), (1, arc[i + 1] / 4.0), (1, arc[i] / 4.0)], (0, 0, 1))
        B.oriented(wood, [(p[0], p[1], p[2] - 0.07) for p in P], (0, 0, -1))
    # --- invisible continuous walk slab just under the planks; web treats "Collider" meshes as hidden colliders
    col = C.mat("M_DeckCollider", color=(0.5, 0.35, 0.25))
    ncol = 24
    for k in range(ncol):
        xa, xc = -Lb / 2 + k * Lb / ncol, -Lb / 2 + (k + 1) * Lb / ncol
        xm = (xa + xc) / 2
        a = math.atan2(z(xc) - z(xa), xc - xa)
        ln = math.hypot(xc - xa, z(xc) - z(xa)) + 0.06
        B.box(col, (0, 0, 0), (ln, (HW + 0.15) * 2, 0.05), Tr(xm, 0, z(xm) - 0.085) @ Matrix.Rotation(-a, 4, "Y"))
    # --- girders: two deep fascia beams (outer) + two inner stringers, in 1.45 m pieces following the arch
    ng = 32
    for k in range(ng):
        xa, xc = -Lb / 2 + k * Lb / ng, -Lb / 2 + (k + 1) * Lb / ng
        for (y, w, h, dz, m) in ((-HW - 0.12, 0.22, 0.46, 0.29, red), (HW + 0.12, 0.22, 0.46, 0.29, red), (-0.55, 0.16, 0.30, 0.22, wood), (0.55, 0.16, 0.30, 0.22, wood)):
            beam(B, m, (xa - 0.01, y, z(xa) - dz), (xc + 0.01, y, z(xc) - dz), w, h)
    # --- bents: cap beam, corbels, splayed posts with concrete foot at the water
    ta = math.tan(SPLAY)
    for k, x in enumerate(xb):
        zt = z(x) - 0.55
        B.box(red, (x, 0, zt + 0.12), (0.30, 2 * HW + 0.5, 0.26))
        for sy in (-1, 1):
            yt = sy * (HW - 0.12)
            B.box(red, (x, yt, zt + 0.02), (0.34, 0.34, 0.24))                 # corbel block on the post head
            z_red0 = -0.15
            for (z0, z1, mm, r) in ((-1.9, z_red0, foot, 0.225), (z_red0, zt, red, 0.225)):
                bx = yt + sy * (zt - z0) * ta
                ln = (z1 - z0) / math.cos(SPLAY)
                B.cyl(mm, (0, 0, 0), r, r, ln, seg=10, M=Tr(x, bx, z0) @ Matrix.Rotation(sy * SPLAY, 4, "X"))
            if k % 2 == 0:                                                    # a floodlight on the fascia every ~6 m (visible in photos)
                B.box(dark, (x + 0.7, sy * (HW + 0.27), z(x + 0.7) - 0.3), (0.2, 0.16, 0.12))
    # --- railing
    ep = [0, 7, 14]                                                         # spans with solid gold-character panels (verify)
    for sy in (-1, 1):
        y = sy * (HW + 0.02)
        zr = lambda x, h: z(x) + h
        for k, x in enumerate(xb):                                          # newel posts with lantern caps
            B.box(red, (x, y, z(x) + 0.07), (0.28, 0.28, 0.14))
            B.box(red, (x, y, z(x) + 0.6), (0.20, 0.20, 1.2))
            lotus_cap(B, red, (x, y, z(x) + 1.18), 1.0)
        for s in range(NBENT - 1):
            xa, xc = xb[s], xb[s + 1]
            sub = [xa + (xc - xa) * j / 3 for j in range(4)]
            for j in (1, 2):                                                # small posts
                B.box(red, (sub[j], y, z(sub[j]) + 0.5), (0.09, 0.09, 1.0))
            for j in range(3):
                a, b = sub[j] + 0.045, sub[j + 1] - 0.045
                if j == 0:
                    a = xa + 0.085
                if j == 2:
                    b = xc - 0.085
                beam(B, red, (a, y, z(a) + 1.04), (b, y, z(b) + 1.04), 0.19, 0.075)     # wide hand rail
                beam(B, red, (a, y, z(a) + 0.93), (b, y, z(b) + 0.93), 0.09, 0.07)
                beam(B, red, (a, y, z(a) + 0.30), (b, y, z(b) + 0.30), 0.08, 0.07)      # lower rail
                if s in ep:
                    continue
                if j == 0:
                    aa, bb = xa + 0.085, xc - 0.085
                    B.box(red, (0, 0, 0), (math.hypot(bb - aa, z(bb) - z(aa)), 0.045, 0.26), Tr((aa + bb) / 2, y, z((aa + bb) / 2) + 0.15) @ Matrix.Rotation(-math.atan2(z(bb) - z(aa), bb - aa), 4, "Y"))
                beam(B, red, (a, y, z(a) + 0.34), (b, y, z(b) + 0.9), 0.05, 0.06)       # X brace
                beam(B, red, (a, y, z(a) + 0.9), (b, y, z(b) + 0.34), 0.05, 0.06)
            if s in ep:
                a, b = xa + 0.085, xc - 0.085
                B.box(red, (0, 0, 0), (math.hypot(b - a, z(b) - z(a)), 0.05, 0.60), Tr((a + b) / 2, y, z((a + b) / 2) + 0.62) @ Matrix.Rotation(-math.atan2(z(b) - z(a), b - a), 4, "Y"))
                for face in (-1, 1):
                    yy = y + face * 0.0265
                    pts = [(a, yy, z(a) + 0.33), (b, yy, z(b) + 0.33), (b, yy, z(b) + 0.91), (a, yy, z(a) + 0.91)]
                    quad(B, S["gpanel"], pts, [(0, 0), (1, 0), (1, 1), (0, 1)] if face < 0 else [(1, 0), (0, 0), (0, 1), (1, 1)], (0, face, 0))
        # a diagonal strut at each newel on the outside (photos: buttress under the rail)
        for x in (xb[0], xb[-1]):
            d = 1 if x < 0 else -1
            beam(B, red, (x, y, z(x) + 0.3), (x + d * 0.6, y, z(x + d * 0.6) + 0.9), 0.07, 0.07)
    # --- end approach stones: island side flows into the gate plaza, shore side steps down to the ground
    for i, (dx, h) in enumerate(((0.55, ZEND), (1.15, ZEND / 2))):
        B.box(stone, (-Lb / 2 - dx, 0, h / 2 - 0.01), (0.6, 2 * HW + 0.4, h))
    B.box(stone, (Lb / 2 + 0.55, 0, ZEND / 2 - 0.01), (1.1, 2 * HW + 0.4, ZEND))


# ---------------------------------------------------------------- Dac Nguyet Lau (DenNgocSon root)
def holed_panel(B, m, M, W, H, r, n=28, ox=0.0, uvflip=False):
    """Rectangle W x H (centre at origin of the panel plane y,z) with a round hole; fan of polygons between circle and border. Faces +x and -x."""
    def border(a):
        c, s = math.cos(a), math.sin(a)
        t = min((W / 2) / abs(c) if abs(c) > 1e-9 else 1e9, (H / 2) / abs(s) if abs(s) > 1e-9 else 1e9)
        return (c * t, s * t)
    corners = [math.atan2(H / 2, W / 2), math.atan2(H / 2, -W / 2), math.atan2(-H / 2, -W / 2), math.atan2(-H / 2, W / 2)]
    corners = [c % (2 * math.pi) for c in corners]
    angs = [2 * math.pi * i / n for i in range(n)]
    for i in range(n):
        a0, a1 = angs[i], angs[i] + 2 * math.pi / n
        poly = [(r * math.cos(a0), r * math.sin(a0)), border(a0)]
        for ca in sorted(corners):
            if a0 < ca < a1:
                poly.append((W / 2 * (1 if math.cos(ca) > 0 else -1), H / 2 * (1 if math.sin(ca) > 0 else -1)))
        poly += [border(a1), (r * math.cos(a1), r * math.sin(a1))]
        for side in (1, -1):
            pts = [(side * ox, p[0], p[1]) for p in poly]
            uvs = [((p[0] + W / 2) / W if side > 0 else 1 - (p[0] + W / 2) / W, (p[1] + H / 2) / H) for p in poly]
            quad(B, m, pts, uvs, (side, 0, 0), M)


def ring_tube(B, m, M, r, depth, n=24):
    """Inner wall of the round window (white plaster)."""
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = [(-depth / 2, r * math.cos(a0), r * math.sin(a0)), (depth / 2, r * math.cos(a0), r * math.sin(a0)),
             (depth / 2, r * math.cos(a1), r * math.sin(a1)), (-depth / 2, r * math.cos(a1), r * math.sin(a1))]
        B.oriented(m, p, (0, -math.cos((a0 + a1) / 2), -math.sin((a0 + a1) / 2)), M)


def dac_nguyet_lau(B, S, br_yaw, br_b, zc):
    """Two-storey gate at the island end (photos: grey render, blue phoenix panel with round window, double curved roof, lantern pillars, wing walls).
    Gate centre 2.8 m beyond the bridge end; local +x = into the temple."""
    S = mats(S)
    st, blue, roof, red, gold, dark, white = S["gstucco"], S["gupper"], S["groof"], S["hred"], S["gold"], S["dark"], S["plaster_white"]
    eave = S["geave"]
    gx, gy = br_b[0] + math.cos(br_yaw) * 2.8, br_b[1] + math.sin(br_yaw) * 2.8
    g = B.w2l(gx, gy)
    MG = Tr(g[0], g[1], 0) @ Rz(br_yaw)
    F = zc
    # plaza from the bridge end to the gate and a brick floor through the passage
    B.box(S["gfloor"], (-1.7, 0, F - 0.03), (4.4, 3.4, 0.06), MG)
    B.box(S["gfloor"], (2.3, 0, F - 0.03), (3.4, 2.4, 0.06), MG)
    # main block with the passage (rounded arch, ~2.2 x 2.9 m)
    B.wall(st, 4.6, 3.5, [], 1.2, F, M=MG @ Tr(0.6, 0, 0) @ Rz(math.pi / 2), gate=C.round_arch(2.2, 1.8, F, n=12))
    B.box(st, (0, 0, F + 3.58), (1.5, 5.0, 0.24), MG)                                    # cornice
    for sx in (-0.78, 0.78):
        for yy in (-1.5, -0.75, 0.0, 0.75, 1.5):
            B.box(dark, (sx, yy, F + 3.58), (0.03, 0.22, 0.1), MG)                       # small lattice windows in the cornice band
    for sx in (-0.605, 0.605):                                                           # white couplet boards beside the passage
        for sy in (-1.72, 1.72):
            left = (sx < 0) == (sy > 0)                                                  # viewer-left board has the left text on both faces
            uv = [(1, 0), (0, 0), (0, 1), (1, 1)] if sx < 0 else [(0, 0), (1, 0), (1, 1), (0, 1)]
            quad(B, S["gcoupL" if left else "gcoupR"], [(sx, sy - 0.2, F + 0.45), (sx, sy + 0.2, F + 0.45), (sx, sy + 0.2, F + 2.85), (sx, sy - 0.2, F + 2.85)],
                 uv, (sx, 0, 0), MG)
    # blue upper panel with round window
    zb0 = F + 3.7
    PH, PW = 1.2, 2.6
    MP = MG @ Tr(0, 0, zb0 + PH / 2)
    holed_panel(B, blue, MP, PW, PH, 0.47, ox=0.5)
    ring_tube(B, white, MP, 0.47, 1.0)
    for sd in (-1, 1):
        for i in range(24):
            a0, a1 = 2 * math.pi * i / 24, 2 * math.pi * (i + 1) / 24
            x = sd * 0.535
            B.oriented(white, [(x, 0.47 * math.cos(a0), 0.47 * math.sin(a0)), (x, 0.47 * math.cos(a1), 0.47 * math.sin(a1)),
                               (x, 0.58 * math.cos(a1), 0.58 * math.sin(a1)), (x, 0.58 * math.cos(a0), 0.58 * math.sin(a0))], (sd, 0, 0), MP)
    B.box(st, (0, 0, zb0 + PH + 0.04), (1.1, PW, 0.08), MG)                              # plate under the eave
    # lantern pillars either side of the block
    for sy in (-2.45, 2.45):
        B.frustum(st, (0.0, sy, F), 0.82, 0.82, 0.62, 0.62, 0.5, MG)
        B.box(st, (0, sy, F + 0.5 + 1.45), (0.52, 0.52, 2.9), MG)
        B.box(st, (0, sy, F + 3.95), (0.74, 0.74, 0.1), MG)
        B.box(st, (0, sy, F + 4.35), (0.60, 0.60, 0.7), MG)
        for sx in (-0.305, 0.305):
            B.box(dark, (sx, sy, F + 4.35), (0.02, 0.2, 0.2), MG)                       # window of the lantern
        B.frustum(st, (0.0, sy, F + 4.7), 0.78, 0.78, 0.4, 0.4, 0.22, MG)
        lotus_cap(B, red, (0.0, sy, F + 4.92), 1.5, MG)
    # two-tier curved roofs (ridge across the passage) + band with the name board + scrolls
    MR = MG @ Rz(math.pi / 2)
    zr1 = zb0 + PH + 0.08
    zf1 = B.roof(roof, 1.4, 0.7, 0.45, over=0.8, flare=0.12, curl=0.3, ridge=0.35, thick=0.14, M=MR, z0=zr1, under=eave, nx=22, ny=14)
    zband = zr1 + 0.45
    B.box(st, (0, 0, zband + 0.2), (1.1, 1.9, 0.4), MG)
    quad(B, S["gplaque"], [(-0.555, -0.5, zband + 0.06), (-0.555, 0.5, zband + 0.06), (-0.555, 0.5, zband + 0.34), (-0.555, -0.5, zband + 0.34)],
         [(1, 0), (0, 0), (0, 1), (1, 1)], (-1, 0, 0), MG)
    quad(B, S["gplaque"], [(0.555, -0.5, zband + 0.06), (0.555, 0.5, zband + 0.06), (0.555, 0.5, zband + 0.34), (0.555, -0.5, zband + 0.34)],
         [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 0, 0), MG)
    zr2 = zband + 0.4
    zf2 = B.roof(roof, 0.9, 0.4, 0.45, over=0.6, flare=0.12, curl=0.3, ridge=0.2, thick=0.12, M=MR, z0=zr2, under=eave, nx=20, ny=12)
    for (zf, L, Wd, ov) in ((zf1, 1.4, 0.7, 0.8), (zf2, 0.9, 0.4, 0.6)):
        Lh, Wh = L / 2 + ov, Wd / 2 + ov
        for sx in (-1, 1):
            for sy in (-1, 1):
                z0 = zf(sx * Lh, sy * Wh)
                curl(B, S["stone_grey"], (0, 0, 0), sx, 0.5 if L > 1 else 0.42, MR @ Tr(sx * Lh * 0.97, sy * Wh * 0.97, z0 - 0.02))
    for sx in (-1, 1):                                                                   # scrolls on the top ridge ends
        curl(B, S["stone_grey"], (0, 0, 0), sx, 0.38, MR @ Tr(sx * 0.35, 0, zf2(sx * 0.35, 0) - 0.02))
    # wing walls with blue relief panels, tiled caps, end pillars with lotus buds, name boards
    for sy in (-1, 1):
        wm = MG @ Tr(0, sy * 3.18, 0)
        B.box(st, (0, 0, F + 1.3), (0.6, 1.0, 2.6), wm)
        for sx in (-0.305, 0.305):
            left = (sx < 0) == (sy > 0)
            u0, u1 = (0.96, 0.04) if sx < 0 else (0.04, 0.96)
            quad(B, S["grelA" if left else "grelB"], [(sx, -0.45, F + 0.3), (sx, 0.45, F + 0.3), (sx, 0.45, F + 2.0), (sx, -0.45, F + 2.0)],
                 [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], (sx, 0, 0), wm)
        B.box(roof, (0, 0, F + 2.68), (0.95, 1.2, 0.14), wm)
        B.box(st, (0, 0, F + 2.9), (0.5, 0.9, 0.32), wm)
        for sx in (-0.255, 0.255):
            left = (sx < 0) == (sy > 0)
            quad(B, S["wboardL" if left else "wboardR"], [(sx, -0.4, F + 2.78), (sx, 0.4, F + 2.78), (sx, 0.4, F + 3.02), (sx, -0.4, F + 3.02)],
                 [(1, 0), (0, 0), (0, 1), (1, 1)] if sx < 0 else [(0, 0), (1, 0), (1, 1), (0, 1)], (sx, 0, 0), wm)
        B.box(roof, (0, 0, F + 3.12), (0.8, 1.0, 0.1), wm)
        yo = sy * 3.95
        B.box(st, (0, yo, F + 1.5), (0.5, 0.5, 3.0), MG)
        B.box(st, (0, yo, F + 3.05), (0.62, 0.62, 0.1), MG)
        B.box(st, (0, yo, F + 3.33), (0.42, 0.42, 0.46), MG)
        lotus_cap(B, red, (0.0, yo, F + 3.56), 1.15, MG)
        # approach balustrade: low grey wall with lattice windows, flaring out from the pillars toward the bridge
        for xa, xb_ in ((-2.2, -0.6),):
            B.box(st, ((xa + xb_) / 2, sy * 2.15, F + 0.38), (xb_ - xa, 0.26, 0.76), MG)
            B.box(S["stone_grey"], ((xa + xb_) / 2, sy * 2.15, F + 0.8), (xb_ - xa + 0.1, 0.34, 0.08), MG)
            for xx in (-1.8, -1.2):
                B.box(dark, (xx, sy * 2.15 + sy * 0.131, F + 0.38), (0.34, 0.012, 0.3), MG)
                B.box(dark, (xx, sy * 2.15 - sy * 0.131, F + 0.38), (0.34, 0.012, 0.3), MG)
            B.box(st, (-2.3, sy * 2.15, F + 0.55), (0.34, 0.34, 1.1), MG)
        # side of the passage inside the temple wall line
    return MG


# ---------------------------------------------------------------- shore-end gate area (ThapBut root)
def dai_nghien(B, S, br_yaw, br_a, rng):
    """Shore-end gate (photos: grey pylon gate with white plaque, lantern pillars, low square-window walls, small wooden ticket hut) + ink slab on top."""
    S = mats(S)
    st, stg, roof, red, wood, white = S["gstucco"], S["stone_grey"], S["roof"], S["hred"], S["wood_dark"], S["plaster_white"]
    gx, gy = br_a[0] - math.cos(br_yaw) * 3.2, br_a[1] - math.sin(br_yaw) * 3.2
    g = B.w2l(gx, gy)
    MG = Tr(g[0], g[1], 0) @ Rz(br_yaw)                    # local +x points to the bridge (toward island) like the bridge frame
    B.box(S["gfloor"], (1.8, 0, -0.02), (3.8, 3.6, 0.1), MG)
    B.box(S["gfloor"], (-2.0, 0, -0.02), (3.0, 2.6, 0.1), MG)
    gw, gd, gh = 4.8, 1.0, 3.3
    B.wall(st, gw, gh, [], gd, 0.0, M=MG @ Tr(gd / 2, 0, 0) @ Rz(math.pi / 2), gate=C.round_arch(2.0, 1.7, 0.0, n=12))
    for sx in (-gd / 2 - 0.006, gd / 2 + 0.006):
        quad(B, S["wplaque"], [(sx, -0.65, gh - 0.55), (sx, 0.65, gh - 0.55), (sx, 0.65, gh - 0.1), (sx, -0.65, gh - 0.1)],
             [(0, 0), (1, 0), (1, 1), (0, 1)] if sx > 0 else [(1, 0), (0, 0), (0, 1), (1, 1)], (sx, 0, 0), MG)
    B.box(st, (0, 0, gh + 0.12), (gd + 0.3, gw + 0.3, 0.24), MG)                           # cornice
    B.box(st, (0, 0, gh + 0.5), (gd * 0.8, gw * 0.55, 0.55), MG)                           # stepped crest
    B.box(st, (0, 0, gh + 0.9), (gd * 0.6, gw * 0.3, 0.3), MG)
    for sy in (-1, 1):                                                                      # lantern pillars
        yy = sy * (gw / 2 + 0.2)
        B.frustum(st, (0, yy, 0), 0.7, 0.7, 0.52, 0.52, 0.4, MG)
        B.box(st, (0, yy, 0.4 + 1.8), (0.46, 0.46, 3.6), MG)
        B.box(st, (0, yy, 4.2), (0.58, 0.58, 0.45), MG)
        lotus_cap(B, red, (0.0, yy, 4.42), 1.2, MG)
        # low white-grey walls with square windows along the shore
        B.box(st, (0, sy * 5.3, 0.55), (0.5, 6.2, 1.1), MG)
        for k in range(5):
            B.box(S["dark"], (0.256, sy * (3.5 + k * 1.3), 0.6), (0.012, 0.4, 0.3), MG)
            B.box(S["dark"], (-0.256, sy * (3.5 + k * 1.3), 0.6), (0.012, 0.4, 0.3), MG)
        B.box(stg, (0, sy * 5.3, 1.14), (0.62, 6.3, 0.08), MG)
    # ink slab on three frogs on top of the crest (Dai Nghien)
    zt = gh + 1.05
    for (fx, fy) in ((-0.25, -0.25), (-0.25, 0.25), (0.3, 0.0)):
        B.blob(stg, (fx, fy, zt + 0.12), 0.18, rng, 6, 3, M=MG, squash=0.7)
    B.cyl(stg, (0, 0, zt + 0.22), 0.5, 0.5, 0.26, seg=14, M=MG, rz=(0.85, 1.0))
    B.cyl(S["dark"], (0, 0, zt + 0.48), 0.34, 0.34, 0.01, seg=12, M=MG, rz=(0.85, 1.0), cap_bot=False)
    # ticket hut (wood walls, hip roof)
    MH = MG @ Tr(2.2, 3.4, 0)
    B.box(wood, (0, 0, 1.15), (1.7, 1.5, 2.3), MH)
    B.box(S["dark"], (-0.86, 0, 1.0), (0.02, 0.6, 1.2), MH)
    B.roof(S["groof"], 1.7, 1.5, 0.7, over=0.5, flare=0.2, curl=0.2, ridge=0.1, thick=0.1, M=MH @ Rz(math.pi / 2), z0=2.3, under=S["geave"], nx=14, ny=10)
