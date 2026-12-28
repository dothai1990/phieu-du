# ab.sh

Cập nhật: 2026-12-19

**Mục đích:** Một dòng perf (kèm danh sách khung giật) cho so sánh A/B. Dùng: `sh tools/ab.sh <cổng> <q> <cam> "<&cờ=...>"`; cờ: trees=0 refl=0 ao=0 post=0 grass=0 shadow=0 dpr=<n> adapt=0 warm=0 tmidtris=1000000000.

**Lưu ý:** máy dùng GPU tích hợp chung màn hình — chỉ đo khi máy rảnh, không chạy song song với lượt chụp khác. Node lấy từ `$NODE` hoặc PATH.

## Bản đồ
- Một script ngắn, đọc thẳng file.

## Liên quan
- `shot.mjs` (mở Chrome/Edge headless, `--measure`, `--eval`), `../README.md` mục "Đo hiệu năng"

## Được dùng bởi
- Các vòng tối ưu fps (HANDOFF), agent đo hiệu năng.
