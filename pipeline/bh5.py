"""BH5 "bo hoan hao" (2026-12-22): shared switch + the world warp that takes the perfection out of building shells.

`BH5=0` in the environment turns every BH5 feature off (bldg.py / neardetail.py / winunit.py / roofedge.py / styles/hanoi.py): used for the "before" previews.

warp(pos): pure function of the WORLD position (x east, y north, z up, metres) applied to every vertex of Bldg_/Near_/Detail_ soups just before they are
saved (Soup.save(warp=True) in build_city / tilebuild). Because it only depends on the position, vertices shared by neighbouring lots and the near parts
that sit on a wall move together: nothing opens up between lots or between a wall and its windows, and a tile built alone equals the tile built in a block.
  - lean: walls are out of plumb, up to ~0.5 % of the height (10 cm at 20 m), smooth over ~60-110 m so neighbours lean alike
  - ripple: ~1 cm bulge / wave along the height (period ~7 m), faded in over the first 3 m
  - top line: +-10 cm undulation of the roof line (period ~5-13 m), faded in between z = 0.5 and 6 m; roofs, parapets, party walls follow it together
Ground (z <= 0) never moves. Cheap far geometry: no triangles are added by the warp.
"""
import os
import numpy as np

ON = os.environ.get("BH5", "1") != "0"


def _s(x):
    return np.sin(x)


def warp(pos):
    """pos (N,3) float -> displaced copy (float32). Only z > 0 moves."""
    if not ON or len(pos) == 0:
        return pos
    p = np.asarray(pos, np.float64)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    zp = np.clip(z, 0.0, 60.0)
    ax = 0.0030 * _s(x * 0.0123 + y * 0.0071 + 1.7) + 0.0020 * _s(x * 0.0331 - y * 0.0207 + 0.3) + 0.0004
    ay = 0.0028 * _s(x * 0.0097 - y * 0.0139 + 0.9) + 0.0020 * _s(x * 0.0191 + y * 0.0283 + 2.1) - 0.0003
    ramp = np.clip(zp / 3.0, 0.0, 1.0)
    rx = 0.010 * _s(0.9 * zp + 0.41 * x + 0.37 * y) * ramp
    ry = 0.010 * _s(0.8 * zp - 0.33 * x + 0.45 * y + 1.3) * ramp
    t = np.clip((zp - 0.5) / 5.5, 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    jz = (0.050 * _s(x * 1.19 + y * 0.83 + 0.2) + 0.035 * _s(x * 0.77 - y * 1.31 + 1.1) + 0.020 * _s(x * 0.48 + y * 0.52 + 2.6)) * t
    out = p.copy()
    out[:, 0] += ax * zp + rx
    out[:, 1] += ay * zp + ry
    out[:, 2] += np.where(z > 0.0, jz, 0.0)
    return out.astype(np.float32)


def warp_pt(x, y, z):
    """scalar helper (roof props etc.) -> (x, y, z)"""
    if not ON:
        return x, y, z
    q = warp(np.array([[x, y, z]], np.float64))[0]
    return float(q[0]), float(q[1]), float(q[2])


def warp_props(props):
    """roof props {t,x,y,z,...} (x east, y north, z = roof height) follow the same warp; sunk 2 cm so they never float above the warped roof"""
    if not ON:
        return props
    for q in props:
        x, y, z = warp_pt(q["x"], q["y"], q["z"]); q["x"], q["y"], q["z"] = round(x, 2), round(y, 2), round(z, 2)
        q["z"] = round(q["z"] - 0.02, 2)
    return props
