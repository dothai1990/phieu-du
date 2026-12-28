# matrix.sh

Cập nhật: 2026-12-19

**Mục đích:** Bảng 4 góc (overview, street, thaprua, thehuc) × Thấp/Cao; mỗi ô chờ 4 s sau sẵn sàng rồi đo 5 s (dùng m3.js). Đóng Chrome khác trước khi đo. Dùng: `sh tools/matrix.sh <cổng> [lần] ["&cờ"]`.

**Lưu ý:** máy dùng GPU tích hợp chung màn hình — chỉ đo khi máy rảnh, không chạy song song với lượt chụp khác. Node lấy từ `$NODE` hoặc PATH.

## Bản đồ
- Một script ngắn, đọc thẳng file.

## Liên quan
- `shot.mjs` (mở Chrome/Edge headless, `--measure`, `--eval`), `../README.md` mục "Đo hiệu năng"

## Được dùng bởi
- Các vòng tối ưu fps (HANDOFF), agent đo hiệu năng.
