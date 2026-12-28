# thehuc_cmp.py

Cập nhật: 2026-12-19

**Mục đích:** Ghép ảnh so sánh "ảnh thật | ảnh dựng" cho cầu Thê Húc: đọc `data/preview/thehuc_v_<view><hậu tố>.png` (từ thehuc_preview.py) và ảnh Commons đã cache, ghi `data/preview/thehuc_cmp_<n><hậu tố>.png`.

**Lưu ý:** Dùng: `python pipeline/landmarks/thehuc_cmp.py <hậu tố> [n ...]`. Bảng n → (ảnh, góc nhìn, khung cắt) nằm đầu file.

## Bản đồ
- Bảng ghép · hàm ghép ảnh bằng PIL.

## Liên quan
- `thehuc_preview.py`, `data/raw/landmarks/refs/thehuc/`

## Được dùng bởi
- Vòng so ảnh khi dựng lại cầu (D24 landmarks)
