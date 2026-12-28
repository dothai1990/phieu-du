# tiles.py

Cập nhật: 2026-12-21

**Mục đích**: D18 S1 (P1). Phần Python thuần (không bpy) của việc cắt kết quả theo ô 100 m thành tile 200 m: toán tile, chia node/đồ mái/cây theo tile, đọc JSON của GLB (tam giác, byte GPU, aabb, vật liệu, node gốc), ghi nguyên tử, dấu vân tay đầu vào, dựng `tile.json` + `region.json`. Phần Blender (xuất GLB) nằm ở `build_city.step_tiles`. Hợp đồng đường dẫn/schema: `pipeline/README.md` mục "Hợp đồng D18 tile".

**Vào/ra**: vào `data/work/cells/*.npz|RoofProps_*.json`, `web/assets/trees.json`, `data/raw/osm/ha-noi/base_20261217/*.json` (chỉ để băm `osm`; thư mục lấy từ `region.py`, P2); ra `web/assets/regions/<id>/…`. `python pipeline/tiles.py` = dựng lại `region.json` từ các `tile.json` (không Blender).

**Logic / vì sao**: tile = `floor(ix/2)` (chia nguyên, ô âm đúng); node thuộc tile của ô mang tên nó; `Ground_Base/Water/Embankment` → features; đồ mái theo ô của lô (khớp nhà `Bldg_` cùng tile), cây theo gốc. `export_names/city_paths` là nguồn duy nhất danh sách node của `step_export` (v1) và `step_tiles` nên tập node giống hệt v1. `gpu` = tổng (đếm × số thành phần × cỡ kiểu) của accessor thuộc tính + chỉ số (đúng cỡ sau giải mã Draco). `write_atomic` không ghi lại khi nội dung giống (giữ mtime, tile không đổi thì không đổi byte).

**Lưu ý**: `TILE_FORMAT` đổi khi đổi công thức xuất (vào `gen` + dấu vân tay → dựng lại hết). Hằng vùng `REGION`/`FEATURE_NODES` ở đầu file: P2 đã tạo `pipeline/regions/<id>.json` + `region.py` (spawns/style/features còn lấy ở đây — P3a nối). `aabb` làm tròn ra ngoài 1 cm; tile chỉ có cây/đồ mái: hộp phẳng. 10/72 tile có hình lấn rect > 30 m (ô `Ground_` cắt theo tâm tam giác nên đất tràn mép, tối đa 144 m) — đúng như v1, sửa ở S4 (cắt đúng rect).

## Bản đồ
`tile_of_cell/xz`, `tkey`, `rect_of`, `region_dir/tile_dir/work_dir`, `sha256_file`, `write_atomic`, `dump_json`, `fingerprint`, `osm_snapshot_id`, `glb_json/glb_stats`, `export_names`, `city_paths`, `split_city/near/props/trees`, `write_tile_json`, `feature_rows`, `build_region`

## Liên quan
geo.py (gốc toạ độ, bbox), build_city.py (`step_tiles`), write_manifest.py (gọi `build_region`), check_tiles.py

## Được dùng bởi
build_city.py, write_manifest.py, check_tiles.py


## D31/D29 hook (2026-12-24)
Hook D29 số 1: `build_region(rid, attribution=None, rc=None)` lấy tên, origin, bbox (`region_bbox`: hợp bbox các area, area dạng danh sách tile thì bbox của các ô), style, spawns từ `rc` (config vùng, tự nạp nếu None). ha-noi cho đúng từng byte `region.json` cũ. attribution None: ha-noi lấy từ manifest.json (như trước), vùng khác lấy từ config. Bỏ hằng `REGION`.

**2026-12-24 (xe máy + kính + cây ship): **`tile_row` thêm `("bikes", "bikes.json", "bikes")` -> `files.bikes` trong tile.json/region.json (đếm `n` = số xe). makeregion/publish.py chép theo `files{}` nên tự có bikes.json, không cần sửa.
