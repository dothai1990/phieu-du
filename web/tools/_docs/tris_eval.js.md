# tris_eval.js

Cập nhật: 2026-12-19

**Mục đích:** Đoạn JS chạy trong trang (`--eval`): tam giác + draw call theo nhóm mesh trong khung nhìn.

**Lưu ý:** máy dùng GPU tích hợp chung màn hình — chỉ đo khi máy rảnh, không chạy song song với lượt chụp khác. Node lấy từ `$NODE` hoặc PATH.

## Bản đồ
- Một script ngắn, đọc thẳng file.

## Liên quan
- `shot.mjs` (mở Chrome/Edge headless, `--measure`, `--eval`), `../README.md` mục "Đo hiệu năng"

## Được dùng bởi
- Các vòng tối ưu fps (HANDOFF), agent đo hiệu năng.
