# fresh_clone_test.py

Cập nhật: 2026-12-19

**Mục đích:** kiểm "máy mới có chơi được không" trước khi push: clone repo (chỉ phần đã commit) vào thư mục trống kèm LFS, rồi chạy như người dùng mới.

**Dùng:** `python setup/fresh_clone_test.py [--dest DIR] [--selftest] [--keep]`. Mặc định clone vào thư mục tạm `phieudu-clone-*`, xong thì xóa (giữ lại bằng `--keep`).

**Các bước:** `git clone --no-local` → `git lfs pull` → **chặn file chữ có byte NUL** trong `web/` (file bị commit khi đang ghi dở — đã từng làm game kẹt "Đang tải", 2026-12-18) → **`node --check` mọi `web/src/*.js`** (nếu có Node) → `install.py play --check` → bật `play.py --no-open` ở cổng trống từ 8840 → tải `assets/manifest.json` và từng file trong `files` (báo lỗi nếu còn là file con trỏ LFS) → `--selftest`: chạy `web/tools/shot.mjs ... --selftest` (cần Node + Chrome/Edge; Node lấy từ biến môi trường NODE, rồi PATH).

**Lưu ý:** clone chạy với `GIT_CLONE_PROTECTION_ACTIVE=false` vì Git 2.45.1 chặn nhầm hook LFS.  chỉ kiểm phần đã commit — sửa chưa commit sẽ không có trong bản clone (script có in cảnh báo). Không kiểm bước `pipeline` (tải Blender ~400 MB) — chạy riêng `install.py pipeline` trên máy mới nếu cần dựng lại.

## Bản đồ
- `run()` · `free_port()` · `main()`: clone → lfs pull → play check → server → tải asset → selftest tùy chọn

## Liên quan
- `setup/install.py` (bước play), `setup/play.py`, `web/tools/shot.mjs`, `web/assets/manifest.json`

## Được dùng bởi
- Quy trình push (HANDOFF mục GitHub): chạy trước khi push lên repo `phieu-du`.


## Ghi chú 2026-12-19
- Quét byte NUL cả `web/`, `pipeline/`, `setup/` (thêm .py/.sh). Kiểm cú pháp JS bằng bản sao `.mjs` (Node cũ coi .js là CommonJS); không có Node thì in "JS syntax check skipped".
- Đọc kết quả lệnh con bằng UTF-8 (tiêu đề game có tiếng Việt; bảng mã mặc định Windows không đọc được).
