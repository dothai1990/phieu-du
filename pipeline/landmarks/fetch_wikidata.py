"""Era + style of inventory buildings from Wikidata (P571 inception, P149 architectural style) -> wikidata.json.

Run: python pipeline/landmarks/fetch_wikidata.py [region]   (default ha-noi; plain python, no Blender)
In:  data/raw/landmarks/<region>/inventory.json (items with a 'wikidata' QID)
Out: data/raw/landmarks/<region>/wikidata_era.json {QID: {year, styles: [labels], label}} — read by procedural.family_of.
Polite: one wbgetentities call per 50 ids + one for style labels, generic User-Agent, cached (rerun = no network).
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
API = 'https://www.wikidata.org/w/api.php'
UA = {'User-Agent': 'landmark-ref-fetch/1.0'}


def get(params):
    url = API + '?' + urllib.parse.urlencode(dict(params, format='json'))
    for wait in (0, 5, 20):
        time.sleep(wait or 1)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    raise RuntimeError('wikidata 429 three times')


def main(region='ha-noi'):
    base = os.path.join(ROOT, 'data', 'raw', 'landmarks', region)
    out_p = os.path.join(base, 'wikidata_era.json')
    cache = json.load(open(out_p, encoding='utf-8')) if os.path.exists(out_p) else {}
    inv = json.load(open(os.path.join(base, 'inventory.json'), encoding='utf-8'))
    ids = sorted({it['wikidata'] for it in inv['items'] if it.get('wikidata')} - set(cache))
    styles = {}
    for i in range(0, len(ids), 50):
        ents = get(dict(action='wbgetentities', ids='|'.join(ids[i:i + 50]), props='claims|labels', languages='vi|en'))['entities']
        for q, e in ents.items():
            cl = e.get('claims', {})
            year = None
            for c in cl.get('P571', []):
                t = c['mainsnak'].get('datavalue', {}).get('value', {}).get('time', '')
                m = re.match(r'[+-](\d{4})', t)
                if m:
                    year = int(m.group(1))
                    break
            st = [c['mainsnak'].get('datavalue', {}).get('value', {}).get('id') for c in cl.get('P149', [])]
            st = [s for s in st if s]
            styles.update({s: None for s in st})
            lab = e.get('labels', {})
            cache[q] = dict(year=year, styles=st, label=(lab.get('vi') or lab.get('en') or {}).get('value'))
    need = [s for s in styles if s]
    if need:
        ents = get(dict(action='wbgetentities', ids='|'.join(need[:50]), props='labels', languages='en'))['entities']
        names = {q: e.get('labels', {}).get('en', {}).get('value', q) for q, e in ents.items()}
        for q in cache.values():
            q['styles'] = [names.get(s, s) for s in q.get('styles', [])]
    tmp = out_p + '.tmp'
    json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, out_p)
    print('wikidata', len(cache), 'items ->', out_p)
    for q, v in cache.items():
        print(q, v['year'], v['styles'])


if __name__ == '__main__':
    main(*(sys.argv[1:2] or []))
