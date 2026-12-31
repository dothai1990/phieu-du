# iconic_metropole.py

Cập nhật: 2026-12-30 (dựng lại Metropole theo các khối building:part OSM)

Mô hình tay khách sạn Sofitel Legend Metropole (node `Metropole`). Chạy trong Blender; `iconic.py` gọi qua `BUILDERS['Metropole']` (lambda `__import__`, nạp muộn). Node vẫn nằm trong `iconic.MULTI` (nhận mọi vòng chân nhà), nhưng khối nhà lấy từ các way `building:part` trong `data/raw/landmarks/ha-noi/footprints.json` (`Metropole.parts`, cùng hệ tọa độ Blender với `iconic_osm.json`; đổi về tọa độ cục bộ bằng `k.B.origin`).

## Bản đồ
- `SPEC` theo id part:
  - `w910882959`: cánh cổ phố Ngô Quyền (OSM 4 tầng) = trệt 4,8 + 2 tầng 4,0 + mái mansard đá 4,2 m có cửa mái.
  - `w910882960`: cánh cổ phố Lê Phụng Hiểu (OSM 3 tầng) = trệt + 1 tầng + mansard 3,8.
  - `w910882958`: cánh Opera Wing (1996, OSM 7 tầng, mái mansard) = trệt 4,6 + 5 tầng 3,4 + mansard 3,8 (`verify` số tầng).
  - `w1233792153`, `w1233792152`: khối trong sân (4 / 2 tầng OSM), trắng, mái bằng lan can.
  - Mọi cánh: tường trắng, cửa chớp xanh đậm (`shutter_g`), mái đá xám (`slate`).
- `metropole(k, rings)`: dựng từng cánh bằng `iconic.facade`; mái che sắt + kính trên cửa chính phố Ngô Quyền (giữa mặt tây của cánh cổ). Thiếu part → quay về `iconic.metropole` cũ.
- Tam giác LOD0: 36 542 (ngân sách `BUDGET_HAND` 40k).

## Vì sao trước đây Metropole là khối kính tối (2026-12-29)
- Kiểm kê vùng (`inventory.py`, đọc bởi `zone.py`) chỉ ghi id `site` `w1582903175` (vùng landuse/tourism=hotel, không phải nhà). Các way nhà `w37933426` (cả khối 122×96 m, Google cao 21 m), `w1233792151`, `w1234286139`, `w1234286140` không vào `LANDMARK_IDS`, nên tile vẫn vẽ hộp 21 m kiểu nhà hiện đại phủ kín mô hình tay. Sửa ở `inventory.py` (mở rộng `site` như `iconic_inventory.main()`); cần dựng lại ô (main).

## Nguồn
- OSM part tags (levels, roof:shape, roof:colour `#3A5A4D`); ảnh `data/raw/landmarks/refs/iconic/Metropole.jpg` (CC BY-SA 3.0, Gryffindor, sân hồ bơi). Commons tìm thêm ảnh mặt phố bị 429/không ra kết quả lần này: chi tiết mặt phố `verify`.

## Liên quan
- `iconic.py` (`facade`, `front_edge`, `clean`, `metropole` cũ), `inventory.py` (ghi `footprints.json` parts).

## Được dùng bởi
- `iconic.py` `BUILDERS['Metropole']` → `build_iconic.py`, `build_landmarks.py`.

- 2026-12-29: entrance = flat white canopy slab with blank sign band on 4 round columns + steps + topiary (was iron+glass marquise, not as in photo Metropole/01); `_balconies()` white balustrade balconies on every third first-floor bay of the two heritage wings. Shutters/glass colours come from iconic.mats (see iconic.py.md). Budget Metropole 40000 -> 48000 (build_landmarks.BUDGET_HAND).

2026-12-30: `_bay_1901` (ảnh Metropole/01): lô gia tròn-vát có bảng trơn "1901", cách cửa chính 3 nhịp về phía bắc, ban công con tiện trên nóc, 4 trụ áp tường + trán tam giác thấp. LOD0 43.047 tam giác (ngân sách 48k).
