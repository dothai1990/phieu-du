# walldetail_pack.py

Cập nhật: 2026-12-23

**Mục đích**: dựng `web/assets/walldetail/` cho walldetail.js: tải bộ ảnh ambientCG (CC0) 1K, lấy Color / NormalGL / Roughness, xếp thành dải dọc.

## Bản đồ
- `LAYERS`: (mã ambientCG, mét mỗi ô, vai trò); thứ tự = số lớp trong shader. Đổi lớp = sửa đây + chạy lại (cache zip ở `data/raw/textures/wd_<mã>.zip`).
- `highpass()`: ảnh màu chia cho bản mờ (Gaussian 128 px trên bản ghép 3×3 để mép liền) rồi nhân màu trung bình → hết mảng sáng/tối lớn lộ lặp.
- Xuất `alb_1024.jpg`, `alb_512.jpg` (màu sRGB), `nr_1024.jpg`, `nr_512.jpg` (R,G = pháp tuyến GL, B = độ nhám), `meta.json` (mã, mét, màu trung bình tuyến tính, nguồn).

## Lệnh
`python web/tools/walldetail_pack.py` (cần Pillow + numpy, mạng tới ambientcg.com). Kết quả 2026-12-23: 3,74 MB.

## Được dùng bởi
web/src/walldetail.js (đọc ảnh + meta.json)
