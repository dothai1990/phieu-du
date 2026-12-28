# propose.py

Cập nhật: 2026-12-23

**Mục đích**: biến 1 ứng viên của `geocode.resolve` thành đề xuất vùng D18 cho pipeline.

**Vào/ra**: `propose(candidate, query=None, with_coverage=True, alternatives=())` → `{version, query, candidate, alternatives, region, tiles{count, range[tx0,tz0,tx1,tz1], size_km}, coverage, notes}`. `region` = đúng schema `pipeline/regions/<id>.json` (`id, name, origin, cell, tile, block, style, areas[core bbox], osm{margin 100, tilesDir, snapshots {}, overrides {}}, detailZones [], landmarks {}, spawns, attribution`) và đã qua `region.RegionConfig` (schema lệch → `RegionError`). `slug(s)`.

**Logic / vì sao**:
- Gốc = toạ độ ứng viên làm tròn 4 số lẻ (giống ha-noi: "ho guom" ra đúng 21.0288, 105.8525). Phép chiếu = `geo.Region` (cùng công thức dựng).
- Cỡ khung theo `kind`: lake/landmark/temple/street/other 1,5 × 1,5 km; district/city/nature 3 × 3 km. Lake/landmark/temple/nature có khung OSM lớn hơn → khung OSM + viền 150 m, tối đa 4 km/cạnh, tâm khung lệch theo đối tượng (spawn đặt ở tâm khung). Quận/thành phố giữ 3 km quanh điểm (ranh giới quận quá to).
- Số tile = `RegionConfig.tiles_of_bbox` (tile 200 m của `tiles.py`): 1,5 km → 64 tile, 3 km → 256.
- `id` = slug("thành phố + tên") cho ngoài loại city (để "Tây Hồ" Hà Nội và Hàng Châu không trùng), tên CJK → dùng `name:en`. `name` = "Thành phố · Tên" (giống "Hà Nội · Hồ Gươm"). `style` = "hanoi" cho vn, còn lại "generic" (chưa có — ghi vào `notes`). `attribution` lấy từ coverage.
- Không ghi vào `pipeline/regions/`; CLI `--out` lưu ra file (gợi ý `data/work/regionsetup/`).

**Lưu ý**: import `geo`, `region`, `tiles` bằng cách thêm `pipeline/` vào `sys.path` (pipeline không phải package có `__init__`). Đổi schema vùng ở `region.py` → kiểm `test_proposal_schema`.

## Liên quan
`pipeline/region.py` (`RegionConfig`, `tiles_of_bbox`, `REGIONS_DIR`), `pipeline/geo.py` (`Region`), `pipeline/tiles.py` (`CELL/TILE/BLOCK`), `coverage.py`, `geocode.py` (`fold`), `docs/D18_PLAN.md` 2.1

## Được dùng bởi
`cli.py`, `tests/test_resolver.py`
