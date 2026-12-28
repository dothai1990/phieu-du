# fetch_osm.py

Cập nhật: 2026-12-21

**Mục đích**: tải 6 lớp OSM từ Overpass vào `data/raw/osm/<vùng>/` (cache, ghi nguyên tử, mỗi lần 1 yêu cầu). Hai kiểu: ảnh chụp nền `base_20261217` (cả bbox v1, 6 file `<lớp>.json`) và từng tile (`tiles/<tx>_<tz>.json.gz`, rect + viền 100 m).

**Dùng**: `python pipeline/fetch_osm.py` (khôi phục: file nền còn thiếu + tile trong sổ mất file) · `--region ha-noi --tiles missing|3_0,4_0` · `--base` · `--dry-run` · `--ledger` (chỉ đồng bộ sổ) · `--sleep S`.

**Logic / vì sao**: `layer_queries(B)` giữ NGUYÊN 6 truy vấn v1 (`out geom;`; cây `out;`). `fetch()`: nghỉ ≥ `--sleep` s giữa các yêu cầu, xoay mirror, 429/503/504 chờ `Retry-After` hoặc 30·n s, JSON có `remark` "runtime error" bị coi là lỗi (kết quả cụt). Tile giao bbox của snapshot nền KHÔNG tải (giữ đúng dữ liệu đã dựng). File tile = JSON `{version, region, tile, fetched, osmBase, bbox, margin, layers{lớp: JSON Overpass}}` gzip mtime=0. Sau mỗi tile cập nhật `ledger.json` (bytes, sha256, ngày tải, số phần tử mỗi lớp).

**Lưu ý**: tải lại từ Overpass cho dữ liệu MỚI hơn ảnh chụp gốc (sha256 trong `setup/data_manifest.json` sẽ lệch — chạy lại `make_data_manifest.py` nếu cố ý). Tile mới thêm vào `data/raw` → `make_data_manifest.py`.

## Bản đồ
`layer_queries`, `fetch`, `_atomic/_gz`, `read_ledger/sync_ledger`, `fetch_base`, `fetch_tile`, `main`

## Liên quan
region.py, tiles.py (`write_atomic/dump_json`), `docs/D18_PLAN.md` 2.2, `docs/BUILD.md` mục 2

## Được dùng bởi
`osmdata.py` (đọc `base_20261217`; P3a sẽ đọc tile), `setup/install.py` (`--fetch` chạy không tham số), P3a/P4 (`--tiles missing`)
