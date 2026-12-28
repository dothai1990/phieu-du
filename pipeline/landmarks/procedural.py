"""Automatic 'procedural landmark' tier (any region): massing from OSM Simple 3D Buildings tags + Hanoi style families.

Run inside Blender (build_landmarks.py / build_iconic.py --proc). In: data/raw/landmarks/<region>/footprints.json +
inventory.json (inventory.py) + optional wikidata_era.json (fetch_wikidata.py: inception year P571, style P149).
Priority-1 buildings with a hand model (iconic.NODES) are skipped.

Family per building (family_of): curated HINTS > worship tags > era (start_date / Wikidata P571) > height > function:
- colonial  (French, < 1945): ochre-yellow / cream render, plinth, arched ground floor or arcade, tall shuttered windows,
             balconies on the piano nobile, pilasters, cornice, central avant-corps + pediment, hipped tile or slate mansard.
- indochine (1920-45 museums / libraries / schools): ochre walls, veranda arcade, deep-eave double tile roof.
- socialist (1955-90): beige / pale-yellow paint, thick floor bands, recessed loggias, brise-soleil on one front, flat roof.
- modern    (1990+, < 12 floors): stone piers + ribbon glass, glass podium, roof box.
- neo       (1995+ neo-colonial hotels / theatres): colonial vocabulary, more floors, balconies everywhere.
- tower     (>= 12 floors / 40 m): granite podium, curtain wall with mullions + spandrel bands, granite frame or punched
             variant, set-back crown with fins / mast.
- temple    (đền / chùa / đình): low ochre walls, red lacquer front, curved tile roof with curled corners, 2 tiers if big.
- church    : cream walls, pointed windows, gable roof, front bell tower + spire.
Variant inside a family = crc32(node) (deterministic). Windows are never one uniform grid: per-bay patterns, end piers,
central bays. Triangle budget BUDGET per building: the bay width grows when the estimate is over (report: TRIS lines).
Roofs: geom2d.safe_inset (fixes the old inverted-roof bug on concave footprints), height clamped to the footprint width.
"""
import json
import math
import os
import re
import zlib

from mathutils import Matrix

import bl_common as C
import geom2d as G
import iconic as I

BUDGET = 8000          # target triangles per automatic building

# curated hints (docs/research/landmarks.md "Tầng tự động"); 'verify' = from memory, not checked against a photo
HINTS = {
    'HoaLo': dict(fam='colonial', wall='yellow', roof='tile', era=1896),
    'TinLanh': dict(fam='church', wall='pale_yellow'),
    'HiltonOpera': dict(fam='neo', wall='cream', era=1999, roof='flat'),
    'HotelOpera': dict(fam='neo', wall='yellow', era=2011, roof='mansard'),
    'VietcombankTower': dict(fam='tower', var='frame', glass='glass_b', era=2001),
    'BIDVTower': dict(fam='tower', var='bands', glass='glass_g', era=2010),
    'BRGTower': dict(fam='tower', var='bands', glass='glass_s'),
    'TechcombankHanoiTower': dict(fam='tower', var='frame', glass='glass_b'),
    'TungShingTower': dict(fam='tower', var='punch', glass='glass_g', era=2000),
    'VoiceOfVietnam': dict(fam='tower', var='frame', glass='glass_s'),
    'BaoTangPhuNu': dict(fam='modern', wall='beige', era=1995),
    'HoGuomTheatre': dict(fam='neo', wall='cream', era=2017, dome=True, roof='flat'),
    'ChoHangDa': dict(fam='modern', wall='concrete', era=2010),
    'NhaThuyTa': dict(fam='temple', wall='cream', open=True),
    'CamTuQuan': dict(fam='monument'),
    'DongHoHoa': dict(fam='monument'),
    'SoGDCK': dict(fam='colonial', wall='yellow', roof='mansard'),
    'ThuVienKHCN': dict(fam='indochine', wall='ochre'),
    'ThuVienHN': dict(fam='indochine', wall='yellow'),
    'TrienLamMyThuat': dict(fam='colonial', wall='yellow', roof='tile'),
    'RapChuongVang': dict(fam='colonial', wall='yellow', roof='flat'),
    'NhaHatHongHa': dict(fam='colonial', wall='cream', roof='tile'),
    'StateCommitteeForOverseasVie': dict(fam='socialist', wall='beige'),
    'CongAnPhuongHoanKiemCoSo2': dict(fam='modern', wall='pale_yellow'),
}

# Hanoi palette (photos in data/raw/landmarks/refs/): textured renders + untextured glass / metal
PAL = {
    'yellow': ('Plaster003', (1.02, 0.78, 0.38)), 'pale_yellow': ('Plaster003', (1.0, 0.89, 0.60)),
    'beige': ('Plaster003', (0.92, 0.86, 0.74)), 'grey_paint': ('Plaster003', (0.80, 0.79, 0.76)),
    'concrete': ('Concrete034', (0.82, 0.80, 0.76)), 'granite': ('Concrete034', (0.50, 0.47, 0.45)),
    'shadow': ('Plaster003', (0.30, 0.29, 0.27)), 'tile_red': ('RoofingTiles006', (0.86, 0.50, 0.38)),
    'tile_moss': ('RoofingTiles006', (0.50, 0.44, 0.33)),
}
GLASS = {'glass_b': (0.10, 0.17, 0.22), 'glass_g': (0.10, 0.19, 0.17), 'glass_s': (0.17, 0.19, 0.21)}


def pal(M, key):
    if key in M:
        return key
    if key in PAL:
        tex, tint = PAL[key]
        M[key] = C.mat('M_Pp_' + key, tex, tint=tint, rough=0.75 if 'tile' in key else 0.92, tile=1.6 if 'tile' in key else 3.0,
                       size=256, nsize=256)
    elif key in GLASS:
        M[key] = C.mat('M_Pp_' + key, color=GLASS[key], rough=0.1, metal=0.3)
    elif key == 'alu':
        M[key] = C.mat('M_Pp_alu', color=(0.55, 0.57, 0.59), rough=0.35, metal=0.7)
    return key


def num(v, d=None):
    try:
        return float(re.findall(r'-?[\d.]+', str(v))[0])
    except (IndexError, ValueError, TypeError):
        return d


def colour_mat(M, hexv, roof=False):
    """building:colour / roof:colour (#rrggbb or a few names) -> tinted PBR material (cached by colour)."""
    names = {'white': '#f2f0ea', 'yellow': '#e8c870', 'grey': '#9a9a96', 'gray': '#9a9a96', 'red': '#a0443a', 'brown': '#8a6248',
             'beige': '#e6d8b8', 'black': '#303030', 'green': '#5d7d5a', 'blue': '#5a6e8a'}
    h = names.get(str(hexv).lower(), str(hexv))
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', h):
        return None
    rgb = tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    key = ('r_' if roof else 'c_') + h[1:].lower()
    if key not in M:
        M[key] = C.mat('M_Pc' + key, 'RoofingTiles006' if roof else 'Plaster003', tint=tuple(min(1.3, c * 1.15) for c in rgb),
                       rough=0.8 if roof else 0.92, tile=1.6 if roof else 3.0, size=256, nsize=256)
    return key


# ------------------------------------------------------------------ classification
WORSHIP = ('church', 'cathedral', 'temple', 'pagoda', 'mosque', 'shrine', 'chapel')


def family_of(name, t, it, wd):
    h = HINTS.get(name, {})
    if h.get('fam'):
        return h['fam']
    b, nm = t.get('building', ''), (it.get('name') or '').lower()
    if b in WORSHIP or t.get('amenity') == 'place_of_worship':
        return 'church' if (b in ('church', 'cathedral', 'chapel') or 'nhà thờ' in nm or 'hội thánh' in nm) else 'temple'
    if t.get('historic') in ('monument', 'memorial') and b in ('', 'yes', 'monument'):
        return 'monument'
    lv = num(t.get('building:levels'), 0)
    H = num(t.get('height'), 0)
    if lv >= 12 or H >= 40:
        return 'tower'
    y = num(t.get('start_date')) or (wd or {}).get('year')
    func = t.get('amenity', '') + ' ' + b
    if y:
        if y < 1945:
            return 'indochine' if (y >= 1920 and re.search('museum|library|school|university|college', func)) else 'colonial'
        if y < 1992:
            return 'socialist'
        return 'neo' if b == 'hotel' and lv <= 8 else 'modern'
    if 'heritage' in (it.get('why') or '') or t.get('historic'):
        return 'colonial' if lv <= 5 else 'socialist'
    if re.search('library|museum|school|university|college', func):
        return 'indochine' if lv <= 3 else 'socialist'
    if lv >= 5:
        return 'socialist' if b in ('government', 'public', 'civic', 'university', 'yes', '') else 'modern'
    return 'colonial'


# ------------------------------------------------------------------ small parts
def win_simple(k, F, u, z, w, h, frame='trim', glass='glass', d=0.03):
    """Cheap window: frame panel + glass + sill (16 tris)."""
    M = k.M
    k.panel(M[frame], F, u, I.arch(w + 0.3, h + 0.3, z - 0.15, 'rect'), d - 0.015)
    k.panel(M[glass], F, u, I.arch(w, h, z, 'rect'), d)
    k.obox(M[frame], F, u, 0.12, z - 0.18, w + 0.4, 0.24, 0.14)


def balcony(k, F, u, z, w, d=0.7, rail='iron'):
    M = k.M
    k.obox(M['trim'], F, u, d / 2, z, w, d, 0.16)
    k.obox(M[rail], F, u, d - 0.03, z + 0.16, w, 0.05, 0.9, sides_only=True)
    k.obox(M[rail], F, u, d - 0.03, z + 1.0, w + 0.05, 0.08, 0.06)


def pediment(k, F, u, w, z, h, d, m):
    a, b, c = I.P(F, u - w / 2, z, d), I.P(F, u + w / 2, z, d), I.P(F, u, z + h, d)
    k.B.oriented(m, [a, b, c], (F[2][0], F[2][1], 0))
    k.obox(m, F, u, d / 2, z - 0.25, w + 0.4, d + 0.2, 0.3)
    for s in (-1, 1):                       # sloped top edges of the pediment (thin slabs)
        e0, e1 = I.P(F, u + s * w / 2, z, 0), I.P(F, u, z + h, 0)
        e2, e3 = I.P(F, u, z + h, d), I.P(F, u + s * w / 2, z, d)
        k.B.oriented(m, [e0, e1, e2, e3], (s * F[1][0], s * F[1][1], 1.0))


# ------------------------------------------------------------------ roofs
def hip(k, pts, z, mat, over=0.5, slope=0.62, maxh=9.0, rh=None, fascia='trim'):
    """Hipped roof over any ring: eaves `over`, ridge/plateau at the largest valid inset (never flips)."""
    B, M = k.B, k.M
    base = G.offset(pts, over) if over > 0 else list(pts)
    want = min(G.min_width(pts) * 0.49, 14.0)
    r1, d = G.safe_inset(pts, want)
    if r1 is None:
        B.prism(M[mat], base, z - 0.1, z + 0.1)
        return z + 0.1
    h = min((d + over) * slope, maxh)
    if rh:                                  # OSM roof:height, clamped to the footprint (old bug: unclamped)
        h = min(rh * d / want, h * 1.6, maxh)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        nx, ny = pts[j][1] - pts[i][1], -(pts[j][0] - pts[i][0])
        B.oriented(M[mat], [(base[i][0], base[i][1], z), (base[j][0], base[j][1], z), (r1[j][0], r1[j][1], z + h),
                            (r1[i][0], r1[i][1], z + h)], (nx, ny, 0.6))
    B.prism(M[mat], r1, z + h - 0.02, z + h, bottom=False, sides=False)
    if over > 0.05:
        B.prism(M[fascia], base, z - 0.22, z, top=False)
    return z + h


def gable(k, pts, z, mat, wallm, slope=0.6, over=0.5):
    """True gable on the oriented box (near-rectangular footprints)."""
    c, t, n, L, W = G.obb(pts)
    Lh, Wh = L / 2 + over, W / 2 + over
    h = min(W / 2 * slope, 7.0)

    def p(u, v, zz):
        return (c[0] + t[0] * u + n[0] * v, c[1] + t[1] * u + n[1] * v, zz)
    B = k.B
    B.oriented(k.M[mat], [p(-Lh, -Wh, z), p(Lh, -Wh, z), p(Lh, 0, z + h + over * slope), p(-Lh, 0, z + h + over * slope)], (-n[0], -n[1], 1))
    B.oriented(k.M[mat], [p(-Lh, Wh, z), p(Lh, Wh, z), p(Lh, 0, z + h + over * slope), p(-Lh, 0, z + h + over * slope)], (n[0], n[1], 1))
    for s in (-1, 1):
        B.oriented(k.M[wallm], [p(s * L / 2, -W / 2, z), p(s * L / 2, W / 2, z), p(s * L / 2, 0, z + h)], (s * t[0], s * t[1], 0))
    return z + h


def mansard(k, pts, z, mat, h=3.4, inset=1.9, dormers=True, bay=3.6):
    B, M = k.B, k.M
    r0 = G.offset(pts, 0.35)
    r1, d = G.safe_inset(pts, inset)
    if r1 is None:
        return hip(k, pts, z, mat, over=0.35, slope=1.0)
    h *= d / inset
    for i in range(len(r0)):
        j = (i + 1) % len(r0)
        nx, ny = (r0[j][1] - r0[i][1]), -(r0[j][0] - r0[i][0])
        B.oriented(M[mat], [(r0[i][0], r0[i][1], z), (r0[j][0], r0[j][1], z), (r1[j][0], r1[j][1], z + h), (r1[i][0], r1[i][1], z + h)],
                   (nx, ny, 0.6))
    top = hip(k, r1, z + h, mat, over=0.0, slope=0.25, maxh=1.5)
    if dormers and h > 2.5:
        for F in I.edges(pts, 8.0):
            nb = int(F[3] / bay)
            for b in range(1, nb, 2):
                u = (b + 0.5) * F[3] / nb
                dd = -d * 0.3
                k.obox(M['trim'], F, u, dd, z, 1.4, 1.5, 1.8)
                k.panel(M['glass'], F, u, I.arch(0.75, 0.9, z + 0.35, 'round', 4), dd + 0.76)
                k.tent(M[mat], F, u, dd, z + 1.8, 1.7, 1.7, 0.7)
    return top


def parapet(k, pts, H, m, h=0.9, cornice=True):
    k.B.prism(k.M['flat'], pts, H - 0.02, H + 0.01, bottom=False, sides=False)
    if cornice:
        k.B.prism(k.M['trim'], G.offset(pts, 0.35), H - 0.4, H - 0.05)
    k.B.prism(k.M[m], G.offset(pts, 0.12), H - 0.05, H + h, top=True, bottom=False)
    return H + h


# ------------------------------------------------------------------ facades
def n_windows(pts, floors, bay):
    return sum(int(F[3] / bay) for F in I.edges(pts, 2.2)) * len(floors)


def fit_bay(pts, floors, bay, cost, budget):
    est = n_windows(pts, floors, bay) * cost
    return bay * min(2.6, max(1.0, est / budget) ** 0.85)


def facade(k, pts, z0, floors, S):
    """Walls + per-bay windows for one ring from z0. floors = [(height, kind)], kinds per family (see place())."""
    M, B = k.M, k.B
    H = z0 + sum(f[0] for f in floors)
    B.prism(M[S['wall']], pts, z0, H, bottom=z0 > 0.1, top=False)
    if z0 < 0.1:
        B.prism(M[S.get('plinth', 'stone')], G.offset(pts, 0.1), -0.3, S.get('plinth_h', 0.6), bottom=False)
    bay = S['bay']
    edges = list(I.edges(pts, 2.2))
    front = max(range(len(edges)), key=lambda i: edges[i][3]) if edges else -1
    z = z0
    for fi, (fh, kind) in enumerate(floors):
        if fi > 0 and S.get('band'):
            bo, bh = S['band']
            B.prism(M[S.get('band_m', 'trim')], G.offset(pts, bo), z - 0.1, z + bh, bottom=True)
        for ei, F in enumerate(edges):
            L = F[3]
            nb = int(L / bay)
            if nb < 1:
                continue
            for b in range(nb):
                place(k, F, (b + 0.5) * L / nb, z, fh, L / nb, kind, S, b, nb, fi, ei == front)
            if S.get('pil') and nb >= 3:
                step = S['pil']
                for b in range(0, nb + 1, step):
                    u = min(max(b * L / nb, 0.3), L - 0.3)
                    k.obox(M['trim'], F, u, 0.1, z, 0.6, 0.2, fh, sides_only=True)
        z += fh
    return H


def place(k, F, u, z, fh, bw, kind, S, b, nb, fi, front):
    M = k.M
    v = S['v']
    end = nb >= 6 and b in (0, nb - 1)            # corner piers / end bays
    mid = abs(b - (nb - 1) / 2) < 1.01 and nb >= 5
    sh = M[S['shutter']] if S.get('shutter') else None
    trim = M['trim']
    if kind == 'arcade':
        w = min(2.6, bw * 0.62)
        k.window(F, u, z + 0.15, w, max(1.2, fh - 0.15 - w / 2 - fh * 0.16), 'round', trim)
    elif kind == 'arch':
        w = 1.4 if not mid else 1.8
        k.window(F, u, z + max(0.9, S.get('plinth_h', 0.6) + 0.2), w, max(1.0, fh * 0.55 - w / 2), 'round', trim)
    elif kind in ('tall', 'tall_bal'):
        if end and v % 2 == 0:
            k.window(F, u, z + fh * 0.3, 0.9, fh * 0.42, 'rect', trim)            # narrow window on the end pier
            return
        w = 1.25 if not mid else 1.4
        h = fh * 0.6
        k.window(F, u, z + fh * 0.18, w, h, 'round' if (mid and fi == 1) else 'rect', trim, sh if not mid else None)
        if kind == 'tall_bal' and (mid or end or S.get('bal_all')):
            balcony(k, F, u, z + fh * 0.18 - 0.2, w + 0.9 if not S.get('bal_all') else bw - 0.6)
        if fi >= 1 and not mid:
            k.obox(trim, F, u, 0.12, z + fh * 0.18 + h + 0.15, w + 0.6, 0.24, 0.22)       # window hood
    elif kind == 'small':
        k.window(F, u, z + fh * 0.25, 1.1, fh * 0.45, 'rect', trim, sh)
    elif kind == 'shop':
        win_simple(k, F, u, z + 0.5, bw - 0.9, fh * 0.68, 'granite' if 'granite' in M else 'trim')
    elif kind == 'sq':                              # socialist: square-ish window, painted frame
        pattern = S.get('pattern', 'WLW')
        c = pattern[b % len(pattern)] if not (front and S.get('brise')) else 'B'
        if c == 'L':
            k.panel(M[pal(M, 'shadow')], F, u, I.arch(bw - 0.5, fh - 0.5, z + 0.1, 'rect'), 0.012)
            k.panel(M['glass'], F, u, I.arch(bw * 0.45, fh * 0.6, z + 0.25, 'rect'), 0.02)
            k.obox(trim, F, u, 0.05, z + 0.1, bw - 0.5, 0.12, 1.05)                      # solid balustrade
        elif c == 'B':                              # brise-soleil cell
            k.panel(M['glass'], F, u, I.arch(bw - 0.3, fh * 0.75, z + 0.3, 'rect'), 0.02)
            for s in (-0.25, 0.25):
                k.obox(trim, F, u + s * bw, 0.35, z, 0.14, 0.7, fh, sides_only=True)
            k.obox(trim, F, u, 0.35, z + fh * 0.55, bw, 0.7, 0.1)
        else:
            win_simple(k, F, u, z + fh * 0.3, min(1.7, bw * 0.5), fh * 0.45)
    elif kind == 'ribbon':
        k.panel(M[pal(M, S.get('glass') or 'glass')], F, u, I.arch(bw - (0.9 if b % 3 else 1.6), fh * 0.55, z + fh * 0.3, 'rect'), 0.02)
    elif kind == 'pair':
        for s in (-1, 1):
            win_simple(k, F, u + s * bw * 0.2, z + fh * 0.28, bw * 0.28, fh * 0.5)
    elif kind == 'veranda':                         # indochine: deep arcade veranda in front of the ground floor
        k.window(F, u, z + 0.15, min(2.8, bw * 0.7), fh * 0.5, 'round', trim)


# ------------------------------------------------------------------ families
def colonial(k, pts, z0, H, S, t, var, neo=False):
    lv = max(1, int(round((H - z0 - 4.6) / 3.9)) + 1)
    if neo:
        lv = max(lv, 3)
    gk = 'arcade' if var % 3 == 0 else 'arch'
    upper = ['tall_bal'] + ['tall'] * max(0, lv - 3) + (['small'] if lv >= 3 else [])
    floors = [(4.6, gk)] + [((H - z0 - 4.6) / max(1, lv - 1), kk) for kk in upper[:lv - 1]] if lv > 1 else [(H - z0, gk)]
    S = dict(S, pil=2 if var % 2 == 0 else 3, plinth_h=0.9, band=(0.16, 0.28))
    S['bay'] = fit_bay(pts, floors, 3.6, 60, BUDGET * 0.6)
    top = facade(k, pts, z0, floors, S)
    B, M = k.B, k.M
    B.prism(M['trim'], G.offset(pts, 0.3), top - 0.45, top - 0.15)
    B.prism(M['trim'], G.offset(pts, 0.55), top - 0.15, top + 0.25)
    top += 0.25
    edges = list(I.edges(pts, 2.2))
    if edges and z0 < 0.1:                          # central avant-corps on the longest edge + pediment
        F = max(edges, key=lambda e: e[3])
        if F[3] > 16:
            wu = min(F[3] * 0.3, 12.0)
            F2 = I.pavilion(k, F, F[3] / 2, wu, 0.9, top - 0.25 + 1.2, M[S['wall']], M['trim'], len(floors), 'round')
            pediment(k, F, F[3] / 2, wu, top + 0.95, min(2.6, wu * 0.2), 1.0, M['trim'])
            if neo or t.get('amenity') in ('theatre', 'townhall', 'courthouse', 'bank'):
                I.columns(k, F, F[3] / 2 - wu / 2 + 0.8, F[3] / 2 + wu / 2 - 0.8, 4, 1.6, S.get('plinth_h', 0.9), 4.6 - 0.9, r=0.32)
    roof = S.get('roof') or ('mansard' if (G.area(pts) > 900 or var % 4 == 1) else 'tile')
    if roof == 'mansard':
        top = mansard(k, pts, top, S.get('rmat', 'slate'), h=3.4, inset=1.9, bay=S['bay'])
    elif roof == 'tile':
        top = hip(k, pts, top, S.get('rmat', pal(M, 'tile_red')), over=0.6, slope=0.55)
    else:
        top = parapet(k, pts, top, 'trim', h=0.9, cornice=False)
        if S.get('dome'):
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            R = min(G.inradius(pts) * 0.5, 9.0)
            B.cyl(M[S['wall']], (c[0], c[1], top - 0.9), R, R, 3.0, seg=20, cap_bot=False)
            I.dome(B, M['slate'], c, top + 2.1, R * 1.02, h=R * 0.7, seg=20, lantern=(M['trim'], 1.0, 1.6))
    return top


def indochine(k, pts, z0, H, S, t, var):
    lv = max(1, min(3, int(round((H - z0) / 4.2))))
    floors = [(4.4, 'veranda')] + [(4.0, 'tall')] * (lv - 1)
    S = dict(S, pil=2, plinth_h=0.9, band=(0.2, 0.3), shutter='shutter_d')
    S['bay'] = fit_bay(pts, floors, 3.8, 60, BUDGET * 0.7)
    top = facade(k, pts, z0, floors, S)
    tm = pal(k.M, 'tile_red')
    # deep-eave lower roof skirt, then a smaller raised hip roof (Indochine double roof)
    z1 = hip(k, pts, top, tm, over=1.5, slope=0.45, maxh=2.2)
    r1, d = G.safe_inset(pts, 2.6)
    if r1 is not None:
        k.B.prism(k.M[S['wall']], r1, z1 - 0.6, z1 + 0.9, top=False, bottom=False)
        return hip(k, r1, z1 + 0.9, tm, over=0.9, slope=0.6)
    return z1


def socialist(k, pts, z0, H, S, t, var):
    lv = max(2, int(round((H - z0) / 3.4)))
    pats = ['WLW', 'LWWL', 'WWL', 'LW']
    floors = [(4.0, 'shop' if var % 2 else 'sq')] + [((H - z0 - 4.0) / max(1, lv - 1), 'sq')] * (lv - 1)
    S = dict(S, pattern=pats[var % len(pats)], band=(0.3, 0.32), band_m='trim', brise=var % 3 != 2, plinth='concrete' if 'concrete' in k.M else 'stone')
    S['bay'] = fit_bay(pts, floors, 3.3, 30, BUDGET * 0.75)
    top = facade(k, pts, z0, floors, S)
    top = parapet(k, pts, top, S['wall'], h=0.8)
    if G.area(pts) > 300:                           # stair / lift housing on the roof
        c, tt, n, L, W = G.obb(pts)
        k.B.box(k.M[S['wall']], (c[0] + tt[0] * L * 0.3, c[1] + tt[1] * L * 0.3, top + 1.2), (3.5, 3.5, 3.2))
    return top


def modern(k, pts, z0, H, S, t, var):
    lv = max(2, int(round((H - z0) / 3.6)))
    up = 'ribbon' if var % 2 == 0 else 'pair'
    floors = [(5.0, 'shop')] + [((H - z0 - 5.0) / max(1, lv - 1), up)] * (lv - 1)
    S = dict(S, band=(0.08, 0.5) if up == 'ribbon' else None, band_m=pal(k.M, 'alu'), pil=1 if up == 'ribbon' else None,
             glass=pal(k.M, S.get('glass', 'glass_b')))
    S['bay'] = fit_bay(pts, floors, 4.2 if up == 'ribbon' else 3.8, 30, BUDGET * 0.75)
    top = facade(k, pts, z0, floors, S)
    top = parapet(k, pts, top, S['wall'], h=1.0, cornice=False)
    if G.area(pts) > 250:
        r1, d = G.safe_inset(pts, 4.0)
        if r1 is not None:
            k.B.prism(k.M[pal(k.M, 'alu')], r1, top - 1.0, top + 2.2, bottom=False)
    return top


def tower(k, pts, z0, H, S, t, var, hint):
    M, B = k.M, k.B
    lv = max(8, int(round(H / 3.6)))
    gl = pal(M, hint.get('glass') or ['glass_b', 'glass_g', 'glass_s'][var % 3])
    alu, gra = pal(M, 'alu'), pal(M, 'granite')
    style = hint.get('var') or ['frame', 'bands', 'punch'][var % 3]
    pod = min(13.0, H * 0.2)
    crown = min(8.0, H * 0.1)
    shaft = H - crown
    # podium: granite piers + tall glazing + canopy
    facade(k, pts, z0, [(pod, 'shop')], dict(wall=gra, bay=6.0, plinth='stone', pil=1, v=var))
    B.prism(M[gra], G.offset(pts, 0.4), pod - 0.4, pod + 0.3)
    if style == 'punch':                            # stone shaft with paired punched windows
        fh = 3.6
        floors = [(fh, 'pair')] * int((shaft - pod) / fh)
        S2 = dict(wall=pal(M, 'beige') if var % 2 else 'stone', v=var, pil=2, band=(0.06, 0.3))
        S2['bay'] = fit_bay(pts, floors, 3.6, 34, BUDGET * 0.6)
        facade(k, pts, pod, floors, S2)
    else:
        B.prism(M[gl], pts, pod, shaft, bottom=False, top=False)
        fl = int((shaft - pod) / 3.6)
        step = 1 if fl <= 18 else 2
        for i in range(1, fl, step):                # spandrel bands
            z = pod + i * (shaft - pod) / fl
            B.prism(M[alu if style == 'bands' else gl], G.offset(pts, 0.05), z - 0.45, z + 0.45, top=False, bottom=False)
        mstep = 1.6 if style == 'bands' else 3.2
        for F in I.edges(pts, 2.0):                 # mullions
            nm = max(1, int(F[3] / mstep))
            for b in range(1, nm):
                k.obox(M[alu], F, b * F[3] / nm, 0.12, pod, 0.12, 0.24, shaft - pod, sides_only=True)
            if style == 'frame':                    # granite corner piers + vertical fins framing the glass
                for u in (1.2, F[3] - 1.2):
                    k.obox(M[gra], F, u, 0.4, pod, 2.4, 0.8, shaft - pod + 0.6, sides_only=True)
        if style == 'frame':
            for z in range(int(pod) + 18, int(shaft) - 4, 18):
                B.prism(M[gra], G.offset(pts, 0.35), z - 0.5, z + 0.5)
    # crown: set-back glass floors + fin parapet (+ mast)
    r1, d = G.safe_inset(pts, 2.5)
    ring = r1 if r1 is not None else pts
    B.prism(M[gra if style != 'bands' else alu], G.offset(pts, 0.3), shaft - 0.2, shaft + 0.5)
    B.prism(M[gl], ring, shaft + 0.5, H, bottom=False)
    for F in I.edges(pts, 3.0):
        nf = max(2, int(F[3] / 2.4))
        for b in range(nf + 1):
            k.obox(M[alu if style == 'bands' else gra], F, min(max(b * F[3] / nf, 0.2), F[3] - 0.2), 0.15, shaft + 0.5, 0.3, 0.3,
                   H - shaft + 2.0, sides_only=True)
    if var % 2 == 0:
        c = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
        B.cyl(M['iron'], (c[0], c[1], H), 0.25, 0.06, 9.0, seg=6)
    return H + 2.0


def temple(k, pts, z0, H, S, t, var, hint):
    M, B = k.M, k.B
    c, tt, n, L, W = G.obb(pts)
    ang = math.atan2(tt[1], tt[0])
    Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
    hw = 3.4 if W < 10 else 4.2
    wm = S['wall']
    B.prism(M[wm], pts, 0, hw, bottom=False, top=False)
    B.prism(M['stone'], G.offset(pts, 0.4), -0.3, 0.45, bottom=False)
    front = 1 if n[1] < 0 else -1                   # long side facing south-ish = front (verify per temple)
    if not hint.get('open'):
        k.B.frustum(M['red'], (0, front * (W / 2 + 0.03), 0.45), min(L * 0.55, 9.0), 0.06, min(L * 0.55, 9.0), 0.06, hw - 1.0, M=Mx)
        for s in (-1, 1):                           # grey stucco pillars at the front corners
            B.frustum(M['stone'], (s * (L / 2 + 0.2), front * (W / 2 + 0.5), 0), 0.7, 0.7, 0.55, 0.55, hw + 1.8, M=Mx)
    else:
        k.B.frustum(M['glass'], (0, 0, 0.45), L + 0.04, W + 0.04, L + 0.04, W + 0.04, hw - 0.9, M=Mx, cap=False)
    rm = pal(M, 'tile_moss' if var % 2 else 'tile_red')
    rh = min(W * 0.4, 4.5)
    B.roof(M[rm], L + 0.2, W + 0.2, rh, over=0.9, flare=0.45, curl=0.8, ridge=max(L - W, 0) / 2 + 0.3, thick=0.15, M=Mx, z0=hw,
           nx=12, ny=8, under=M['red'])
    B.frustum(M[rm], (0, 0, hw + rh - 0.05), max(L - W, 1.0) + 0.6, 0.35, max(L - W, 1.0) + 0.6, 0.35, 0.45, M=Mx)     # ridge
    if L > 14 and W > 8:                            # đình / big hall: second raised tier
        B.frustum(M[wm], (0, 0, hw + rh * 0.5), L * 0.5, W * 0.45, L * 0.5, W * 0.45, rh * 0.6, M=Mx, cap=False)
        B.roof(M[rm], L * 0.55, W * 0.5, rh * 0.7, over=0.7, flare=0.4, curl=0.7, ridge=L * 0.12, thick=0.14, M=Mx,
               z0=hw + rh * 1.05, nx=10, ny=6, under=M['red'])
    return hw + rh


def church(k, pts, z0, H, S, t, var):
    M, B = k.M, k.B
    c, tt, n, L, W = G.obb(pts)
    wh = max(7.0, min(H, 12.0))
    S = dict(S, bay=4.2, pil=1)
    facade(k, pts, 0, [(wh, 'arch')], S)
    top = gable(k, pts, wh, 'slate', S['wall'], slope=1.0) if G.rectangularity(pts) > 0.8 else hip(k, pts, wh, 'slate', slope=1.0)
    # bell tower at the end of the long axis nearest the south / west street side (verify)
    s = -1 if (tt[0] + tt[1]) > 0 else 1
    tw = max(3.5, min(W * 0.35, 6.0))
    bx, by = c[0] + tt[0] * s * (L / 2 - tw / 2), c[1] + tt[1] * s * (L / 2 - tw / 2)
    ang = math.atan2(tt[1], tt[0])
    Mx = Matrix.Translation((bx, by, 0)) @ Matrix.Rotation(ang, 4, 'Z')
    th = top + 6.0
    B.frustum(M[S['wall']], (0, 0, 0), tw, tw, tw, tw, th, M=Mx, cap=False)
    B.frustum(M['trim'], (0, 0, th), tw + 0.5, tw + 0.5, tw + 0.5, tw + 0.5, 0.4, M=Mx)
    B.frustum(M['slate'], (0, 0, th + 0.4), tw, tw, 0.2, 0.2, tw * 1.6, M=Mx, cap=False)
    B.cyl(M['iron'], (bx, by, th + 0.4 + tw * 1.6), 0.06, 0.06, 1.6, seg=4)
    N = (tt[0] * s, tt[1] * s)                      # outward normal of the tower's end face
    T = (-N[1], N[0])
    Fs = ((bx + N[0] * tw / 2 - T[0] * tw / 2, by + N[1] * tw / 2 - T[1] * tw / 2), T, N, tw)
    k.window(Fs, tw / 2, th - 3.4, 1.1, 2.0, 'pointed', M['trim'])
    return th + tw * 1.6


def monument(k, pts, z0, H, S, t, var):
    M = k.M
    h = num(t.get('height'), 3.0) or 3.0
    k.B.prism(M['stone'], G.offset(pts, 0.3), -0.2, 0.5)
    k.B.prism(M[pal(M, 'granite')], pts, 0.5, max(1.0, h))
    return max(1.0, h)


# ------------------------------------------------------------------ one building
def build_one(k, name, f, style, it=None, wd=None):
    it = it or {}
    t = f.get('tags', {})
    hint = HINTS.get(name, {})
    fam = family_of(name, t, it, wd) if style == 'hanoi' else ('temple' if t.get('amenity') == 'place_of_worship' else 'modern')
    var = zlib.crc32(name.encode('utf-8')) & 0xffff
    M = k.M
    wall_default = {'colonial': ['yellow', 'cream', 'pale_yellow'][var % 3], 'neo': 'cream', 'indochine': 'ochre',
                    'socialist': ['beige', 'pale_yellow', 'grey_paint'][var % 3], 'modern': ['concrete', 'beige', 'white'][var % 3],
                    'tower': 'stone', 'temple': 'ochre', 'church': 'cream', 'monument': 'stone'}[fam]
    wall = colour_mat(M, t.get('building:colour')) or pal(M, hint.get('wall') or wall_default)
    rtag = colour_mat(M, t.get('roof:colour'), roof=True)
    S = dict(wall=wall, v=var, shutter='shutter_g' if fam in ('colonial', 'neo') and var % 4 != 3 else None,
             roof=hint.get('roof'), rmat=rtag, dome=hint.get('dome'), glass=hint.get('glass'))
    if fam == 'colonial' and S['roof'] is None and t.get('roof:shape') in ('gabled', 'hipped', 'pyramidal'):
        S['roof'] = 'tile'
    if S['rmat'] is None:
        S.pop('rmat')
    rings = [I.clean(r) for r in f['rings'] if len(r) >= 4]
    o = I.origin_of(rings)
    loc = I.local(rings, o)
    parts = [p for p in f.get('parts', []) if len(p['ring']) >= 4]
    if parts and not hint.get('fam'):              # tall S3DB parts decide the family too (a 45 m 'bank' is not colonial)
        hmax = max(num(p['tags'].get('height')) or num(p['tags'].get('building:levels'), 0) * 3.4 for p in parts)
        if hmax >= 40:
            fam = 'tower'
        elif hmax >= 22 and fam == 'colonial':
            fam = 'neo'
    if parts:
        for p in parts:
            pt = p['tags']
            ring = G.ccw([(q[0] - o[0], q[1] - o[1]) for q in I.clean(p['ring'])])
            if len(ring) < 3:
                continue
            rh = num(pt.get('roof:height'), 0)
            h = num(pt.get('height')) or (num(pt.get('building:levels'), 3) * 3.4 + rh)
            mh = num(pt.get('min_height')) or num(pt.get('building:min_level'), 0) * 3.4
            shape = pt.get('roof:shape', 'flat')
            Sp = dict(S, wall=colour_mat(M, pt.get('building:colour')) or wall)
            top = max(mh + 0.5, h - rh)
            if top - mh < 2.6:                      # thin slab / canopy part
                k.B.prism(M[Sp['wall']], ring, mh, top, bottom=mh > 0.1)
                z = top
            elif fam == 'tower' and top > 30:
                z = tower(k, ring, mh, top, Sp, t, var, hint)
                continue
            else:
                lv = max(1, int(round((top - mh) / 3.6)))
                kinds = {'colonial': ['arch'] + ['tall'] * 12, 'neo': ['arch'] + ['tall_bal'] * 12, 'socialist': ['sq'] * 14,
                         'indochine': ['veranda'] + ['tall'] * 12}.get(fam, ['shop'] + ['ribbon'] * 40)
                floors = [((top - mh) / lv, kinds[min(i, len(kinds) - 1)] if mh < 0.1 else kinds[-1]) for i in range(lv)]
                Sp['bay'] = fit_bay(ring, floors, 3.6, 60 if fam in ('colonial', 'neo', 'indochine') else 35,
                                    BUDGET * 0.8 / max(1, len(parts)))
                Sp['band'] = (0.16, 0.25)
                z = facade(k, ring, mh, floors, Sp)
                k.B.prism(M['trim'], G.offset(ring, 0.25), z - 0.3, z + 0.05, bottom=True, top=shape in ('flat', ''))
            rm = colour_mat(M, pt.get('roof:colour'), roof=True) or S.get('rmat') or ('slate' if shape == 'mansard' else pal(M, 'tile_red'))
            roof_part(k, ring, z, shape, rh, rm, wall)
        return fam + '+parts'
    pts = max(loc, key=len)
    lv = num(t.get('building:levels'))
    h = num(t.get('height')) or (lv * 3.6 + 1.0 if lv else None) or \
        {'tower': 60.0, 'socialist': 16.0, 'modern': 18.0, 'temple': 6.0, 'church': 10.0, 'monument': 3.0, 'neo': 21.0,
         'indochine': 10.0}.get(fam, 13.0)
    fn = {'colonial': colonial, 'neo': lambda *a: colonial(*a, neo=True), 'indochine': indochine, 'socialist': socialist,
          'modern': modern, 'church': church, 'monument': monument}
    if fam == 'tower':
        tower(k, pts, 0.0, h, S, t, var, hint)
    elif fam == 'temple':
        temple(k, pts, 0.0, h, S, t, var, hint)
    else:
        fn[fam](k, pts, 0.0, h, S, t, var)
    return fam


def roof_part(k, ring, z, shape, rh, rm, wall):
    B, M = k.B, k.M
    if shape in ('dome', 'onion'):
        c = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
        R = G.inradius(ring)
        I.dome(B, M[rm], c, z, R, h=min(rh or R, R * 1.3), seg=16)
    elif shape in ('flat', '', None):
        B.prism(M['flat'], ring, z - 0.02, z + 0.05, bottom=False, sides=False)
    elif shape == 'mansard':
        mansard(k, ring, z, rm, h=min(rh or 3.4, 5.0), dormers=False)
    elif shape == 'gabled' and G.rectangularity(ring) > 0.85:
        gable(k, ring, z, rm, wall, slope=min(1.2, (rh or 0) / max(1.0, G.obb(ring)[4] / 2)) or 0.6)
    else:
        hip(k, ring, z, rm, over=0.4, slope=1.0 if shape in ('pyramidal', 'skillion') else 0.62, rh=rh or None)


def build_all(region='ha-noi', priorities=(1, 2, 3), skip=(), only=None):
    base = os.path.join(C.ROOT, 'data', 'raw', 'landmarks', region)
    fp, ip, wp = (os.path.join(base, n) for n in ('footprints.json', 'inventory.json', 'wikidata_era.json'))
    if not (os.path.exists(fp) and os.path.exists(ip)):
        print('PROC no inventory for', region)
        return []
    foot = json.load(open(fp, encoding='utf-8'))
    inv = json.load(open(ip, encoding='utf-8'))
    wdj = json.load(open(wp, encoding='utf-8')) if os.path.exists(wp) else {}
    style = inv.get('style') or 'generic'
    M = I.mats()
    out = []
    for it in inv['items']:
        name = it['node']
        if it['priority'] not in priorities or name in skip or (only and name not in only) or not foot.get(name, {}).get('rings'):
            continue
        f = foot[name]
        rings = [I.clean(r) for r in f['rings'] if len(r) >= 4]
        if not rings:
            continue
        o = I.origin_of(rings)
        B = C.Builder(name, (o[0], o[1], 0.0))
        try:
            fam = build_one(I.K(B, M), name, f, style, it, wdj.get(it.get('wikidata') or '', {}))
        except Exception as e:                 # one bad footprint must not stop the region build
            import traceback
            traceback.print_exc()
            print('PROC fail', name, e)
            continue
        print('PROC', name, fam)
        out.append(B)
    print('PROC built', len(out), 'region', region)
    return out
