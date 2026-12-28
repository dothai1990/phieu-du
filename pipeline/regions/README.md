# pipeline/regions/

Cập nhật: 2026-12-23 (D18 / P2; D30 heightsSidecar)

Cấu hình nguồn của từng vùng: `<id>.json` (đọc/kiểm bằng `pipeline/region.py`). Khóa, ý nghĩa và cách dùng: `pipeline/README.md` mục "Vùng + tải OSM theo tile (D18 / P2)"; thiết kế: `docs/D18_PLAN.md` 2.1–2.3.

| File | Vai trò |
|---|---|
| `ha-noi.json` | vùng Hà Nội · Hồ Gươm: gốc tâm hồ (21.0288, 105.8525), lưới 100/200/800 m, `areas` = bbox v1 (72 tile), `osm.snapshots.base_20261217`, `detailZones[lake-front]` (luật cứng của `zone.classify` dưới dạng dữ liệu; `zone.py` chưa đọc), landmarks, spawn, ghi công |

Thêm vùng mới: tạo `<id>.json` (copy `ha-noi.json`, đổi `id/name/origin/areas/spawns`, bỏ `snapshots` nếu chưa có ảnh chụp nền), chạy `python pipeline/region.py <id>` để kiểm, rồi `python pipeline/fetch_osm.py --region <id> --tiles missing`. `cell/tile/block` phải bằng `pipeline/tiles.py` (100/200/800).

Dữ liệu OSM thô của vùng nằm ở `data/raw/osm/<id>/` (không ở đây). Sổ chủ sở hữu nhà theo tile (plan 1.1: `pipeline/regions/<id>/ledger/<tx>_<tz>.json`) chưa tạo — P3 quyết (hiện chỗ trống ở `data/raw/osm/<id>/ledger.json` → `owners`).

## Liên kết
`pipeline/region.py`, `pipeline/geo.py`, `pipeline/fetch_osm.py`, `pipeline/check_region.py`

## Khóa `heightsSidecar` (D30, 2026-12-23)
`"heightsSidecar": "data/raw/heights/<id>.json"` (đường dẫn tương đối gốc repo): chiều cao nhà theo vệ tinh do `pipeline/heights_sidecar.py <id>` ghi; `zone.configure(rc)` nạp. Không có khóa / không có file → chiều cao đoán như cũ. `ha-noi.json` đã có khóa.
