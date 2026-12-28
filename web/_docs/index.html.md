# index.html

(2026-12-18, SPEC D18) Tên app "Phiêu Du": `<title>` và `<h1>` màn hình bắt đầu; dưới tiêu đề có `<p id="region">` mặc định "Hà Nội · Hồ Gươm" (ui.setRegion ghi đè bằng `manifest.region`).

Cập nhật: 2026-12-19

Trang chính: importmap (three, three/addons/, three-mesh-bvh), canvas, màn hình bắt đầu/tạm dừng, bảng phím, nguồn dữ liệu.

## Bản đồ
- importmap
- #start #pause #hints #credits #hud

## Liên quan
- src/main.js, src/style.css

## Được dùng bởi
- serve.mjs

- 2026-12-18 (D22): hai bộ chọn chất lượng (màn bắt đầu + tạm dừng) có thêm nút "Tối đa" (`data-q="max"`, tooltip "Cho máy tính mạnh").

- Bảng phím #hints (D26): W/S tiến lùi · A/D sang trái, sang phải · Chuột xoay hướng · Giữ chuột trái nhìn quanh · Space bay lên · Shift hạ xuống · Cuộn gần, xa · R · H · Esc

- (2026-12-19, D27) thêm `#edgehint` trong `#hud` (dòng nhỏ "Hết khu vực", opacity do ui.setEdge).

## D18 S3 (2026-12-21)
- Thêm `#regionrow` ('Khu vực', `[data-regions]`) và `#spawnrow` ('Xuất phát', `[data-spawns]`), mặc định ẩn.

## D18 S3 (2026-12-21)
- Màn bắt đầu thêm hàng chọn: `#regionrow` (nút trong `[data-regions]`, từ `manifest.regions`) và `#spawnrow` (`[data-spawns]`, từ `region.spawns`), cả hai `hidden` khi chỉ có <= 1 mục; hàng "Nhân vật" `[data-chars]` + `#charnote` (D19). Mã điều khiển: ui.js `setRegions/setSpawns/setChars`. Cập nhật: 2026-12-21

## D29 màn "Bạn muốn đến đâu?" (Cập nhật: 2026-12-23)
- Thêm `<link src/startscreen.css>` và `<section id="where" hidden>` trước `#start`: `h1`, `#wPick` (`#wList` thẻ nơi đã dựng theo thành phố, form `#wSearch` + `#wQ` placeholder "Gõ tên một nơi, ví dụ Hồ Gươm" + nút "Tìm", `#wMsg`), `#wAsk`, `#wBuild` (JS vẽ). Điều khiển: `src/startscreen.js`.
- Hàng nút cuối `#start` thêm `#btnWhere` "Đi nơi khác" (về màn chọn nơi).

## 2026-12-24
`#where` thêm `#wManageLink` (nút "Các vùng đã dựng" dưới ô tìm), `#wManage` (trang quản lý), `#wBuild` có lớp `wwide`. Menu bắt đầu + tạm dừng có nút `[data-regions]` (ẩn tới khi có server máy nhà, `startscreen.wireWhereLink`).
