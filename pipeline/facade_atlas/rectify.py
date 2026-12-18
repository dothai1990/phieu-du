"""Rectify hand-picked element quads (elements.json) from the Commons photos into upright crops.
Reads pipeline/facade_atlas/elements.json (corner points TL,TR,BR,BL in photo pixels of data/raw/facade_refs/<ref>),
writes data/work/facade_atlas/cells/<id>.png (element + MARGIN of surrounding wall, perspective removed, blur regions applied).
Run: python -I pipeline/facade_atlas/rectify.py [id ...]   (no ids = all)"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "data", "raw", "facade_refs")
CELLS = os.path.join(ROOT, "data", "work", "facade_atlas", "cells")
MARGIN = 0.04  # fraction of element size kept around the element (surrounding wall)
MAXSIDE = 640  # px, longest side of a rectified cell before packing

def homography(src, dst):
    """3x3 H with H*src_i ~ dst_i (DLT, 4 points)."""
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(h, 1.0).reshape(3, 3)

def apply(H, x, y):
    w = H[2, 0] * x + H[2, 1] * y + H[2, 2]
    return (H[0, 0] * x + H[0, 1] * y + H[0, 2]) / w, (H[1, 0] * x + H[1, 1] * y + H[1, 2]) / w

def rectify(img, pts, margin=MARGIN, maxside=MAXSIDE, aspect=None):
    P = [tuple(map(float, p)) for p in pts]
    Hu = homography([(0, 0), (1, 0), (1, 1), (0, 1)], P)  # unit square -> photo
    m = margin
    corners = [apply(Hu, *c) for c in [(-m, -m), (1 + m, -m), (1 + m, 1 + m), (-m, 1 + m)]]
    # native edge lengths -> output size (keeps the quad's own aspect)
    d = lambda a, b: float(np.hypot(a[0] - b[0], a[1] - b[1]))
    w_nat = (d(P[0], P[1]) + d(P[3], P[2])) / 2
    h_nat = (d(P[0], P[3]) + d(P[1], P[2])) / 2
    asp = aspect or (w_nat / h_nat)
    long_nat = max(w_nat, h_nat) * (1 + 2 * m)
    up = 2.0 if long_nat < 200 else 1.0  # tiny sources get up to 2x (still blurry, but usable at atlas scale)
    f = min(up, maxside / long_nat)
    cw = max(24, int(round(w_nat * (1 + 2 * m) * f))) if asp >= 1 else max(24, int(round(h_nat * (1 + 2 * m) * f * asp)))
    ch = max(24, int(round(cw / asp)))
    # dst pixel corners -> photo corners
    Hd = homography([(0, 0), (cw, 0), (cw, ch), (0, ch)], corners)
    Hi = Hd  # PIL wants output->input coefficients
    coeffs = (Hi[0, 0], Hi[0, 1], Hi[0, 2], Hi[1, 0], Hi[1, 1], Hi[1, 2], Hi[2, 0], Hi[2, 1])
    out = img.transform((cw, ch), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    return out, asp

def quad_src(e, w):
    """element corners in photo pixels. pts/r are in 'view' coords = photo scaled to 1500 px wide (as shown by review.py grid), unless e['src']."""
    pts = e["pts"] if "pts" in e else [[e["r"][0], e["r"][1]], [e["r"][2], e["r"][1]], [e["r"][2], e["r"][3]], [e["r"][0], e["r"][3]]]
    k = 1.0 if e.get("src") else w / 1500.0
    return [[x * k, y * k] for x, y in pts]

def build(e):
    img = Image.open(os.path.join(REF, e["ref"])).convert("RGB")
    out, asp = rectify(img, quad_src(e, img.width), aspect=e.get("aspect"))
    W, H = out.size
    m = MARGIN / (1 + 2 * MARGIN)
    for fx0, fy0, fx1, fy1 in e.get("blur", []):  # element-fraction rects (0..1 = element rect)
        x0 = int((MARGIN + fx0 * 1) / (1 + 2 * MARGIN) * W); x1 = int((MARGIN + fx1) / (1 + 2 * MARGIN) * W)
        y0 = int((MARGIN + fy0) / (1 + 2 * MARGIN) * H); y1 = int((MARGIN + fy1) / (1 + 2 * MARGIN) * H)
        box = (max(0, x0), max(0, y0), min(W, x1), min(H, y1))
        if box[2] > box[0] and box[3] > box[1]:
            reg = out.crop(box)
            r = max(3, min(reg.size) // 4)
            out.paste(reg.filter(ImageFilter.GaussianBlur(r)), box)
    return out, asp

def main(ids):
    os.makedirs(CELLS, exist_ok=True)
    els = json.load(open(os.path.join(ROOT, "pipeline", "facade_atlas", "elements.json"), encoding="utf8"))["elements"]
    n = 0
    for e in els:
        if ids and e["id"] not in ids:
            continue
        out, asp = build(e)
        out.save(os.path.join(CELLS, e["id"] + ".png"))
        n += 1
    print("rectified", n)

if __name__ == "__main__":
    main(set(sys.argv[1:]))
