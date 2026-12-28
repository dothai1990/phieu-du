# fetch_iconic_refs.py

Cập nhật: 2026-12-25 (vòng 3 công trình: LOD, texture nhỏ, 4 mô hình điểm)

Tải 1 ảnh tham chiếu giấy phép tự do cho mỗi công trình ưu tiên 1 (Wikimedia Commons): ảnh P18 của Wikidata nếu có, không thì tìm trên Commons theo `QUERY`. Chỉ nhận CC0 / CC BY / CC BY-SA / public domain, ảnh ngang.

## Bản đồ
- `get`: UA chung, nghỉ 1,5 s mỗi lượt, 429/503 thì lùi 20/40/… s.
- `main`: bỏ qua node đã có jpg (chạy lại = làm tiếp); ghi `data/raw/landmarks/refs/iconic/<Node>.jpg` + `refs.json` (trang file, tác giả, giấy phép).
- Lượt 2026-12-24: có 8/12 (thiếu Tháp Hòa Phong, Đền Bà Kiệu, Tòa án Tối cao, Bưu điện Lê Thạch — ảnh tìm ra là PDF nên đã xóa).

## Liên quan
- `inventory.json` (danh sách node + wikidata).

## Được dùng bởi
- `iconic_cmp.py` (ảnh ghép), ghi công trong `docs/research/landmarks.md`.

## Vòng 3 (2026-12-25)
- `python pipeline/landmarks/fetch_iconic_refs.py <Node ...>`: tải cho các node chỉ định (mọi mức ưu tiên); không đối số = ưu tiên 1 như cũ. `QUERY` thêm 4 mục điểm; `TALL` = tượng (nhận ảnh dọc).
- Tìm tự động ra ảnh sai (Lý Thái Tổ ở Kiến Sơ, trang PDF cho Lê Thái Tổ) → ảnh vòng 3 chọn tay bằng tìm kiếm Commons rồi `info()` + tải (giấy phép kiểm tự động), ghi `refs.json` khóa `<Node>`, `<Node>_2`, `<Node>_3`.
