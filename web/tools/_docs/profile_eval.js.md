# profile_eval.js

Cập nhật: 2026-12-19

**Mục đích:** Đoạn JS chạy trong trang qua `shot.mjs --eval=@tools/profile_eval.js`: thời gian từng pass (composer, bóng, phản chiếu) + số tam giác.

**Lưu ý:** máy dùng GPU tích hợp chung màn hình — chỉ đo khi máy rảnh, không chạy song song với lượt chụp khác. Node lấy từ `$NODE` hoặc PATH.

## Bản đồ
- Một script ngắn, đọc thẳng file.

## Liên quan
- `shot.mjs` (mở Chrome/Edge headless, `--measure`, `--eval`), `../README.md` mục "Đo hiệu năng"

## Được dùng bởi
- Các vòng tối ưu fps (HANDOFF), agent đo hiệu năng.
