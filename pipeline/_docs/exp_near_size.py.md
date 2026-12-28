# exp_near_size.py

Cập nhật: 2026-12-19

**Mục đích**: thí nghiệm kích thước Draco của near_detail: xuất một phần các `Near_*_NoCol.npz` với nhiều biến thể (bỏ NORMAL, lượng tử, làm tròn màu/uv...) và in byte theo vật liệu. Không nằm trong dây chuyền dựng.

Chạy: `blender -b -t 3 --python pipeline/exp_near_size.py -- base nonormal cs8 ...` (`EXP_STEP=n` lấy mỗi ô thứ n, mặc định 18; `EXP_CELLS="1_2,2_2"` chọn ô; kết quả `data/work/exp/*.glb`). Kết quả đo 2026-12-19 (tập con 8.4k nhà): NORMAL ~28 % dung lượng, uv ~25 %, màu ~24 %; lượng tử Draco `color`/`generic` KHÔNG có tác dụng (COLOR_0 là u8); `normal` 8→5 bit chỉ -3 %; `position` 14→12 -3 %.

## Liên quan
build_city.py (cùng cách dựng mesh từ npz), winunit.py (làm tròn màu/uv), citygen.py (MATS).
