# inventory.py

Cập nhật: 2026-12-24

Bước kiểm kê công trình biểu tượng dùng chung cho mọi vùng (makeregion gọi được): `python pipeline/landmarks/inventory.py --region <id> [--wikidata]`.

## Bản đồ
- Đọc `pipeline/regions/<id>.json` + mọi thư mục ảnh chụp (`<lớp>.json`) và tile (`tiles/*.json.gz`, lớp buildings + landmarks).
- `score`: wikidata +3, wikipedia +1, historic +2, heritage +2, tourism +2, building thờ tự/công sở +2, amenity công cộng +1, cao ≥ 50 m / ≥ 15 tầng +2, ≥ 1500 m² +1, có tên +1, sitelink Wikidata ≥ 10 +2 / ≥ 30 +5. Ưu tiên: ≥ 8 → 1 (tối đa 15), ≥ 5 → 2, ≥ 3 → 3.
- Bỏ nhà nằm trong vòng `landmarks.cut` của vùng (đã có mô hình tay: Tháp Rùa, Ngọc Sơn…).
- `CURATED`: vùng có danh sách tay (ha-noi → `iconic_inventory.ITEMS`) thì tên node + ưu tiên theo danh sách đó.
- `building:part` có tâm nằm trong viền nhà được gắn vào nhà đó (kèm thẻ S3DB).
- Ghi `data/raw/landmarks/<id>/inventory.json`, `footprints.json`, `wikidata.json` (cache sitelink). Ghi nguyên tử.

## Giới hạn
- Chỉ nhận đối tượng có thẻ `building` (trừ danh sách tay) → khu như Văn Miếu (OSM ghi amenity/historic dạng vùng, nhà không tên) gần như trống (van-mieu: 1 nhà P3).

## Liên quan
- `iconic_inventory.py` (danh sách tay + nối vòng relation), `pipeline/geo.py` (`Region`).

## Được dùng bởi
- `procedural.py`; makeregion (hook đề xuất, chưa móc).
