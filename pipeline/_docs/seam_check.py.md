# seam_check.py

Cập nhật: 2026-12-21

**Mục đích**: kiểm mép tile + sổ chủ sở hữu của bản dựng theo tile (P3a). Python + numpy, không Blender; đọc soup `data/work/<id>/tiles/<t>/cells/*.npz` (số thực chưa qua Draco).

**Vào/ra**: `python pipeline/seam_check.py [--region ha-noi] [--tiles 2_3,2_4,… | all-built] [--ledger-only]`; in kết quả, exit 1 nếu lỗi.

**Logic / vì sao**: (1) `Ground_Base_<t>` không vượt rect; mỗi 1 m dọc cạnh chung (±5 cm): phủ đúng "rect − hồ" cả hai phía, mỗi mẫu đúng 1 tam giác hợp hai tile (không hở, không chồng); hồ lấy từ snapshot nền. (2) Đường/lề/cỏ (`Ground_<ô>`): hợp hai tile phủ giống nhau ±4 mm hai bên cạnh — chỉ tính chuỗi ≥ 2 mẫu lệch (viền dải đường cắt chéo cạnh làm lệch 1 mẫu, không phải lỗi). (3) Sổ: không id nào 2 chủ; tập chủ trong prep.pkl = file sổ. Đã thử âm tính (bỏ ground một tile → báo lỗi).

## Bản đồ
`tris_of/tile_layers`, `cover_count`, `in_lake`, `check_seams`, `check_ledger`, `main`

## Liên quan
tilebuild.py, tiles.py, region.py, citygen.py (MI vật liệu)

## Được dùng bởi
quy trình P3a/P4 (S4: `seam_check`, `ledger_check` trong D18_PLAN mục 4)

## D18 P3b (2026-12-21)
Thêm mục 4 `check_cells` (mọi file ô nằm trong 4 ô của tile, không (loại, ô) nào ở 2 tile — gồm `Near_<ix>_<iz>`; `lots_debug.json`: chỉ nhà thuộc sổ của tile có lô, không nhà nào do 2 tile ghi) và mục 5 `check_wires` (`wires_debug.json`: cột đầu trong rect, nhịp không trùng giữa tile, bằng nhịp của dựng cả vùng từ `data/work/prep.pkl` v1 — không thiếu/thừa). `--work DIR` cho thư mục làm việc riêng.


## D31/D29 hook (2026-12-24)
D31 clutter: `CELL_RE` nhận thêm `Near_<ô>_Clut` / `_ClutW` (và tên cũ `Clut_`/`ClutW_`); ô chỉ có clutter (không có `Near_..._NoCol`) là hợp lệ, vẫn kiểm nằm trong ô của tile và không nằm ở 2 tile.
`check_wires`: chỉ so với `data/work/prep.pkl` khi vùng là ha-noi (hook D29 số 4). Bản tham chiếu `W.build` không có `near_out` nên không có span ngõ nhỏ (lane); span trên đường không hề có trong bản tham chiếu bị bỏ khỏi phép so (so cùng loại). Mọi kiểm khác giữ nguyên.


## Bản tham chiếu nhịp dây dựng trong bộ nhớ (2026-12-25)
Lỗi: seam_check FAIL 4 tile (-1_-2, -1_1, 0_-2, 0_1; 5 nhịp phố Lê Thái Tổ / Đinh Tiên Hoàng "missing"). Nguyên nhân: bản tham chiếu đọc `data/work/prep.pkl` (v1, 2026-12-23) — file này chỉ được viết lại khi chạy bước 'prep' v1, nên vẫn còn 66 nhà landmark mà zone.py giờ đã bỏ. Cột ở các nhịp đó chỉ có mặt tiền landmark trong 22 m → tile (prep mới, không landmark) bỏ cột, tham chiếu thì giữ. Tile đúng, tham chiếu cũ.
Sửa: `ref_prep(rc)` dựng prep cả vùng trong bộ nhớ từ OSM RAW v1 với luật zone hiện tại (giống `build_city.step_prep`, không cần Blender; `O.use_source(None)`, `O.use_view(None)`); không đọc `data/work/prep.pkl` nữa. Điều kiện có tham chiếu: ha-noi và có `rc.base_osm_dir()`.
Dòng tóm tắt `wires:` trước luôn in cứng "none missing" dù có lỗi; giờ in số thật: `wires: N spans of T tiles; whole-region reference M spans, K differ`, và dòng FAIL liệt kê `road <id> #<k> missing|extra`. `check_wires` trả về `(errs, n, nref, nmiss)`.
Kiểm: sau sửa 47/47 nhịp khớp, PASS; tính lại nhịp của cả 72 tile từ prep.pkl của tile bằng wires.py hiện tại = wires_debug.json (không cần dựng lại tile).
