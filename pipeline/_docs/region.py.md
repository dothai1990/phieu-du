# region.py

Cập nhật: 2026-12-21

**Mục đích**: D18/P2. Đọc + kiểm `pipeline/regions/<id>.json` và cho toán tile/ô + nguồn OSM của một vùng. Python thuần (không bpy), chạy được trong Blender.

**Vào/ra**: `region.load("ha-noi")` → `RegionConfig` (`.geo` = `geo.Region`, `.areas`, `.snapshots`, `.spawns`, `.detail_zones`, `.landmarks`…). `python pipeline/region.py [id]` in tóm tắt (số tile theo snapshot, tile thiếu).

**Logic / vì sao**: toán lưới KHÔNG viết lại — `tile_of_xz/tile_of_cell/tkey/rect_of` gọi `tiles.py` (tile 200 m = 2×2 ô 100 m, `floor`, mét cảnh +X đông / −Z bắc); JSON phải ghi lại đúng `cell/tile/block` của `tiles.py` nếu không `load` báo `RegionError`. Tile giao (diện tích > 0) với bbox của snapshot (`cover:"intersects"`; `"contains"` = nằm trọn) thuộc snapshot đó; `osm.overrides` ép tay. `tile_bbox(t, margin)` = rect tile + viền (mặc định 100 m) đổi sang lat/lon (6 số lẻ). `area_tiles()` = mọi tile của `areas` (bbox lat/lon hoặc `tiles:[tx0,tz0,tx1,tz1]`). `base_osm_dir()` = thư mục snapshot đầu tiên có đủ 6 `<lớp>.json`; không có thì `data/raw/osm/` cũ nếu nó còn đủ 6 file; không nữa thì thư mục snapshot đầu (thiếu file → `osmdata.load` báo lỗi rõ). Thư mục snapshot khôi phục dở không thắng bản cũ đủ file (review 2026-12-21).

**Lưu ý**: `tiles.py` import ngược `region` (lười, trong `osm_snapshot_id`) — `region` import `tiles` ở đầu file, đừng thêm import vòng ở đầu `tiles.py`. `detailZones` chỉ là dữ liệu; `zone.py` chưa đọc (P3a).

## Bản đồ
`RegionError`, `RegionConfig` (grid · lat/lon↔rect · snapshot/nguồn OSM), `load`, `__main__` tóm tắt

## Liên quan
`pipeline/regions/README.md`, `geo.py`, `tiles.py`, `fetch_osm.py`, `check_region.py`, `docs/D18_PLAN.md` 2.1–2.3

## Được dùng bởi
`fetch_osm.py`, `osmdata.py` (RAW), `tiles.py` (`osm_snapshot_id`), `check_region.py`; P3a (vòng lặp tile, `zone.py`)

**2026-12-21 (P3a)**: `zone.configure(rc)` đọc `rc.detail_zones` (đã thêm `streets` vào `regions/ha-noi.json`); `tilebuild` dùng `osm_source/tile_bbox/area_tiles/parse_tkey/base_osm_dir`. Sổ chủ: `pipeline/regions/<id>/ledger/` (không phải `ledger_path()` cũ).

**2026-12-23 (D29)**: `pipeline/regionsetup/propose.py` dùng `RegionConfig` (kiểm config đề xuất), `tiles_of_bbox`, `REGIONS_DIR` (chỉ đọc).

**2026-12-24**: `RegionConfig` kiểm thêm `landmarks` là object và `landmarks.inventory` (nếu có) là chuỗi đường dẫn (`data/raw/landmarks/<id>/inventory.json`); `zone.configure` đọc khóa này (xem `zone.py.md`). Khóa `landmarks.nodes` của ha-noi mở rộng từ 4 → 76 node (16 node biểu tượng + inventory).
