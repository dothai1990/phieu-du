# preview.py

Cập nhật: 2026-12-19

Nhập lại glb vào Blender sạch (cũng là kiểm file), dựng trời/nắng/nền, render PNG Eevee Next vào `data/preview/`.

## Bản đồ
- `setup_world`, `render`, `setup_view`; bảng `V` góc nhìn từng công trình; nhánh `pigeon` exec `pipeline/pigeon/preview_pigeon.py`.
- Chạy: `... preview.py -- landmarks|pigeon`.

## Liên quan
- `web/assets/landmarks.glb` hoặc `pigeon.glb`.

## Được dùng bởi
- Người dùng/kiểm tra bằng mắt; không file nào import.
