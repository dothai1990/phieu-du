# flybot.sh (tools)

Cập nhật: 2026-12-31

Lệnh duy nhất để chạy bot bay kiểm: `sh web/tools/flybot.sh [tùy chọn]` (từ đâu cũng được, tự `cd` về gốc repo).

## Lệnh
```sh
sh web/tools/flybot.sh --quick              # lấy mẫu: 8 ô + 2 ô v1, q=high
sh web/tools/flybot.sh                      # cả vùng: 72 ô + 9 ô v1
sh web/tools/flybot.sh --tiles=0_0,-1_2     # chỉ các ô này (v1:i_j cho ô v1, i,j = 0..2)
sh web/tools/flybot.sh --q=low|max          # mức chất lượng khác
sh web/tools/flybot.sh --report --run=TÊN   # chỉ ghép lại báo cáo từ các ô đã xong (không cần GPU)
```
Khác: `--no-v1`, `--run=TÊN` (mặc định `quick-<q>` / `full-<q>`, có `-sel` khi `--tiles`), `--fresh` (xoá lần chạy cũ), `--batch=N`, `--size=1600x900`, `--port=8874`.

## Làm gì
- Lấy khoá GPU (`tools/gpulock.sh`) cho TỪNG đợt (24 ô / 9 ô v1), nhả giữa các đợt để việc GPU khác chen vào.
- Gọi `flybot.mjs`; mã 3 = còn việc → chạy tiếp; lỗi → thử lại, quá 3 lần liền thì dừng.
- Chạy lại cùng lệnh sau khi mất điện = chạy tiếp (ô đã có `tiles/<ô>.json` được bỏ qua; ô hỏng 2 lần được thử thêm 1 lần mỗi lượt chạy script, nhờ `FLYBOT_SESSION`).

## Liên quan
- `flybot.mjs` ([flybot.mjs.md](flybot.mjs.md)), `gpulock.sh` ([gpulock.sh.md](gpulock.sh.md)).
- Biến môi trường: `NODE`, `PYTHON`, `CHROME`.
