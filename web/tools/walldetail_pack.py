"""Build web/assets/walldetail/: close-range PBR detail for walls + ground (walldetail.js).

Downloads ambientCG (CC0) 1K-JPG sets, keeps Color / NormalGL / Roughness, and packs them as vertical strips
(one layer per square, layer order = LAYERS):
  alb_<N>.jpg : albedo, high-passed (low-frequency blotches removed so the tile does not show as a repeat), sRGB
  nr_<N>.jpg  : R,G = NormalGL x,y ; B = roughness (linear)
  meta.json   : layer ids, metres per tile, mean linear albedo per layer, sources
N = 1024 (Toi da) and 512 (Cao). Cache of the zips: data/raw/textures/wd_<id>.zip (re-run reuses it).
Run: python web/tools/walldetail_pack.py
"""
import io, json, os, sys, urllib.request, zipfile
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CACHE = os.path.join(ROOT, 'data', 'raw', 'textures')
OUT = os.path.join(ROOT, 'web', 'assets', 'walldetail')
# (ambientCG id, metres per tile, role) -- order is the layer index used by walldetail.js
LAYERS = [
    ('Plaster003', 1.6, 'plaster / render'),
    ('PaintedPlaster017', 1.6, 'painted plaster, peeling'),
    ('Bricks097', 1.6, 'old brick under plaster'),
    ('Concrete034', 2.0, 'concrete (walls, pavers)'),
    ('Tiles036', 1.2, 'glazed wall tile cladding'),
    ('Asphalt031', 2.5, 'asphalt'),
]


def fetch(aid):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'wd_{aid}.zip')
    if not os.path.exists(p):
        req = urllib.request.Request(f'https://ambientcg.com/get?file={aid}_1K-JPG.zip', headers={'User-Agent': 'texture-fetch'})
        data = urllib.request.urlopen(req, timeout=120).read()
        with open(p + '.part', 'wb') as f:
            f.write(data)
        os.replace(p + '.part', p)
    z = zipfile.ZipFile(p)

    def pick(suffix):
        n = [m for m in z.namelist() if m.endswith(suffix)]
        if not n:
            raise SystemExit(f'{aid}: no {suffix} in zip')
        return Image.open(io.BytesIO(z.read(n[0]))).convert('RGB').resize((1024, 1024), Image.LANCZOS)
    return pick('_Color.jpg'), pick('_NormalGL.jpg'), pick('_Roughness.jpg')


def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def highpass(img):
    """Divide out the low frequencies (blur of a 3x3 wrapped copy, sigma = 1/8 tile) so one tile has no big light/dark patch."""
    lin = to_lin(np.asarray(img, np.float32) / 255.0)
    mean = lin.reshape(-1, 3).mean(0)
    big = Image.fromarray((to_srgb(np.tile(lin, (3, 3, 1))) * 255).astype(np.uint8))
    blur = to_lin(np.asarray(big.filter(ImageFilter.GaussianBlur(128)), np.float32)[1024:2048, 1024:2048] / 255.0)
    out = lin / np.maximum(blur, 1e-3) * mean
    return Image.fromarray((to_srgb(out) * 255 + 0.5).astype(np.uint8)), mean


def main():
    os.makedirs(OUT, exist_ok=True)
    albs, nrs, meta = [], [], {'layers': [], 'source': 'ambientCG.com (CC0 1.0)', 'tool': 'web/tools/walldetail_pack.py'}
    for aid, metres, role in LAYERS:
        col, nor, rough = fetch(aid)
        hp, mean = highpass(col)
        albs.append(hp)
        n = np.asarray(nor, np.uint8)
        r = np.asarray(rough.convert('L'), np.uint8)
        nrs.append(Image.fromarray(np.dstack([n[..., 0], n[..., 1], r])))
        meta['layers'].append({'id': aid, 'metres': metres, 'role': role, 'mean': [round(float(x), 4) for x in mean],
                               'url': f'https://ambientcg.com/view?id={aid}'})
        print(aid, 'mean', mean.round(3), file=sys.stderr)
    for size in (1024, 512):
        for name, imgs in (('alb', albs), ('nr', nrs)):
            strip = Image.new('RGB', (size, size * len(imgs)))
            for i, im in enumerate(imgs):
                strip.paste(im.resize((size, size), Image.LANCZOS), (0, i * size))
            strip.save(os.path.join(OUT, f'{name}_{size}.jpg'), quality=88 if name == 'nr' else 85, optimize=True)
    with open(os.path.join(OUT, 'meta.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(meta, f, indent=1)
        f.write('\n')
    tot = sum(os.path.getsize(os.path.join(OUT, x)) for x in os.listdir(OUT))
    print(f'wrote {OUT} ({tot / 1e6:.2f} MB)')


if __name__ == '__main__':
    main()
