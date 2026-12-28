# fetch_chunked.py

Cập nhật: 2026-12-19

**Mục đích:** tải file lớn theo từng đoạn HTTP Range 32 MB. Proxy công ty cắt kết nối sau ~50 MB (Invoke-WebRequest và BITS đều đứt).

**Dùng:** `python -I pipeline/fetch_chunked.py <url> <dest>`. Ghi `<dest>.part`, xong đổi tên thành `<dest>` và tạo `<dest>.done`. Chạy lại = tải tiếp từ byte đang có; có `.done` thì bỏ qua.

**Vì sao Python:** `ssl.create_default_context()` trên Windows đọc kho chứng chỉ hệ thống (có CA của proxy) và không kiểm tra thu hồi chứng chỉ → không cần tắt kiểm tra TLS (curl trong bash lỗi CRYPT_E_NO_REVOCATION_CHECK).

**Lưu ý:** mỗi đoạn thử lại 5 lần; server phải hỗ trợ Range. Mỗi đoạn bắt buộc HTTP 206 + `Content-Range: bytes <have>-<end>/<total>` khớp + đủ số byte; proxy trả 200 + cả file thì coi là lỗi (không ghi nối, tránh hỏng file). Trước khi đổi tên và tạo `.done` kiểm kích thước `.part` = `total`, lệch thì thoát (xóa `.part` rồi chạy lại).

## Bản đồ
- `req()` · tính `total` · vòng tải đoạn · đổi tên + `.done`

## Liên quan
- README gốc mục "Công cụ"; `docs/BUILD.md` (lệnh tải Blender)

## Được dùng bởi
- Tải Blender 4.5.18 portable (2026-12-17); agent pipeline cho file > 50 MB.
