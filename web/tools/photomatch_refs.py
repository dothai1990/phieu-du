"""Photo-match references: find geotagged Wikimedia Commons photos inside the game area, make a contact sheet, download the chosen ones.

  python web/tools/photomatch_refs.py search <workdir>          -> <workdir>/cands.json + sheet_*.jpg (numbered thumbnails)
  python web/tools/photomatch_refs.py fetch <workdir> <n,n,..>  -> data/raw/photo_refs/<file>.jpg + refs.json (licence, author, camera)

Only free licences are kept (CC0 / PD / CC BY / CC BY-SA). Camera lat/lon come from the Commons {{Location}} template (the camera spot)
and the heading from its 'heading:' field when the uploader set it. Scene x/z use the pipeline/geo.py contract (origin 21.0288,105.8525;
+X east, -Z north). Polite: one request at a time, generic User-Agent, results cached in <workdir>.
"""
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'data', 'raw', 'photo_refs')
UA = {'User-Agent': 'photo-match-research/1.0 (local game reference script)'}
API = 'https://commons.wikimedia.org/w/api.php?'
CENTRES = [(21.0288, 105.8525, 600), (21.0345, 105.8510, 450), (21.0245, 105.8560, 450), (21.0330, 105.8485, 350)]
SKIP = re.compile(r'night|đêm|dem |evening|sunset|interior|inside|museum|food|dish|pho\b|portrait|logo|map|plan|diagram|tet|firework'
                  r'|banner|statue detail|menu|\.svg|\.pdf|\.tif', re.I)
STREET = re.compile(r'street|phố|pho |hang|hàng|ta hien|tạ hiện|ma may|mã mây|dinh tien|đinh tiên|trang tien|tràng tiền|opera|nhà hát'
                    r'|lake|hồ|turtle|tháp rùa|thap rua|old quarter|alley|ngõ|ngo |road|view|roof', re.I)
FREE = re.compile(r'^(cc0|cc[- ]by(-sa)?[- ]\d|public domain|pd)', re.I)
A, E2 = 6378137.0, 6.69437999014e-3


def to_scene(lat, lon, lat0=21.0288, lon0=105.8525):
    phi = math.radians(lat0)
    s = 1 - E2 * math.sin(phi) ** 2
    mlat = math.radians(1) * A * (1 - E2) / s ** 1.5
    mlon = math.radians(1) * A * math.cos(phi) / s ** 0.5
    return round((lon - lon0) * mlon, 1), round(-(lat - lat0) * mlat, 1)


def fetch_bytes(url):
    for k in range(6):  # 429 = Commons asks us to slow down: wait and retry
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                data = r.read()
            time.sleep(1.5)
            return data
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == 5:
                raise
            time.sleep(int(e.headers.get('Retry-After') or 0) or 20 * (k + 1))


def api(params, cache=None):
    if cache and os.path.exists(cache):
        return json.load(open(cache, encoding='utf8'))
    url = API + urllib.parse.urlencode(dict(params, format='json'))
    data = json.loads(fetch_bytes(url))
    if cache:
        json.dump(data, open(cache, 'w', encoding='utf8'))
    return data


def strip_html(s):
    return re.sub(r'<[^>]+>', '', s or '').strip()


def get(url, path):
    if os.path.exists(path):
        return
    data = fetch_bytes(url)
    open(path + '.part', 'wb').write(data)
    os.replace(path + '.part', path)


def search(work):
    os.makedirs(work, exist_ok=True)
    titles = {}
    for i, (lat, lon, r) in enumerate(CENTRES):
        res = api({'action': 'query', 'list': 'geosearch', 'gscoord': f'{lat}|{lon}', 'gsradius': r, 'gslimit': 500, 'gsnamespace': 6,
                   'gsprimary': 'all'}, os.path.join(work, f'geo_{i}.json'))
        for g in res.get('query', {}).get('geosearch', []):
            if not SKIP.search(g['title']) and re.search(r'\.jpe?g$', g['title'], re.I):
                titles[g['title']] = (g['lat'], g['lon'])
    names = sorted(titles)
    cands = []
    for k in range(0, len(names), 40):
        chunk = names[k:k + 40]
        res = api({'action': 'query', 'titles': '|'.join(chunk), 'prop': 'imageinfo|revisions', 'rvprop': 'content', 'rvslots': 'main',
                   'iiprop': 'url|extmetadata|size', 'iiurlwidth': 320}, os.path.join(work, f'info_{k}.json'))
        for p in res.get('query', {}).get('pages', {}).values():
            ii = (p.get('imageinfo') or [{}])[0]
            md = ii.get('extmetadata', {})
            lic = strip_html(md.get('LicenseShortName', {}).get('value'))
            if not FREE.search(lic) or ii.get('width', 0) < 1000 or ii.get('width', 0) < ii.get('height', 1):
                continue
            text = ((p.get('revisions') or [{}])[0].get('slots', {}).get('main', {}).get('*', ''))
            loc = re.search(r'\{\{\s*(?:Location|Camera location)(?:\s+dec)?\s*\|([^}]*)\}\}', text, re.I)
            heading = None
            if loc:
                h = re.search(r'heading:\s*([A-Z]+|[-\d.]+)', loc.group(1))
                if h:
                    v = h.group(1)
                    comp = {'N': 0, 'NNE': 22.5, 'NE': 45, 'ENE': 67.5, 'E': 90, 'ESE': 112.5, 'SE': 135, 'SSE': 157.5, 'S': 180, 'SSW': 202.5,
                            'SW': 225, 'WSW': 247.5, 'W': 270, 'WNW': 292.5, 'NW': 315, 'NNW': 337.5}
                    heading = comp.get(v) if v.isalpha() else float(v)
            lat, lon = titles[p['title']]
            cands.append({'title': p['title'], 'lat': lat, 'lon': lon, 'heading': heading, 'licence': lic,
                          'author': strip_html(md.get('Artist', {}).get('value'))[:120], 'date': strip_html(md.get('DateTimeOriginal', {}).get('value'))[:20],
                          'thumb': ii.get('thumburl'), 'page': ii.get('descriptionurl'), 'w': ii.get('width'), 'h': ii.get('height')})
    cands.sort(key=lambda c: (c['heading'] is None, c['title']))
    for i, c in enumerate(cands):
        c['n'] = i
    json.dump(cands, open(os.path.join(work, 'cands.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(len(titles), 'geotagged jpgs,', len(cands), 'free landscape candidates,', sum(c['heading'] is not None for c in cands), 'with heading')
    # contact sheet only for photos with a heading whose title names a street / the lake (keeps the thumbnail downloads small)
    sheets(work, [c for c in cands if c['heading'] is not None and STREET.search(c['title'])])


def sheets(work, cands, per=48):
    from PIL import Image, ImageDraw
    tdir = os.path.join(work, 'thumbs')
    os.makedirs(tdir, exist_ok=True)
    for s in range(0, len(cands), per):
        sheet = Image.new('RGB', (8 * 200, 6 * 150), 'black')
        d = ImageDraw.Draw(sheet)
        for j, c in enumerate(cands[s:s + per]):
            path = os.path.join(tdir, f"{c['n']}.jpg")
            try:
                get(c['thumb'], path)
                im = Image.open(path).convert('RGB')
                im.thumbnail((198, 130))
                sheet.paste(im, ((j % 8) * 200, (j // 8) * 150))
            except Exception as e:  # noqa: BLE001 - a missing thumb only leaves a gap
                print('thumb fail', c['n'], e)
            d.text(((j % 8) * 200 + 2, (j // 8) * 150 + 132), f"{c['n']} h={c['heading']}", fill='yellow')
        sheet.save(os.path.join(work, f'sheet_{s // per}.jpg'), quality=85)
    print('sheets in', work)


def fetch(work, picks):
    cands = {c['n']: c for c in json.load(open(os.path.join(work, 'cands.json'), encoding='utf8'))}
    os.makedirs(OUT, exist_ok=True)
    refs = []
    for n in picks:
        c = cands[n]
        name = re.sub(r'[^A-Za-z0-9]+', '_', c['title'][5:].rsplit('.', 1)[0])[:70] + '.jpg'
        big = re.sub(r'/\d+px-', '/1280px-', c['thumb'])  # thumb bucket (320/330 px) -> 1280 px (Commons only serves listed sizes)
        get(big, os.path.join(OUT, name))
        x, z = to_scene(c['lat'], c['lon'])
        refs.append({'file': name, 'title': c['title'], 'author': c['author'], 'licence': c['licence'], 'url': c['page'], 'date': c['date'],
                     'lat': c['lat'], 'lon': c['lon'], 'heading_deg': c['heading'], 'scene_x': x, 'scene_z': z})
    path = os.path.join(OUT, 'refs.json')
    old = json.load(open(path, encoding='utf8')) if os.path.exists(path) else {}
    keep = {r['file']: r for r in old.get('refs', [])}  # keep hand-set camera fields
    for r in refs:
        r.update({k: v for k, v in keep.get(r['file'], {}).items() if k.startswith('cam_') or k in ('spot', 'note')})
    json.dump({'note': 'Photo-match references (local only). Camera = Commons {{Location}}; cam_* = matched game camera.', 'refs': refs},
              open(path, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('saved', len(refs), 'refs ->', path)


if __name__ == '__main__':
    if sys.argv[1] == 'search':
        search(sys.argv[2])
    elif sys.argv[1] == 'fetch':
        fetch(sys.argv[2], [int(v) for v in sys.argv[3].split(',')])
