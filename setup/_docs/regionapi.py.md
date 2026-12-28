# regionapi.py

Cập nhật: 2026-12-24 (giao diện dựng vùng)

API máy nhà cho màn "Bạn muốn đến đâu?" và trang "Các vùng đã dựng". Dùng chung: `setup/play.py` gọi thẳng `handle()`; `web/serve.mjs` chạy `python setup/regionapi.py api` mỗi yêu cầu (gói JSON qua stdin, trả `{status, body}`). Trạng thái việc dựng nằm trong `data/work/jobs/` nên tắt/bật server vẫn còn, hai server thấy cùng một việc. Chỉ thư viện chuẩn.

## Bản đồ
- `handle(method, path, headers, body, port)` → `(status, dict)`; bảng `routes`. Chặn: Host phải là `127.0.0.1:<port>`/`localhost:<port>`, Origin (nếu có) cũng vậy → 403; POST phải `Content-Type: application/json` → 415; thân ≤ 8 KB.
- Điểm cuối: `GET /api/regions` (manifest, thumb), `POST /api/resolve {q}` (`_resolve`: id có config mà manifest chưa có → `resume_region_id` = vùng dựng dở, `existing_region_id` = null), `POST /api/estimate {lat, lon, name, sizeKm}`, `POST /api/build {lat, lon, name, sizeKm?, id?, confirmHome?}` → `{jobId}` (409 khi đang có việc), `GET /api/build` → `{job}`, `POST /api/build/cancel`, `GET /api/manage` (`manage_view`: CLI `--regions-json` + `playable` + việc hiện tại), `POST /api/rebuild {id, confirmHome}` (dựng lại phần cũ: lấy điểm + tên từ `--regions-json`, thêm `--id`; vùng chính cần `confirmHome`, khi đó thêm `--publish-protected`), `POST /api/delete {id, confirmHome}` (CLI `--delete-region`; 409 khi đang dựng).
- `SIZES` 0,2–3 km. Lệnh dựng: `--yes --pick-lat= --pick-lon= --name= --progress-json= --lock-wait=720 [--id=] [--size-km=] [--publish-protected]` (dạng `--opt=giá trị`, mảng đối số, không shell).
- Chạy việc: `_start_job` (khóa `data/work/jobs/.start.lock` bằng mkdir để hai lần bấm không ra hai việc) ghi `<jobId>.job.json {args, progress}`, chạy nền `regionapi.py --run-job <file>` (`_spawn_detached`: BELOW_NORMAL + DETACHED + NEW_PROCESS_GROUP; POSIX nice 10). `run_job` chạy CLI (BELOW_NORMAL + NO_WINDOW), chờ, ghi mã thoát vào `<progress>.exit`.
- `_job_view`: đọc tiến độ; còn "running" mà runner đã chết → mã thoát: 0 done, 4 hoặc có `.cancel` → cancelled, 1/2/3/5 → error với câu `EXIT_VI`; không có mã (tắt máy) → "Việc dựng bị dừng giữa chừng, bấm Thử lại để dựng tiếp.". Luôn thêm `logLines` = 15 dòng cuối `<jobId>.log`.
- Giả (`fake: true`, UI `?fakebuild=1`): `_fake_resolve`, `_fake_estimate`, `fake_job` = cùng JSON với CLI thật (11 bước, bản đồ 16 ô có 2 ô dùng chung, chờ máy rảnh, dựng từng ô, tóm tắt); `fakeFail` (UI `&fakefail=1`) → dừng ở bước cửa hàng với lỗi Overpass. `FAKE_STEP_S` (mặc định 4 s/bước). Xóa ở chế độ giả không làm gì.
- `pid_alive` dùng ctypes trên Windows (không dùng `os.kill(pid, 0)`: trên Windows lệnh này giết tiến trình).

## Được dùng bởi
`setup/play.py` (`handle`, `MAX_BODY`), `web/serve.mjs` (`api` qua stdin), `web/src/startscreen.js` + `builder.js` (các điểm cuối).

## Liên quan
`pipeline/makeregion/cli.py` + `manage.py` — qua: hợp đồng tiến độ trong `pipeline/makeregion/README.md`.
