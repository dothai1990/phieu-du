# shot.mjs

Cập nhật: 2026-12-19

Công cụ dev: mở Chrome headless, chờ game sẵn sàng, chụp màn hình qua DevTools, gom lỗi console, in kết quả selftest.

## Bản đồ
- send/evaluate
- vòng chờ __app.ready / __selftest
- `--eval=<js đã encodeURIComponent | @tệp.js>`: chạy một biểu thức/async IIFE trong trang sau khi sẵn sàng, in `eval: <kết quả>` (dùng để đo/thử trong trang)

## Liên quan
- Chrome

## Được dùng bởi
- chạy tay (tools/)

## Ghi chú
- Mặc định dùng GPU máy (in `gpu:`); `--soft` ép SwiftShader. `--measure=N` in `perf:` (fps, avgMs, p95Ms, maxMs) sau N giây, không giới hạn vsync.


## Ghi chú 2026-12-18
- Trình duyệt: env `CHROME`, không có thì tự tìm Chrome (Program Files, x86) rồi Edge — máy mới không cần cài Chrome.

**Cập nhật: 2026-12-24**: đợi Chrome mở cổng gỡ lỗi tới 120 s (240 × 0,5 s, trước 30 s) — máy bận Blender làm Chrome khởi động chậm, lượt chụp hỏng "reading find".

**Cập nhật: 2026-12-29**: dọn hồ sơ Chrome tạm. Lúc khởi động xoá các thư mục `hg-shot-*`/`hg-pm-*` trong os.tmpdir() cũ hơn 3 giờ (đổi tên được mới xoá — Chrome còn giữ file thì Windows không cho đổi tên, nên không đụng lượt đang chạy); hồ sơ của chính lượt chạy bị xoá ở `finally`, `process.on('exit')`, và SIGINT/SIGTERM (taskkill /T Chrome rồi xoá). Lượt bị `taskkill /F` thì lượt sau dọn. Khoá GPU: dùng `tools/gpulock.sh` ([gpulock.sh.md](gpulock.sh.md)).
