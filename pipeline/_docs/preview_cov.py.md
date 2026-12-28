# preview_cov.py

Cập nhật: 2026-12-19

**Mục đích**: ảnh Eevee kiểm độ phủ: `data/preview/cov_french.png` (mặt tiền Pháp) + `cov_alley.png` (tường hông hướng hẻm có cửa lõm). Dựng cảnh từ `Bldg_/Ground_/Near_*.npz` quanh 2 mục tiêu trong `data/work/cov_targets.json` (tạo bằng `cov_targets.py`), atlas `albedo_delit_2k.jpg` × màu đỉnh như `preview_win.py`. Chạy: `blender -b -t 3 --python pipeline/preview_cov.py`.

## Liên quan
preview_near.py (mats/soup_obj/render), preview_win.py (cùng cách dựng vật liệu atlas), cov_targets.py.
