# grade_refs.py

Ảnh tham chiếu màu cho D31 (chỉnh màu theo ảnh thật ban ngày Hà Nội).

- `python web/tools/grade_refs.py fetch` — tìm trên Wikimedia Commons (5 truy vấn: Hồ Gươm, Đinh Tiên Hoàng, phố cổ, Hàng Gai), lấy ảnh ngang ≥ 1200 px giấy phép CC/PD, bản 1280 px, ghi nguyên tử vào `data/raw/grade_refs/` + `refs.json` (tên, tác giả, giấy phép, link). CHỈ để máy, không commit.
- `python web/tools/grade_refs.py refstats` / `stats <ảnh...>` — thu về 256 px, bỏ 30 % trên (trời), in: độ sáng trung bình, p2/p98 (điểm đen/trắng), bão hòa HSV, R/G, B/G. Dùng để so ảnh game (`web/_shots/look/*.png`) với ảnh thật.
- Kết quả 2026-12-23 (14 ảnh): luma 0,377, p2 0,052, p98 0,846, sat 0,27, R/G 1,05, B/G 0,87.
- Cần Pillow + numpy. Liên quan: `web/src/config.js` (`CFG.look`), `web/src/stage.js` (chỉnh màu).
