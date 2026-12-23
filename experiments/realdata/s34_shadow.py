"""Round 3 / method 1: shadow length -> height on Esri z19 imagery (Vantor LG04, 2025-06-01, 0.34 m).
For each OSM building: edges whose outward normal faces the shadow direction cast shadows; rays from those edges along the
shadow azimuth sample luminance; shadow = dark run starting near the edge; only rays that hit no other OSM footprint
within REACH m (shadow on open ground, not on a neighbour roof). Per building: median run length over valid rays + spread.
usage: python s34_shadow.py [shadow_az_deg] [shift_e,shift_n]   -> out/v3_shadow.json  {id: {L, n_rays, iqr, ...}}"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from s31_esri_tiles import px_of, mpp
import numpy as np
from PIL import Image

META = json.load(open(os.path.join(CACHE, "esri_z19_mosaic.json")))
AZ = float(sys.argv[1]) if len(sys.argv) > 1 else 262.0
SH = tuple(float(t) for t in sys.argv[2].split(",")) if len(sys.argv) > 2 else (0.0, 0.0)
REACH = 22.0; STEP = 0.17; BACK = 3.0
MPP = mpp(21.028)


def lum_img():
    im = np.asarray(Image.open(os.path.join(CACHE, "esri_z19_mosaic.png")).convert("RGB"), np.float32)
    L = 0.299 * im[..., 0] + 0.587 * im[..., 1] + 0.114 * im[..., 2]
    green = im[..., 1] - 0.5 * (im[..., 0] + im[..., 2])  # tree canopy flag
    return L, green


# local-metre (e,n) -> mosaic pixel, linearised around bbox centre (error << 1 px over 1.5 km)
_la0, _lo0 = ll(0, 0)
_p0 = np.array(px_of(_la0, _lo0, META))
_pe = np.array(px_of(*ll(100, 0), META)) - _p0
_pn = np.array(px_of(*ll(0, 100), META)) - _p0


def to_px(e, n):
    e = np.asarray(e) + SH[0]; n = np.asarray(n) + SH[1]
    return _p0[0] + (e * _pe[0] + n * _pn[0]) / 100, _p0[1] + (e * _pe[1] + n * _pn[1]) / 100


def bilin(A, x, y):
    x0 = np.clip(np.floor(x).astype(int), 0, A.shape[1] - 2); y0 = np.clip(np.floor(y).astype(int), 0, A.shape[0] - 2)
    fx = x - x0; fy = y - y0
    return (A[y0, x0] * (1 - fx) * (1 - fy) + A[y0, x0 + 1] * fx * (1 - fy) + A[y0 + 1, x0] * (1 - fx) * fy + A[y0 + 1, x0 + 1] * fx * fy)


def run_length(prof, s, gprof):
    """shadow run: from the roof->dark drop near s=0 to the dark->lit rise. Returns (L, contrast, start, end) or None."""
    k = np.convolve(prof, np.ones(3) / 3, mode="same")
    near = (s > -BACK) & (s < 2.5)
    if not near.any():
        return None
    d = np.gradient(k)
    i0 = np.where(near)[0][np.argmin(d[near])]  # strongest drop near the edge
    dark = k[i0:i0 + 8].mean() if i0 + 8 < len(k) else None
    if dark is None:
        return None
    lit_ref = np.percentile(k[i0:], 90)
    thr = dark + 0.5 * (lit_ref - dark)
    if lit_ref - dark < 25:
        return None
    j = i0 + 2
    while j < len(k) and k[j] < thr:
        j += 1
    if j >= len(k) - 3:
        return None  # never lit again within reach
    # canopy: dark run mostly green -> reject
    if np.mean(gprof[i0:j] > 12) > 0.4:
        return None
    return (s[j] - s[i0], float(lit_ref - dark), float(s[i0]), float(s[j]))


def main():
    L, G = lum_img()
    B = load_osm_buildings()
    for b in B:
        b["ring"] = [tuple(p) for p in b["ring"]]
        b["A"] = abs(area(b["ring"]))
        xs = [p[0] for p in b["ring"]]; ys = [p[1] for p in b["ring"]]
        b["bb"] = (min(xs), min(ys), max(xs), max(ys))
    # coarse grid index for footprint hits
    cell = 20.0; grid = {}
    for k, b in enumerate(B):
        x0, y0, x1, y1 = b["bb"]
        for gx in range(int(x0 // cell), int(x1 // cell) + 1):
            for gy in range(int(y0 // cell), int(y1 // cell) + 1):
                grid.setdefault((gx, gy), []).append(k)
    a = math.radians(AZ); u = np.array([math.sin(a), math.cos(a)])  # shadow direction (east, north)
    s = np.arange(-BACK, REACH, STEP)
    out = {}
    for k, b in enumerate(B):
        if b["A"] < 15 or b["A"] > 5000:
            continue
        r = b["ring"]; sgn = 1 if area(r) > 0 else -1  # ccw positive
        rays = []
        for i in range(len(r)):
            p, q = np.array(r[i]), np.array(r[(i + 1) % len(r)])
            e = q - p; le = np.linalg.norm(e)
            if le < 2:
                continue
            nrm = np.array([e[1], -e[0]]) / le * sgn  # outward normal for ccw ring
            if nrm @ u < math.cos(math.radians(40)):
                continue
            for t in np.arange(0.2, 0.81, 0.6 / max(1, int(le / 1.2))):
                rays.append(p + t * e)
        res = []
        for p0 in rays:
            pts = p0[None, :] + s[:, None] * u[None, :]
            # stop the ray at the first other footprint
            far = REACH
            cand = set()
            for pp in pts[s > 0.3][::12]:
                cand.update(grid.get((int(pp[0] // cell), int(pp[1] // cell)), []))
            for c in cand:
                if c == k:
                    continue
                o = B[c]
                for j_, pp in enumerate(pts):
                    if s[j_] <= 0.3 or s[j_] >= far:
                        continue
                    x0, y0, x1, y1 = o["bb"]
                    if x0 <= pp[0] <= x1 and y0 <= pp[1] <= y1 and pip(tuple(pp), o["ring"]):
                        far = s[j_]; break
            if far < 8:
                continue  # neighbour roof too close: shadow not measurable
            m = s < far
            px, py = to_px(pts[m, 0], pts[m, 1])
            rl = run_length(bilin(L, px, py), s[m], bilin(G, px, py))
            if rl and rl[3] < far - 0.5:
                res.append(rl)
        if len(res) >= 3:
            Ls = np.array([x[0] for x in res])
            out[str(b["id"])] = {"L": round(float(np.median(Ls)), 2), "iqr": round(float(np.subtract(*np.percentile(Ls, [75, 25]))), 2),
                                 "n": len(res), "n_rays": len(rays), "contrast": round(float(np.median([x[1] for x in res])), 1),
                                 "start": round(float(np.median([x[2] for x in res])), 2), "area": round(b["A"], 1)}
    json.dump({"az": AZ, "shift": SH, "res": out}, open(os.path.join(OUT, "v3_shadow.json"), "w"))
    print("az", AZ, "shift", SH, "measured", len(out))


if __name__ == "__main__":
    main()
