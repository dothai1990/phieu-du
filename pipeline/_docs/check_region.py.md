# check_region.py

Cập nhật: 2026-12-21

**Mục đích**: kiểm đồng nhất D18/P2 không cần Blender/mạng: `python pipeline/check_region.py` (exit 1 khi lỗi).

**Kiểm**: `geo.Region` = hàm cấp module (bit-exact, 2003 điểm + góc bbox), vòng xuôi–ngược; `region.py` = `tiles.py` trên 72 tile của `web/assets/regions/ha-noi/region.json` (chỉ số, rect, 4 ô/tile, ô âm); `areas` = đúng 72 tile; snapshot nền phục vụ mọi tile + file có mặt + `tiles.osm_snapshot_id() == 0e3032c1` (không đổi sau khi chuyển thư mục); `ledger.json` khớp (+ tile đã tải: file + bytes); cấu hình sai lưới bị từ chối.

**Kết quả 2026-12-21**: PASS.

## Liên quan
geo.py, region.py, tiles.py, fetch_osm.py

## Được dùng bởi
chạy tay sau khi đổi geo/region/regions/*.json; P4 có thể gọi trong chuỗi kiểm


## D31/D29 hook (2026-12-24)
Hook D29 số 5: `--region <id>` (mặc định ha-noi) và `--stage ROOT` (đọc `ROOT/regions/<id>/region.json`). ha-noi: các kiểm cũ, số cũ. Vùng khác: cùng kiểm lưới/ô với số lấy từ config + (5) ô đã dựng == ô trong vùng, file có đủ bytes/sha256, tile.json, sổ chủ nhà mỗi ô, origin khớp config.
