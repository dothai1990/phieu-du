# osmdata.py

Cập nhật: 2026-12-21

**Mục đích**: Đọc JSON OSM (v1: `RAW` = snapshot nền `data/raw/osm/ha-noi/base_20261217/` lấy từ `region.load('ha-noi').base_osm_dir()`, rơi về `data/raw/osm/` cũ nếu thư mục chưa có; P3a thay bằng nguồn theo tile) → toạ độ mét (qua geo.to_blender) + hàm hình học 2D (nối vòng relation, diện tích, điểm trong đa giác, khoảng cách, lưới đoạn).

## Bản đồ
`load*`, `stitch`, `rel_rings`, `area/ccw/centroid/pip/ring_dist/is_convex`, `SegGrid` (nearest/within), `load_buildings/lake/roads/green/trees`

## Liên quan
geo.py:to_blender, region.py (đường dẫn snapshot)

## Được dùng bởi
zone.py, groundgen.py, trees.py, citygen.py, build_city.py

**2026-12-21 (D18 P3a)**: nguồn theo tile: `use_source('snapshot'|'tile', path)` (thư mục lớp `.json` hoặc `.json.gz` của `fetch_osm`; cache theo nguồn, giữ tối đa 2), `use_view(default, water)` (hộp lat/lon S,W,N,E: `load()` bỏ phần tử có `bounds`/toạ độ nằm ngoài; lớp nước dùng hộp rộng hơn), `NOLAKE=([],[])`, `ring_dist` trên vòng rỗng = 1e9. Không gọi `use_source` thì như v1 (RAW). Dùng bởi tilebuild.step_prep.

## 1231 đường né nhà / công trình
`load_roads()` = `parse_roads(highways)` + `apply_road_clear(..., road_clear_ways())` (đọc `data/raw/landmarks/*/road_clear.json`, xem [road_clear.py.md](road_clear.py.md)): đường bị dịch / hẹp / tách mảnh (id mảnh sau = id*100+k).
