"""Region-generic landmark inventory (a makeregion step): OSM (+ optional Wikidata fame) -> priority 1-3 list + footprints.

Run: python pipeline/landmarks/inventory.py --region <id> [--wikidata]
In:  pipeline/regions/<id>.json, every OSM snapshot dir (<layer>.json) and tile file (<tile>.json.gz, layers{}) of the region.
Out: data/raw/landmarks/<id>/inventory.json  (node, name, osm ids, wikidata, lat/lon, scene x/z, radius, priority, score, why)
     data/raw/landmarks/<id>/footprints.json (Blender x east / y north rings + Simple-3D-Buildings parts with their tags)
     data/raw/landmarks/<id>/wikidata.json   (cache of sitelink counts, only with --wikidata)
Lots (2026-12-29): a landmark also absorbs (drops from the tiles) every other OSM building way whose centroid lies inside its footprint, or inside a
`LOTS` area of that landmark (e.g. the Music Garden south of the Opera), or that has >= OVERLAP_DROP of its own area inside the footprint. The ids go into
the item's `osm`; the lot area rings go to footprints.json `lot` (pipeline/check_lm_overlap.py checks footprint + lot against the tile buildings).
Priority: score >= 8 -> 1, >= 5 -> 2, >= 3 -> 3 (P1 capped at MAX_P1 by score). Hand-curated lists (CURATED, e.g. ha-noi ->
iconic_inventory.ITEMS) override node names and priorities for their OSM ids. No region-specific rule anywhere else.
"""
import argparse
import glob
import gzip
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from pipeline import geo  # noqa: E402

CURATED = {'ha-noi': 'iconic_inventory'}        # module with ITEMS (node, osm, p) for hand-modelled buildings
MAX_P1 = 15
OVERLAP_DROP = 0.4      # a building way with this share of its area inside a landmark footprint belongs to the landmark (duplicate / courtyard wing)
# curated landmark node -> OSM area ways (green / landuse / building outline) that belong to its grounds: buildings inside are dropped with it
LOTS = {'ha-noi': {'NhaHatLon': ['w1234036437']}}      # Music Garden = the Opera's southern grounds (6 tiny garden ways, bogus 14-17 m heights stuck out of the lawn)
WORSHIP = {'cathedral', 'church', 'chapel', 'temple', 'mosque', 'shrine', 'synagogue', 'pagoda', 'monastery'}
CIVIC = {'government', 'civic', 'public', 'palace', 'castle', 'train_station', 'museum', 'townhall', 'courthouse', 'university'}
AMEN = {'theatre', 'townhall', 'post_office', 'courthouse', 'library', 'bank', 'place_of_worship', 'arts_centre', 'university', 'cinema'}
TOUR = {'attraction', 'museum', 'gallery', 'viewpoint'}
UA = {'User-Agent': 'landmark-inventory/1.0 (research; low volume)'}


def num(v):
    try:
        return float(re.findall(r'[\d.]+', str(v))[0])
    except (IndexError, ValueError):
        return None


def score(t, area, links):
    s, why = 0, []
    def add(k, w):
        nonlocal s
        s += k
        why.append(w)
    if t.get('wikidata'):
        add(3, 'wikidata')
    if t.get('wikipedia'):
        add(1, 'wikipedia')
    if t.get('historic') and t['historic'] not in ('no',):
        add(2, 'historic=' + t['historic'])
    if t.get('heritage'):
        add(2, 'heritage')
    if t.get('tourism') in TOUR:
        add(2, 'tourism=' + t['tourism'])
    b = t.get('building', '')
    if b in WORSHIP or b in CIVIC:
        add(2, 'building=' + b)
    if t.get('amenity') in AMEN:
        add(1, 'amenity=' + t['amenity'])
    h, lv = num(t.get('height')), num(t.get('building:levels'))
    if (h or 0) >= 50 or (lv or 0) >= 15:
        add(2, 'tall')
    if area >= 1500:
        add(1, 'large')
    if t.get('name'):
        add(1, 'name')
    if links >= 30:
        add(5, 'sitelinks>=30')
    elif links >= 10:
        add(2, 'sitelinks>=10')
    return s, why


def node_name(name, oid, used):
    s = unicodedata.normalize('NFKD', (name or '').replace('đ', 'd').replace('Đ', 'D'))
    s = ''.join(c for c in s if c.isascii() and (c.isalnum() or c == ' '))
    s = ''.join(w[:1].upper() + w[1:] for w in s.split())[:28] or 'LM'
    if s[0].isdigit():
        s = 'LM' + s
    base, k = s, 2
    while s in used:
        s, k = base + str(k), k + 1
    used.add(s)
    return s


def load_elements(rc_dir_files):
    els = {}
    for path in rc_dir_files:
        if path.endswith('.json.gz'):
            layers = json.load(gzip.open(path, 'rt', encoding='utf-8')).get('layers', {})
            docs = [layers.get('buildings', {}), layers.get('landmarks', {}), layers.get('green', {})]
        else:
            docs = [json.load(open(path, encoding='utf-8'))]
        for d in docs:
            for e in d.get('elements', []):
                k = e['type'][0] + str(e['id'])
                if k not in els or 'geometry' in e or 'members' in e:
                    els[k] = e
    return els


def overlap_m2(a, b, step=0.75):
    """Area (m2) shared by two polygons (x, y metre rings), sampled on a step grid."""
    x0, x1 = max(min(p[0] for p in a), min(p[0] for p in b)), min(max(p[0] for p in a), max(p[0] for p in b))
    y0, y1 = max(min(p[1] for p in a), min(p[1] for p in b)), min(max(p[1] for p in a), max(p[1] for p in b))
    n, y = 0, y0 + step / 2
    while y < y1:
        x = x0 + step / 2
        while x < x1:
            n += inside((x, y), a) and inside((x, y), b)      # inside() only needs consistent axis order
            x += step
        y += step
    return n * step * step


def rings_of(e):
    from iconic_inventory import _rings
    return _rings(e)


def inside(pt, ring):
    y, x = pt
    c = False
    for i in range(len(ring)):
        y1, x1 = ring[i]
        y2, x2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def area_m2(ring, G):
    p = [G.to_blender(*q)[:2] for q in ring]
    return abs(sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p)))) / 2


def wikidata_links(qids, cache_path):
    cache = json.load(open(cache_path, encoding='utf-8')) if os.path.exists(cache_path) else {}
    todo = sorted(q for q in qids if q not in cache)
    for i in range(0, len(todo), 50):
        q = urllib.parse.urlencode(dict(action='wbgetentities', ids='|'.join(todo[i:i + 50]), props='sitelinks', format='json'))
        for a in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request('https://www.wikidata.org/w/api.php?' + q, headers=UA), timeout=40) as r:
                    ents = json.loads(r.read()).get('entities', {})
                break
            except Exception:
                time.sleep(15 * (a + 1))
        else:
            ents = {}
        for k, v in ents.items():
            cache[k] = len(v.get('sitelinks', {}))
        time.sleep(1.5)
    with open(cache_path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(cache, f, indent=0, sort_keys=True)
    os.replace(cache_path + '.tmp', cache_path)
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--region', default='ha-noi')
    ap.add_argument('--wikidata', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(ROOT, 'pipeline', 'regions', a.region + '.json'), encoding='utf-8'))
    G = geo.Region(cfg['origin'])
    osm_root = os.path.join(ROOT, 'data', 'raw', 'osm', a.region)
    files = sorted(glob.glob(os.path.join(osm_root, '*', 'buildings.json')) + glob.glob(os.path.join(osm_root, '*', 'landmarks.json'))
                   + glob.glob(os.path.join(osm_root, '*', 'green.json'))
                   + glob.glob(os.path.join(osm_root, cfg.get('osm', {}).get('tilesDir', 'tiles'), '*.json.gz')))
    els = load_elements(files)
    bbs = [ar['bbox'] for ar in cfg.get('areas', []) if 'bbox' in ar]
    out_dir = os.path.join(ROOT, 'data', 'raw', 'landmarks', a.region)
    os.makedirs(out_dir, exist_ok=True)
    links = wikidata_links({e['tags']['wikidata'] for e in els.values() if e.get('tags', {}).get('wikidata')},
                           os.path.join(out_dir, 'wikidata.json')) if a.wikidata else {}
    cur = {}
    if a.region in CURATED:
        for it in __import__(CURATED[a.region]).ITEMS:
            for k in it['osm'] + ([it['site']] if it.get('site') else []):
                cur[k] = it
            # `site` (e.g. Metropole landuse area) -> every building way inside it, same rule as iconic_inventory.main();
            # without this zone.py kept the hotel block w37933426 (21 m tile box swallowing the hand model, 2026-12-29)
            if it.get('site') in els and rings_of(els[it['site']]):
                site = rings_of(els[it['site']])[0]
                for k, e in els.items():
                    g = e.get('geometry')
                    if k[0] == 'w' and g and e.get('tags', {}).get('building') and not e['tags'].get('building:part') and \
                            inside((sum(q['lat'] for q in g) / len(g), sum(q['lon'] for q in g) / len(g)), site):
                        cur.setdefault(k, it)
    parts = [(k, e) for k, e in els.items() if e.get('tags', {}).get('building:part') and e.get('geometry')]
    cand, used = [], set()
    for k, e in sorted(els.items()):
        t = e.get('tags', {})
        if t.get('building:part') or not (t.get('building') or t.get('historic') or t.get('tourism') or k in cur):
            continue
        rings = rings_of(e) if k[0] != 'n' else [[(e['lat'], e['lon'])]]
        pts = [p for r in rings for p in r]
        if not pts:
            continue
        lat, lon = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        if bbs and not any(b['south'] <= lat <= b['north'] and b['west'] <= lon <= b['east'] for b in bbs):
            continue
        ar = area_m2(rings[0], G) if k[0] != 'n' and len(rings[0]) > 2 else 0
        s, why = score(t, ar, links.get(t.get('wikidata'), 0))
        it = cur.get(k)
        if it is None and (s < 3 or not t.get('building')):
            continue
        x, _, z = G.to_scene(lat, lon)
        if not it and any((x - cx) ** 2 + (-z - cy) ** 2 < r * r for _, cx, cy, r in cfg.get('landmarks', {}).get('cut', [])):
            continue                         # already drawn by a hand model listed in the region's landmarks.cut
        rad = max(((G.to_scene(*p)[0] - x) ** 2 + (G.to_scene(*p)[2] - z) ** 2) ** 0.5 for p in pts)
        prt = [(pk, pe) for pk, pe in parts if len(rings[0]) > 2 and inside(
            (sum(q['lat'] for q in pe['geometry']) / len(pe['geometry']), sum(q['lon'] for q in pe['geometry']) / len(pe['geometry'])), rings[0])]
        cand.append(dict(k=k, e=e, t=t, rings=rings, parts=prt, s=s, why=why, lat=lat, lon=lon, x=x, z=z, r=rad, cur=it))
    # curated site area first, so its centre/radius/rings stay the item's (places camera, procedural)
    cand.sort(key=lambda c: (-(100 if c['cur'] else c['s']), not (c['cur'] and c['k'] == c['cur'].get('site')), c['k']))
    # lots: other building ways inside a landmark footprint / its LOTS area / mostly overlapping it
    blds = []
    for k, e in els.items():
        g = e.get('geometry')
        if k[0] == 'w' and g and e.get('tags', {}).get('building') and not e['tags'].get('building:part') and len(g) > 3:
            ring = [tuple(G.to_blender(q['lat'], q['lon'])[:2]) for q in g]
            xs, ys = [q[0] for q in ring], [q[1] for q in ring]
            blds.append((k, ring, (min(xs), min(ys), max(xs), max(ys)), (sum(xs) / len(xs), sum(ys) / len(ys))))
    cand_keys = {c['k'] for c in cand}

    def lot_rings(c):
        out = []
        for lk in LOTS.get(a.region, {}).get(c['cur']['node'] if c['cur'] else '', []):
            if lk in els and rings_of(els[lk]):
                out.append([tuple(G.to_blender(*q)[:2]) for q in rings_of(els[lk])[0]])
        return out

    def absorb(c):
        main = [tuple(G.to_blender(*q)[:2]) for q in c['rings'][0]] if len(c['rings'][0]) > 2 else []
        lots = lot_rings(c)
        got = []
        for k, ring, bb, ctr in blds:
            if k in cand_keys or k in cur:
                continue
            hit = False
            for lr in lots + ([main] if main else []):
                x0, y0 = min(q[0] for q in lr), min(q[1] for q in lr)
                x1, y1 = max(q[0] for q in lr), max(q[1] for q in lr)
                if bb[2] < x0 or bb[0] > x1 or bb[3] < y0 or bb[1] > y1:
                    continue
                if inside(ctr, lr):
                    hit = True
                elif lr is main:
                    ar = abs(sum(ring[i][0] * ring[i - 1][1] - ring[i - 1][0] * ring[i][1] for i in range(len(ring)))) / 2
                    hit = ar > 1 and overlap_m2(ring, lr) >= OVERLAP_DROP * ar
                if hit:
                    break
            if hit:
                got.append(k)
        return got, lots

    items, foot, n1 = [], {}, 0
    for c in cand:
        it = c['cur']
        if it:
            p, node = it['p'], it['node']
            if node in used:                # several OSM ids of one curated building (Metropole site): merge
                continue
            used.add(node)
        else:
            p = 1 if c['s'] >= 8 else 2 if c['s'] >= 5 else 3
            if p == 1:
                n1 += 1
                if n1 > MAX_P1:
                    p = 2
            node = node_name(c['t'].get('name:en') or c['t'].get('name'), c['k'], used)
        ids = [k for k, v in cur.items() if v is it] if it else [c['k']]
        extra, lots = absorb(c)
        ids += [k for k in extra if k not in ids]
        items.append(dict(node=node, name=c['t'].get('name', ''), osm=sorted(ids), wikidata=c['t'].get('wikidata'), lat=round(c['lat'], 6),
                          lon=round(c['lon'], 6), x=round(c['x'], 1), z=round(c['z'], 1), radius=round(c['r'], 1), priority=p,
                          score=c['s'], why=('curated: ' + it['why']) if it else ', '.join(c['why']), curated=bool(it),
                          parts=len(c['parts'])))
        foot[node] = dict(osm=sorted(ids), tags={t: v for t, v in c['t'].items() if t.startswith(('building', 'height', 'min_height', 'roof', 'start_date', 'historic', 'amenity'))},
                          rings=[[list(map(lambda v: round(v, 3), G.to_blender(*q)[:2])) for q in r] for r in c['rings'] if len(r) > 2],
                          lot=[[[round(v, 3) for v in q] for q in r] for r in lots], absorbed=sorted(extra),
                          parts=[dict(osm=pk, tags=pe['tags'], ring=[list(map(lambda v: round(v, 3), G.to_blender(q['lat'], q['lon'])[:2]))
                                                                     for q in pe['geometry']]) for pk, pe in c['parts']])
    items.sort(key=lambda i: (i['priority'], -i['score'], i['node']))
    doc = dict(region=a.region, style=cfg.get('style'), coords='x east, z south (scene metres)', sources=[os.path.relpath(f, ROOT) for f in files],
               counts={str(p): sum(1 for i in items if i['priority'] == p) for p in (1, 2, 3)}, items=items)
    for name, obj in (('inventory.json', doc), ('footprints.json', foot)):
        path = os.path.join(out_dir, name)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(path + '.tmp', path)
    print('inventory', a.region, doc['counts'], 'parts', sum(i['parts'] for i in items))


if __name__ == '__main__':
    main()
