# flickrun.mjs (tools)
Cập nhật: 2026-12-24

Bản sao shot.mjs cho eval dài: `--cdpt=<giây>` thời hạn mỗi lệnh CDP (mặc định 150), `--pngdir=<thư mục>` lưu các dòng `PNG:<tên>:<base64>` của kết quả eval thành ảnh. Dùng với flick2.js.

## Liên quan
shot.mjs, flick2.js.

**Cập nhật: 2026-12-29**: dọn hồ sơ Chrome tạm. Lúc khởi động xoá các thư mục `hg-shot-*`/`hg-pm-*` trong os.tmpdir() cũ hơn 3 giờ (đổi tên được mới xoá — Chrome còn giữ file thì Windows không cho đổi tên, nên không đụng lượt đang chạy); hồ sơ của chính lượt chạy bị xoá ở `finally`, `process.on('exit')`, và SIGINT/SIGTERM (taskkill /T Chrome rồi xoá). Lượt bị `taskkill /F` thì lượt sau dọn. Khoá GPU: dùng `tools/gpulock.sh` ([gpulock.sh.md](gpulock.sh.md)).
