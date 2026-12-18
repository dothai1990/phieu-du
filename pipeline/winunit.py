"""Real recessed window / door / shopfront units for near_detail.glb, textured from the photo atlas (web/assets/facade_atlas/).

Unit = casing (3 strips) projecting 12-20 cm from the wall + reveals + sill with drip edge + lintel + one quad set back inside the casing.
The quad is material `facadeAtlas` (glTF name M_facadeAtlas); its uv0 = the opening ("glass_rect") part of the chosen atlas cell, in glTF uv
(origin top-left, same as meta.json). Casing / sill / shutters are plain `paint`. Cell choice is deterministic from the lot seed.
"""
import json, math, os, random
from prim import wquad, squad, hquad, shade, col4

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, "web", "assets", "facade_atlas", "meta.json")
FALLBACK = {"window_modern": "window_tube", "window_french": "window_tube", "shopfront": "door", "door": "shopfront", "window_tube": "window_french"}
_CELLS = {}


def cells():
    if not _CELLS and os.path.exists(META):
        m = json.load(open(META, encoding="utf8"))
        for c in m["cells"]:
            u0, v0, u1, v1 = c["u0"], c["v0"], c["u1"], c["v1"]
            gr = c.get("glass_rect") or [0.0, 0.0, 1.0, 1.0]
            g = dict(id=c["id"], type=c["type"], lit=bool(c.get("lit")),
                     rect=(u0 + (u1 - u0) * gr[0], v0 + (v1 - v0) * gr[1], u0 + (u1 - u0) * gr[2], v0 + (v1 - v0) * gr[3]))
            g["g"] = c["aspect"] * (gr[2] - gr[0]) / max(gr[3] - gr[1], 1e-3)       # opening width / height
            _CELLS.setdefault(c["type"], []).append(g)
    return _CELLS


def pick(typ, w, h, rng, lit=False):
    cs = cells()
    t = typ
    while not cs.get(t) and t in FALLBACK:
        t = FALLBACK[t]
    lst = cs.get(t) or []
    if not lst:
        return None
    if lit and any(c["lit"] for c in lst):
        lst = [c for c in lst if c["lit"]]
    lst = sorted(lst, key=lambda c: abs(math.log(c["g"] * h / w)))[:4]       # closest opening shapes, then hash among them
    return lst[rng.randrange(len(lst))]


def atlas_quad(N, f, u0, v0, u1, v1, w, cell, tint=1.0, u_cols=1):
    """Textured quad (split into u_cols columns, each showing the whole opening: wide shops tile photos)."""
    gu0, gv0, gu1, gv1 = cell["rect"]
    c = col4((int(255 * tint),) * 3)
    for k in range(u_cols):
        a, b = u0 + (u1 - u0) * k / u_cols, u0 + (u1 - u0) * (k + 1) / u_cols
        # soup uv is Blender uv (v up); the exporter writes v' = 1 - v, so pass 1 - v_meta to land on the meta.json rect
        uvs = [(gu0, 1 - gv1), (gu1, 1 - gv1), (gu1, 1 - gv0), (gu0, 1 - gv0)]
        N.quad("facadeAtlas", f.P(a, w, v0), f.P(b, w, v0), f.P(b, w, v1), f.P(a, w, v1), f.dir(0, 1), uvs, c)


def unit(N, f, uc, v0, w, h, cell, dep, cc, rng, kind="win", cols=1, shut=None, open_shutter=None, lod=0):
    """kind: win (with sill), door (threshold step, no sill), shop (wide, no sill). cc = casing colour. shut = colour of a closed shutter/board.
    lod 0 = full (~28 tris: casing fronts + outer sides, reveals, sill with drip edge, lintel), 1 = lite (~18: no outer sides / drip / lintel),
    2 = minimal (~12: reveals + top casing + sill front), to keep near_detail.glb inside its size budget."""
    g = 0.03                                                    # glass plane just outside the solid wall
    cw = {"win": rng.uniform(0.06, 0.09), "door": 0.1, "shop": 0.12}[kind]
    u0, u1, v1 = uc - w / 2, uc + w / 2, v0 + h
    cs, ci = shade(cc, 0.86), shade(cc, 0.6)
    top = v1 + cw
    if shut is not None:                                        # closed shutter / roll-down door: boards in the opening
        n = 5 if lod == 0 else 3
        for k in range(n):
            a, b = v0 + h * k / n, v0 + h * (k + 1) / n
            wquad(N, f, "paint", u0, a, u1, b, g + 0.02, shade(shut, 0.9 if k % 2 else 1.05))
    elif cell is not None:
        atlas_quad(N, f, u0, v0, u1, v1, g, cell, tint=rng.uniform(0.9, 1.0), u_cols=cols)
    else:
        wquad(N, f, "glass", u0, v0, u1, v1, g, (56, 70, 82))
    # reveals (the recess) + casing fronts
    squad(N, f, "paint", g, dep, v0, v1, u0, ci, 1.0); squad(N, f, "paint", g, dep, v0, v1, u1, ci, -1.0)
    hquad(N, f, "paint", u0, u1, g, dep, v1, ci, False)
    wquad(N, f, "paint", u0, v1, u1, top, dep, cc)
    if lod < 2:
        wquad(N, f, "paint", u0 - cw, v0, u0, top, dep, cc); wquad(N, f, "paint", u1, v0, u1 + cw, top, dep, cc)
    if lod == 0:
        squad(N, f, "paint", 0.0, dep, v0, top, u0 - cw, cs, -1.0); squad(N, f, "paint", 0.0, dep, v0, top, u1 + cw, cs, 1.0)
        lw = 0.04                                               # lintel: small slab over the casing
        wquad(N, f, "paint", u0 - cw - lw, top, u1 + cw + lw, top + 0.07, dep + 0.03, shade(cc, 0.97))
        hquad(N, f, "paint", u0 - cw - lw, u1 + cw + lw, 0.0, dep + 0.03, top + 0.07, shade(cc, 1.02), True)
    if kind == "win":                                           # sill: deeper than the casing
        ds = dep + 0.06; sc = shade(cc, 0.9); su0, su1 = u0 - cw - 0.05, u1 + cw + 0.05
        hquad(N, f, "paint", su0, su1, g, ds, v0, shade(sc, 1.05), True)
        if lod == 0:                                            # drip edge: the lower front steps back under a small lip
            wquad(N, f, "paint", su0, v0 - 0.03, su1, v0, ds, sc)
            hquad(N, f, "paint", su0, su1, ds - 0.035, ds, v0 - 0.03, shade(sc, 0.5), False)
            wquad(N, f, "paint", su0, v0 - 0.06, su1, v0 - 0.03, ds - 0.035, shade(sc, 0.8))
        else:
            wquad(N, f, "paint", su0, v0 - 0.05, su1, v0, ds, sc)
    else:                                                       # door step / shop plinth
        wquad(N, f, "paint", u0 - cw, 0.0, u1 + cw, 0.08, dep + 0.1, (150, 148, 142))
        hquad(N, f, "paint", u0 - cw, u1 + cw, 0.0, dep + 0.1, 0.08, (160, 158, 150), True)
    if open_shutter is not None and lod == 0:                   # French: two open louvred leaves flat against the wall
        sw = w * 0.5
        for a, b in ((u0 - cw - 0.02 - sw, u0 - cw - 0.02), (u1 + cw + 0.02, u1 + cw + 0.02 + sw)):
            wquad(N, f, "paint", a, v0 - 0.05, b, top, 0.045, open_shutter)
            for k in (1, 2, 3):
                v = v0 - 0.05 + (top - v0 + 0.05) * k / 4
                wquad(N, f, "paint", a, v - 0.012, b, v + 0.012, 0.052, shade(open_shutter, 0.7))
