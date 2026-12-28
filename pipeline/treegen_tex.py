"""Procedural leaf / flower / aerial-root tiles for the tree library (own drawing, CC0): one 2048x2048 RGBA atlas, 4x4 tiles of 512 px.
Each tile has a world size in metres (w, h); drawing uses separate px/m per axis so a 0.6 x 3 m willow strand still fills its square tile.
Transparent pixels keep the mean leaf colour, so alpha-tested edges do not get dark or white fringes."""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter

# 2026-12-25: TREEGEN_T=1024 draws a 4096 atlas (near leaves at 1-2 m were magnified 2-4x); all drawing is metres x T, so only px change
T = int(os.environ.get("TREEGEN_T", "512"))
SS = 2  # supersample
# tile id -> (col, row, world w m, world h m)
TILES = {  # (col, row, world w m, world h m[, cell span cols, rows]); 2026-12-24 photo leaves: smaller cards, real leaf sizes inside
    "lieu_strand": (0, 0, 0.45, 2.4, 1, 2), "lieu_clump": (1, 0, 0.85, 0.85), "locvung_clump": (2, 0, 0.85, 0.85), "locvung_flower": (3, 0, 0.55, 1.5),
    "si_clump": (1, 1, 0.95, 0.95), "si_root": (2, 1, 0.9, 4.0), "sau_leaf": (3, 1, 1.1, 1.1),
    "xacu_leaf": (0, 2, 1.15, 1.15), "phuong_leaf": (1, 2, 1.3, 1.3), "phuong_flower": (2, 2, 1.1, 1.1), "bang_leaf": (3, 2, 1.35, 1.35),
    "sua_leaf": (0, 3, 1.0, 1.0), "banglang_clump": (1, 3, 1.0, 1.0), "banglang_flower": (2, 3, 0.9, 1.2), "phuong_leaf2": (3, 3, 1.3, 1.3),
}


def _lin(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Tile:
    def __init__(self, tid, rng, bg):
        self.c, self.r, self.w, self.h = TILES[tid][:4]
        self.sx, self.sy = T * SS / self.w, T * SS / self.h
        self.im = Image.new("RGBA", (T * SS, T * SS), bg + (0,))
        self.d = ImageDraw.Draw(self.im)
        self.rng = rng

    def px(self, x, y):  # metres from tile centre (y up) -> pixels
        return (T * SS / 2 + x * self.sx, T * SS / 2 - y * self.sy)

    def poly(self, pts, col):
        self.d.polygon([self.px(*p) for p in pts], fill=col + (255,))

    def line(self, p, q, col, wm):
        a, b = self.px(*p), self.px(*q)
        self.d.line([a, b], fill=col + (255,), width=max(1, int(wm * (self.sx + self.sy) / 2)))

    def leaf(self, x, y, ang, L, W, col, shape="ovate", vein=True):
        """Leaf from base (x,y) pointing at angle `ang` (rad, from +x)."""
        n = 14
        prof = {"ovate": lambda t: math.sin(math.pi * t ** 0.75) ** 0.8, "obovate": lambda t: math.sin(math.pi * t ** 1.5) ** 0.8,
                "lance": lambda t: math.sin(math.pi * t ** 0.9) ** 1.1, "oblong": lambda t: min(1, 4 * t * (1 - t) * 1.6) ** 0.7,
                "round": lambda t: math.sin(math.pi * t) ** 0.6}[shape]
        ca, sa = math.cos(ang), math.sin(ang)
        left, right = [], []
        for i in range(n + 1):
            t = i / n
            w = prof(t) * W / 2
            lx, ly = t * L, w
            left.append((x + lx * ca - ly * sa, y + lx * sa + ly * ca))
            right.append((x + lx * ca + ly * sa, y + lx * sa - ly * ca))
        dark = _lin(col, (10, 30, 10), 0.22)
        light = _lin(col, (255, 255, 200), 0.10)
        self.poly(left + [(x + L * ca, y + L * sa)], light)
        self.poly(right[::-1] + [(x, y)], dark)
        self.poly(left + right[::-1], col)
        if vein:
            self.line((x, y), (x + L * 0.95 * ca, y + L * 0.95 * sa), _lin(col, (235, 235, 170), 0.35), max(L, W) * 0.035)

    def finish(self):
        return self.im.resize((T, T), Image.LANCZOS)


def _jit(col, rng, a=14):
    return tuple(max(0, min(255, c + rng.randint(-a, a))) for c in col)


def _stem(t, p, q, col=(80, 62, 40), w=0.012):
    t.line(p, q, col, w)


def compound(t, rng, x, y, ang, L, nleaf, lw, ll, col, shape="ovate", pairs=True, curve=0.0, tip=True):
    """Pinnate leaf: rachis from (x,y), leaflets on both sides."""
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = x, y
    seg = L / (nleaf + 1)
    a = ang
    for i in range(nleaf):
        a += curve
        ca, sa = math.cos(a), math.sin(a)
        nx, ny = px + ca * seg, py + sa * seg
        _stem(t, (px, py), (nx, ny), (95, 105, 50), 0.01)
        s = 0.55 + 0.45 * math.sin(math.pi * (i + 0.6) / (nleaf + 0.2))  # leaflets biggest in the middle
        for sg in ((1, -1) if pairs else ((1,) if i % 2 == 0 else (-1,))):
            t.leaf(nx, ny, a + sg * rng.uniform(0.9, 1.2), ll * s, lw * s, _jit(col, rng), shape)
        px, py = nx, ny
    if tip:
        t.leaf(px, py, a, ll * 0.9, lw * 0.9, _jit(col, rng), shape)


def draw_procedural(seed=7):
    """Legacy own-drawn tiles (CC0). Still used for flowers + aerial roots; the leaf tiles are overwritten by draw_all() with photo clusters."""
    rng = random.Random(seed)
    atlas = Image.new("RGBA", (T * 4, T * 4), (0, 0, 0, 0))

    def put(tid, tile):
        c, r = TILES[tid][:2]
        atlas.paste(tile.finish(), (c * T, r * T))

    def new(tid, bg):
        return Tile(tid, rng, bg)

    # --- willow: hanging twig with narrow leaves; and a leafy clump
    g = (118, 152, 52)
    t = new("lieu_strand", g)
    for k in range(5):
        x0 = rng.uniform(-0.28, 0.28)
        wob = rng.uniform(-0.05, 0.05)
        pts = [(x0 + wob * math.sin(i * 0.7 + k), 1.7 - i * 0.12) for i in range(28)]
        for a, b in zip(pts, pts[1:]):
            _stem(t, a, b, (96, 90, 52), 0.012)
        for i, (px, py) in enumerate(pts[1:], 1):
            if py > -1.6 and rng.random() < 0.97:
                for sg in (-1, 1):
                    t.leaf(px, py, -math.pi / 2 + sg * rng.uniform(0.4, 0.9), rng.uniform(0.2, 0.3), 0.04, _jit(g, rng, 18), "lance")
    put("lieu_strand", t)
    t = new("lieu_clump", g)
    for k in range(7):
        a0 = rng.uniform(0, math.tau)
        x0, y0 = math.cos(a0) * 0.15, math.sin(a0) * 0.15
        ang = rng.uniform(-3.0, 0.0) if rng.random() < 0.6 else rng.uniform(0, math.tau)
        for i in range(9):
            px, py = x0 + math.cos(ang) * 0.06 * i, y0 + math.sin(ang) * 0.06 * i
            for sg in (-1, 1):
                t.leaf(px, py, ang + sg * rng.uniform(0.6, 1.1), rng.uniform(0.17, 0.25), 0.035, _jit(g, rng, 18), "lance")
    put("lieu_clump", t)

    # --- lộc vừng: glossy obovate leaves in rosettes at twig tips; red hanging raceme
    g = (62, 118, 46)
    t = new("locvung_clump", g)
    for k in range(7):
        a0 = rng.uniform(0, math.tau); r0 = rng.uniform(0, 0.28)
        cx, cy = math.cos(a0) * r0, math.sin(a0) * r0
        for j in range(7):
            ang = rng.uniform(0, math.tau)
            t.leaf(cx, cy, ang, rng.uniform(0.2, 0.3), rng.uniform(0.08, 0.12), _jit(g, rng, 16), "obovate")
    put("locvung_clump", t)
    t = new("locvung_flower", (150, 40, 50))
    for k in range(3):
        x0 = rng.uniform(-0.15, 0.15)
        t.line((x0, 0.74), (x0 + rng.uniform(-0.02, 0.02), -0.2), (120, 100, 60), 0.01)
        for i in range(110):
            y = 0.72 - rng.random() ** 0.9 * 1.1
            x = x0 + rng.uniform(-0.04, 0.04)
            col = _jit((205, 35, 55) if rng.random() < 0.7 else (235, 120, 130), rng, 20)
            t.line((x, y), (x + rng.uniform(-0.05, 0.05), y - rng.uniform(0.03, 0.09)), col, 0.01)
    put("locvung_flower", t)

    # --- si / đa: small dark ovate glossy leaves; aerial roots curtain
    g = (36, 88, 38)
    t = new("si_clump", g)
    for k in range(5):
        a0 = rng.uniform(0, math.tau); ln = rng.uniform(0.25, 0.4)
        x0, y0 = math.cos(a0) * 0.12, math.sin(a0) * 0.12
        t.line((x0, y0), (x0 + math.cos(a0) * ln, y0 + math.sin(a0) * ln), (70, 60, 40), 0.012)
        for j in range(10):
            f = j / 9
            px, py = x0 + math.cos(a0) * ln * f, y0 + math.sin(a0) * ln * f
            for sg in (-1, 1):
                t.leaf(px, py, a0 + sg * rng.uniform(0.6, 1.3), rng.uniform(0.11, 0.16), rng.uniform(0.05, 0.07), _jit(g, rng, 16), "ovate")
    put("si_clump", t)
    t = new("si_root", (95, 80, 60))
    for k in range(16):
        x0 = rng.uniform(-0.4, 0.4); top = 2.0
        n = 40
        pts = [(x0 + 0.03 * math.sin(i * 0.4 + k) + (k % 3 - 1) * 0.004 * i, top - i * (rng.uniform(3.6, 4.0) / n)) for i in range(n)]
        col = _jit((98, 78, 58), rng, 14)
        wd = rng.uniform(0.008, 0.02)
        for a, b in zip(pts, pts[1:]):
            _stem(t, a, b, col, wd * (1.0 - (top - a[1]) / 6))
    put("si_root", t)

    # --- sấu: pinnate leaf 9-11 leaflets, mid light green; tuft of 3 fronds
    g = (88, 138, 48)
    t = new("sau_leaf", g)
    for k in range(3):
        compound(t, rng, rng.uniform(-0.15, 0.15), -0.6, math.pi / 2 + rng.uniform(-0.6, 0.6), 1.25, 9, 0.09, 0.28, g, "oblong", curve=rng.uniform(-0.05, 0.05))
    put("sau_leaf", t)
    # --- xà cừ: paripinnate 4-6 pairs of broad glossy leaflets, darker
    g = (40, 98, 42)
    t = new("xacu_leaf", g)
    for k in range(3):
        compound(t, rng, rng.uniform(-0.2, 0.2), -0.6, math.pi / 2 + rng.uniform(-0.7, 0.7), 1.15, 5, 0.17, 0.34, g, "ovate", tip=False, curve=rng.uniform(-0.04, 0.04))
    put("xacu_leaf", t)
    # --- phượng: bipinnate feathery
    g = (112, 165, 62)
    for tid in ("phuong_leaf", "phuong_leaf2"):
        t = new(tid, g)
        for k in range(3):
            ang = math.pi / 2 + rng.uniform(-0.7, 0.7)
            x0, y0 = rng.uniform(-0.2, 0.2), -0.7
            L = 1.3
            ca, sa = math.cos(ang), math.sin(ang)
            nsub = 9
            for i in range(1, nsub + 1):
                f = i / (nsub + 1)
                px, py = x0 + ca * L * f, y0 + sa * L * f
                sl = 0.42 * (0.5 + 0.5 * math.sin(math.pi * f))
                for sg in (-1, 1):
                    compound(t, rng, px, py, ang + sg * 1.2, sl, 8, 0.028, 0.065, _jit(g, rng, 10), "oblong", tip=False)
            _stem(t, (x0, y0), (x0 + ca * L, y0 + sa * L), (95, 110, 55), 0.012)
        put(tid, t)
    t = new("phuong_flower", (200, 50, 30))
    for k in range(14):
        a0 = rng.uniform(0, math.tau); r0 = rng.uniform(0, 0.4)
        cx, cy = math.cos(a0) * r0, math.sin(a0) * r0
        for j in range(5):
            ang = rng.uniform(0, math.tau)
            col = _jit((220, 45, 28) if rng.random() < 0.75 else (240, 110, 40), rng, 15)
            t.leaf(cx, cy, ang, rng.uniform(0.1, 0.15), rng.uniform(0.08, 0.12), col, "round", vein=False)
        t.leaf(cx, cy, rng.uniform(0, 6.28), 0.12, 0.03, (245, 235, 170), "lance", vein=False)
    put("phuong_flower", t)

    # --- bàng: big obovate leaves in a rosette
    g = (72, 128, 40)
    t = new("bang_leaf", g)
    for ring, (cnt, L0) in enumerate(((5, 0.5), (7, 0.7))):
        for j in range(cnt):
            ang = j * math.tau / cnt + rng.uniform(-0.3, 0.3) + ring * 0.4
            L = L0 * rng.uniform(0.85, 1.1)
            t.leaf(0, 0, ang, L, L * 0.55, _jit(g, rng, 18), "obovate")
    put("bang_leaf", t)

    # --- sưa: imparipinnate with 7-9 oval leaflets, fresh light green
    g = (124, 172, 74)
    t = new("sua_leaf", g)
    for k in range(4):
        compound(t, rng, rng.uniform(-0.2, 0.2), -0.55, math.pi / 2 + rng.uniform(-0.8, 0.8), 0.95, 5, 0.1, 0.19, g, "ovate", pairs=False, curve=rng.uniform(-0.05, 0.05))
    put("sua_leaf", t)

    # --- bằng lăng: oblong leaves; pink-purple panicle
    g = (66, 126, 54)
    t = new("banglang_clump", g)
    for k in range(6):
        a0 = rng.uniform(0, math.tau); r0 = rng.uniform(0, 0.25)
        cx, cy = math.cos(a0) * r0, math.sin(a0) * r0
        for j in range(6):
            ang = a0 + rng.uniform(-1.2, 1.2)
            t.leaf(cx, cy, ang, rng.uniform(0.3, 0.42), rng.uniform(0.11, 0.16), _jit(g, rng, 16), "oblong")
    put("banglang_clump", t)
    t = new("banglang_flower", (170, 90, 170))
    for k in range(22):
        y = 0.5 - rng.random() ** 1.3 * 1.0
        x = rng.uniform(-0.3, 0.3) * (0.4 + (0.55 - y) * 0.6)
        col = _jit((185, 100, 190) if rng.random() < 0.6 else (215, 150, 215), rng, 15)
        for j in range(5):
            t.leaf(x, y, rng.uniform(0, 6.28), rng.uniform(0.07, 0.1), rng.uniform(0.06, 0.09), col, "round", vein=False)
    put("banglang_flower", t)
    return atlas




# ---------------------------------------------------------------- photo leaf clusters (2026-12-24)
# Leaves cut from ambientCG LeafSet photos (CC0, data/raw/trees/leaves, pipeline/treegen_fetch.py --leaves): colour = species green x the photo's
# own luminance detail (veins, gloss, blemishes), normals from the set's NormalGL rotated with each leaf + a random per-leaf tilt, a soft
# contact shadow under every new leaf. Outputs an RGBA albedo atlas and an RGB tangent-space normal atlas with the same layout.
import os
import numpy as np
from PIL import ImageChops

LEAF_RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw", "trees", "leaves")
# tile -> (leaf sets, leaf length m, width scale, layout, species colour sRGB)
PHOTO = {
    "lieu_strand": (("LeafSet013",), 0.11, 0.9, "strand", (118, 152, 52)),
    "lieu_clump": (("LeafSet013",), 0.10, 0.9, "twig", (118, 152, 52)),
    "locvung_clump": (("LeafSet022",), 0.17, 1.0, "rosette", (62, 118, 46)),
    "si_clump": (("LeafSet022",), 0.075, 1.0, "twig", (36, 88, 38)),
    "sau_leaf": (("LeafSet018", "LeafSet022"), 0.10, 0.75, "pinnate", (88, 138, 48)),
    "xacu_leaf": (("LeafSet022",), 0.10, 0.9, "pinnate", (40, 98, 42)),
    # 2026-12-25: phượng is twice-compound with ~1.3 cm leaflets (L0), drawn procedurally ("bipinnate"); the old "frond" layout pasted 16 cm leaf photos
    "phuong_leaf": (("LeafSet019",), 0.013, 1.0, "bipinnate", (112, 165, 62)),
    "phuong_leaf2": (("LeafSet019",), 0.013, 1.0, "bipinnate", (104, 158, 58)),
    "bang_leaf": (("LeafSet022", "LeafSet009"), 0.24, 1.0, "rosette", (72, 128, 40)),
    "sua_leaf": (("LeafSet024",), 0.05, 1.0, "pinnate", (124, 172, 74)),
    "banglang_clump": (("LeafSet022", "LeafSet018"), 0.17, 0.9, "twig", (66, 126, 54)),
}


def _label(mask):
    """4-connected components of a small bool mask (pure python BFS; ~256x256)."""
    h, w = mask.shape; lab = np.zeros((h, w), np.int32); n = 0; boxes = []
    for y0 in range(h):
        for x0 in range(w):
            if mask[y0, x0] and not lab[y0, x0]:
                n += 1; st = [(y0, x0)]; lab[y0, x0] = n; ys = [y0, y0]; xs = [x0, x0]; cnt = 0
                while st:
                    y, x = st.pop(); cnt += 1
                    ys[0] = min(ys[0], y); ys[1] = max(ys[1], y); xs[0] = min(xs[0], x); xs[1] = max(xs[1], x)
                    for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                        if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                            lab[yy, xx] = n; st.append((yy, xx))
                boxes.append((cnt, xs[0], ys[0], xs[1], ys[1]))
    return boxes


_CUT = {}


def leaves_of(aid):
    """Upright leaf cutouts (tip up) of one LeafSet: list of (RGBA image, normal RGB image)."""
    if aid in _CUT:
        return _CUT[aid]
    d = os.path.join(LEAF_RAW, aid)
    if not os.path.exists(os.path.join(d, ".done")):
        raise SystemExit("missing %s: run python pipeline/treegen_fetch.py --leaves" % d)
    col = Image.open(os.path.join(d, "diff.jpg")).convert("RGB")
    opa = Image.open(os.path.join(d, "opa.jpg")).convert("L")
    nor = Image.open(os.path.join(d, "nor.jpg")).convert("RGB")
    W = col.size[0]; S = 256; k = W / S
    small = np.asarray(opa.resize((S, S), Image.BILINEAR)) > 100
    out = []
    for cnt, x0, y0, x1, y1 in sorted(_label(small), key=lambda b: (b[2] // 40, b[1])):
        if cnt < 250:
            continue
        box = (max(0, int((x0 - 2) * k)), max(0, int((y0 - 2) * k)), min(W, int((x1 + 3) * k)), min(W, int((y1 + 3) * k)))
        a = np.asarray(opa.crop(box), float) / 255.0
        ys, xs = np.nonzero(a > 0.5)
        cx, cy = xs.mean(), ys.mean()
        cov = np.cov(np.stack([xs - cx, ys - cy]))
        ev, evec = np.linalg.eigh(cov); ax = evec[:, 1]  # main axis (image coords, y down)
        ang = math.degrees(math.atan2(-ax[1], ax[0]))  # CCW from +x, y up
        rot = 90 - ang
        c = col.crop(box).convert("RGBA"); c.putalpha(opa.crop(box))
        n = nor.crop(box)
        c = c.rotate(rot, Image.BICUBIC, expand=True)
        n = n.rotate(rot, Image.BICUBIC, expand=True, fillcolor=(128, 128, 255))
        nv = np.asarray(n, float) / 127.5 - 1.0
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        nx = cr * nv[..., 0] - sr * nv[..., 1]; ny = sr * nv[..., 0] + cr * nv[..., 1]
        nv = np.stack([nx, ny, nv[..., 2]], -1)
        bb = c.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox()
        if not bb:
            continue
        c = c.crop(bb); nimg = Image.fromarray(np.clip((nv + 1) * 127.5, 0, 255).astype(np.uint8)).crop(bb)
        # tip vs petiole: the petiole end is the thinner one over its last 12 %
        al = np.asarray(c.getchannel("A")) > 100; hgt = al.shape[0]; e = max(2, hgt // 8)
        if al[:e].sum() < al[-e:].sum():  # top end thinner -> petiole on top: flip so the tip points up
            c = c.rotate(180); nimg = _flip_normals(np.asarray(nimg))
        out.append((c, nimg))
    _CUT[aid] = out
    print("leafset", aid, len(out), "leaves", flush=True)
    return out


def _flip_normals(na):
    """Rotate a normal image by 180 degrees: pixels reversed and (x, y) negated."""
    na = na[::-1, ::-1].astype(np.int16)
    na = np.stack([255 - na[..., 0], 255 - na[..., 1], na[..., 2]], -1)
    return Image.fromarray(na.astype(np.uint8))


class PTile:
    """One photo cluster tile: float accumulators for colour, alpha, normal."""
    def __init__(self, tid, rng):
        c, r, w, h = TILES[tid][:4]
        cw, ch = (TILES[tid][4:6] or (1, 1))
        self.W, self.H = T * cw, T * ch
        self.sx, self.sy = self.W / w, self.H / h
        self.rgb = np.zeros((self.H, self.W, 3)); self.a = np.zeros((self.H, self.W)); self.n = np.zeros((self.H, self.W, 3)); self.n[..., 2] = 1
        self.rng = rng

    def px(self, x, y):
        return (self.W / 2 + x * self.sx, self.H / 2 - y * self.sy)

    def line(self, p, q, col, wm):
        im = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(im).line([self.px(*p), self.px(*q)], fill=255, width=max(1, int(round(wm * self.sx))))
        m = np.asarray(im, float)[..., None] / 255.0
        self.rgb = self.rgb * (1 - m) + np.array(col, float) / 255.0 * m
        self.a = np.maximum(self.a, m[..., 0])

    def leaf(self, cut, x, y, ang, L, ws, col, tilt, depth):
        """Paste a cutout with its base at (x, y) m, tip toward `ang` (rad, CCW from +x), length L m."""
        c, n = cut
        hp = max(4, int(L * self.sy * 1.0 if abs(math.sin(ang)) > 0.7 else L * (self.sx + self.sy) / 2))
        wp = max(2, int(hp * c.size[0] / c.size[1] * ws))
        if self.rng.random() < 0.5:
            c = c.transpose(Image.FLIP_LEFT_RIGHT); na = np.asarray(n)[:, ::-1].copy(); na[..., 0] = 255 - na[..., 0]; n = Image.fromarray(na)
        c = c.resize((wp, hp), Image.LANCZOS); n = n.resize((wp, hp), Image.BILINEAR)
        rot = math.degrees(ang) - 90
        c = c.rotate(rot, Image.BICUBIC, expand=True); n = n.rotate(rot, Image.BILINEAR, expand=True, fillcolor=(128, 128, 255))
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        # base point (bottom centre of the upright leaf) after rotation about the image centre
        bx, by = 0.0, hp / 2.0  # offset from centre, image y down
        rx, ry = cr * bx + sr * by, -sr * bx + cr * by
        X, Yp = self.px(x, y)
        ox, oy = int(round(X - (c.size[0] / 2 + rx))), int(round(Yp - (c.size[1] / 2 + ry)))
        x0, y0 = max(0, ox), max(0, oy); x1, y1 = min(self.W, ox + c.size[0]), min(self.H, oy + c.size[1])
        if x1 <= x0 or y1 <= y0:
            return
        ca = np.asarray(c, float)[y0 - oy:y1 - oy, x0 - ox:x1 - ox] / 255.0
        nv = np.asarray(n, float)[y0 - oy:y1 - oy, x0 - ox:x1 - ox] / 127.5 - 1.0
        nx = cr * nv[..., 0] - sr * nv[..., 1]; ny = sr * nv[..., 0] + cr * nv[..., 1]
        nv = np.stack([nx + tilt[0], ny + tilt[1], np.abs(nv[..., 2])], -1); nv /= np.linalg.norm(nv, axis=-1, keepdims=True) + 1e-6
        al = ca[..., 3]
        # colour: species green x the photo's luminance detail (normalised by this leaf's mean)
        lum = ca[..., :3] @ np.array([0.3, 0.59, 0.11])
        m = lum[al > 0.5].mean() if (al > 0.5).any() else 0.5
        det = np.clip(lum / max(m, 1e-3), 0.35, 1.7)[..., None] ** 0.85
        rgb = np.array(col, float) / 255.0 * det * (0.78 + 0.22 * depth) * (1 + 0.12 * (tilt[1] - abs(tilt[0]) * 0.3))
        # soft contact shadow of this leaf on what is already there (light from the top-left)
        sh = Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(1, hp / 14)))
        sa = np.asarray(sh, float) / 255.0
        sy0, sx0 = y0 + max(1, hp // 16), x0 + max(1, hp // 24)
        sy1, sx1 = min(self.H, sy0 + sa.shape[0]), min(self.W, sx0 + sa.shape[1])
        self.rgb[sy0:sy1, sx0:sx1] *= (1 - 0.35 * sa[:sy1 - sy0, :sx1 - sx0])[..., None]
        A = al[..., None]
        self.rgb[y0:y1, x0:x1] = self.rgb[y0:y1, x0:x1] * (1 - A) + rgb * A
        self.n[y0:y1, x0:x1] = self.n[y0:y1, x0:x1] * (1 - A) + nv * A
        self.a[y0:y1, x0:x1] = np.maximum(self.a[y0:y1, x0:x1], al)

    def images(self):
        a = np.clip(self.a, 0, 1)
        rgb = self.rgb.copy()
        # bleed leaf colour into transparent texels (no dark fringes in the mips)
        prem = Image.fromarray(np.clip(rgb * a[..., None] * 255, 0, 255).astype(np.uint8)); am = Image.fromarray((a * 255).astype(np.uint8))
        for r in (2, 6, 16, 40):
            pb = np.asarray(prem.filter(ImageFilter.BoxBlur(r)), float); ab = np.asarray(am.filter(ImageFilter.BoxBlur(r)), float)[..., None]
            fill = (a < 0.02)[..., None] & (ab > 0.5)
            rgb = np.where(fill & (rgb.sum(-1, keepdims=True) == 0), pb / np.maximum(ab, 1), rgb)
        mean = (self.rgb * a[..., None]).sum((0, 1)) / max(a.sum(), 1)
        rgb = np.where(rgb.sum(-1, keepdims=True) == 0, mean, rgb)
        alb = Image.fromarray(np.concatenate([np.clip(rgb * 255, 0, 255), a[..., None] * 255], -1).astype(np.uint8), "RGBA")
        n = self.n.copy(); n[a < 0.05] = (0, 0, 1)
        nor = Image.fromarray(np.clip((n * 0.5 + 0.5) * 255, 0, 255).astype(np.uint8), "RGB")
        return alb, nor


def _leaflet_cuts(rng, n=3):
    """Procedural leaflet cutouts (tip up, base at the bottom centre): long narrow oblong with a midrib, edges darker, normal bulging outward from the midrib."""
    H = 96; out = []
    for i in range(n):
        W = int(H * rng.uniform(0.3, 0.4)); hw0 = W / 2 - 1
        yy, xx = np.mgrid[0:H, 0:W]; t_ = 1 - (yy + 0.5) / H; x = (xx + 0.5) - W / 2
        hw = hw0 * np.clip(np.sin(math.pi * np.clip(t_ * 0.92 + 0.04, 0, 1)) ** 0.6, 0, 1) + 0.01
        al = np.clip((hw - np.abs(x)) / 1.5 + 0.5, 0, 1)
        r = np.abs(x) / hw
        lum = 0.62 + 0.3 * (1 - np.clip(r, 0, 1)) - 0.22 * (np.abs(x) < 1.6) * (t_ > 0.04)
        g = np.clip(lum * 255, 0, 255)
        c = Image.fromarray(np.stack([g, g, g, al * 255], -1).astype(np.uint8), "RGBA")
        nx = np.clip(x / hw, -1, 1) * 0.5; nz = np.sqrt(1 - nx * nx)
        nn = Image.fromarray(np.clip(np.stack([nx, np.zeros_like(nx), nz], -1) * 127.5 + 127.5, 0, 255).astype(np.uint8), "RGB")
        out.append((c, nn))
    return out


def _cluster(t, tid, rng):
    sets, L0, ws, lay, col = PHOTO[tid]
    cuts = [c for s in sets for c in leaves_of(s)]
    stem = (92, 78, 52)
    w, h = TILES[tid][2], TILES[tid][3]
    jit = lambda: tuple(max(0, min(255, c + rng.randint(-12, 12))) for c in col)
    tl = lambda: (rng.gauss(0, 0.45), rng.gauss(0.1, 0.45))
    pick = lambda: cuts[rng.randrange(len(cuts))]
    R = min(w, h) / 2
    if lay == "twig":  # twigs from near the centre, alternate leaves angled forward
        for k in range(14):
            a0 = (k + rng.random() * 0.7) * math.tau / 14; ln = R * rng.uniform(0.6, 0.95)
            x0, y0 = math.cos(a0) * R * 0.12, math.sin(a0) * R * 0.12
            t.line((x0, y0), (x0 + math.cos(a0) * ln, y0 + math.sin(a0) * ln), stem, 0.006)
            nl = max(4, int(ln / (L0 * 0.35)))
            for j in range(nl):
                f = (j + 0.5) / nl; px_, py_ = x0 + math.cos(a0) * ln * f, y0 + math.sin(a0) * ln * f
                sg = 1 if j % 2 else -1
                t.leaf(pick(), px_, py_, a0 + sg * rng.uniform(0.5, 1.0), L0 * rng.uniform(0.8, 1.15), ws, jit(), tl(), rng.random())
    elif lay == "rosette":  # leaves radiating from twig tips (bàng, lộc vừng)
        for k in range(5 if L0 > 0.2 else 7):
            a0 = rng.uniform(0, math.tau); r0 = rng.uniform(0.15, 0.6) * R
            cx, cy = math.cos(a0) * r0, math.sin(a0) * r0
            t.line((0, 0), (cx, cy), stem, 0.008)
            n = rng.randint(6, 9)
            for j in range(n):
                ang = j * math.tau / n + rng.uniform(-0.3, 0.3)
                t.leaf(pick(), cx, cy, ang, L0 * rng.uniform(0.75, 1.1), ws, jit(), tl(), j / n)
    elif lay == "pinnate":  # compound leaves: rachis with leaflet pairs
        for k in range(6):
            ang = (k + rng.random() * 0.6) * math.tau / 6; ln = R * rng.uniform(0.75, 0.95)
            x0, y0 = -math.cos(ang) * R * 0.25, -math.sin(ang) * R * 0.25
            t.line((x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln), stem, 0.005)
            npair = max(3, int(ln / (L0 * 0.55)))
            for j in range(npair):
                f = 0.15 + 0.85 * (j + 0.5) / npair; px_, py_ = x0 + math.cos(ang) * ln * f, y0 + math.sin(ang) * ln * f
                for sg in (-1, 1):
                    t.leaf(pick(), px_, py_, ang + sg * rng.uniform(0.9, 1.3), L0 * rng.uniform(0.8, 1.1), ws, jit(), tl(), rng.random())
            t.leaf(pick(), x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln, ang, L0, ws, jit(), tl(), 1.0)
    elif lay == "frond":  # phượng: bipinnate, fern-like pinnae along a rachis
        for k in range(5):
            ang = (k + rng.random() * 0.6) * math.tau / 5; ln = R * 0.95
            x0, y0 = -math.cos(ang) * R * 0.3, -math.sin(ang) * R * 0.3
            t.line((x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln), stem, 0.005)
            for j in range(9):
                f = (j + 0.5) / 9; px_, py_ = x0 + math.cos(ang) * ln * f, y0 + math.sin(ang) * ln * f
                for sg in (-1, 1):
                    t.leaf(pick(), px_, py_, ang + sg * 1.25, L0 * (0.6 + 0.6 * math.sin(math.pi * f)), ws, jit(), tl(), rng.random())
    elif lay == "bipinnate":  # phượng: rachis -> pinnae (pairs) -> ~1 cm leaflets (pairs); leaflets are drawn, not cut from photos
        lcuts = _leaflet_cuts(rng)
        for k in range(10):  # ~35-50 cm leaves scattered over the card, pointing outward
            rb = rng.uniform(0.04, 0.4) * R; ab = rng.uniform(0, math.tau)
            x0, y0 = math.cos(ab) * rb, math.sin(ab) * rb
            ang = ab + rng.uniform(-1.0, 1.0); ln = R * rng.uniform(0.6, 0.8)
            while ln > 0.1 and math.hypot(x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln) + 0.14 > R * 0.99:
                ln *= 0.93
            t.line((x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln), stem, 0.003)
            npin = max(6, int(ln / 0.032))
            for j in range(npin):
                f = 0.1 + 0.9 * (j + 0.6) / npin; px_, py_ = x0 + math.cos(ang) * ln * f, y0 + math.sin(ang) * ln * f
                plen = 0.05 + 0.09 * math.sin(math.pi * min(1.0, f * 0.9 + 0.1))  # pinna length 5-14 cm, longest mid-rachis
                for sg in (-1, 1):
                    pa = ang + sg * rng.uniform(1.05, 1.3)
                    ex, ey = px_ + math.cos(pa) * plen, py_ + math.sin(pa) * plen
                    t.line((px_, py_), (ex, ey), stem, 0.0015)
                    pc = jit()
                    nl = max(4, int(plen / (L0 * 0.5)))
                    for i in range(nl):
                        g = (i + 0.5) / nl; lx, ly = px_ + (ex - px_) * g, py_ + (ey - py_) * g
                        for s2 in (-1, 1):
                            t.leaf(lcuts[rng.randrange(len(lcuts))], lx, ly, pa + s2 * rng.uniform(0.95, 1.25), L0 * (1.1 - 0.35 * g) * rng.uniform(0.85, 1.1), ws, pc, tl(), rng.random())
                    t.leaf(lcuts[0], ex, ey, pa, L0 * 0.8, ws, pc, tl(), 1.0)
    elif lay == "strand":  # liễu: hanging twigs, narrow leaves pointing down
        for k in range(6):
            x0 = rng.uniform(-0.6, 0.6) * w / 2; top = h / 2 - 0.02; wob = rng.uniform(-0.03, 0.03)
            n = 30; pts = [(x0 + wob * math.sin(i * 0.5 + k), top - i * (h * 0.97 / n)) for i in range(n)]
            for p, q in zip(pts, pts[1:]):
                t.line(p, q, stem, 0.004)
            for i, (px_, py_) in enumerate(pts[1:], 1):
                for sg in (-1, 1):
                    if rng.random() < 0.85:
                        t.leaf(pick(), px_, py_, -math.pi / 2 + sg * rng.uniform(0.25, 0.6), L0 * rng.uniform(0.8, 1.15), ws, jit(), tl(), rng.random())


def draw_all(seed=7):
    """Returns (albedo RGBA atlas, normal RGB atlas). Flowers + aerial roots stay own-drawn; leaf tiles are photo clusters."""
    atlas = draw_procedural(seed)
    nat = Image.new("RGB", atlas.size, (128, 128, 255))
    rng = random.Random(seed + 1)
    for tid in PHOTO:
        t = PTile(tid, rng)
        _cluster(t, tid, rng)
        alb, nor = t.images()
        c, r = TILES[tid][:2]
        atlas.paste(alb, (c * T, r * T)); nat.paste(nor, (c * T, r * T))
    return atlas, nat


def tile_uv(tid, inset=0.004):
    c, r, w, h = TILES[tid][:4]
    cw, ch = (TILES[tid][4:6] or (1, 1))
    return (c / 4 + inset, r / 4 + inset, (c + cw) / 4 - inset, (r + ch) / 4 - inset)


if __name__ == "__main__":
    import sys
    a, n = draw_all()
    a.save(sys.argv[1] if len(sys.argv) > 1 else "atlas.png"); n.save((sys.argv[1] if len(sys.argv) > 1 else "atlas.png").replace(".png", "_n.png"))
