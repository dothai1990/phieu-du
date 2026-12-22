"""Contact sheet of the preview_char.py renders: data/preview/char_<id>_sheet.png (3 columns, tiles 450x300).
Run: python pipeline/characters/make_sheet.py chimlac hac co      (plain python + Pillow; run preview.sh first)"""
import glob, os, sys
from PIL import Image

PREV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "preview")
ORDER = ["Idle0_side", "Idle0_front", "Idle0_top", "Idle0_back", "Walk", "Flap", "Flap_front", "Glide0_side", "Glide0_front", "Glide0_top", "Land9_side"]


def find(cid, key):
    pat = {"Walk": "Walk*_side", "Flap": "Flap*_side", "Flap_front": "Flap*_front"}.get(key, key)
    hit = sorted(glob.glob(os.path.join(PREV, "char_%s_%s.png" % (cid, pat))))
    return hit[0] if hit else None


for cid in sys.argv[1:]:
    files = [f for f in (find(cid, k) for k in ORDER) if f]
    cols, w, h = 3, 450, 300
    sheet = Image.new("RGB", (cols * w, ((len(files) + cols - 1) // cols) * h))
    for i, f in enumerate(files):
        sheet.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), ((i % cols) * w, (i // cols) * h))
    out = os.path.join(PREV, "char_%s_sheet.png" % cid)
    sheet.save(out)
    print("WROTE", out, len(files))
