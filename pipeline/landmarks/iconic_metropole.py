"""Sofitel Legend Metropole Hà Nội (node Metropole): wings from the OSM building:part ways (S3DB) of the hotel site + photos.

Run inside Blender: iconic.py BUILDERS['Metropole'] imports this lazily. Same kit (iconic.facade) and materials as iconic.py.
Wings (data/raw/landmarks/ha-noi/footprints.json 'Metropole'.parts, Blender x/y metres, same frame as iconic_osm.json):
- w910882959  heritage wing on Ngô Quyền (OSM 4 levels): ground + 2 storeys + slate mansard with dormers.
- w910882960  heritage wing on Lê Phụng Hiểu (OSM 3 levels): ground + 1 storey + mansard.
- w910882958  Opera Wing (1996, OSM 7 levels, roof mansard): ground + 5 storeys + mansard (verify storey count on a photo).
- w1233792153 / w1233792152  courtyard blocks (4 / 2 levels): plain white, flat roof with balustrade (pool photo).
All white walls, dark-green open shutters beside every window, grey slate mansard, white balustraded balconies, flat white canopy
on 4 columns over the Ngô Quyền entrance (2026-12-29 per web/assets/places/Metropole/01.webp; ref data/raw/landmarks/refs/iconic/Metropole.jpg).
Fallback when the parts are missing: iconic.metropole (old 4-ring model).
"""
import json
import os

import iconic as I

FP = os.path.join(I.C.ROOT, 'data', 'raw', 'landmarks', 'ha-noi', 'footprints.json')
SH = dict(wall='white', shutter='shutter_g', plinth=0.8)
SPEC = {
    'w910882959': dict(SH, floors=[(4.8, 'rect'), (4.0, 'rect'), (4.0, 'rect')], bay=3.6,
                       roof=dict(type='mansard', h=4.2, inset=2.2, dormers=True)),
    'w910882960': dict(SH, floors=[(4.8, 'rect'), (4.0, 'rect')], bay=3.6,
                       roof=dict(type='mansard', h=3.8, inset=2.0, dormers=True)),
    'w910882958': dict(SH, floors=[(4.6, 'rect')] + [(3.4, 'rect')] * 5, bay=4.2,
                       roof=dict(type='mansard', h=3.8, inset=2.0, dormers=True)),
    'w1233792153': dict(wall='white', plinth=0.6, floors=[(4.4, 'rect'), (3.6, 'rect'), (3.6, 'rect')], bay=3.8,
                        roof=dict(type='flat', parapet='balustrade')),
    'w1233792152': dict(wall='white', plinth=0.6, floors=[(4.4, 'rect'), (3.6, 'rect')], bay=3.8,
                        roof=dict(type='flat', parapet='balustrade')),
}


def metropole(k, rings):
    M = k.M
    try:
        parts = json.load(open(FP, encoding='utf-8'))['Metropole']['parts']
    except (OSError, KeyError, ValueError):
        parts = []
    o = k.B.origin
    wings = {}
    for p in parts:
        if p.get('osm') in SPEC and len(p['ring']) >= 4:
            wings[p['osm']] = I.clean([(x - o.x, y - o.y) for x, y in p['ring']])
    if 'w910882959' not in wings:
        print('METROPOLE parts missing -> old model')
        return I.metropole(k, rings)
    for pid, pts in wings.items():
        I.facade(k, pts, SPEC[pid])
    F = I.front_edge(wings['w910882959'], (-1.0, 0.0))
    _bay_1901(k, F, SPEC['w910882959'])
    for pid in ('w910882959', 'w910882960'):        # wrought-iron balconies with white balustrades on first-floor bays (photo)
        if pid in wings:
            _balconies(k, wings[pid], SPEC[pid])
    # Ngô Quyền entrance (photo): flat white canopy slab with a blank sign band on 4 round white columns, steps, topiary on top
    u = F[3] / 2
    W, D = 9.4, 3.9
    k.obox(M['trim'], F, u, D / 2 - 0.2, 4.1, W, D, 0.5)
    k.obox(M['trim'], F, u, D - 0.2, 4.0, W + 0.5, 0.3, 0.95)              # front sign band (blank, D25)
    k.obox(M['trim'], F, u, D / 2 - 0.2, 4.6, W + 0.4, D + 0.3, 0.16)      # cornice slab
    for s in (-1, 1):
        for d in (D - 0.6, 1.4):
            c = I.P(F, u + s * (W / 2 - 0.8), 0, d)
            k.B.cyl(M['trim'], (c[0], c[1], 0.0), 0.3, 0.27, 4.1, seg=10, cap_bot=False)
    for s in (-1, 1):
        c = I.P(F, u + s * 1.3, 0, D - 0.6)
        k.B.cyl(M['trim'], (c[0], c[1], 0.0), 0.3, 0.27, 4.1, seg=10, cap_bot=False)
    I.stairs(k, F, u, D - 0.2, W - 1.0, 4)
    k.obox(M['glass'], F, u, 0.35, 0.5, 4.2, 0.1, 3.4)                     # entrance doors in the shade of the canopy
    M['topiary'] = M.get('topiary') or I.C.mat('M_IcoTopiary', color=(0.06, 0.20, 0.07), rough=0.9)
    for b in range(7):
        c = I.P(F, u - W / 2 + 0.9 + b * (W - 1.8) / 6, 0, D - 0.3)
        k.B.cyl(M['topiary'], (c[0], c[1], 4.76), 0.38, 0.30, 0.7, seg=6)
    for s in (-1, 1):
        k.obox(M['trim'], F, u + s * (W / 2 + 0.7), 1.5, 0.0, 0.6, 0.6, 1.0)


def _bay_1901(k, F, spec):
    """2026-12-30 (photo Metropole/01): the rounded 1901 bay three window bays north of the entrance: corbelled base, canted
    first-floor oriel with a narrow shuttered window on each side of a blank plaque, balustraded balcony on top; giant pilasters
    and a low pediment frame its pavilion."""
    M, B, L = k.M, k.B, F[3]
    nb = int(L / spec['bay'])
    step = L / nb
    north = -1.0 if F[1][1] < 0 else 1.0                 # direction of +u that points north (Blender y)
    u = L / 2 + north * 3 * step                         # centre of a window bay (the entrance is the middle one)
    z0 = spec['floors'][0][0]                            # first-floor level
    z1 = z0 + spec['floors'][1][0]                       # second-floor level = balcony on the bay
    H = sum(f[0] for f in spec['floors'])
    shape = ((-2.3, 0.0), (-2.0, 0.75), (-0.75, 1.3), (0.75, 1.3), (2.0, 0.75), (2.3, 0.0))

    def ring(sc):
        return [I.P(F, u + x * sc, 0, d * sc)[:2] for x, d in shape]

    def facets(sc):                                      # wall frames (a, t, n, len) of the 5 outer faces
        r = ring(sc)
        for i, (a, b) in enumerate(zip(r, r[1:])):
            ln = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
            t = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
            yield i, (a, t, (t[1], -t[0]), ln)

    for sc, za, zb in ((0.5, z0 - 0.85, z0 - 0.55), (0.72, z0 - 0.55, z0 - 0.25), (0.9, z0 - 0.25, z0 + 0.05)):
        B.prism(M['trim'], ring(sc), za, zb, bottom=True)
    B.prism(M['white'], ring(1.0), z0 + 0.05, z1 - 0.2, bottom=False, top=False)
    B.prism(M['trim'], ring(1.04), z0 + 0.05, z0 + 0.3)
    B.prism(M['trim'], ring(1.1), z1 - 0.2, z1 + 0.15, bottom=True)
    for i, Fs in facets(1.0):
        m = Fs[3] / 2
        if i in (1, 3):                                   # narrow windows with open green shutters
            k.window(Fs, m, z0 + 0.9, 0.62, 2.2, 'rect', M['trim'], frame=0.08, relief=0.06)
            for s in (-1, 1):
                k.obox(M['shutter_g'], Fs, m + s * 0.52, 0.06, z0 + 0.9, 0.24, 0.07, 2.2)
        elif i == 2:                                      # blank plaque (the "1901" cartouche, no text)
            k.obox(M['trim'], Fs, m, 0.05, z0 + 1.55, 1.15, 0.1, 0.9)
            k.obox(M['stone'], Fs, m, 0.11, z0 + 1.68, 0.85, 0.04, 0.64)
    for i, Fs in facets(1.04):                            # balcony balustrade
        k.obox(M['trim'], Fs, Fs[3] / 2, -0.1, z1 + 1.0, Fs[3] + 0.08, 0.18, 0.13)
        n = max(2, int(Fs[3] / 0.28))
        for j in range(n + 1):
            k.obox(M['trim'], Fs, j * Fs[3] / n, -0.1, z1 + 0.15, 0.1, 0.1, 0.85, sides_only=True)
    half = 1.5 * step                                     # pavilion: 3 window bays
    for x in (-half, -0.5 * step - 0.75, 0.5 * step + 0.75, half):
        k.obox(M['trim'], F, u + x, 0.15, z0, 0.5, 0.3, H - z0 - 0.45, sides_only=True)
        k.obox(M['trim'], F, u + x, 0.2, H - 0.85, 0.72, 0.4, 0.4)
    zp, rise, w = H + 0.25, 1.9, half + 0.45
    B.oriented(M['white'], [I.P(F, u - w, zp, 0.62), I.P(F, u + w, zp, 0.62), I.P(F, u, zp + rise, 0.62)], (F[2][0], F[2][1], 0))
    for s in (-1, 1):                                     # raking cornice of the pediment
        a, b = I.P(F, u + s * w, zp, 0.66), I.P(F, u, zp + rise, 0.66)
        B.oriented(M['trim'], [a, b, (b[0], b[1], b[2] + 0.28), (a[0], a[1], a[2] + 0.28)], (F[2][0], F[2][1], 0))
        c, d = I.P(F, u + s * w, zp + 0.28, -0.1), I.P(F, u, zp + rise + 0.28, -0.1)
        B.oriented(M['trim'], [(a[0], a[1], a[2] + 0.28), (b[0], b[1], b[2] + 0.28), d, c], (0, 0, 1))


def _balconies(k, pts, spec):
    """Balcony slab + railing in front of every third first-floor window (same bay layout as iconic.facade)."""
    M, bay = k.M, spec.get('bay', 3.6)
    z0 = spec['floors'][0][0]
    for F in I.edges(pts, 2.2):
        L = F[3]
        nb = int(L / bay)
        for b in range(1, nb, 3):
            u = (b + 0.5) * L / nb
            k.obox(M['trim'], F, u, 0.55, z0 + 0.62, 2.5, 1.1, 0.16)
            k.obox(M['trim'], F, u, 1.05, z0 + 1.55, 2.5, 0.12, 0.09)
            for s in (-1, 1):
                k.obox(M['trim'], F, u + s * 1.2, 0.55, z0 + 1.55, 0.09, 1.1, 0.09)
                k.obox(M['iron'], F, u + s * 1.2, 1.0, z0 + 0.78, 0.05, 0.05, 0.78, sides_only=True)
            for j in range(-2, 3):
                k.obox(M['iron'], F, u + j * 0.45, 1.0, z0 + 0.78, 0.05, 0.05, 0.78, sides_only=True)
