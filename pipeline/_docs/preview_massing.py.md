# preview_massing.py

Cập nhật: 2026-12-23

**Mục đích**: ảnh kiểm D31 "phá khối hộp": Eevee dựng ô Bldg_ + Ground_ (không Near_) của 2 thư mục work (trước `MASS=0` / sau) từ 3 độ cao: phố 2 m, mái 40 m, chim 120 m, cùng một chỗ ở Phố Cổ; ghép `massing_compare.png` (hàng: phố, mái, chim; trái trước, phải sau).

## Bản đồ
- `load(work, rid, tiles, coll)` — đọc npz ô (màu đỉnh), trả vị trí đỉnh nhà.
- `street_spot(pos, ...)` — lưới chiếm chỗ 1 m từ tam giác nhà > 2 m, chọn điểm trống có đường thẳng trống dài nhất (= một con phố) + hướng nhìn.
- `cam_at`, `main`.

Chạy: `blender -b -t 3 --python pipeline/preview_massing.py -- --before data/work/massing_before --after data/work/massing --tiles -1_-3,0_-3` → `data/preview/massing_*.png`. Mặt tường chỉ là màu đỉnh (không có shader web: không cửa sổ vẽ).

## Liên quan
massing.py, tiles.py (`rect_of`), build_city.py (dựng tile vào `--work`).

## Được dùng bởi
(chạy tay)
