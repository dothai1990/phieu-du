"""Procedural leaf / flower / aerial-root tiles for the tree library (own drawing, CC0): one 2048x2048 RGBA atlas, 4x4 tiles of 512 px.
Each tile has a world size in metres (w, h); drawing uses separate px/m per axis so a 0.6 x 3 m willow strand still fills its square tile.
Transparent pixels keep the mean leaf colour, so alpha-tested edges do not get dark or white fringes."""
import math, random
from PIL import Image, ImageDraw, ImageFilter

T = 512
SS = 2  # supersample
# tile id -> (col, row, world w m, world h m)
TILES = {
    "lieu_strand": (0, 0, 0.9, 3.4), "lieu_clump": (1, 0, 1.1, 1.1), "locvung_clump": (2, 0, 1.2, 1.2), "locvung_flower": (3, 0, 0.55, 1.5),
    "si_clump": (0, 1, 1.1, 1.1), "si_root": (1, 1, 0.9, 4.0), "sau_leaf": (2, 1, 1.5, 1.5), "xacu_leaf": (3, 1, 1.5, 1.5),
    "phuong_leaf": (0, 2, 1.7, 1.7), "phuong_flower": (1, 2, 1.1, 1.1), "bang_leaf": (2, 2, 1.8, 1.8), "sua_leaf": (3, 2, 1.3, 1.3),
    "banglang_clump": (0, 3, 1.4, 1.4), "banglang_flower": (1, 3, 0.9, 1.2), "phuong_leaf2": (2, 3, 1.7, 1.7),
}


def _lin(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Tile:
    def __init__(self, tid, rng, bg):
        self.c, self.r, self.w, self.h = TILES[tid]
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


def draw_all(seed=7):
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


def tile_uv(tid, inset=0.004):
    c, r, w, h = TILES[tid]
    return (c / 4 + inset, r / 4 + inset, (c + 1) / 4 - inset, (r + 1) / 4 - inset)


if __name__ == "__main__":
    import sys
    draw_all().save(sys.argv[1] if len(sys.argv) > 1 else "atlas.png")
