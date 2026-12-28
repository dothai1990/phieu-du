# core.py

Cập nhật: 2026-12-23

**Mục đích**: phần dùng chung: đường dẫn, ghi atomic, dấu vân tay, marker bước, file tiến độ, hủy, chạy tiến trình con, khóa Blender.

**Bản đồ**: `state_dir/stage_dir`, `write_json_atomic` (newline \n, thử lại khi Windows khóa file), `sha256_file`, `fp_files` (đường dẫn + cỡ + mtime), `fp_bytes`, `newest`, `read_marker/write_marker/marker_ok`, `Progress` (log tiếng Anh + JSON tiến độ, nhịp 5 s bằng thread, `pct` theo trọng số = giây ước tính, `cancel_path`), `run_cmd` (Popen BELOW_NORMAL, log vào file, đọc dòng mới mỗi 1 s, hủy → terminate), `find_blender` (biến `BLENDER` hoặc `../tools/blender/blender-4.5*/blender.exe`), `BlenderLock` (mkdir `data/work/.blender.lock`, chờ kiểm mỗi phút, mặc định tối đa 180 phút), `Cancelled`, `StepError(msg, vi)`.

## Liên quan
`steps.py`, `cli.py`, README mục "Hợp đồng tiến độ".

## Giao diện dựng vùng (2026-12-24)
`Progress` thêm `tiles` (khóa ô "x_y" → wait|download|build|check|done|fail|shared; `set_tiles(keys, state, write=True)`), `waiting` (BlenderLock bật khi khóa bận, tắt khi lấy được), `summary` (bước summary ghi). `doc()` có thêm `waiting`, `tiles: [{k, s}]`, `summary`.
