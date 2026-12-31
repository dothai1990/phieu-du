# check_trees.py
Cập nhật: 2026-12-21

**Mục đích**: kiểm cây chèn (`src=infill` trong data/work/trees_debug.json): cách mặt nhà >= 2,6 m (scene z = -y Blender) và cách nhau >= 12 m; thoát 1 nếu vi phạm.

## Liên quan
trees.py, build_trees.py; đọc data/work/prep.pkl.

## D18 P3b (2026-12-21)
Thêm chế độ `--tiles a,b|all-built [--region] [--work]`: đọc `trees_debug.json` + `prep.pkl` của từng tile; gốc nằm trong rect, không gốc trùng giữa 2 tile, giãn cách trên HỢP mọi tile (kể cả mép) theo `styles.SPACING` của loại thấp ưu tiên hơn, infill ≥ 2,6 m / shore + park ≥ 1,5 m cách mặt nhà. Không tham số = chế độ v1 cũ.

## Đường phố thật (D31, 2026-12-23)
- Biết nguồn `row` (hạng/giãn cách lấy từ trees.py `ROW_SPACING`); giới hạn mặt nhà của `row` = 1,5 m như shore/park.


## D31/D29 hook (2026-12-24)
Cây hàng phố `row` (trees.py, D31): spacing/rank đã nhận; thêm kiểm khoảng cách tới mặt tiền >= mức nhỏ nhất của `ROW_CLASS` (2,0 m).

- 2026-12-30: chế độ `--tiles` kiểm thêm trần cao trong tầm nhìn địa danh (`trees.sight_cap`, đọc `trees.json` của tile), in số cây trong vòng trần.
