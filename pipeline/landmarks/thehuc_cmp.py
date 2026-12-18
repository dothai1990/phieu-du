"""Side-by-side photo | render images for the Cau The Huc remodel: python pipeline/landmarks/thehuc_cmp.py <suffix> [n ...]
Reads data/preview/thehuc_v_<view><suffix>.png (thehuc_preview.py) and the cached Commons photos; writes data/preview/thehuc_cmp_<n><suffix>.png."""
import os, sys
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REFS = os.path.join(ROOT, "data", "raw", "landmarks", "refs", "thehuc")
PREV = os.path.join(ROOT, "data", "preview")
# n: (photo, view, crop box of the photo in 0..1 or None)
PAIRS = {
    1: ("On_Th_H_c_Bridge_25-12-2016.jpg", "sideclose", None),
    2: ("Ngoc_Son_Temple_on_Hoan_Kiem_Lake_9753135371_.jpg", "deck", None),
    3: ("C_ng_n_Ng_c_S_n.jpg", "gatefront", None),
    4: ("Huc_Bridge.jpg", "end", None),
    5: ("The_Huc_Bridge_2013.jpg", "whole", None),
    6: ("Musical_group_on_The_Huc_Bridge_in_Hanoi_20240123_1402_3331.jpg", "deckrail", None),
    7: ("Huc_Bridge_in_Hanoi_Vietnam_20240204_1301_5726.jpg", "gate", None),
    8: ("Sunbeam_Bridge_Hanoi_1_26721054549_.jpg", "shoredeck", None),
}
suf = sys.argv[1] if len(sys.argv) > 1 else ""
ns = [int(a) for a in sys.argv[2:]] or list(PAIRS)
for n in ns:
    ph, view, box = PAIRS[n]
    a = Image.open(os.path.join(REFS, ph)).convert("RGB")
    b = Image.open(os.path.join(PREV, "thehuc_v_%s%s.png" % (view, suf))).convert("RGB")
    h = 800
    a = a.resize((int(a.width * h / a.height), h), Image.LANCZOS)
    b = b.resize((int(b.width * h / b.height), h), Image.LANCZOS)
    S = Image.new("RGB", (a.width + b.width + 8, h), "white")
    S.paste(a, (0, 0))
    S.paste(b, (a.width + 8, 0))
    S.save(os.path.join(PREV, "thehuc_cmp_%d%s.png" % (n, suf)))
    print("wrote", n)
