"""Normalise rectified cells, pack them into the facade atlas and write web/assets/facade_atlas/*.
Inputs : pipeline/facade_atlas/elements.json, data/work/facade_atlas/cells/<id>.png (rectify.py), data/raw/facade_refs/refs.json
Outputs: web/assets/facade_atlas/{albedo.jpg (4096), albedo_2k.jpg, normal.jpg (2048), meta.json}, data/preview/facade_atlas_sheet.png
Run: python -I pipeline/facade_atlas/pack_atlas.py
Pure PIL + numpy. Colour: per-photo gentle white balance (strength WB_K) + per-cell exposure match; shadows are kept (noted in meta)."""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "data", "raw", "facade_refs")
CELLS = os.path.join(ROOT, "data", "work", "facade_atlas", "cells")
OUT = os.path.join(ROOT, "web", "assets", "facade_atlas")
PREV = os.path.join(ROOT, "data", "preview", "facade_atlas_sheet.png")
MARGIN = 0.04
A = 4096
GUT = 8
WB_K = 0.6
TARGET_LUMA = 0.40
TYPES = ["window_tube", "window_french", "window_modern", "door", "shopfront", "balcony"]

def photo_gains(ref, cache={}):
    if ref in cache:
        return cache[ref]
    im = Image.open(os.path.join(REF, ref)).convert("RGB")
    im.thumbnail((400, 400))
    a = np.asarray(im, float) / 255
    l = a.mean(2)
    lo, hi = np.percentile(l, [25, 92])
    m = (l >= lo) & (l <= hi)
    mean = a[m].mean(0)
    g = mean.mean() / np.maximum(mean, 1e-3)
    g = np.clip(g, 0.85, 1.18)
    g = 1 + (g - 1) * WB_K
    cache[ref] = g
    return g

def normalise(im, ref):
    a = np.asarray(im, float) / 255
    a = a * photo_gains(ref)
    l = float((a @ np.array([.299, .587, .114])).mean())
    gain = float(np.clip(TARGET_LUMA / max(l, 1e-3), 0.72, 1.45))
    a = np.clip(a * gain, 0, 1)
    out = Image.fromarray((a * 255 + .5).astype(np.uint8))
    return out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=35, threshold=2))

def pack(cells, scale):
    """shelf packing, returns positions or None if it does not fit."""
    order = sorted(range(len(cells)), key=lambda i: -cells[i].size[1])
    x = y = rowh = 0
    pos = [None] * len(cells)
    for i in order:
        w = int(round(cells[i].size[0] * scale)) + 2 * GUT
        h = int(round(cells[i].size[1] * scale)) + 2 * GUT
        if x + w > A:
            x, y, rowh = 0, y + rowh, 0
        if y + h > A:
            return None
        pos[i] = (x, y, w, h)
        x += w; rowh = max(rowh, h)
    return pos

TIGHT = {"wt014a": [0.03, 0.0, 0.73, 1.0]}     # element-fraction crop overrides (wall left inside the picked rect)
SWPX = 192                                      # swatch px (fixed, not scaled with the cells)

def delight(im, strength=0.9, keep_mean=False):
    """Remove baked sun / cast shadow: divide by a heavily blurred luminance (clamped), keep colour, dirt and slat structure."""
    a = np.asarray(im, float) / 255
    l = a @ np.array([.299, .587, .114])
    h, w = l.shape
    sig = max(6.0, 0.22 * min(h, w))
    pad = int(sig * 2.5)
    lp = np.pad(l, pad, mode="reflect")
    bl = np.asarray(Image.fromarray((lp * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(sig)), float)[pad:-pad, pad:-pad] / 255
    gain = np.clip(l.mean() / np.maximum(bl, 0.04), 0.65, 1.7) ** strength
    out = a * gain[..., None]
    out *= (float(l.mean()) if keep_mean else TARGET_LUMA) / max(float((out @ np.array([.299, .587, .114])).mean()), 1e-3)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8))

def make_swatch(sw):
    """Cut a patch from a rectified cell, de-light it, upsample to SWPX (keeps the aspect), optional neutralisation."""
    c = Image.open(os.path.join(CELLS, sw["cell"] + ".png")).convert("RGB")
    W, H = c.size
    x0, y0, x1, y1 = sw["rect"]
    p = c.crop((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H)))
    k = SWPX / max(p.size)
    p = p.resize((max(32, int(p.size[0] * k)), max(32, int(p.size[1] * k))), Image.LANCZOS)
    p = delight(p, 0.8, keep_mean=True)
    if sw.get("smooth"):
        p = p.filter(ImageFilter.GaussianBlur(sw["smooth"]))
        a = np.asarray(p, float) / 255
        p = Image.fromarray((np.clip(a.mean() + (a - a.mean()) * sw.get("flat", 1.0), 0, 1) * 255).astype(np.uint8))
    if sw.get("gain"):
        p = Image.fromarray((np.clip(np.asarray(p, float) * sw["gain"], 0, 255)).astype(np.uint8))
    if sw.get("neutral"):
        a = np.asarray(p, float) / 255
        g = (a @ np.array([.299, .587, .114]))[..., None]
        a = g + (a - g) * (1 - sw["neutral"])
        a = a / a.mean() * 0.78
        p = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return p

def pack_items(sizes, scale, fixed):
    """shelf packing of (w,h) px sizes (scaled unless fixed[i]); returns positions or None."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1] * (1 if fixed[i] else scale))
    x = y = rowh = 0
    pos = [None] * len(sizes)
    for i in order:
        s = 1.0 if fixed[i] else scale
        w = int(round(sizes[i][0] * s)) + 2 * GUT
        h = int(round(sizes[i][1] * s)) + 2 * GUT
        if x + w > A:
            x, y, rowh = 0, y + rowh, 0
        if y + h > A:
            return None
        pos[i] = (x, y, w, h)
        x += w; rowh = max(rowh, h)
    return pos

# cells never used on the 3D units / street shader because they carry readable lettering (read by winunit.py and web/src/facadeatlas.js from meta.exclude)
EXCLUDE = ["sf014", "sf018", "sf068a", "sf069a", "sf069b"]


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import swatches
    els = json.load(open(os.path.join(ROOT, "pipeline", "facade_atlas", "elements.json"), encoding="utf8"))["elements"]
    refs = json.load(open(os.path.join(REF, "refs.json"), encoding="utf8"))
    ref_ix = {r["file"]: i for i, r in enumerate(refs)}
    els = [e for e in els if os.path.exists(os.path.join(CELLS, e["id"] + ".png"))]
    k = 1 + 2 * MARGIN
    cells, lit_cells, tights = [], [], []
    for e in els:
        raw = Image.open(os.path.join(CELLS, e["id"] + ".png")).convert("RGB")
        W, H = raw.size
        t = TIGHT.get(e["id"], [0.0, 0.0, 1.0, 1.0])                       # tight crop = the picked element rect (wall margin dropped)
        box = [int(round(((MARGIN + t[0]) / k) * W)), int(round(((MARGIN + t[1]) / k) * H)), int(round(((MARGIN + t[2]) / k) * W)), int(round(((MARGIN + t[3]) / k) * H))]
        crop = raw.crop(tuple(box))
        n = normalise(crop, e["ref"])
        cells.append(n); lit_cells.append(delight(n)); tights.append(t)
    sws = [make_swatch(s) for s in swatches.SW]
    sizes = [c.size for c in cells] + [s.size for s in sws]
    fixed = [False] * len(cells) + [True] * len(sws)
    lo, hi = 0.3, 1.8
    for _ in range(14):
        mid = (lo + hi) / 2
        if pack_items(sizes, mid, fixed): lo = mid
        else: hi = mid
    scale = min(lo, 1.6)
    pos = pack_items(sizes, scale, fixed)
    atl = {"albedo": Image.new("RGB", (A, A), (150, 146, 138)), "delit": Image.new("RGB", (A, A), (150, 146, 138))}
    meta_cells, meta_sw = [], []
    def put(src_orig, src_delit, p):
        x, y, w, h = p
        cw, ch = w - 2 * GUT, h - 2 * GUT
        for key, src in (("albedo", src_orig), ("delit", src_delit)):
            c = src.resize((cw, ch), Image.LANCZOS)
            arr = np.pad(np.asarray(c), ((GUT, GUT), (GUT, GUT), (0, 0)), mode="edge")   # gutter = edge replication (no mip bleeding)
            atl[key].paste(Image.fromarray(arr), (x, y))
        return (x + GUT) / A, (y + GUT) / A, (x + GUT + cw) / A, (y + GUT + ch) / A, cw, ch
    for i, (e, t) in enumerate(zip(els, tights)):
        u0, v0, u1, v1, cw, ch = put(cells[i], lit_cells[i], pos[i])
        cell = {"id": e["id"], "type": e["type"], "u0": round(u0, 6), "v0": round(v0, 6), "u1": round(u1, 6), "v1": round(v1, 6),
                "aspect": round(cw / ch, 4), "ref": ref_ix[e["ref"]], "lit": bool(e.get("lit", False)), "tight": True}
        if refs[ref_ix[e["ref"]]].get("city"):
            cell["city"] = refs[ref_ix[e["ref"]]]["city"]
        if e.get("glass"):
            fx0, fy0, fx1, fy1 = e["glass"]                                  # fractions of the element rect -> fractions of the tight crop
            t0, t1 = t[0], t[2]; s0, s1 = t[1], t[3]
            gr = [(fx0 - t0) / (t1 - t0), (fy0 - s0) / (s1 - s0), (fx1 - t0) / (t1 - t0), (fy1 - s0) / (s1 - s0)]
            cell["glass_rect"] = [round(max(0.0, min(1.0, v)), 4) for v in gr]
        meta_cells.append(cell)
    for j, (s, im) in enumerate(zip(swatches.SW, sws)):
        u0, v0, u1, v1, cw, ch = put(im, im, pos[len(cells) + j])
        meta_sw.append({"id": s["id"], "kind": s["kind"], "u0": round(u0, 6), "v0": round(v0, 6), "u1": round(u1, 6), "v1": round(v1, 6),
                        "m": s["m"], "px": [cw, ch], "src": s["cell"]})
    os.makedirs(OUT, exist_ok=True)
    files = {}
    for key, name in (("albedo", "albedo"), ("delit", "albedo_delit")):
        atl[key].save(os.path.join(OUT, name + ".jpg"), quality=82, optimize=True, subsampling=0)
        atl[key].resize((2048, 2048), Image.LANCZOS).save(os.path.join(OUT, name + "_2k.jpg"), quality=82, optimize=True)
    a2 = atl["delit"].resize((2048, 2048), Image.LANCZOS)
    # cheap height -> normal (2k) from the de-lit atlas: luminance relief, glass opening recessed
    lum = np.asarray(a2.convert("L"), float) / 255
    hgt = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
    for c in meta_cells:
        if "glass_rect" in c:
            cu0, cv0, cu1, cv1 = c["u0"], c["v0"], c["u1"], c["v1"]
            gx0, gy0, gx1, gy1 = c["glass_rect"]
            X0 = int((cu0 + gx0 * (cu1 - cu0)) * 2048); X1 = int((cu0 + gx1 * (cu1 - cu0)) * 2048)
            Y0 = int((cv0 + gy0 * (cv1 - cv0)) * 2048); Y1 = int((cv0 + gy1 * (cv1 - cv0)) * 2048)
            hgt[Y0:Y1, X0:X1] -= 0.35
    hgt = np.asarray(Image.fromarray((np.clip(hgt, -1, 1) * 127 + 128).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), float) / 127
    gy, gx = np.gradient(hgt)
    s = 2.2
    n = np.dstack([-gx * s, gy * s, np.ones_like(gx)])  # +Y up (OpenGL / three.js)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * .5 + .5) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, "normal.jpg"), quality=88)
    used = sorted({c["ref"] for c in meta_cells})
    attrib = [{"ref": i, "file": refs[i]["file"], "title": refs[i]["title"], "page": refs[i]["page"], "author": refs[i]["author"],
               "licence": refs[i]["licence"], "licence_url": refs[i].get("licence_url", ""), "city": refs[i].get("city", "")} for i in used]
    meta = {"version": 2, "size": A, "exclude": EXCLUDE, "origin": "top-left (v grows downward; use flipY=false or v'=1-v)", "normal": {"file": "normal.jpg", "size": 2048, "convention": "OpenGL +Y up"},
            "files": {"albedo": "albedo.jpg", "albedo_2k": "albedo_2k.jpg", "albedo_delit": "albedo_delit.jpg", "albedo_delit_2k": "albedo_delit_2k.jpg"},
            "note": "v2: cells are TIGHT crops of the opening (no surrounding wall). glass_rect = [x0,y0,x1,y1] opening area as fractions of the cell. "
                    "albedo_delit* = same layout with baked sun/shadow divided out (use these on the 3D units; no shader de-light needed); albedo* keep the photo light. "
                    "swatches = small material patches in the same atlas (kind paint/louvre/iron/plaster/interior; m = metres covered by the full patch; sample a sub-rect, no tiling).",
            "licence": "Atlas is a derivative of CC BY / CC BY-SA photos from Wikimedia Commons: distribute under CC BY-SA 4.0 with the attribution list below.",
            "cells": meta_cells, "swatches": meta_sw, "attribution": attrib}
    # newline="\n": repo stores LF; a CRLF file on Windows breaks the manifest byte sizes
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w", encoding="utf8", newline="\n"), indent=1, ensure_ascii=False)
    sheet(els, cells)
    sz = {f: os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)}
    print("cells", len(meta_cells), "swatches", len(meta_sw), "scale %.2f" % scale, {k: round(v / 1e6, 2) for k, v in sz.items()}, "total MB %.2f" % (sum(sz.values()) / 1e6))
    for key in ("delit",):
        atl[key].save(os.path.join(ROOT, "data", "preview", "facade_atlas_v2_delit_sheet.png"))

def sheet(els, cells):
    try: f = ImageFont.truetype("arial.ttf", 14)
    except Exception: f = ImageFont.load_default()
    rowh, W = 220, 2400
    img = Image.new("RGB", (W, 40), (24, 24, 24))
    rows = []
    for t in TYPES:
        items = [(e, c) for e, c in zip(els, cells) if e["type"] == t]
        x, row = 0, []
        for e, c in items:
            h = rowh - 20; w = int(c.size[0] * h / c.size[1])
            if x + w + 6 > W:
                rows.append((t, row)); x, row = 0, []
            row.append((e["id"], c.resize((w, h), Image.LANCZOS))); x += w + 6
        if row: rows.append((t, row))
    img = Image.new("RGB", (W, 24 + len(rows) * rowh), (24, 24, 24))
    d = ImageDraw.Draw(img)
    for r, (t, row) in enumerate(rows):
        x, y = 0, 24 + r * rowh
        d.text((4, y - 18), t, fill=(255, 220, 0), font=f)
        for id_, c in row:
            img.paste(c, (x, y)); d.text((x + 3, y + 2), id_, fill=(255, 255, 0), font=f); x += c.size[0] + 6
    os.makedirs(os.path.dirname(PREV), exist_ok=True)
    img.save(PREV)

if __name__ == "__main__":
    main()
