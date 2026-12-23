"""Colour reference for the D31 grade: fetch a few Wikimedia Commons photos of Hoan Kiem / Hanoi streets (local only, not committed)
and print simple image statistics, so game shots can be compared with real daytime photos.

  python web/tools/grade_refs.py fetch            -> data/raw/grade_refs/*.jpg + refs.json (title, author, licence, url)
  python web/tools/grade_refs.py stats <png/jpg...> -> one line per image + mean: luma mean/p2/p98, saturation, R/G/B balance
  python web/tools/grade_refs.py refstats          -> stats of every photo in data/raw/grade_refs/

Stats are computed on the picture as shown (sRGB 8 bit), downscaled to 256 px wide; the top 30 % (mostly sky) is skipped for the
balance numbers so the comparison is about the city, not the sky.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'data', 'raw', 'grade_refs')
UA = {'User-Agent': 'grade-ref-fetch/1.0 (local research script)'}
QUERIES = ['Hoan Kiem Lake', 'Hoàn Kiếm lake daytime', 'Dinh Tien Hoang street Hanoi', 'Hanoi Old Quarter street', 'Hang Gai Hanoi']


def api(params):
    url = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(dict(params, format='json'))
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.load(r)


def strip_html(s):
    return re.sub(r'<[^>]+>', '', s or '').strip()


def fetch(per_query=3):
    os.makedirs(OUT, exist_ok=True)
    refs, seen = [], set()
    for q in QUERIES:
        res = api({'action': 'query', 'generator': 'search', 'gsrsearch': 'filetype:bitmap ' + q, 'gsrnamespace': 6, 'gsrlimit': 12,
                   'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size', 'iiurlwidth': 1280})
        pages = sorted((res.get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 0))
        got = 0
        for p in pages:
            ii = (p.get('imageinfo') or [{}])[0]
            md = ii.get('extmetadata') or {}
            title = p['title']
            lic = strip_html(md.get('LicenseShortName', {}).get('value'))
            if title in seen or not title.lower().endswith(('.jpg', '.jpeg')) or ii.get('width', 0) < 1200 or ii.get('width', 0) < ii.get('height', 1):
                continue
            if not re.search(r'CC|Public domain|PD', lic or '', re.I):
                continue
            name = re.sub(r'[^A-Za-z0-9._-]+', '_', title.split(':', 1)[1])[:80]
            dst = os.path.join(OUT, name)
            try:
                with urllib.request.urlopen(urllib.request.Request(ii['thumburl'], headers=UA), timeout=60) as r:
                    data = r.read()
                with open(dst + '.part', 'wb') as f:
                    f.write(data)
                os.replace(dst + '.part', dst)
            except Exception as e:  # noqa: BLE001 - skip one bad file, keep the rest
                print('skip', title, e)
                continue
            seen.add(title)
            refs.append({'file': name, 'title': title, 'author': strip_html(md.get('Artist', {}).get('value')), 'licence': lic,
                         'source': ii.get('descriptionurl'), 'query': q})
            got += 1
            if got >= per_query:
                break
    with open(os.path.join(OUT, 'refs.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'note': 'Colour reference only (D31 grade). Local, do not commit.', 'refs': refs}, f, ensure_ascii=False, indent=1)
    print(len(refs), 'photos ->', OUT)


def stats(path):
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert('RGB')
    im = im.resize((256, max(1, round(256 * im.height / im.width))))
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = a[int(a.shape[0] * 0.3):]  # skip the sky band
    luma = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    mx, mn = a.max(-1), a.min(-1)
    sat = np.where(mx > 1e-3, (mx - mn) / np.maximum(mx, 1e-3), 0)
    m = a.reshape(-1, 3).mean(0)
    return {'luma': float(luma.mean()), 'p2': float(np.percentile(luma, 2)), 'p98': float(np.percentile(luma, 98)),
            'sat': float(sat.mean()), 'r_g': float(m[0] / max(m[1], 1e-3)), 'b_g': float(m[2] / max(m[1], 1e-3))}


def print_stats(paths):
    rows = []
    for p in paths:
        s = stats(p)
        rows.append(s)
        print('%-60s luma %.3f p2 %.3f p98 %.3f sat %.3f R/G %.3f B/G %.3f' % (os.path.basename(p)[:60], s['luma'], s['p2'], s['p98'], s['sat'], s['r_g'], s['b_g']))
    if rows:
        k = rows[0].keys()
        avg = {x: sum(r[x] for r in rows) / len(rows) for x in k}
        print('%-60s luma %.3f p2 %.3f p98 %.3f sat %.3f R/G %.3f B/G %.3f' % ('MEAN (%d)' % len(rows), avg['luma'], avg['p2'], avg['p98'], avg['sat'], avg['r_g'], avg['b_g']))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'refstats'
    if cmd == 'fetch':
        fetch()
    elif cmd == 'stats':
        print_stats(sys.argv[2:])
    else:
        print_stats(sorted(os.path.join(OUT, f) for f in os.listdir(OUT) if f.lower().endswith(('.jpg', '.jpeg'))))
