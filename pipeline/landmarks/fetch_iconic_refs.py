"""Download one free-licence reference photo per iconic building (Wikimedia Commons).

Wikidata P18 image when the item has a wikidata id, else a Commons file search.
Out: data/raw/landmarks/refs/iconic/<node>.jpg + refs.json (file page, author, licence).
Cached: a node with a jpg is skipped. Polite: generic UA, 1.5 s between calls, 429 -> back off.
Run: python pipeline/landmarks/fetch_iconic_refs.py
"""
import json
import os
import sys
import re
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'data/raw/landmarks/refs/iconic')
UA = {'User-Agent': 'landmark-ref-fetch/1.0 (research; low volume)'}
FREE = ('cc0', 'cc by', 'cc-by', 'public domain', 'pd', 'cc by-sa', 'cc-by-sa', 'attribution')
# Commons search terms for every P1 node (also used when P18 is missing / not free)
QUERY = {
    'NhaHatLon': 'Hanoi Opera House facade',
    'NhaThoLon': 'St. Joseph Cathedral Hanoi facade',
    'BuuDienHN': 'Hanoi Post Office Dinh Tien Hoang',
    'TrangTienPlaza': 'Trang Tien Plaza Hanoi',
    'UBNDHaNoi': 'Hanoi People\'s Committee building Dinh Tien Hoang',
    'NganHangNN': 'State Bank of Vietnam Ly Thai To Hanoi',
    'BacBoPhu': 'Bac Bo Phu Hanoi Government Guesthouse',
    'Metropole': 'Sofitel Legend Metropole Hanoi',
    'ThapHoaPhong': 'Hoa Phong Tower Hanoi',
    'DenBaKieu': 'Den Ba Kieu Hanoi',
    'ToaAnToiCao': 'Supreme People\'s Court Hanoi building',
    'BuuDienLeThach': 'Le Thach street Hanoi post office building',
    # round 3 (OSM point nodes, no footprint): pass the node names on the command line
    'LyThaiToStatue': 'Ly Thai To statue Hanoi',
    'LeThaiToMonument': 'Le Thai To statue Hanoi Hoan Kiem',
    'Nha48HangNgang': '48 Hang Ngang Hanoi',
    'ChuaLyTrieu': 'Ly Trieu Quoc Su pagoda Hanoi',
}
TALL = {'LyThaiToStatue', 'LeThaiToMonument'}   # statues: portrait photos are fine


def get(url, binary=False):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                data = r.read()
            time.sleep(1.5)
            return data if binary else json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(20 * (i + 1))
                continue
            raise
        except Exception:
            time.sleep(5 * (i + 1))
    raise RuntimeError('failed ' + url)


def info(title):
    q = urllib.parse.urlencode(dict(action='query', titles=title, prop='imageinfo', iiprop='url|extmetadata|size',
                                    iiurlwidth=900, format='json'))
    pages = get('https://commons.wikimedia.org/w/api.php?' + q)['query']['pages']
    p = next(iter(pages.values()))
    ii = (p.get('imageinfo') or [None])[0]
    if not ii:
        return None
    md = ii.get('extmetadata', {})
    lic = md.get('LicenseShortName', {}).get('value', '')
    art = re.sub('<[^>]+>', '', md.get('Artist', {}).get('value', '')).strip()
    return dict(title=title, page=ii.get('descriptionurl'), thumb=ii.get('thumburl'), licence=lic, author=art,
                free=any(f in lic.lower() for f in FREE), w=ii.get('width'), h=ii.get('height'))


def candidates(node, qid):
    if qid:
        try:
            ent = get('https://www.wikidata.org/wiki/Special:EntityData/%s.json' % qid)['entities'][qid]
            for c in ent.get('claims', {}).get('P18', []):
                yield 'File:' + c['mainsnak']['datavalue']['value']
        except Exception:
            pass
    q = urllib.parse.urlencode(dict(action='query', list='search', srsearch=QUERY.get(node, node),
                                    srnamespace=6, srlimit=6, format='json'))
    for s in get('https://commons.wikimedia.org/w/api.php?' + q).get('query', {}).get('search', []):
        yield s['title']


def main():
    os.makedirs(OUT, exist_ok=True)
    inv = json.load(open(os.path.join(ROOT, 'data/raw/landmarks/inventory.json'), encoding='utf-8'))
    rp = os.path.join(OUT, 'refs.json')
    refs = json.load(open(rp, encoding='utf-8')) if os.path.exists(rp) else {}
    want = set(sys.argv[1:])                       # node names given -> fetch those (any priority)
    for it in inv['items']:
        node = it['node']
        if (node not in want if want else it['priority'] != 1) or os.path.exists(os.path.join(OUT, node + '.jpg')):
            continue
        for t in candidates(node, it.get('wikidata')):
            try:
                m = info(t)
            except Exception as e:
                print('info fail', t, e)
                continue
            if m and m['free'] and m['thumb'] and ((m['w'] or 0) >= (m['h'] or 0) * 0.6 or node in TALL):
                data = get(m['thumb'], binary=True)
                tmp = os.path.join(OUT, node + '.jpg.tmp')
                open(tmp, 'wb').write(data)
                os.replace(tmp, os.path.join(OUT, node + '.jpg'))
                refs[node] = m
                print('OK', node, m['title'], m['licence'])
                break
        else:
            print('NONE', node)
        json.dump(refs, open(rp + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.replace(rp + '.tmp', rp)


if __name__ == '__main__':
    main()
