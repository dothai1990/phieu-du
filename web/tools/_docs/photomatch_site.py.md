# photomatch_site.py

So ảnh thật (2026-12-24): kiểm chỗ đặt camera trước khi chụp. Với mỗi view trong `views.json`: đường OSM gần nhất (tên, cách bao nhiêu mét, hướng trục đường theo la bàn, điểm gần nhất trên tim đường), camera có nằm TRONG nhà OSM không, và hướng la bàn từ camera tới các công trình có tên trong 220 m.

## Bản đồ
- Chạy: `PYTHONIOENCODING=utf8 python web/tools/photomatch_site.py [views.json]` (mặc định `web/_shots/photomatch/views.json`).
- Đọc OSM thô `data/raw/osm/ha-noi/base_20261217/{highways,buildings,landmarks}.json` (Overpass JSON có `geometry`).
- `to_scene` lấy từ `photomatch_refs.py` (cùng gốc pipeline/geo.py: +X đông, −Z bắc). yaw game = 360 − hướng la bàn.
- `seg_dist` (khoảng cách điểm–đoạn + hướng đoạn), `inside` (điểm trong đa giác).

## Liên quan
- `photomatch_refs.py` — hàm `to_scene`.
- `photomatch.mjs` — chụp theo `views.json` đã chỉnh.

## Được dùng bởi
- Tay (khi chỉnh `cam_*` trong `data/raw/photo_refs/refs.json` và `views.json`).

## Ghi chú
- Cách dùng: điểm tụ (VP) của đường trong ảnh thật lệch giữa bao nhiêu phần bề ngang → góc lệch = atan(lệch × 2 × tan(hfov/2)); hướng nhìn = trục đường ± góc đó. Đường chân trời thấp hơn giữa ảnh → camera ngửa lên (pitch dương).
- GPS điện thoại hay lệch 5–15 m: Hàng Bài GPS nằm bên TÂY đường (ảnh chụp từ vỉa hè đông), Hàng Da GPS nằm trong nhà.
