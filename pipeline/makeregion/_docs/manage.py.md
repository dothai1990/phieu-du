# manage.py

Cập nhật: 2026-12-24

Danh sách vùng + xóa vùng cho trang "Các vùng đã dựng". Không mạng, không Blender.

## Bản đồ
- `regions_json()` → `{regions: [{id, name, home, live, bytes, builtAt, tiles, tilesToBuild, shared, stale:[bước], frame, lat, lon}]}` cho mọi `pipeline/regions/<id>.json` (dùng `steps.plan`/`tile_state` với Progress im lặng). `lat/lon` = điểm đã chọn (`makeregion.point`), không có thì gốc frame. Config hỏng → `{id, broken, error}`.
- `delete_region(rid, confirm_home)` → `(mã, {ok, trash, error_vi})`. Vùng chính (`hooks.HOME`) cần `confirm_home`. Vùng khác đang dùng chung ô (`sharedTiles`) → từ chối. KHÔNG xóa hẳn: dời `web/assets/regions/<id>`, `pipeline/regions/<id>.json`, `pipeline/regions/<id>/`, `data/work/<id>` vào `data/work/_trash/<id>-<giờ>/` (đổi tên, cùng ổ), rồi chạy `pipeline/write_manifest.py`. Khôi phục: dời ngược lại + chạy lại write_manifest.

## Được dùng bởi
`cli.py` (`--regions-json`, `--delete-region ID [--confirm-home]`) ← `setup/regionapi.py` (`/api/manage`, `/api/delete`).
