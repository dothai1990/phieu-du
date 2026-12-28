# play.py

Cập nhật: 2026-12-23

## Bản đồ
- `Handler.translate_path`: realpath rồi bắt buộc nằm trong `web/` (root + sep).
- `MIME`: .glb .wasm .js .mjs .json .hdr .exr .ktx2 .png .jpg ...
- `make_server`: thử cổng từ 8765 trở đi, chỉ bind 127.0.0.1.

- D29 `Handler._api` + `do_GET/do_POST`: đường `/api/*` → `regionapi.handle(method, path, headers, body, port)` (đọc ≤ 8 KB + 1), trả JSON; POST khác `/api/` → 405.

## Liên quan
- `setup/regionapi.py` (import qua `sys.path` thư mục `setup/`)
- `web/index.html`, `web/assets/`, `web/vendor/` (phục vụ nguyên trạng, thay `web/serve.mjs` khi không có Node)

## Được dùng bởi
- INSTALL.md; chạy tay.
