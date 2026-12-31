# check_tiles.py

Cập nhật: 2026-12-21

**Mục đích**: kiểm đầu ra tile D18 (S1) mà không cần Blender: `python pipeline/check_tiles.py [--region id] [--fast] [--no-v1]` (exit 1 khi lỗi). `--fast` bỏ sha256; `--no-v1` bỏ so với file v1.

**Kiểm**: khóa `region.json`; hàng tile = `tile.json`; file tồn tại + bytes + sha256; không file `.tmp`; `tris/gpu` khớp GLB; tile glb KHÔNG ảnh, là Draco, vật liệu ⊂ `materials.glb`; near không NORMAL; mỗi node đúng tile và mỗi ô (Bldg/Ground/Detail/Near) đúng 1 lần; `aabb` phủ hình thật; cây nằm trong tile; so với v1: tập node, tam giác TỪNG node, tập thuộc tính TỪNG node, tổng tam giác city (+features) và near, hợp `props.json`/`trees.json` = `roofprops.json`/`trees.json`; manifest v2 (khóa v1 còn, `regions`, `shared.materials`).

**Kết quả 2026-12-21**: PASS — 72 tile, 257 file, 252 ô, city 875.522 + features 1.354 = 876.876 tam giác (= v1), near 3.138.062 (= v1), props 13.848, cây 1.012.

## Liên quan
tiles.py, build_city.py (`step_tiles`), write_manifest.py

## Được dùng bởi
chạy tay sau `-- tiles`; I1 có thể gọi trong bộ cài

**2026-12-21 (D18 P3a)**: `--stage DIR` kiểm tile dựng staging (không manifest/v1): tile.json, bytes/sha256, ô đúng tile + duy nhất (gồm `Ground_Base_<tx>_<tz>`), không ảnh, vật liệu ⊂ materials.glb, ground vượt rect > 12 m = LỖI, nhà lấn > 30 m = cảnh báo. Chế độ v1 dùng `overflow()` theo từng node: cảnh báo riêng "ground > 12 m ngoài rect" (lỗi gom theo tâm của v1) và "building overhang > 30 m" (luật chủ sở hữu cho phép). `node_boxes(path)` đọc min/max POSITION từng node.


## D31/D29 hook (2026-12-24)
D31 clutter: node trong near.glb của tile vẫn tên `Near_<ô>_NoCol` (clutter được gộp vào), tên cũ `Clut_`/`ClutW_` được nhận (không so với v1). So với v1 `near_detail.glb` (không có clutter): ô chỉ có clutter được phép có node thừa; số tam giác mỗi node nằm trong [v1, v1 + tam giác của `Near_<ô>_Clut/_ClutW.npz` ở `data/work/cells`]; ô không có clutter phải bằng v1 đúng. Không có `data/work/cells` thì chỉ kiểm cận dưới (có cảnh báo).

## So với v1, chế độ published (2026-12-25, hàm `compare_v1`)
Từ khi tile dựng đường D31 + clutter + ánh sáng nướng, "bằng v1 từng tam giác" không còn đúng; mỗi khác biệt do thiết kế được xử lý riêng, có hằng số + lý do ngay đầu file. Đo ngày 2026-12-25 (v1 dựng 14:48-15:03, prep.pkl 10:02 mới hơn inventory 09:58 → v1 KHÔNG cũ):
- `Ground_Base` v1 bỏ khỏi so sánh (tile có `Ground_Base_<t>` riêng). `Water`/`Embankment`: phải y hệt v1.
- `Ground_<ô>`: tile ≥ v1 (trừ 8 tam giác, `Ground_-2_7` 20→14 do cắt mép) và ≤ 3x v1 (đo 2,37x: `build_tile_ground` thêm bó vỉa, vỉa hè nâng, lòng đường có mui; v1 dùng `build_ground_buckets` cũ; vật liệu pavement 68k→224k, asphalt 26k→58k). Ô Ground chỉ có ở tile phải cách mép lưới ≤ 2 ô (lưới tile = bbox làm tròn lên cả tile, v1 cắt ở bbox).
- `Bldg`/`Detail`: thuộc tính y hệt; tổng tam giác trong 0,1 % (đo −3 / 1,03 triệu); node chỉ một bên (Bldg_1_0, 5_8, 6_1) phải có node cùng loại trong 2 ô ở bên kia, ≤ 3 % số node; tam giác đổi ô ≤ 3 % (đo 1,7 %). Lý do: lô ở mép tile được gán ô khác (v1 chọn điểm của lô, tile chọn tile chủ rồi kẹp vào 4 ô của tile); không có hình học trùng (so từng tam giác, tile và v1 cùng 281-284 cặp trùng nội bộ node).
- `Near`: thuộc tính tile = v1 + `_AO`,`_GI` (D31, v1 `step_near` không truyền hmap); tổng tam giác trong [v1, v1 + clutter v1 × 1,05] (clutter đọc từ `data/work/cells`; ClutW tile +1,9 % ở mép vùng vì dây không bị cắt ở BOUNDS v1). `Near_NoCol` tổng ở cells v1 và tile bằng nhau (4.245.789).
- Cây: `trees.json` v1 do `build_trees.py` giữ (`step_trees` v1 bỏ qua khi có `assets/trees/lib.json`), tile tự đặt cây theo ô gồm hàng cây phố `row` (1.556). Kiểm: ≥ 75 % cây v1 nằm trong tile (đo 79 %: 799 cây OSM trùng cm), tile ≥ v1, không vị trí cây trùng, cây đúng ô. Props vẫn bằng nhau từng cái.
- Giữ lỗi thật: node sai tile, ô xuất hiện hai lần, tổng Bldg lệch > 0,1 % (hình học nhân đôi), Ground > 3x, Near ngoài dải, thuộc tính khác. `--stage` không đổi.

## Cập nhật: 2026-12-28 (main): cây v1 so theo khoảng cách
- Kiểm cây chuyển sang so theo khoảng cách: một cây của v1 tính là có trong ô nếu cách một cây của ô không quá `TREE_MOVE` = 5,1 m. Trước đây phải trùng toạ độ tới 1 cm.
- Lý do: `trees.off_road()` (12-28) dời 48 cây OSM đang đứng trên lòng đường lên vỉa hè, xa nhất 5 m. Lần dựng lại 12-28 chỉ còn 74 % cây trùng toạ độ, dưới ngưỡng 75 %, nên kiểm báo FAIL oan.
- Sau khi đổi: PASS. Phần ghép theo ô lưới nằm trong khối `trees.json` của `main()`.

- 2026-12-30 (main): CLUT_SLACK comment: OQ poles + lamps are now clipped at v1 BOUNDS in tiles; only ClutW tangles are not.
