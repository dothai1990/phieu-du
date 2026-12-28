# ui.js

Cập nhật: 2026-12-21

Lớp giao diện: màn hình bắt đầu/tạm dừng, thanh tải, bảng phím, nguồn dữ liệu, độ cao, nút chất lượng. Chữ tiếng Việt ngắn.

## Bản đồ
- UI: setProgress, ready, showError, setRegion(r) (dòng vùng dưới tiêu đề, lấy từ `manifest.region`: chuỗi hoặc {name|title}), setQuality, panel, setCredits, mode, setAlt (chỉ ghi DOM khi số độ cao đổi)

## Liên quan
- index.html (id phần tử)

## Được dùng bởi
- main.js

- 2026-12-18 (D22): không đổi code; nút "Tối đa" (`data-q="max"`) thêm trong index.html, ui.setQuality bật theo `data-q`.

- (2026-12-19, D27) `setEdge(pressing, nowMs, hold)`: dòng "Hết khu vực" (`#edgehint` trong index.html, style nội tuyến) hiện khi chim ép sát biên, mờ dần ~1,5 s sau khi rời; không có banner.

## D19 chọn nhân vật (Cập nhật: 2026-12-21)
- `setChars([{id,name,note}], current)` dựng hàng nút trong `[data-chars]` (index.html, màn hình bắt đầu), `setChar(id)` đánh dấu + hiện dòng ghi chú `#charnote`; `onChar(id)` do main.js gán.

## D18 S3 (2026-12-21)
- `setRegions(list,current)`, `setSpawns(list,current)`, `setSpawn(id)`, `onRegion`, `onSpawn`: hàng 'Khu vực' / 'Xuất phát' ở màn bắt đầu, ẩn khi <= 1 mục.
