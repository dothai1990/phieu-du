"""Photo-match pairs + image stats: real photo | game shot side by side, and simple numbers per region (sky / buildings / ground).

  python web/tools/photomatch_compose.py <rawdir> <outdir> [variant ...]
     reads data/raw/photo_refs/refs.json (refs with a 'cam_id'), game shots <rawdir>/<cam_id>_<q>_<variant>.png
     writes <outdir>/<cam_id>_<q>_<variant>.jpg (real | game), <outdir>/<cam_id>_<q>_ba.jpg when 2+ variants (real | first | last),
     and <outdir>/stats.json; prints one table line per image.

The game frame is centre-cropped to the photo's aspect (same vertical FOV), both scaled to 720 px high. Regions are horizontal bands,
per ref 'cam_split' = [sky_end, ground_start] as fractions of the height (default [0.3, 0.7]). Stats on 8-bit sRGB as displayed:
luma = Rec.709 mean, contrast = luma std, p2/p98, sat = mean HSV saturation, R/G and B/G = ratio of channel means.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
REFS = os.path.join(ROOT, 'data', 'raw', 'photo_refs')
H = 720


def crop_to(im, aspect):
    w, h = im.size
    if w / h > aspect:
        nw = int(round(h * aspect))
        return im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    nh = int(round(w / aspect))
    return im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))


def fit(im):
    return im.resize((int(round(im.size[0] * H / im.size[1])), H), Image.LANCZOS)


def stats(im, split):
    a = np.asarray(im.convert('RGB'), dtype=np.float32)
    h = a.shape[0]
    bands = {'all': a, 'sky': a[:int(h * split[0])], 'bldg': a[int(h * split[0]):int(h * split[1])], 'ground': a[int(h * split[1]):]}
    out = {}
    for k, b in bands.items():
        b = b.reshape(-1, 3)
        luma = b @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        mx, mn = b.max(1), b.min(1)
        sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
        m = b.mean(0)
        out[k] = {'luma': round(float(luma.mean()), 1), 'contrast': round(float(luma.std()), 1), 'p2': round(float(np.percentile(luma, 2)), 1),
                  'p98': round(float(np.percentile(luma, 98)), 1), 'sat': round(float(sat.mean()), 3),
                  'rg': round(float(m[0] / max(m[1], 1)), 3), 'bg': round(float(m[2] / max(m[1], 1)), 3)}
    return out


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 8 + 7 * len(text), 18), fill=(0, 0, 0))
    d.text((4, 3), text, fill=(255, 255, 0))
    return im


def side(images, labels):
    w = sum(i.size[0] for i in images) + 6 * (len(images) - 1)
    out = Image.new('RGB', (w, H), (20, 20, 20))
    x = 0
    for im, t in zip(images, labels):
        out.paste(label(im.copy(), t), (x, 0))
        x += im.size[0] + 6
    return out


def main(raw, outdir, variants):
    refs = [r for r in json.load(open(os.path.join(REFS, 'refs.json'), encoding='utf8'))['refs'] if r.get('cam_id')]
    os.makedirs(outdir, exist_ok=True)
    allstats = {}
    fmt = '{:<22} {:<6} | all L {:5.1f} C {:4.1f} S {:.3f} rg {:.3f} bg {:.3f} | sky L {:5.1f} | bldg L {:5.1f} C {:4.1f} S {:.3f} rg {:.3f} bg {:.3f}' \
          ' | grd L {:5.1f} S {:.3f} rg {:.3f}'
    for r in refs:
        photo = Image.open(os.path.join(REFS, r['file'])).convert('RGB')
        aspect = photo.size[0] / photo.size[1]
        photo = fit(photo)
        split = r.get('cam_split', [0.3, 0.7])
        s = stats(photo, split)
        allstats[r['cam_id'] + '_photo'] = s
        line = lambda name, s: print(fmt.format(name[:22], '', s['all']['luma'], s['all']['contrast'], s['all']['sat'], s['all']['rg'], s['all']['bg'],
                                                 s['sky']['luma'], s['bldg']['luma'], s['bldg']['contrast'], s['bldg']['sat'], s['bldg']['rg'],
                                                 s['bldg']['bg'], s['ground']['luma'], s['ground']['sat'], s['ground']['rg']))
        line(r['cam_id'] + ' PHOTO', s)
        for q in ('low', 'high', 'max'):
            got = []
            for v in variants:
                p = os.path.join(raw, f"{r['cam_id']}_{q}_{v}.png")
                if not os.path.exists(p):
                    continue
                g = fit(crop_to(Image.open(p).convert('RGB'), aspect))
                gs = stats(g, split)
                allstats[f"{r['cam_id']}_{q}_{v}"] = gs
                line(f"{r['cam_id']} {q} {v}", gs)
                side([photo, g], ['anh that', f'game {q} {v}']).save(os.path.join(outdir, f"{r['cam_id']}_{q}_{v}.jpg"), quality=88)
                got.append((v, g))
            if len(got) >= 2:
                side([photo, got[0][1], got[-1][1]], ['anh that', f'{q} truoc ({got[0][0]})', f'{q} sau ({got[-1][0]})']).save(
                    os.path.join(outdir, f"{r['cam_id']}_{q}_ba.jpg"), quality=88)
    json.dump(allstats, open(os.path.join(outdir, 'stats.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:] or ['cur'])
