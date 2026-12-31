"""Python helper of web/tools/flybot.mjs. Doc: _docs/flybot_data.py.md

  python web/tools/flybot_data.py roads <region> <out.json>     carriageway centre lines in scene metres (x east, z south)
  python web/tools/flybot_data.py sheet <list.json> <out.jpg>   contact sheet: [{"file": jpg, "label": str}]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def roads(region, out):
    sys.path.insert(0, os.path.join(ROOT, "pipeline"))
    import groundgen as G
    import roadmask as RM
    res = []
    for r in RM.load_all_roads(region):
        tags = r.get("tags") or {}
        if r["hw"] not in G.KERBED or G.is_crossing(r) or tags.get("tunnel") == "yes" or tags.get("bridge") == "yes":
            continue
        # prep.pkl is in Blender metres (x east, y north); the web scene has z = -y
        res.append({"id": r["id"], "name": r.get("name") or "", "hw": round(G.road_w(r) / 2, 2), "pts": [[round(p[0], 2), round(-p[1], 2)] for p in r["pts"]]})
    if not res:
        raise SystemExit("no roads found")
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, ensure_ascii=False)
    os.replace(tmp, out)


def sheet(src, out):
    from PIL import Image, ImageDraw, ImageFont
    with open(src, encoding="utf-8") as f:
        items = [i for i in json.load(f) if os.path.exists(i["file"])]
    if not items:
        return
    cw, ch, lh, cols = 480, 270, 22, 3
    rows = (len(items) + cols - 1) // cols
    img = Image.new("RGB", (cw * cols, (ch + lh) * rows), (20, 20, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    for n, it in enumerate(items):
        x, y = (n % cols) * cw, (n // cols) * (ch + lh)
        with Image.open(it["file"]) as s:
            img.paste(s.convert("RGB").resize((cw, ch)), (x, y + lh))
        d.text((x + 4, y + 3), it["label"][:68], fill=(255, 255, 255), font=font)
    tmp = out + ".tmp.jpg"
    img.save(tmp, quality=82)
    os.replace(tmp, out)


if __name__ == "__main__":
    {"roads": roads, "sheet": sheet}[sys.argv[1]](sys.argv[2], sys.argv[3])
