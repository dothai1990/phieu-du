"""Review helpers for picking elements by eye (run with python -I).
  review.py sheets            -> data/work/facade_atlas/review/sheet_<n>.jpg  (12 refs per sheet, numbered)
  review.py grid 007 [x0 y0 x1 y1] -> data/work/facade_atlas/review/grid_007.jpg  (photo with labelled pixel grid; optional crop box in photo px)
  review.py quads              -> data/work/facade_atlas/review/quads_<n>.jpg  (elements.json quads drawn on photos, to check corner picks)"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "data", "raw", "facade_refs")
REV = os.path.join(ROOT, "data", "work", "facade_atlas", "review")
os.makedirs(REV, exist_ok=True)

def font(n):
    try:
        return ImageFont.truetype("arial.ttf", n)
    except Exception:
        return ImageFont.load_default()

def sheets():
    fs = sorted(f for f in os.listdir(REF) if f.endswith(".jpg"))
    per = 12
    for si in range(0, len(fs), per):
        grp = fs[si:si + per]
        W, H = 520, 400
        sh = Image.new("RGB", (4 * W, 3 * H), (30, 30, 30))
        d = ImageDraw.Draw(sh)
        for i, f in enumerate(grp):
            im = Image.open(os.path.join(REF, f)).convert("RGB")
            im.thumbnail((W - 6, H - 6))
            x, y = (i % 4) * W, (i // 4) * H
            sh.paste(im, (x + 3, y + 3))
            d.rectangle([x + 3, y + 3, x + 62, y + 28], fill=(0, 0, 0))
            d.text((x + 7, y + 5), f[:3], fill=(255, 255, 0), font=font(20))
        sh.save(os.path.join(REV, "sheet_%02d.jpg" % (si // per)), quality=82)
    print("sheets", (len(fs) + per - 1) // per)

def grid(name, box=None, out_w=1500):
    im = Image.open(os.path.join(REF, name + ".jpg")).convert("RGB")
    ox, oy = 0, 0
    if box:
        ox, oy = box[0], box[1]
        im = im.crop(box)
    sc = out_w / im.width
    view = im.resize((out_w, int(im.height * sc)), Image.LANCZOS)
    d = ImageDraw.Draw(view)
    step = 100 if im.width <= 2200 else (200 if im.width <= 4200 else 400)
    if box and im.width <= 1200: step = 50
    f = font(15)
    for gx in range((ox // step + 1) * step, ox + im.width, step):
        x = (gx - ox) * sc
        d.line([(x, 0), (x, view.height)], fill=(255, 255, 0), width=1)
        d.text((x + 2, 2), str(gx), fill=(255, 255, 0), font=f)
    for gy in range((oy // step + 1) * step, oy + im.height, step):
        y = (gy - oy) * sc
        d.line([(0, y), (view.width, y)], fill=(0, 255, 255), width=1)
        d.text((2, y + 1), str(gy), fill=(0, 255, 255), font=f)
    p = os.path.join(REV, "grid_%s%s.jpg" % (name, "_c" if box else ""))
    view.save(p, quality=85)
    print(p, "src", Image.open(os.path.join(REF, name + ".jpg")).size)

def quads():
    el = json.load(open(os.path.join(ROOT, "pipeline", "facade_atlas", "elements.json"), encoding="utf8"))["elements"]
    by = {}
    for e in el:
        by.setdefault(e["ref"], []).append(e)
    for ref, es in by.items():
        im = Image.open(os.path.join(REF, ref)).convert("RGB")
        sc = 1500 / im.width
        v = im.resize((1500, int(im.height * sc)))
        d = ImageDraw.Draw(v)
        for e in es:
            pts = [(x, y) for x, y in (e["pts"] if "pts" in e else [[e["r"][0], e["r"][1]], [e["r"][2], e["r"][1]], [e["r"][2], e["r"][3]], [e["r"][0], e["r"][3]]])]
            if e.get("src"): pts = [(x * sc, y * sc) for x, y in pts]
            d.line(pts + [pts[0]], fill=(255, 0, 0), width=3)
            d.text((pts[0][0] + 4, pts[0][1] + 2), e["id"], fill=(255, 255, 0), font=font(18))
        v.save(os.path.join(REV, "quads_%s" % ref), quality=85)
    print("quads", len(by))

if __name__ == "__main__":
    c = sys.argv[1]
    if c == "sheets":
        sheets()
    elif c == "grid":
        grid(sys.argv[2], [int(v) for v in sys.argv[3:7]] if len(sys.argv) >= 7 else None)
    elif c == "quads":
        quads()
