"""Style "hanoi" (D18 P3b): the Ha Noi look that bldg.py and trees.py read. Selected by pipeline/regions/<id>.json `style`; loaded by styles.load().
Pure data + one position function; the numbers are exactly the constants that used to sit in bldg.py / trees.py (no visual change).
Typology ids: 0 tube house, 1 old house, 2 French colonial, 3 modern, 4 collective housing (bldg.T_TUBE .. T_TT).
Not here (other owners): kit.py / neardetail.py / texgen.py palettes (sign + facade agents)."""
import os
BH5 = os.environ.get("BH5", "1") != "0"
NAME = "hanoi"
VERSION = 2            # bump when a number below changes
T_TUBE, T_OLD, T_FR, T_MOD, T_TT = 0, 1, 2, 3, 4

# ---------------------------------------------------------------- buildings (bldg.py)
GHT = {0: 3.9, 1: 3.2, 2: 4.5, 3: 4.4, 4: 3.4}   # ground-floor height the facade shader assumes per style
# streets with French-colonial frontage (verify: docs/research/buildings.md)
FRENCH_STREETS = ("Tràng Tiền", "Hàng Khay", "Lý Thái Tổ", "Lê Thái Tổ", "Ngô Quyền", "Hàng Bài", "Tràng Thi", "Phan Chu Trinh", "Lý Thường Kiệt",
                  "Lê Phụng Hiểu", "Tông Đản", "Trần Hưng Đạo", "Quang Trung", "Lê Thánh Tông", "Nhà Chung", "Cách mạng Tháng Tám", "Nguyễn Du",
                  "Đinh Tiên Hoàng", "Đinh Lễ", "Bà Triệu", "Hai Bà Trưng", "Lò Đúc", "Yết Kiêu", "Lê Lai", "Trần Quang Khải")

WALL_PAL = {
    T_TUBE: [((240, 222, 165), 16), ((232, 200, 125), 8), ((236, 233, 224), 14), ((176, 176, 170), 13), ((196, 204, 208), 5), ((232, 198, 192), 5),
             ((196, 216, 196), 4), ((205, 145, 115), 4), ((156, 190, 216), 3), ((168, 118, 96), 3), ((136, 136, 130), 7), ((218, 198, 168), 10),
             ((222, 214, 120), 3), ((205, 120, 100), 2), ((250, 246, 235), 3)],
    T_OLD: [((205, 170, 110), 20), ((176, 130, 96), 18), ((190, 186, 170), 14), ((226, 205, 150), 14), ((150, 140, 128), 14), ((215, 195, 165), 10),
            ((178, 98, 72), 8)],
    T_FR: [((236, 205, 132), 38), ((245, 232, 190), 26), ((232, 190, 150), 10), ((250, 244, 228), 9), ((226, 214, 170), 10), ((205, 170, 120), 7)],
    T_MOD: [((150, 178, 198), 14), ((96, 118, 138), 14), ((196, 196, 192), 16), ((240, 238, 232), 10), ((220, 205, 170), 8), ((126, 140, 130), 6),
            ((180, 150, 120), 5), ((84, 96, 112), 8)],
    T_TT: [((222, 212, 160), 28), ((178, 188, 170), 20), ((205, 196, 182), 16), ((226, 190, 176), 8), ((190, 196, 200), 14), ((232, 226, 200), 8)],
}
# 2026-12-22 BH5: modern blocks get a wider, less grey range of tones (warm stone, terracotta, charcoal, glass teal / blue, off-white, sand)
MOD_EXTRA = [((214, 196, 168), 9), ((190, 128, 100), 6), ((70, 78, 90), 7), ((92, 140, 150), 7), ((236, 232, 222), 8), ((170, 160, 140), 8),
             ((128, 156, 120), 4), ((150, 120, 100), 4), ((120, 150, 190), 6), ((200, 180, 140), 6)]
SAT = {T_TUBE: 0.82, T_OLD: 0.84, T_FR: 0.84, T_MOD: 0.88, T_TT: 0.82}   # BH5: street-house wall palette saturation x0.82-0.88 (anh: "hoi qua sat", -15..20 %)


def desat(c, k):
    g = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return tuple(max(0, min(255, int(round(g + (v - g) * k)))) for v in c)


if BH5:
    WALL_PAL[T_MOD] = WALL_PAL[T_MOD] + MOD_EXTRA
    WALL_PAL = {t: [(desat(c, SAT[t]), w) for c, w in lst] for t, lst in WALL_PAL.items()}

# 2026-12-30 Old Quarter (Blender x east / y north box, north of the lake): older, darker, more varied house paint (street review 1229 item 7:
# "pale and clean"); tube / old houses only, the French quarter keeps WALL_PAL. Already muted values: no SAT pass. wires.py reads the box too.
OLD_QUARTER = (-650.0, 265.0, 450.0, 1000.0)
OQ_PAL = {
    T_TUBE: [((190, 148, 82), 16), ((206, 180, 112), 16), ((168, 128, 68), 8), ((134, 142, 118), 12), ((196, 182, 148), 13), ((182, 178, 166), 9),
             ((138, 134, 124), 9), ((162, 108, 82), 6), ((176, 140, 126), 4), ((114, 138, 134), 5), ((130, 104, 80), 4)],
    T_OLD: [((184, 142, 80), 22), ((152, 112, 82), 16), ((162, 158, 140), 14), ((196, 170, 112), 16), ((122, 116, 104), 14), ((176, 160, 130), 10),
            ((150, 86, 64), 8)],
}

# 2026-12-18 realism: weathered corrugated iron (rusty red, faded green, grey zinc), greyer concrete, duller tile (docs/research/buildings.md, refs oq_aerial)
TON_COLS = [((158, 72, 50), 26), ((132, 64, 46), 14), ((176, 90, 60), 8), ((66, 116, 84), 20), ((88, 130, 98), 6), ((120, 126, 124), 10),
            ((150, 154, 152), 6), ((62, 96, 140), 5), ((110, 78, 60), 5)]
TILE_COLS = [((150, 80, 58), 30), ((128, 76, 58), 22), ((112, 98, 88), 20), ((170, 100, 70), 10), ((88, 84, 80), 12), ((100, 106, 84), 6)]
FLAT_COLS = [((140, 138, 132), 26), ((122, 120, 116), 22), ((158, 154, 146), 16), ((104, 102, 98), 12), ((170, 160, 146), 8), ((150, 134, 120), 6),
             ((186, 184, 178), 5)]

FLOORS = {T_TUBE: [(2, 8), (3, 24), (4, 30), (5, 24), (6, 11), (7, 3)], T_OLD: [(1, 45), (2, 55)], T_FR: [(2, 25), (3, 45), (4, 30)],
          T_TT: [(4, 25), (5, 65), (6, 10)]}
MOD_BIG = [(6, 18), (8, 25), (10, 20), (12, 15), (15, 11), (18, 7), (24, 4)]
MOD_SMALL = [(3, 20), (4, 25), (5, 25), (6, 20), (8, 10)]


def mix(x, y):
    """Base typology weights (tube, old, french, modern, tap the) by position (x east, y north, m from the origin); bldg.mix_at feeds it the noise-bent point."""
    if y > 300:
        return [78, 5, 5, 6, 6] if x < 330 else [50, 5, 4, 12, 29]
    if y < -90:
        return [16, 3, 40, 22, 19] if (y > -430 and abs(x) < 320) else [20, 3, 22, 32, 23]
    if x < -230:
        return [52, 6, 20, 10, 12]
    if x > 150:
        return [34, 5, 28, 18, 15] if x < 330 else [35, 5, 8, 20, 32]
    return [42, 5, 33, 12, 8]



# ---------------------------------------------------------------- trees (trees.py)
# natural height range of the model family (m) -> trees.json h; model H is read by the web from lib.json (scale = h / H)
HRANGE = {"lieu": (8.5, 11.5), "locvung": (6.5, 9.0), "si": (12.0, 19.0), "sau": (13.0, 19.0), "xacu": (15.0, 21.0),
          "phuong": (8.5, 11.5), "bang": (9.5, 13.0), "sua": (10.0, 14.0), "banglang": (7.5, 10.0)}
NVAR = {"lieu": 3, "locvung": 2, "si": 3, "sau": 2, "xacu": 2, "phuong": 2, "bang": 2, "sua": 2, "banglang": 2}
CROWN_R = {"lieu": 5.0, "locvung": 4.2, "si": 8.0, "sau": 4.2, "xacu": 8.0, "phuong": 6.5, "bang": 5.0, "sua": 3.4, "banglang": 4.2}

# street keyword (as in OSM name) -> weighted species. Official plan (Hà Nội 2026): Hàng Khay / Lê Thái Tổ / Đinh Tiên Hoàng = lộc vừng, sấu, bằng lăng;
# Trần Hưng Đạo sấu; Lý Thường Kiệt phượng; Quang Trung xà cừ; Bà Triệu sấu + lộc vừng. Others `verify` (rule of thumb from Hanoi street-tree studies).
STREETS = [
    ("Đinh Tiên Hoàng", {"sau": 4, "locvung": 3, "banglang": 2, "phuong": 1}),
    ("Lê Thái Tổ", {"locvung": 3, "sau": 3, "banglang": 3, "si": 1}),
    ("Hàng Khay", {"locvung": 4, "sau": 3, "banglang": 2}),
    ("Tràng Tiền", {"sau": 4, "bang": 3, "banglang": 1}),
    ("Tràng Thi", {"xacu": 4, "sau": 3, "bang": 1}),
    ("Hàng Bài", {"xacu": 3, "bang": 3, "sau": 2}),
    ("Trần Hưng Đạo", {"sau": 8, "xacu": 1}),
    ("Lý Thường Kiệt", {"phuong": 6, "xacu": 2, "sau": 1}),
    ("Quang Trung", {"xacu": 8, "sau": 1}),
    ("Bà Triệu", {"sau": 5, "locvung": 3, "bang": 1}),
    ("Phan Chu Trinh", {"sau": 4, "xacu": 3, "bang": 1}),
    ("Hai Bà Trưng", {"xacu": 4, "sau": 3, "bang": 1}),
    ("Lê Thánh Tông", {"sua": 3, "bang": 3, "sau": 2}),
    ("Ngô Quyền", {"sau": 4, "xacu": 2, "bang": 2}),
    ("Lý Thái Tổ", {"sua": 3, "banglang": 3, "locvung": 2, "si": 1, "phuong": 1}),
    ("Hàng Bông", {"bang": 4, "si": 2, "sau": 2}),
    ("Lê Lai", {"bang": 3, "sau": 3, "xacu": 2}),
    ("Hàng Trống", {"bang": 4, "si": 2, "sua": 1}),
    ("Cầu Gỗ", {"bang": 4, "si": 2, "sau": 1}),
    ("Hồ Hoàn Kiếm", {"lieu": 4, "locvung": 3, "phuong": 2, "banglang": 1}),
]
DEFAULT_STREET = {"bang": 4, "sau": 3, "xacu": 2, "si": 1, "phuong": 1, "sua": 1}
LAKE_MIX = {"lieu": 4, "locvung": 4, "sau": 3, "phuong": 2, "banglang": 2, "si": 1, "xacu": 1}      # shore promenade, d < ~14 m from the water edge
LAKE_EDGE = {"lieu": 5, "locvung": 4, "banglang": 1, "si": 1}                                            # right at the embankment (d < 6.5 m)
PARK_MIX = {"sua": 4, "phuong": 3, "bang": 3, "banglang": 3, "locvung": 2, "si": 1, "sau": 2, "lieu": 1}

BIG_CROWN = ("si", "xacu", "sau", "phuong", "bang")      # crowns > ~5 m radius: swapped for willow / lộc vừng near the landmark views

PARK_MAX_LAKE = 400.0       # parks / grass patches farther than this from the lake edge get no scatter trees (the lakeside look of v1)
SHORE_OFFSET = (2.2, 3.6)   # lakeshore row: metres inland of the embankment
SHORE_STEP = (11.0, 16.0)   # lakeshore row: spacing between candidates
PARK_STEP = {"park": 9.0, "grass": 16.0}
INFILL_STEP = (22.0, 32.0)  # D28 street infill: spacing along a named street (sides alternate)
INFILL_KEEP = 0.20          # share of infill candidates tried (replaces the v1 caps: 6 per street name + 110 per region, which needed global state)
# spacing (m) a candidate keeps from every higher-priority tree; priority = category RANK (low first), then hash (high first)
SPACING = {"osm": 3.2, "shore": 6.5, "park": 7.0, "infill": 12.0}
RANK = {"osm": 0, "shore": 1, "park": 2, "infill": 3}
