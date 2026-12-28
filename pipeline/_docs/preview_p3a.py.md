# preview_p3a.py

Cập nhật: 2026-12-21

**Mục đích**: ảnh nhìn từ trên xuống (Workbench, trực giao, màu đỉnh) các tile đã dựng + viền rect đỏ để xem mép bằng mắt. Chỉ Blender, không trình duyệt.

**Vào/ra**: `blender -b -t 2 --python pipeline/preview_p3a.py -- --stage DIR --tiles a,b,… --out PNG [--px 1400] [--region ha-noi]`. Vẽ soup trước xuất (`data/work/<id>/tiles/<t>/cells/*.npz`, bỏ `Near_`); hồ = màu nền lộ qua lỗ `Ground_Base`.

**Lưu ý**: importer glTF của Blender 4.5 lỗi với thuộc tính `_BA/_AO` nên không nạp `city.glb`. camera clip_end 4000 (mặc định 100 m làm ảnh trống).

## Bản đồ
`opt`, `main`

## Liên quan
tilebuild.py, tiles.py

## Được dùng bởi
tay (ảnh `data/preview/p3a_tiles*.png`)

## D18 P3b (2026-12-21)
`--trees`: vẽ thêm mọi cây (work/<t>/trees.json) thành đĩa tán bán kính r, màu theo loài; dùng cho `data/preview/p3b_lake.png`.
