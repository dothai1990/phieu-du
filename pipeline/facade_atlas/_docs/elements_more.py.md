# elements_more.py

Cập nhật: 2026-12-19

**Mục đích:** Bảng thứ hai các phần tử cửa chọn tay (cùng định dạng hàng với `make_elements.ROWS`): mã ô, loại (window_french…), số ảnh tham chiếu, khung 4 góc theo ảnh rộng 1500 px, tùy chọn.

**Lưu ý:** Toạ độ theo bản xem rộng 1500 px của ảnh; thêm hàng rồi chạy lại make_elements → rectify → pack_atlas.

## Bản đồ
- Dữ liệu, không có hàm.

## Liên quan
- `make_elements.py` (gộp ROWS + ROWS2), `rectify.py`, `pack_atlas.py`, `data/raw/facade_refs/refs.json`

## Được dùng bởi
- `make_elements.py`

Cập nhật: 2026-12-21: thêm ROWS2 cho ảnh 060-072 (cửa nhôm, ban công, chớp Hội An) + bảng CITY (số ảnh -> thành phố). refs.json có trường `city` (đặt từ CITY/tiêu đề).

**2026-12-21**: bỏ dict CITY thừa (thành phố lấy từ refs.json `city`). Cập nhật: 2026-12-21
