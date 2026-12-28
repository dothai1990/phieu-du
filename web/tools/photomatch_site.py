"""Photo-match camera check: for every view in views.json, list the nearest OSM roads (name, distance, compass bearing of the road axis),
whether the camera point falls inside an OSM building, and the compass bearing from the camera to named landmarks within 200 m.

  python web/tools/photomatch_site.py [views.json]      (default web/_shots/photomatch/views.json)

Scene coords: +X east, -Z north (pipeline/geo.py). Game yaw = 360 - compass heading.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from photomatch_refs import to_scene  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OSM = os.path.join(ROOT, 'data', 'raw', 'osm', 'ha-noi', 'base_20261217')


def load(name):
    return json.load(open(os.path.join(OSM, name), encoding='utf8'))['elements']


def pts(el):
    return [to_scene(p['lat'], p['lon']) for p in el.get('geometry', []) if p]


def seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz or 1e-9
    t = max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L2))
    qx, qz = ax + t * dx, az + t * dz
    return math.hypot(px - qx, pz - qz), (qx, qz), (math.degrees(math.atan2(dx, -dz)) % 180)


def inside(p, poly):
    x, z = p; c = False
    for i in range(len(poly)):
        (x1, z1), (x2, z2) = poly[i], poly[i - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-12) + x1:
            c = not c
    return c


def main(vpath):
    views = json.load(open(vpath, encoding='utf8'))
    roads = [(e.get('tags', {}), pts(e)) for e in load('highways.json') if e.get('type') == 'way']
    blds = [(e.get('tags', {}), pts(e)) for e in load('buildings.json') if e.get('type') == 'way']
    lms = [(e.get('tags', {}), pts(e)) for e in load('landmarks.json') if e.get('type') == 'way' and e.get('tags', {}).get('name')]
    for v in views:
        p = (v['x'], v['z'])
        print(f"== {v['id']} at {p} yaw {v['yaw']} (compass {(360 - v['yaw']) % 360:.0f})")
        near = []
        for t, g in roads:
            for a, b in zip(g, g[1:]):
                d, q, br = seg_dist(p, a, b)
                if d < 35:
                    near.append((d, t.get('name', '-'), t.get('highway'), br, q))
        seen = set()
        for d, n, h, br, q in sorted(near):
            if (n, h) in seen:
                continue
            seen.add((n, h))
            print(f"   road {n} ({h}) {d:.1f} m, axis {br:.0f}/{br + 180:.0f} deg, nearest pt {q[0]:.1f},{q[1]:.1f}")
        for t, g in blds:
            if len(g) > 2 and inside(p, g):
                print(f"   INSIDE building {t.get('name', '')} levels {t.get('building:levels')} height {t.get('height')}")
        for t, g in lms:
            if not g:
                continue
            cx, cz = sum(x for x, _ in g) / len(g), sum(z for _, z in g) / len(g)
            d = math.hypot(cx - p[0], cz - p[1])
            if d < 220:
                print(f"   landmark {t.get('name')} {d:.0f} m, compass {math.degrees(math.atan2(cx - p[0], -(cz - p[1]))) % 360:.0f}")


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'web', '_shots', 'photomatch', 'views.json'))
