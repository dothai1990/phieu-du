"""Round 3 helper: render image crops of the Esri z19 mosaic around OSM buildings with footprints overlaid (for visual checks).
usage: python s32_view.py OUT.png [--half 30] [--scale 3] [--shift dx,dy] id1 id2 ...   (shift in metres east,north applied to OSM)
Target building = yellow outline, neighbours = cyan, label = id / truth / area. Sheet of up to 12 crops (4 per row)."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from s31_esri_tiles import px_of, mpp
from PIL import Image, ImageDraw

META = json.load(open(os.path.join(CACHE, "esri_z19_mosaic.json")))
_IM = None
_B = None


def mosaic():
    global _IM
    if _IM is None:
        _IM = Image.open(os.path.join(CACHE, "esri_z19_mosaic.png")).convert("RGB")
    return _IM


def bld():
    global _B
    if _B is None:
        _B = {b["id"]: b for b in load_osm_buildings()}
    return _B


def ring_px(b, shift=(0, 0)):
    out = []
    for e, n in b["ring"]:
        la, lo = ll(e + shift[0], n + shift[1])
        out.append(px_of(la, lo, META))
    return out


def crop(oid, half=30, scale=3, shift=(0, 0), label=None):
    B = bld(); b = B[oid]
    ce, cn = centroid(b["ring"])
    la, lo = ll(ce + shift[0], cn + shift[1])
    cx, cy = px_of(la, lo, META)
    r = half / mpp(la)
    box = (int(cx - r), int(cy - r), int(cx + r), int(cy + r))
    im = mosaic().crop(box).resize((int(2 * r * scale), int(2 * r * scale)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for o in B.values():
        oe, on = o["ring"][0]
        if abs(oe - ce) > half * 1.6 or abs(on - cn) > half * 1.6:
            continue
        pts = [((x - box[0]) * scale, (y - box[1]) * scale) for x, y in ring_px(o, shift)]
        d.line(pts + [pts[0]], fill=(255, 230, 0) if o["id"] == oid else (0, 220, 255), width=3 if o["id"] == oid else 1)
    d.rectangle((0, 0, im.width, 18), fill=(0, 0, 0))
    d.text((4, 3), label or str(oid), fill=(255, 255, 255))
    # 10 m scale bar
    L = 10 / mpp(la) * scale
    d.line((6, im.height - 8, 6 + L, im.height - 8), fill=(255, 0, 0), width=3)
    return im


def sheet(path, ids, labels=None, **kw):
    ims = [crop(i, label=(labels or {}).get(i), **kw) for i in ids]
    w, h = ims[0].size; cols = min(4, len(ims)); rows = math.ceil(len(ims) / cols)
    S = Image.new("RGB", (cols * w, rows * h), (40, 40, 40))
    for k, im in enumerate(ims):
        S.paste(im, ((k % cols) * w, (k // cols) * h))
    S.save(path)


if __name__ == "__main__":
    a = sys.argv[1:]; out = a.pop(0); kw = {}
    while a and a[0].startswith("--"):
        k = a.pop(0)[2:]; v = a.pop(0)
        kw[k] = tuple(float(t) for t in v.split(",")) if k == "shift" else float(v)
    sheet(out, [int(x) for x in a], **kw)
