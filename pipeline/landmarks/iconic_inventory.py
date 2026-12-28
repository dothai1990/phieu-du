"""Inventory of iconic buildings in region ha-noi + their OSM footprints.

Reads the region OSM snapshot (no network) and writes:
  data/raw/landmarks/inventory.json   list for people/agents (priority 1-3, why)
  data/raw/landmarks/iconic_osm.json  footprints (Blender x,y metres) for iconic.py
Run: python pipeline/landmarks/iconic_inventory.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from pipeline import geo  # noqa: E402

SNAP = os.path.join(ROOT, 'data/raw/osm/ha-noi/base_20261217')
OUT = os.path.join(ROOT, 'data/raw/landmarks')

# node = glb root node name; osm = way/relation ids whose footprint we model
# site = a non-building outline: model every building way whose centroid is inside it
ITEMS = [
    # --- priority 1: modelled now ---
    dict(node='NhaHatLon', name='Nhà Hát Lớn Hà Nội', osm=['w37933050'], wikidata='Q1186043', p=1,
         why='Nhà hát 1911 kiểu Palais Garnier; ảnh so thật: đang là hộp trắng'),
    dict(node='NhaThoLon', name='Nhà thờ Lớn (St Joseph)', osm=['w28912942'], wikidata='Q1923783', p=1,
         why='Nhà thờ gothic 1886, 2 tháp chuông 31,5 m, đá xám'),
    dict(node='BuuDienHN', name='Bưu điện Hà Nội (75 Đinh Tiên Hoàng)', osm=['w704153620'], wikidata='Q113457479', p=1,
         why='Tòa bưu điện bờ hồ có tháp đồng hồ, nhìn thẳng ra hồ'),
    dict(node='TrangTienPlaza', name='Tràng Tiền Plaza', osm=['w1582903212'], wikidata='Q7833421', p=1,
         why='Trung tâm thương mại tân cổ điển góc Tràng Tiền/Hàng Bài; ảnh so thật thiếu dãy vòm'),
    dict(node='UBNDHaNoi', name='UBND Thành phố Hà Nội (79 Đinh Tiên Hoàng)', osm=['r16523383'], wikidata='Q10843014', p=1,
         why='Trụ sở thành phố, mặt bờ đông hồ'),
    dict(node='NganHangNN', name='Ngân hàng Nhà nước (49 Lý Thái Tổ)', osm=['w170207454'], wikidata='Q2234553', p=1,
         why='Banque de l\'Indochine 1930, art deco đá xám'),
    dict(node='BacBoPhu', name='Bắc Bộ Phủ / Nhà khách Chính phủ', osm=['w704153616'], wikidata='Q10743330', p=1,
         why='Dinh Thống sứ 1919, vàng Pháp, mái mansard'),
    dict(node='Metropole', name='Sofitel Legend Metropole', osm=[], site='w1582903175', wikidata=None, p=1,
         why='Khách sạn 1901 trắng cửa chớp xanh, phố Ngô Quyền'),
    dict(node='ThapHoaPhong', name='Tháp Hòa Phong', osm=['w1219991538'], wikidata='Q10825843', p=1,
         why='Tháp 3 tầng cổng chùa Báo Ân 1846, ngay bờ đông hồ'),
    dict(node='DenBaKieu', name='Đền Bà Kiệu', osm=['r16640104'], wikidata='Q16481078', p=1,
         why='Cổng đền 2 tầng mái cong, mặt hồ phía đông'),
    dict(node='ToaAnToiCao', name='Tòa án Nhân dân Tối cao (48 Lý Thường Kiệt)', osm=['w1088847126'], wikidata=None, p=1,
         why='Palais de Justice 1906, vàng Pháp, bậc lớn + cột'),
    dict(node='BuuDienLeThach', name='Bưu điện cũ phố Lê Thạch (khối Pháp)', osm=['w704153622'], wikidata=None, p=1,
         why='Khối Pháp vàng 3 tầng + mansard (ảnh so thật "dth"); OSM ghi Cục Cảnh sát PCCC — verify chủ sở hữu'),
    # --- priority 2 ---
    dict(node='HiltonOpera', name='Hilton Hanoi Opera', osm=['w37933051'], wikidata='Q5764576', p=2,
         why='Khách sạn tân cổ điển vòm cong ôm Nhà Hát Lớn'),
    dict(node='VietcombankTower', name='Tòa nhà Vietcombank', osm=['w170207462'], wikidata=None, p=2,
         why='Tháp kính 22 tầng 80 m, cao nhất quanh hồ'),
    dict(node='BIDVTower', name='BIDV Tower', osm=['w481822477'], wikidata=None, p=2, why='Tháp 25 tầng phố Hàng Vôi'),
    dict(node='NhaThuyTa', name='Nhà hàng Thủy Tạ', osm=['w1117240270'], wikidata=None, p=2, why='Nhà ven hồ, bờ tây bắc'),
    dict(node='SoGDCK', name='Sở Giao dịch Chứng khoán Hà Nội', osm=['w1087647923'], wikidata=None, p=2, why='Khối Pháp góc Tràng Tiền'),
    dict(node='TrienLamMyThuat', name='Nhà triển lãm Mỹ thuật 16 Tràng Tiền', osm=['w1582903210'], wikidata=None, p=2, why='Nhà Pháp phố Tràng Tiền'),
    dict(node='RapCongNhan', name='Rạp Công Nhân', osm=['w1582903215'], wikidata='Q10812079', p=2, why='Rạp hát 1929 phố Tràng Tiền'),
    dict(node='ThuVienKHCN', name='Thư viện KH&CN Quốc gia', osm=['w863234966'], wikidata=None, p=2, why='Nhà Pháp phố Lý Thường Kiệt'),
    dict(node='HoaLo', name='Nhà tù Hỏa Lò (cổng)', osm=['w340128580'], wikidata='Q1359941', p=2, why='Cổng "Maison Centrale" (D25: không chữ)'),
    dict(node='CamTuQuan', name='Đài Cảm Tử Quân', osm=['w700853410'], wikidata=None, p=2, why='Tượng đài bờ đông bắc hồ'),
    dict(node='LeThaiToMonument', name='Đài tưởng niệm Vua Lê Thái Tổ', osm=['n4742507123'], wikidata=None, p=2, why='Tượng vua bờ tây hồ'),
    dict(node='LyThaiToStatue', name='Tượng đài Lý Thái Tổ', osm=['n443033827', 'w704153598'], wikidata=None, p=2, why='Tượng 10 m, vườn hoa bờ đông (w704153598 = bệ, thành phố đang vẽ hộp)'),
    dict(node='DongHoHoa', name='Đồng hồ hoa (Thụy Sĩ)', osm=['w1220678563'], wikidata=None, p=2, why='Đồng hồ hoa bờ nam'),
    dict(node='TinLanh', name='Hội thánh Tin lành Hà Nội', osm=['w1255802866'], wikidata='Q10772316', p=2, why='Nhà thờ nhỏ phố Hàng Da'),
    dict(node='HotelOpera', name="Hotel de l'Opera", osm=['w222427943'], wikidata=None, p=2, why='Khách sạn Pháp kiểu mới Tràng Tiền'),
    # --- priority 3 ---
    dict(node='RapChuongVang', name='Rạp Chuông Vàng', osm=['w700840688'], wikidata=None, p=3, why='Rạp cũ phố Hàng Bạc'),
    dict(node='NhaHatHongHa', name='Nhà hát Hồng Hà', osm=['w700853373'], wikidata='Q10800832', p=3, why='Rạp phố Đường Thành'),
    dict(node='ChoHangDa', name='Chợ Hàng Da', osm=['w28847036'], wikidata=None, p=3, why='Chợ nhiều tầng'),
    dict(node='Nha48HangNgang', name='Nhà 48 Hàng Ngang', osm=['n445345255', 'w1510707032'], wikidata='Q10800786', p=3, why='Nhà lưu niệm, nhà ống cổ (w1510707032 = lô ống chứa điểm)'),
    dict(node='NhaCo87MaMay', name='Nhà cổ 87 Mã Mây', osm=['w323366879'], wikidata=None, p=3, why='Nhà ống cổ'),
    dict(node='ThuVienHN', name='Thư viện Hà Nội', osm=['w704147290'], wikidata=None, p=3, why='Phố Tràng Thi'),
    dict(node='BaoTangPhuNu', name='Bảo tàng Phụ nữ Việt Nam', osm=['w704147278'], wikidata='Q10743287', p=3, why='Hiện đại, phố Lý Thường Kiệt'),
    dict(node='ChuaBaDa', name='Chùa Bà Đá', osm=['w701605967'], wikidata=None, p=3, why='Chùa phố Nhà Thờ'),
    dict(node='ChuaLyTrieu', name='Chùa Lý Triều Quốc Sư', osm=['n445345257'], wikidata=None, p=3, why='Chùa phố Lý Quốc Sư'),
    dict(node='NhaHatKich', name='Nhà hát Kịch Hà Nội', osm=['w700840697'], wikidata=None, p=3, why='Phố Mã Mây'),
    dict(node='ToaThuongTham', name='Tòa Thượng thẩm', osm=['w704134579'], wikidata=None, p=3, why='Cạnh Tòa án Tối cao'),
]
SKIPPED = [
    dict(name='Hàm Cá Mập (quảng trường Đông Kinh Nghĩa Thục)', why='đã phá dỡ; OSM 2026-12-17 không còn nhà ở đó'),
    dict(name='Bảo tàng Lịch sử Quốc gia', osm='w37933258', why='ngoài bbox (x≈649 > mép đông ≈ 589)'),
    dict(name='Ô Quan Chưởng', why='ngoài bbox phía bắc (21.0377 > 21.0355)'),
    dict(name='Chùa Quán Sứ', osm='w704134588', why='ngoài bbox phía tây'),
]


def _load():
    els = {}
    for layer in ('buildings', 'landmarks'):
        d = json.load(open(os.path.join(SNAP, layer + '.json'), encoding='utf-8'))
        for e in d['elements']:
            k = e['type'][0] + str(e['id'])
            if k not in els or 'geometry' in e or 'members' in e:
                els[k] = e
    return els


def _rings(e):
    if e.get('geometry'):
        return [[(p['lat'], p['lon']) for p in e['geometry']]]
    parts = [[(p['lat'], p['lon']) for p in m['geometry']] for m in e.get('members', [])
             if m.get('role', 'outer') == 'outer' and m.get('geometry')]
    rs = []
    while parts:                       # stitch outer ways that share end points into closed rings
        cur = parts.pop(0)
        grown = True
        while cur[0] != cur[-1] and grown:
            grown = False
            for i, q in enumerate(parts):
                if q[0] == cur[-1]:
                    cur += q[1:]
                elif q[-1] == cur[-1]:
                    cur += q[-2::-1]
                elif q[-1] == cur[0]:
                    cur = q[:-1] + cur
                elif q[0] == cur[0]:
                    cur = q[:0:-1] + cur
                else:
                    continue
                parts.pop(i)
                grown = True
                break
        rs.append(cur)
    return rs


def _centroid(ring):
    return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)


def _inside(pt, ring):
    y, x = pt
    c = False
    for i in range(len(ring)):
        y1, x1 = ring[i]
        y2, x2 = ring[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def main():
    els = _load()
    inv, foot = [], {}
    for it in ITEMS:
        ids = list(it['osm'])
        if it.get('site'):
            site = _rings(els[it['site']])[0]
            for k, e in els.items():
                if k[0] == 'w' and e.get('tags', {}).get('building') and e.get('geometry'):
                    if _inside(_centroid(_rings(e)[0]), site):
                        ids.append(k)
            ids.sort()
        rings, tags = [], {}
        for k in ids:
            e = els.get(k)
            if e is None:
                continue
            tags.update({t: v for t, v in e.get('tags', {}).items() if t.startswith(('building', 'height', 'roof'))})
            if k[0] == 'n':
                rings.append([(e['lat'], e['lon'])])
            else:
                rings.extend(_rings(e))
        pts = [p for r in rings for p in r]
        lat, lon = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else (None, None)
        x, _y, z = geo.to_scene(lat, lon)
        r = max(((geo.to_scene(*p)[0] - x) ** 2 + (geo.to_scene(*p)[2] - z) ** 2) ** 0.5 for p in pts) if pts else 0
        inv.append(dict(node=it['node'], name=it['name'], osm=ids, wikidata=it.get('wikidata'), lat=round(lat, 6), lon=round(lon, 6),
                        x=round(x, 1), z=round(z, 1), radius=round(r, 1), priority=it['p'], why=it['why'], osmTags=tags))
        foot[it['node']] = dict(osm=ids, tags=tags, rings=[[list(map(lambda v: round(v, 3), geo.to_blender(*p)[:2])) for p in rg] for rg in rings])
    os.makedirs(OUT, exist_ok=True)
    doc = dict(region='ha-noi', snapshot='base_20261217', coords='x east, z south (scene metres, geo.to_scene)',
               owner='landmarks agent (pipeline/landmarks); other agents skip these buildings', items=inv, skipped=SKIPPED)
    for path, obj in ((os.path.join(OUT, 'inventory.json'), doc), (os.path.join(OUT, 'iconic_osm.json'), foot)):
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    for i in inv:
        print(i['priority'], i['node'], i['osm'], i['x'], i['z'], 'r', i['radius'], i['osmTags'])


if __name__ == '__main__':
    main()
