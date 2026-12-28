# serve.mjs

Cập nhật: 2026-12-23

Server tĩnh nhỏ (đúng MIME cho glb/wasm/js/json/ktx2). Cổng mặc định 8765, bận thì thử cổng kế.

## Bản đồ
- listen(port, tries)
- kiểm tra đường dẫn: `file === root` hoặc `startsWith(root + path.sep)` (chặn thư mục anh em như `web-secret`); luồng đọc file có `.on('error')` -> hủy phản hồi

- D29 `api(req, res)`: mọi `/api/*` → sinh `python setup/regionapi.py api` (mảng đối số, không shell, `windowsHide`), gói `{method, path, port, headers{host, origin, content-type}, body}` qua stdin, trả `{status, body}` của helper; thân > 8 KB bị cắt (helper trả lỗi); quá 170 s → 504. Python: env `PYTHON`, mặc định `python` (Windows) / `python3`.

## Liên quan
- node:http, node:child_process; `setup/regionapi.py` (toàn bộ luật API: chỉ máy này, một việc dựng một lúc)

## Được dùng bởi
- chạy tay

## 2026-12-24
Chờ trợ giúp API tối đa 320 s (xóa vùng chạy lại write_manifest); câu lỗi "Chưa kết nối được, thử lại sau.". Điểm cuối mới (`/api/manage`, `/api/rebuild`, `/api/delete`) đi cùng đường `api()` sang `setup/regionapi.py`.
