# setup/ — cài đặt và chạy game

Cập nhật: 2026-12-18. Tài liệu người dùng (tracked): `../INSTALL.md`, `../docs/INSTALL.md`.

## File
| File | Việc |
|---|---|
| `install.py` | Installer: `play` / `pipeline` / `data` / `all`, `--check`, `--fetch`, `--tools-dir` |
| `play.py` | Server tĩnh 127.0.0.1 cho `web/`, tự chọn cổng từ 8765, mở trình duyệt; `/api/*` cho màn chọn nơi (D29) qua `regionapi.py` |
| `regionapi.py` | API máy nhà cho màn "Bạn muốn đến đâu?" và trang "Các vùng đã dựng": danh sách vùng, tìm nơi, ước tính, dựng vùng nền (`--run-job` ghi mã thoát) + tiến độ theo ô, dựng lại phần cũ, xóa (dời vào `_trash`); dùng chung với `web/serve.mjs` ([_docs/regionapi.py.md](_docs/regionapi.py.md)) |
| `make_data_manifest.py` | Ghi `data_manifest.json` từ `data/raw` |
| `fresh_clone_test.py` | Clone sạch (LFS) vào thư mục trống rồi chạy play check + server + tải asset (+ `--selftest`); chạy trước khi push ([_docs/fresh_clone_test.py.md](_docs/fresh_clone_test.py.md)) |
| `blender_path.py` | In đường dẫn blender.exe (env `BLENDER` hoặc `local_paths.json`) |
| `tools.lock.json` | URL, kích thước, sha256 của Blender 4.5.18 và commit BlenderGIS |
| `data_manifest.json` | sha256 + size của từng file `data/raw` (74 file) |
| `local_paths.json` | (git-ignore) đường dẫn Blender trên máy này, do `install.py pipeline` ghi |

## Liên kết
- `install.py` đọc `tools.lock.json`, `data_manifest.json`, `../web/assets/manifest.json`; gọi `../pipeline/fetch_*.py` khi `--fetch`; ghi `local_paths.json`.
- `blender_path.py` đọc `local_paths.json`; dùng cho `pipeline/landmarks/blend.sh` (sau khi sửa).
- Logic tải đoạn chép từ `../pipeline/fetch_chunked.py` (không import, để pipeline đổi độc lập).
- `.gitattributes` (LFS) và `.gitignore` ở gốc repo quyết định file nào vào repo.
