# iconic_inventory.py

Cập nhật: 2026-12-25 (vòng 3 công trình: LOD, texture nhỏ, 4 mô hình điểm)

Lập danh sách công trình biểu tượng trong vùng ha-noi từ ảnh chụp OSM `data/raw/osm/ha-noi/base_20261217` (không tải mạng).

## Bản đồ
- `ITEMS`: danh sách tay (node glb, tên, id OSM, wikidata, ưu tiên 1–3, lý do). `site` = đường viền khu (Metropole): lấy mọi nhà có tâm nằm trong.
- `SKIPPED`: Hàm Cá Mập (đã phá, OSM không còn), Bảo tàng Lịch sử QG / Ô Quan Chưởng / chùa Quán Sứ (ngoài bbox).
- `_rings`: way lấy geometry; relation nối các way outer chung đầu mút thành vòng kín.
- `main`: ghi nguyên tử `data/raw/landmarks/inventory.json` (cho người + agent khác bỏ qua các nhà này; tọa độ cảnh x Đông, z Nam) và `iconic_osm.json` (vòng chân nhà theo tọa độ Blender x Đông, y Bắc, cho `iconic.py`).

## Liên quan
- `pipeline/geo.py` (`to_scene`, `to_blender`).

## Được dùng bởi
- `iconic.py`, `fetch_iconic_refs.py`; agent "mặt tiền thật quanh hồ" đọc `inventory.json` để bỏ qua.

## Vòng 3 (2026-12-25)
- `LyThaiToStatue` thêm `w704153598` (bệ tượng, thành phố đang vẽ hộp 3,3 m), `Nha48HangNgang` thêm `w1510707032` (lô nhà ống chứa điểm). Hai id này vào `data/raw/landmarks/ha-noi/inventory.json` (chạy lại `inventory.py --region ha-noi --wikidata`) → zone.py bỏ 2 hộp → CẦN dựng lại ô chứa chúng.
