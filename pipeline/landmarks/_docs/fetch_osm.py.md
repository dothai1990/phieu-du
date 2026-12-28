# fetch_osm.py

Cập nhật: 2026-12-19

Tải OSM (Overpass) quanh Ngọc Sơn/Tháp Rùa/Tháp Bút → `data/raw/landmarks/osm.json`. Thử lần lượt overpass-api.de, overpass.private.coffee, maps.mail.ru; retry/backoff; ghi nguyên tử + `.done`.

## Bản đồ
- Hằng: `BB` (bbox 21.0268,105.8500,21.0335,105.8555), `Q` (truy vấn: tên, bridge, islet, historic, building, water).
- Chạy: thân module (không hàm).

## Liên quan
- OSM (Overpass API, User-Agent bắt buộc).

## Được dùng bởi
- `build_landmarks.py` (đọc osm.json: way 9566428, 178995269, 9566542, 39168425, 178995262, 178995271, 1580455261).
