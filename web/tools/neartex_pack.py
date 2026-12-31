"""Build web/assets/neartex/: photo-scanned close-range layers for paving, kerb, painted wood, road repairs and a weathering mask
(web/src/neartex.js). Sources: ambientCG.com, CC0 1.0, 1K-JPG sets (zips cached in data/raw/textures/wd_<id>.zip).
  alb_<N>.jpg  : vertical strip, one square per layer, albedo sRGB with the low frequencies divided out (the game keeps its own colour:
                 the shader uses albedo / layer mean)
  nr_<N>.jpg   : same layout, paving layers only: R,G = NormalGL x,y ; B = roughness
  mask_<N>.jpg : R = rain-leak streaks (hang from the top), G = peeled-paint / blotch shapes, B = dark spots (gum, oil, mould dots)
  meta.json    : layers (pavers across one texture, or metres per tile), mean linear albedo, sources
N = 1024 (Toi da) and 512 (Cao). Run: python web/tools/neartex_pack.py
"""
import io, json, os, sys, urllib.request, zipfile
import numpy as np
from PIL import Image, ImageFile, ImageFilter

ImageFile.MAXBLOCK = 2 ** 23                          # large 4:4:4 JPEGs overflow the default encoder buffer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CACHE = os.path.join(ROOT, 'data', 'raw', 'textures')
OUT = os.path.join(ROOT, 'web', 'assets', 'neartex')

# order = layer index used by neartex.js. pavers = paver columns in one texture (0 = no grid), metres = tile size when no grid.
LAYERS = [
    ('PavingStones112', 5, 0.0, 'concrete paving tiles, mossy joints (sidewalk 30/40 cm)'),
    ('PavingStones136', 4, 0.0, 'large square slabs (sidewalk 50 cm)'),
    ('PavingStones111', 8, 0.0, 'dark stone setts (lakeside)'),
    ('PavingStones092', 0, 0.0, 'red brick running bond (lakeside)'),
    ('Granite005A', 0, 0.9, 'granite kerb stone'),
    ('Planks023A', 0, 0.9, 'weathered wood grain (doors, shutters)'),
    ('Road015C', 0, 5.0, 'cracked, patched asphalt'),
]
NR_LAYERS = 4                                  # normals / roughness only for the paving
MASKS = [('Leaking012C', '_Roughness.jpg'), ('PaintedPlaster013', '_Color.jpg'), ('Leaking013C', '_Roughness.jpg')]


def fetch(aid):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'wd_{aid}.zip')
    if not os.path.exists(p):
        req = urllib.request.Request(f'https://ambientcg.com/get?file={aid}_1K-JPG.zip', headers={'User-Agent': 'texture-fetch'})
        data = urllib.request.urlopen(req, timeout=120).read()
        with open(p + '.part', 'wb') as f:
            f.write(data)
        os.replace(p + '.part', p)
    return zipfile.ZipFile(p)


def pick(z, suffix):
    n = [m for m in z.namelist() if m.endswith(suffix)]
    if not n:
        raise SystemExit(f'no {suffix} in {z.filename}')
    return Image.open(io.BytesIO(z.read(n[0]))).convert('RGB').resize((1024, 1024), Image.LANCZOS)


def to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def highpass(img, sigma):
    lin = to_lin(np.asarray(img, np.float32) / 255.0)
    mean = lin.reshape(-1, 3).mean(0)
    big = Image.fromarray((to_srgb(np.tile(lin, (3, 3, 1))) * 255).astype(np.uint8))
    blur = to_lin(np.asarray(big.filter(ImageFilter.GaussianBlur(sigma)), np.float32)[1024:2048, 1024:2048] / 255.0)
    out = lin / np.maximum(blur, 1e-3) * mean
    return (to_srgb(out) * 255 + 0.5).astype(np.uint8), mean


def joint_phase(rgb, n, axis):
    """Offset (pixels) of the joint lines of a regular grid with n pavers: the shift whose n lines are darkest."""
    lum = rgb.astype(np.float32).mean(2).mean(axis)          # axis 0 -> per column, 1 -> per row
    step = len(lum) / n
    score = [np.mean([lum[int(round(s + k * step)) % len(lum)] for k in range(n)]) for s in range(int(step))]
    return int(np.argmin(score))


def brick_rows(rgb):
    """Row count of a running-bond brick photo: strongest period of the light mortar lines in the row profile."""
    prof = rgb.astype(np.float32).mean(2).mean(1)
    f = np.abs(np.fft.rfft(prof - prof.mean()))
    lo, hi = 8, 40
    return int(lo + np.argmax(f[lo:hi]))


def peel_mask(rgb):
    """PaintedPlaster013 = orange paint flaking off grey render and brick: what is not saturated orange is the peeled share."""
    a = rgb.astype(np.float32) / 255.0
    sat = (a[..., 0] - a[..., 2]) / np.maximum(a[..., 0], 1e-3)
    m = np.clip((0.55 - sat) / 0.25, 0, 1)
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), np.float32) / 255.0


def streak_mask(rgb):
    """Leak sets store the wet trails in the roughness map: darker than the surface = trail."""
    g = rgb.astype(np.float32).mean(2)
    bg = np.percentile(g, 70)
    return np.clip((bg - g) / max(bg * 0.8, 1.0), 0, 1)


def main():
    os.makedirs(OUT, exist_ok=True)
    albs, nrs, meta = [], [], {'layers': [], 'source': 'ambientCG.com (CC0 1.0)', 'tool': 'web/tools/neartex_pack.py'}
    for i, (aid, pavers, metres, role) in enumerate(LAYERS):
        z = fetch(aid)
        col = pick(z, '_Color.jpg')
        alb, mean = highpass(col, 200 if aid.startswith('Road') else 128)
        nr = None
        if i < NR_LAYERS:
            nor = np.asarray(pick(z, '_NormalGL.jpg'), np.uint8)
            rough = np.asarray(pick(z, '_Roughness.jpg').convert('L'), np.uint8)
            nr = np.dstack([nor[..., 0], nor[..., 1], rough])
        entry = {'id': aid, 'role': role, 'url': f'https://ambientcg.com/view?id={aid}'}
        if aid == 'PavingStones092':
            entry['rows'] = brick_rows(alb)
        if pavers:                                              # roll the photo so that joint lines sit at uv = k / pavers
            sx, sy = joint_phase(alb, pavers, 0), joint_phase(alb, pavers, 1) if aid != 'PavingStones111' else 0
            alb = np.roll(alb, (-sy, -sx), (0, 1))
            if nr is not None:
                nr = np.roll(nr, (-sy, -sx), (0, 1))
            entry['pavers'] = pavers
        if metres:
            entry['metres'] = metres
        entry['mean'] = [round(float(x), 4) for x in mean]
        meta['layers'].append(entry)
        albs.append(Image.fromarray(alb))
        if nr is not None:
            nrs.append(Image.fromarray(nr))
        print(aid, 'mean', mean.round(3), {k: entry[k] for k in ('pavers', 'rows') if k in entry}, file=sys.stderr)
    ch = []
    for aid, suffix in MASKS:
        rgb = np.asarray(pick(fetch(aid), suffix), np.uint8)
        ch.append(peel_mask(rgb) if aid.startswith('PaintedPlaster') else streak_mask(rgb))
        print(aid, 'mask mean', round(float(ch[-1].mean()), 3), file=sys.stderr)
    mask = Image.fromarray((np.dstack(ch) * 255 + 0.5).astype(np.uint8))
    meta['masks'] = [{'id': a, 'url': f'https://ambientcg.com/view?id={a}'} for a, _ in MASKS]
    for size in (1024, 512):
        for name, imgs, q in (('alb', albs, 82), ('nr', nrs, 86)):
            strip = Image.new('RGB', (size, size * len(imgs)))
            for i, im in enumerate(imgs):
                strip.paste(im.resize((size, size), Image.LANCZOS), (0, i * size))
            strip.save(os.path.join(OUT, f'{name}_{size}.jpg'), quality=q, optimize=True)
        mask.resize((size, size), Image.LANCZOS).save(os.path.join(OUT, f'mask_{size}.jpg'), quality=90, optimize=True, subsampling=0)
    with open(os.path.join(OUT, 'meta.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(meta, f, indent=1)
        f.write('\n')
    tot = sum(os.path.getsize(os.path.join(OUT, x)) for x in os.listdir(OUT))
    print(f'wrote {OUT} ({tot / 1e6:.2f} MB)')


if __name__ == '__main__':
    main()
