"""Side-by-side check images: reference photo | Blender render for each iconic building (system Python + Pillow).

In:  data/raw/landmarks/refs/iconic/<Node>.jpg (fetch_iconic_refs.py), data/preview/landmark_<Node>.png (build_iconic.py)
Out: data/preview/landmark_<Node>_cmp.jpg + data/preview/landmark_sheet.jpg (all renders, 4 per row)
Run: python pipeline/landmarks/iconic_cmp.py
"""
import glob
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, 'data', 'raw', 'landmarks', 'refs', 'iconic')
PREV = os.path.join(ROOT, 'data', 'preview')
H = 420


def fit(im, h=H):
    return im.resize((max(1, int(im.width * h / im.height)), h))


def main():
    shots = sorted(p for p in glob.glob(os.path.join(PREV, 'landmark_*.png')))
    tiles = []
    for p in shots:
        node = os.path.basename(p)[len('landmark_'):-4]
        render = fit(Image.open(p).convert('RGB'))
        tiles.append(render)
        ref = os.path.join(REF, node + '.jpg')
        if not os.path.exists(ref):
            continue
        r = fit(Image.open(ref).convert('RGB'))
        out = Image.new('RGB', (r.width + render.width + 8, H), 'white')
        out.paste(r, (0, 0))
        out.paste(render, (r.width + 8, 0))
        out.save(os.path.join(PREV, 'landmark_%s_cmp.jpg' % node), quality=85)
    if tiles:
        tw = max(t.width for t in tiles)
        cols = 4
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * tw, rows * H), 'white')
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * tw, (i // cols) * H))
        sheet.save(os.path.join(PREV, 'landmark_sheet.jpg'), quality=80)
    print('cmp', len(tiles))


if __name__ == '__main__':
    main()
