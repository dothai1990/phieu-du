# blend.sh

Cập nhật: 2026-12-19

Lệnh chạy Blender 4.5.18 portable không giao diện: `-b -t 4 --python <script> -- <args>`.

## Bản đồ
- Lấy đường dẫn Blender từ `python setup/blender_path.py` (env `BLENDER` hoặc `setup/local_paths.json` do `setup/install.py pipeline` ghi) → `exec`. Không còn đường dẫn cứng theo máy.

## Liên quan
- `setup/blender_path.py`, `setup/install.py` (cài Blender portable).

## Được dùng bởi
- README các thư mục landmarks/pigeon.
